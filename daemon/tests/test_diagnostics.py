"""Unit tests for adaptive battery cutoff calibration and kernel diagnostics classifier."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from andor_daemon.diagnostics import (
    DEFAULT_CRITICAL_THRESHOLD_PCT,
    DiagnosticsTracker,
    classify_kernel_line,
)


def _write_fake_bat(ps_root: Path, status: str, capacity: int, voltage_uv: int = 11200000) -> None:
    bat = ps_root / "BAT0"
    bat.mkdir(parents=True, exist_ok=True)
    (bat / "status").write_text(status + "\n", encoding="utf-8")
    (bat / "capacity").write_text(f"{capacity}\n", encoding="utf-8")
    (bat / "voltage_now").write_text(f"{voltage_uv}\n", encoding="utf-8")
    (bat / "current_now").write_text("1200000\n", encoding="utf-8")
    (bat / "charge_now").write_text("500000\n", encoding="utf-8")
    (bat / "charge_full").write_text("2820000\n", encoding="utf-8")
    (bat / "charge_full_design").write_text("3684000\n", encoding="utf-8")


def _write_fake_boot_id(proc_root: Path, boot_id: str) -> None:
    p = proc_root / "sys" / "kernel" / "random"
    p.mkdir(parents=True, exist_ok=True)
    (p / "boot_id").write_text(boot_id + "\n", encoding="utf-8")


class TestDiagnosticsTracker(unittest.TestCase):
    def test_classify_kernel_lines(self) -> None:
        self.assertEqual(
            classify_kernel_line("Jan 01 15:47:36 host kernel: i915 0000:00:02.0: [drm] *ERROR* CPU pipe A FIFO underrun"),
            "display_flicker",
        )
        self.assertEqual(
            classify_kernel_line("Jan 01 15:44:52 host kernel: amdgpu 0000:01:00.0: PCI CONFIG reset"),
            "display_flicker",
        )
        self.assertEqual(
            classify_kernel_line("Jan 01 15:44:49 host kernel: PM: suspend entry (deep)"),
            "thermal_power",
        )
        self.assertEqual(
            classify_kernel_line("Jan 01 16:00:00 host kernel: Out of memory: Killed process 1234"),
            "memory_oom",
        )
        self.assertIsNone(classify_kernel_line("Jan 01 16:00:00 host kernel: wlo1: associated"))

    def test_detects_abrupt_cutoff_and_raises_critical_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            state_dir = root / "state"
            ps_root = root / "power_supply"
            proc_root = root / "proc"

            # Boot 1: discharging at 16%, then abrupt power loss (no mark_clean_shutdown)
            _write_fake_boot_id(proc_root, "boot-1111")
            _write_fake_bat(ps_root, "Discharging", 16, voltage_uv=10850000)
            t1 = DiagnosticsTracker(state_dir=state_dir, power_supply_root=ps_root, proc_root=proc_root)
            self.assertEqual(t1.critical_threshold_pct, DEFAULT_CRITICAL_THRESHOLD_PCT)
            res = t1.poll_battery()
            self.assertIsNotNone(res["alert"])  # 16% <= 20% default critical

            # Boot 2: starts charging at 15% with a new boot_id -> detects cutoff at 16% -> threshold = 16 + 8 = 24%
            _write_fake_boot_id(proc_root, "boot-2222")
            _write_fake_bat(ps_root, "Charging", 15, voltage_uv=11700000)
            t2 = DiagnosticsTracker(state_dir=state_dir, power_supply_root=ps_root, proc_root=proc_root)
            self.assertEqual(t2.critical_threshold_pct, 24)
            snap = t2.get_battery_snapshot()
            self.assertEqual(snap["cutoff_count"], 1)
            self.assertEqual(snap["last_cutoff_pct"], 16)
            self.assertEqual(snap["critical_threshold_pct"], 24)

            diag_lines = (state_dir / "diagnostics.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(diag_lines), 1)
            self.assertEqual(json.loads(diag_lines[0])["category"], "abrupt_battery_cutoff")

            # Clean shutdown in Boot 2 must NOT trigger a false cutoff in Boot 3
            _write_fake_bat(ps_root, "Discharging", 30)
            t2.poll_battery()
            t2.mark_clean_shutdown()

            _write_fake_boot_id(proc_root, "boot-3333")
            t3 = DiagnosticsTracker(state_dir=state_dir, power_supply_root=ps_root, proc_root=proc_root)
            self.assertEqual(t3.critical_threshold_pct, 24)
            self.assertEqual(t3.get_battery_snapshot()["cutoff_count"], 1)


if __name__ == "__main__":
    unittest.main()
