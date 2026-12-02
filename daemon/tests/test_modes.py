"""Unit tests for Bridge Modes and logical monitor role resolution."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from andor_daemon.modes import MODES, resolve_monitor_roles, workspace_role


class TestModesAndRoles(unittest.TestCase):
    def test_bridge_modes_tokens_match_spec(self) -> None:
        self.assertEqual(MODES["radar"].color_hex, "#D9383A")
        self.assertEqual(MODES["web"].color_hex, "#F59E0B")
        self.assertEqual(MODES["intel"].color_hex, "#06B6D4")
        self.assertEqual(workspace_role(1), "bridge")
        self.assertEqual(workspace_role(4), "holo")
        self.assertEqual(workspace_role(7), "data")
        self.assertIsNone(workspace_role(10))

    def test_single_monitor_laptop(self) -> None:
        monitors = [{"name": "eDP-1", "x": 0, "y": 0, "width": 1366, "height": 768, "transform": 0}]
        roles = resolve_monitor_roles(monitors)
        self.assertEqual(roles.bridge, "eDP-1")
        self.assertIsNone(roles.holo)
        self.assertIsNone(roles.data)
        self.assertFalse(roles.is_multi_monitor())

    def test_three_monitors_geometry_heuristic(self) -> None:
        monitors = [
            {"name": "HDMI-A-1", "x": 0, "y": 200, "width": 1080, "height": 1920, "transform": 1},
            {"name": "DP-1", "x": 1080, "y": 0, "width": 1920, "height": 1080, "transform": 0},
            {"name": "DP-2", "x": 1080, "y": 1080, "width": 1920, "height": 1080, "transform": 2},
        ]
        roles = resolve_monitor_roles(monitors)
        self.assertEqual(roles.data, "HDMI-A-1")
        self.assertEqual(roles.holo, "DP-1")
        self.assertEqual(roles.bridge, "DP-2")
        self.assertTrue(roles.is_multi_monitor())

    def test_explicit_roles_file_overrides_geometry(self) -> None:
        monitors = [
            {"name": "HEADLESS-1", "x": 0, "y": 0, "width": 1920, "height": 1080, "transform": 0},
            {"name": "HEADLESS-2", "x": 1920, "y": 0, "width": 1920, "height": 1080, "transform": 0},
            {"name": "HEADLESS-3", "x": 3840, "y": 0, "width": 1080, "height": 1920, "transform": 1},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            rf = Path(tmp) / "monitors.roles.json"
            rf.write_text(
                json.dumps({"bridge": "HEADLESS-1", "holo": "HEADLESS-2", "data": "HEADLESS-3"}),
                encoding="utf-8",
            )
            roles = resolve_monitor_roles(monitors, roles_file=rf)
            self.assertEqual(roles.bridge, "HEADLESS-1")
            self.assertEqual(roles.holo, "HEADLESS-2")
            self.assertEqual(roles.data, "HEADLESS-3")


if __name__ == "__main__":
    unittest.main()
