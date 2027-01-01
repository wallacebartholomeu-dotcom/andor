"""Adaptive battery cutoff tracker and kernel/system diagnostics logger for ANDOR.

Persists lightweight JSONL logs under ~/.local/state/andor/ (never committed to Git):
- battery_history.jsonl      : periodic + state-change samples of BAT0 (%, V, W, health)
- battery_calibration.json   : detects abrupt battery cutoffs across boots and raises
                               the HUD critical red-alert threshold automatically
- diagnostics.jsonl          : kernel/DRM flicker (e.g. i915 FIFO underrun, PSR, GPU resets),
                               thermal/power, OOM, and session crash events
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import time
from typing import Any


DEFAULT_CRITICAL_THRESHOLD_PCT = 20
DEFAULT_WARN_MARGIN_PCT = 8
MAX_ADAPTIVE_THRESHOLD_PCT = 45
MAX_LOG_BYTES = 2 * 1024 * 1024  # 2 MiB rotation cap

_KERNEL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "display_flicker",
        re.compile(
            r"FIFO underrun|PSR|flip_done timed out|vblank wait timed out|GPU HANG|"
            r"i915.*\*ERROR\*|amdgpu.*\*ERROR\*|drm.*\*ERROR\*|PCI CONFIG reset",
            re.IGNORECASE,
        ),
    ),
    (
        "thermal_power",
        re.compile(
            r"thermal|throttl|critical temp|overheating|PM: suspend|ACPI.*battery|power_supply",
            re.IGNORECASE,
        ),
    ),
    (
        "memory_oom",
        re.compile(r"Out of memory|oom-kill|invoked oom-killer", re.IGNORECASE),
    ),
    (
        "crash_fault",
        re.compile(r"segfault|general protection fault|Hyprland.*crash|BUG:|Call Trace:", re.IGNORECASE),
    ),
]


def classify_kernel_line(line: str) -> str | None:
    """Return a diagnostic category if the kernel log line is pertinent, else None."""
    for category, pattern in _KERNEL_PATTERNS:
        if pattern.search(line):
            return category
    return None


def read_boot_id(proc_root: Path = Path("/proc")) -> str:
    try:
        return (proc_root / "sys" / "kernel" / "random" / "boot_id").read_text(encoding="utf-8").strip()
    except OSError:
        return "unknown"


def read_battery_sysfs(power_supply_root: Path = Path("/sys/class/power_supply"), bat_name: str = "BAT0") -> dict[str, Any]:
    """Read live battery metrics from sysfs without external dependencies."""
    bat_dir = power_supply_root / bat_name
    if not bat_dir.is_dir():
        return {"present": False}

    def _read_str(name: str, default: str = "") -> str:
        try:
            return (bat_dir / name).read_text(encoding="utf-8").strip()
        except OSError:
            return default

    def _read_int(name: str, default: int = 0) -> int:
        raw = _read_str(name)
        try:
            return int(raw)
        except ValueError:
            return default

    status = _read_str("status", "Unknown")
    capacity = _read_int("capacity", 0)
    voltage_uv = _read_int("voltage_now", 0)
    current_ua = _read_int("current_now", 0)
    power_uw = _read_int("power_now", 0)

    # Some batteries report charge_* (uAh), others energy_* (uWh)
    charge_now = _read_int("charge_now", 0) or _read_int("energy_now", 0)
    charge_full = _read_int("charge_full", 0) or _read_int("energy_full", 0)
    charge_design = _read_int("charge_full_design", 0) or _read_int("energy_full_design", 0)

    voltage_v = round(voltage_uv / 1_000_000.0, 2) if voltage_uv > 0 else 0.0
    current_a = round(abs(current_ua) / 1_000_000.0, 2) if current_ua != 0 else 0.0
    if power_uw > 0:
        power_w = round(power_uw / 1_000_000.0, 1)
    elif voltage_v > 0 and current_a > 0:
        power_w = round(voltage_v * current_a, 1)
    else:
        power_w = 0.0

    health_pct = round((charge_full / charge_design) * 100.0, 1) if (charge_full > 0 and charge_design > 0) else 0.0

    return {
        "present": True,
        "name": bat_name,
        "status": status,
        "capacity": capacity,
        "voltage_v": voltage_v,
        "current_a": current_a,
        "power_w": power_w,
        "charge_now": charge_now,
        "charge_full": charge_full,
        "health_pct": health_pct,
    }


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.is_file() and path.stat().st_size >= MAX_LOG_BYTES:
            rotated = path.with_suffix(path.suffix + ".1")
            try:
                path.replace(rotated)
            except OSError:
                pass
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError:
        pass


class DiagnosticsTracker:
    """Tracks battery discharge/cutoffs adaptively and records pertinent kernel events."""

    def __init__(
        self,
        state_dir: Path,
        power_supply_root: Path = Path("/sys/class/power_supply"),
        proc_root: Path = Path("/proc"),
        bat_name: str = "BAT0",
    ) -> None:
        self.state_dir = state_dir
        self.power_supply_root = power_supply_root
        self.proc_root = proc_root
        self.bat_name = bat_name

        self.battery_log_path = state_dir / "battery_history.jsonl"
        self.calibration_path = state_dir / "battery_calibration.json"
        self.diagnostics_log_path = state_dir / "diagnostics.jsonl"
        self.journal_cursor_path = state_dir / "journal.cursor"

        self.boot_id = read_boot_id(proc_root)
        self.calibration: dict[str, Any] = {
            "critical_threshold_pct": DEFAULT_CRITICAL_THRESHOLD_PCT,
            "warn_margin_pct": DEFAULT_WARN_MARGIN_PCT,
            "cutoff_events": [],
            "last_seen": None,
            "clean_shutdown": True,
        }
        self._last_bat_log_ts: float = 0.0
        self._last_bat_cap: int | None = None
        self._last_bat_status: str | None = None
        self._critical_notified_cap: int | None = None

        self._load_and_check_abrupt_cutoff()

    def _load_and_check_abrupt_cutoff(self) -> None:
        if self.calibration_path.is_file():
            try:
                loaded = json.loads(self.calibration_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.calibration.update(loaded)
            except (OSError, json.JSONDecodeError, TypeError):
                pass

        last_seen = self.calibration.get("last_seen")
        was_clean = bool(self.calibration.get("clean_shutdown", True))

        if (
            isinstance(last_seen, dict)
            and not was_clean
            and last_seen.get("boot_id")
            and last_seen.get("boot_id") != self.boot_id
            and str(last_seen.get("status", "")).lower() == "discharging"
        ):
            cap = int(last_seen.get("capacity", 0))
            if 0 <= cap <= 50:
                event = {
                    "detected_at": _now_iso(),
                    "previous_boot_id": last_seen.get("boot_id"),
                    "last_sample_ts": last_seen.get("ts"),
                    "cutoff_capacity_pct": cap,
                    "cutoff_voltage_v": last_seen.get("voltage_v", 0.0),
                    "cutoff_power_w": last_seen.get("power_w", 0.0),
                }
                events = list(self.calibration.get("cutoff_events") or [])
                events.append(event)
                self.calibration["cutoff_events"] = events[-20:]

                margin = int(self.calibration.get("warn_margin_pct", DEFAULT_WARN_MARGIN_PCT))
                max_cutoff = max(int(e.get("cutoff_capacity_pct", 0)) for e in self.calibration["cutoff_events"])
                new_thresh = min(MAX_ADAPTIVE_THRESHOLD_PCT, max(DEFAULT_CRITICAL_THRESHOLD_PCT, max_cutoff + margin))
                self.calibration["critical_threshold_pct"] = new_thresh

                _append_jsonl(
                    self.diagnostics_log_path,
                    {
                        "ts": _now_iso(),
                        "boot_id": self.boot_id,
                        "category": "abrupt_battery_cutoff",
                        "message": (
                            f"Desligamento abrupto detectado no boot anterior em {cap}% "
                            f"({last_seen.get('voltage_v', 0.0)}V). Novo limiar crítico: {new_thresh}%."
                        ),
                        "detail": event,
                    },
                )

        # Mark session active (unclean until stop() is called cleanly)
        self.calibration["clean_shutdown"] = False
        self._save_calibration()

    def _save_calibration(self) -> None:
        try:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.calibration_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self.calibration, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(self.calibration_path)
        except OSError:
            pass

    def mark_clean_shutdown(self) -> None:
        self.calibration["clean_shutdown"] = True
        self._save_calibration()

    @property
    def critical_threshold_pct(self) -> int:
        return int(self.calibration.get("critical_threshold_pct", DEFAULT_CRITICAL_THRESHOLD_PCT))

    def get_battery_snapshot(self) -> dict[str, Any]:
        info = read_battery_sysfs(self.power_supply_root, self.bat_name)
        if not info.get("present"):
            return info
        crit = self.critical_threshold_pct
        warn = min(60, crit + 7)
        cutoffs = self.calibration.get("cutoff_events") or []
        last_cutoff = cutoffs[-1]["cutoff_capacity_pct"] if cutoffs else None
        info["critical_threshold_pct"] = crit
        info["warning_threshold_pct"] = warn
        info["cutoff_count"] = len(cutoffs)
        info["last_cutoff_pct"] = last_cutoff
        return info

    def poll_battery(self) -> dict[str, Any]:
        """Sample BAT0, persist history/last_seen, and return optional alert payload."""
        info = self.get_battery_snapshot()
        if not info.get("present"):
            return {"info": info, "alert": None}

        now = time.monotonic()
        cap = int(info["capacity"])
        status = str(info["status"])
        discharging = status.lower() == "discharging"

        # Log every 30s while discharging (or on any %/status change), every 120s otherwise
        interval = 30.0 if discharging else 120.0
        changed = (cap != self._last_bat_cap) or (status != self._last_bat_status)
        if changed or (now - self._last_bat_log_ts) >= interval:
            sample = {
                "ts": _now_iso(),
                "boot_id": self.boot_id,
                "status": status,
                "capacity": cap,
                "voltage_v": info["voltage_v"],
                "current_a": info["current_a"],
                "power_w": info["power_w"],
                "charge_now": info["charge_now"],
                "charge_full": info["charge_full"],
                "health_pct": info["health_pct"],
            }
            _append_jsonl(self.battery_log_path, sample)
            self.calibration["last_seen"] = sample
            self._save_calibration()
            self._last_bat_log_ts = now
            self._last_bat_cap = cap
            self._last_bat_status = status

        alert: tuple[str, str, str] | None = None
        crit = int(info["critical_threshold_pct"])
        if discharging and cap <= crit:
            if self._critical_notified_cap is None or cap <= self._critical_notified_cap - 2:
                self._critical_notified_cap = cap
                last_c = info.get("last_cutoff_pct")
                extra = f" (último corte registrado: {last_c}%)" if last_c is not None else ""
                alert = (
                    "BATERIA CRÍTICA",
                    f"Carga em {cap}% ({info['voltage_v']:.2f}V) — limiar {crit}%{extra}. Conecte o carregador!",
                    "critical",
                )
        elif not discharging or cap > crit + 2:
            self._critical_notified_cap = None

        return {"info": info, "alert": alert}

    def poll_kernel_diagnostics(self) -> int:
        """Harvest new pertinent kernel events via journalctl cursor without keeping a daemon subprocess."""
        cmd = ["journalctl", "-k", "--no-pager", "-o", "short-iso"]
        if self.journal_cursor_path.is_file():
            cmd += ["--cursor-file", str(self.journal_cursor_path)]
        else:
            self.state_dir.mkdir(parents=True, exist_ok=True)
            cmd += ["-b", "0", "--cursor-file", str(self.journal_cursor_path)]

        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3.0, check=False)
        except (OSError, subprocess.SubprocessError):
            return 0

        if proc.returncode != 0 or not proc.stdout:
            return 0

        logged = 0
        for line in proc.stdout.splitlines():
            category = classify_kernel_line(line)
            if not category:
                continue
            _append_jsonl(
                self.diagnostics_log_path,
                {
                    "ts": _now_iso(),
                    "boot_id": self.boot_id,
                    "category": category,
                    "message": line.strip(),
                },
            )
            logged += 1
        return logged
