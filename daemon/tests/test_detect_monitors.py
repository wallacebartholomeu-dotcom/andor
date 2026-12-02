"""Tests for scripts/detect-monitors.sh calibration output and Hyprland Lua syntax."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DETECT_SCRIPT = REPO_ROOT / "scripts" / "detect-monitors.sh"
BRIDGE_PROFILE = REPO_ROOT / "config" / "hypr" / "profiles" / "bridge-3mon.lua"


class TestDetectMonitors(unittest.TestCase):
    def test_generates_valid_lua_and_roles_json_for_3_monitors(self) -> None:
        sample_monitors = [
            {
                "name": "HDMI-A-1",
                "make": "Portable",
                "model": "15.6-FHD",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.0,
                "x": 0,
                "y": 0,
                "transform": 1,
                "disabled": False,
            },
            {
                "name": "DP-1",
                "make": "AOC",
                "model": "24G2",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.0,
                "x": 1080,
                "y": 0,
                "transform": 0,
                "disabled": False,
            },
            {
                "name": "DP-2",
                "make": "AOC",
                "model": "24G2",
                "width": 1920,
                "height": 1080,
                "refreshRate": 60.0,
                "x": 1080,
                "y": 1080,
                "transform": 2,
                "disabled": False,
            },
        ]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            mon_json = tmp_path / "monitors.json"
            out_dir = tmp_path / "andor_cfg"
            mon_json.write_text(json.dumps(sample_monitors), encoding="utf-8")

            proc = subprocess.run(
                [
                    str(DETECT_SCRIPT),
                    "--non-interactive",
                    "--from-json",
                    str(mon_json),
                    "--output-dir",
                    str(out_dir),
                    "--data-transform",
                    "1",
                    "--data-scale",
                    "1.25",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)

            roles = json.loads((out_dir / "monitors.roles.json").read_text(encoding="utf-8"))
            self.assertEqual(roles, {"bridge": "DP-2", "holo": "DP-1", "data": "HDMI-A-1"})

            lua_text = (out_dir / "monitors.local.lua").read_text(encoding="utf-8")
            self.assertIn('output = "DP-2"', lua_text)
            self.assertIn("transform = 2", lua_text)
            self.assertIn('position = "864x1080"', lua_text)  # round(1080 / 1.25) == 864
            self.assertIn("scale = 1.25", lua_text)

            # Verify generated monitors.local.lua + bridge-3mon.lua directly with Hyprland 0.57 parser
            if shutil.which("Hyprland"):
                fake_home = tmp_path / "home"
                cfg_andor = fake_home / ".config" / "andor"
                cfg_andor.mkdir(parents=True)
                shutil.copy2(out_dir / "monitors.local.lua", cfg_andor / "monitors.local.lua")

                fake_runtime = tmp_path / "runtime"
                fake_runtime.mkdir(mode=0o700)
                env = {
                    "HOME": str(fake_home),
                    "XDG_RUNTIME_DIR": str(fake_runtime),
                    "PATH": "/usr/bin:/bin",
                }
                verify = subprocess.run(
                    ["Hyprland", "--verify-config", "-c", str(BRIDGE_PROFILE)],
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(verify.returncode, 0, verify.stdout + verify.stderr)
                self.assertIn("config ok", verify.stdout)


if __name__ == "__main__":
    unittest.main()
