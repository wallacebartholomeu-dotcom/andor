"""Lightweight zero-dependency system telemetry readers (/proc, CUPS, Local+Zulu clock)."""

from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import time
from typing import Any


_WHOLE_DISK_RE = re.compile(r"^(?:sd[a-z]+|vd[a-z]+|hd[a-z]+|xvd[a-z]+|nvme\d+n\d+|mmcblk\d+)$")


def parse_proc_net_dev(text: str) -> dict[str, tuple[int, int]]:
    """Return {iface: (rx_bytes, tx_bytes)} excluding loopback."""
    stats: dict[str, tuple[int, int]] = {}
    for line in text.splitlines()[2:]:
        if ":" not in line:
            continue
        iface, rest = line.split(":", 1)
        iface = iface.strip()
        if not iface or iface == "lo":
            continue
        cols = rest.split()
        if len(cols) >= 9:
            stats[iface] = (int(cols[0]), int(cols[8]))
    return stats


def parse_proc_stat_cpu(text: str) -> tuple[int, int]:
    """Return (idle_jiffies, total_jiffies) from the aggregate 'cpu' line."""
    for line in text.splitlines():
        if line.startswith("cpu "):
            vals = [int(v) for v in line.split()[1:]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            total = sum(vals)
            return idle, total
    return 0, 0


def parse_proc_meminfo(text: str) -> dict[str, float]:
    """Return memory stats in GiB and percent used."""
    values: dict[str, int] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if parts:
            try:
                values[key] = int(parts[0])
            except ValueError:
                pass

    total_kb = values.get("MemTotal", 0)
    avail_kb = values.get("MemAvailable", values.get("MemFree", 0))
    used_kb = max(0, total_kb - avail_kb)
    pct = (used_kb / total_kb * 100.0) if total_kb > 0 else 0.0
    return {
        "used_gb": round(used_kb / (1024 * 1024), 2),
        "total_gb": round(total_kb / (1024 * 1024), 2),
        "used_pct": round(pct, 1),
    }


def format_rate(bytes_per_sec: float) -> str:
    if bytes_per_sec >= 1024 * 1024:
        return f"{bytes_per_sec / (1024 * 1024):.1f}M"
    if bytes_per_sec >= 1024:
        return f"{bytes_per_sec / 1024:.0f}K"
    return f"{bytes_per_sec:.0f}B"


def read_clock(now: datetime | None = None) -> dict[str, str]:
    local_dt = now.astimezone() if now else datetime.now().astimezone()
    utc_dt = local_dt.astimezone(timezone.utc)
    return {
        "local": local_dt.strftime("%H:%M"),
        "local_sec": local_dt.strftime("%H:%M:%S"),
        "zulu": utc_dt.strftime("%H:%MZ"),
        "date": local_dt.strftime("%Y-%m-%d"),
    }


def read_disk_usage(mount_path: str | Path = "/") -> dict[str, float | str]:
    """Return filesystem consumption (GiB) and usage (%) matching `df` semantics via statvfs."""
    target = str(mount_path)
    try:
        st = os.statvfs(target)
    except OSError:
        return {"mount": target, "used_gb": 0.0, "avail_gb": 0.0, "total_gb": 0.0, "used_pct": 0.0}

    total_b = st.f_blocks * st.f_frsize
    free_b = st.f_bfree * st.f_frsize
    avail_b = st.f_bavail * st.f_frsize
    used_b = max(0, total_b - free_b)
    denom_b = used_b + avail_b
    pct = (used_b / denom_b * 100.0) if denom_b > 0 else 0.0
    gib = 1024 ** 3
    return {
        "mount": target,
        "used_gb": round(used_b / gib, 1),
        "avail_gb": round(avail_b / gib, 1),
        "total_gb": round(total_b / gib, 1),
        "used_pct": round(pct, 1),
    }


def parse_proc_diskstats(text: str) -> tuple[int, int, int]:
    """Return total (read_sectors, write_sectors, io_ms) across whole physical block devices."""
    read_sectors = 0
    write_sectors = 0
    io_ms = 0
    for line in text.splitlines():
        cols = line.split()
        if len(cols) < 13:
            continue
        dev_name = cols[2]
        if not _WHOLE_DISK_RE.match(dev_name):
            continue
        try:
            read_sectors += int(cols[5])
            write_sectors += int(cols[9])
            io_ms += int(cols[12])
        except ValueError:
            continue
    return read_sectors, write_sectors, io_ms


def parse_proc_net_tcp_listening_port(text: str, port: int) -> bool:
    """Return True if any socket in /proc/net/tcp{,6} is in LISTEN (0A) state on `port`."""
    target_hex = f"{port:04X}"
    for line in text.splitlines()[1:]:
        cols = line.split()
        if len(cols) < 4:
            continue
        local_addr = cols[1]
        state = cols[3].upper()
        if state == "0A" and ":" in local_addr and local_addr.rsplit(":", 1)[1].upper() == target_hex:
            return True
    return False


def parse_nmcli_active_vpn(text: str) -> list[str]:
    """Parse `nmcli -t -f NAME,TYPE connection show --active` and return active VPN/WireGuard names."""
    names: list[str] = []
    for line in text.splitlines():
        if ":" not in line:
            continue
        name, conn_type = line.rsplit(":", 1)
        conn_type = conn_type.strip().lower()
        name = name.strip()
        if name and conn_type in ("vpn", "wireguard"):
            names.append(name)
    return names


class TelemetryCollector:
    """Stateful collector computing CPU% and RX/TX deltas with minimal overhead."""

    def __init__(
        self,
        proc_root: Path = Path("/proc"),
        cups_ttl_sec: float = 5.0,
        vpn_ttl_sec: float = 3.0,
        sys_net_root: Path = Path("/sys/class/net"),
    ) -> None:
        self.proc_root = proc_root
        self.cups_ttl_sec = cups_ttl_sec
        self.vpn_ttl_sec = vpn_ttl_sec
        self.sys_net_root = sys_net_root
        self._last_cpu: tuple[int, int] | None = None
        self._last_net: tuple[float, dict[str, tuple[int, int]]] | None = None
        self._last_disk_io: tuple[float, int, int, int] | None = None
        self._last_cups: tuple[float, list[str]] | None = None
        self._last_vpn: tuple[float, list[str]] | None = None

    def read_cpu_pct(self) -> float:
        try:
            text = (self.proc_root / "stat").read_text(encoding="utf-8")
        except OSError:
            return 0.0
        idle, total = parse_proc_stat_cpu(text)
        if self._last_cpu is None:
            self._last_cpu = (idle, total)
            return 0.0
        prev_idle, prev_total = self._last_cpu
        self._last_cpu = (idle, total)
        d_total = total - prev_total
        d_idle = idle - prev_idle
        if d_total <= 0:
            return 0.0
        return round(max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0)), 1)

    def read_mem(self) -> dict[str, float]:
        try:
            text = (self.proc_root / "meminfo").read_text(encoding="utf-8")
        except OSError:
            return {"used_gb": 0.0, "total_gb": 0.0, "used_pct": 0.0}
        return parse_proc_meminfo(text)

    def read_net_rate(self) -> dict[str, Any]:
        now = time.monotonic()
        try:
            text = (self.proc_root / "net" / "dev").read_text(encoding="utf-8")
        except OSError:
            return {"rx_bps": 0.0, "tx_bps": 0.0, "rx_fmt": "0B", "tx_fmt": "0B"}
        current = parse_proc_net_dev(text)
        if self._last_net is None:
            self._last_net = (now, current)
            return {"rx_bps": 0.0, "tx_bps": 0.0, "rx_fmt": "0B", "tx_fmt": "0B"}

        prev_ts, prev = self._last_net
        dt = max(0.05, now - prev_ts)
        self._last_net = (now, current)

        rx_delta = 0
        tx_delta = 0
        for iface, (rx, tx) in current.items():
            if iface in prev:
                p_rx, p_tx = prev[iface]
                rx_delta += max(0, rx - p_rx)
                tx_delta += max(0, tx - p_tx)

        rx_bps = rx_delta / dt
        tx_bps = tx_delta / dt
        return {
            "rx_bps": round(rx_bps, 1),
            "tx_bps": round(tx_bps, 1),
            "rx_fmt": format_rate(rx_bps),
            "tx_fmt": format_rate(tx_bps),
        }

    def read_cups_jobs(self) -> list[str]:
        now = time.monotonic()
        if self._last_cups is not None and (now - self._last_cups[0]) < self.cups_ttl_sec:
            return list(self._last_cups[1])
        jobs: list[str] = []
        try:
            proc = subprocess.run(
                ["lpstat", "-o"],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=False,
            )
            if proc.returncode == 0:
                jobs = [ln.strip() for ln in proc.stdout.splitlines() if ln.strip()]
        except (OSError, subprocess.SubprocessError):
            jobs = []
        self._last_cups = (now, jobs)
        return jobs

    def read_vpn_names(self) -> list[str]:
        now = time.monotonic()
        if self._last_vpn is not None and (now - self._last_vpn[0]) < self.vpn_ttl_sec:
            return list(self._last_vpn[1])
        names: list[str] = []
        try:
            proc = subprocess.run(
                ["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active"],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=False,
            )
            if proc.returncode == 0:
                names = parse_nmcli_active_vpn(proc.stdout)
        except (OSError, subprocess.SubprocessError):
            names = []

        if not names and self.sys_net_root.is_dir():
            try:
                for entry in sorted(self.sys_net_root.iterdir()):
                    if entry.name.startswith(("tun", "wg")):
                        names.append(entry.name)
            except OSError:
                pass

        self._last_vpn = (now, names)
        return names

    def read_disk_io_rate(self) -> dict[str, Any]:
        now = time.monotonic()
        zero = {
            "read_bps": 0.0,
            "write_bps": 0.0,
            "io_bps": 0.0,
            "io_pct": 0.0,
            "read_fmt": "0B",
            "write_fmt": "0B",
            "io_fmt": "0B",
        }
        try:
            text = (self.proc_root / "diskstats").read_text(encoding="utf-8")
        except OSError:
            return zero
        r_sec, w_sec, io_ms = parse_proc_diskstats(text)
        if self._last_disk_io is None:
            self._last_disk_io = (now, r_sec, w_sec, io_ms)
            return zero
        prev_ts, prev_r, prev_w, prev_io_ms = self._last_disk_io
        dt = max(0.05, now - prev_ts)
        self._last_disk_io = (now, r_sec, w_sec, io_ms)

        read_bps = max(0, r_sec - prev_r) * 512.0 / dt
        write_bps = max(0, w_sec - prev_w) * 512.0 / dt
        io_bps = read_bps + write_bps
        io_pct = max(0.0, min(100.0, (max(0, io_ms - prev_io_ms) / (dt * 1000.0)) * 100.0))
        return {
            "read_bps": round(read_bps, 1),
            "write_bps": round(write_bps, 1),
            "io_bps": round(io_bps, 1),
            "io_pct": round(io_pct, 1),
            "read_fmt": format_rate(read_bps),
            "write_fmt": format_rate(write_bps),
            "io_fmt": format_rate(io_bps),
        }

    def read_ssh_status(self) -> dict[str, Any]:
        active = False
        for fname in ("tcp", "tcp6"):
            try:
                text = (self.proc_root / "net" / fname).read_text(encoding="utf-8")
                if parse_proc_net_tcp_listening_port(text, 22):
                    active = True
                    break
            except OSError:
                continue
        ips: list[str] = []
        if active:
            try:
                proc = subprocess.run(
                    ["hostname", "-I"],
                    capture_output=True,
                    text=True,
                    timeout=1.0,
                    check=False,
                )
                if proc.returncode == 0:
                    ips = [tok for tok in proc.stdout.split() if tok]
            except (OSError, subprocess.SubprocessError):
                ips = []
        return {"active": active, "port": 22, "ips": ips}

    def snapshot(self) -> dict[str, Any]:
        cups = self.read_cups_jobs()
        vpn_names = self.read_vpn_names()
        disk = read_disk_usage("/")
        disk.update(self.read_disk_io_rate())
        return {
            "cpu_pct": self.read_cpu_pct(),
            "mem": self.read_mem(),
            "disk": disk,
            "net": self.read_net_rate(),
            "vpn": {"active": bool(vpn_names), "names": vpn_names},
            "ssh": self.read_ssh_status(),
            "cups": {"count": len(cups), "jobs": cups},
            "clock": read_clock(),
        }
