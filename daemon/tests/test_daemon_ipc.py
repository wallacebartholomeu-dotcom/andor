"""Async integration tests for AndorDaemon IPC, Bridge Modes, and HOLOTABLE LOCK."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import tempfile
import unittest

from andor_daemon.daemon import AndorDaemon
from andor_daemon.hypr_ipc import HyprIPC


class FakeHyprlandServer:
    """Simulates Hyprland .socket.sock and .socket2.sock on temporary UNIX sockets."""

    def __init__(self, tmp_dir: Path, monitors: list[dict]) -> None:
        self.cmd_path = tmp_dir / ".socket.sock"
        self.evt_path = tmp_dir / ".socket2.sock"
        self.monitors = monitors
        self.commands: list[str] = []
        self._cmd_server: asyncio.AbstractServer | None = None
        self._evt_server: asyncio.AbstractServer | None = None
        self._evt_writers: list[asyncio.StreamWriter] = []

    async def start(self) -> None:
        self._cmd_server = await asyncio.start_unix_server(self._on_cmd, path=str(self.cmd_path))
        self._evt_server = await asyncio.start_unix_server(self._on_evt, path=str(self.evt_path))

    async def stop(self) -> None:
        for w in self._evt_writers:
            w.close()
            try:
                await w.wait_closed()
            except OSError:
                pass
        if self._cmd_server:
            self._cmd_server.close()
            await self._cmd_server.wait_closed()
        if self._evt_server:
            self._evt_server.close()
            await self._evt_server.wait_closed()

    async def _on_evt(self, _r: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._evt_writers.append(writer)

    async def emit_event(self, event_line: str) -> None:
        payload = (event_line + "\n").encode("utf-8")
        for w in list(self._evt_writers):
            w.write(payload)
            await w.drain()

    async def _on_cmd(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        raw = (await reader.read()).decode("utf-8").strip()
        self.commands.append(raw)
        if raw == "j/monitors":
            resp = json.dumps(self.monitors)
        elif raw.startswith("keyword ") or raw.startswith("dispatch ") or raw.startswith("eval "):
            resp = "ok"
        else:
            resp = "ok"
        writer.write(resp.encode("utf-8"))
        await writer.drain()
        writer.close()
        await writer.wait_closed()


class TestAndorDaemonIPC(unittest.IsolatedAsyncioTestCase):
    async def _send_daemon(self, sock: Path, payload: dict) -> dict:
        reader, writer = await asyncio.open_unix_connection(str(sock))
        writer.write((json.dumps(payload) + "\n").encode("utf-8"))
        await writer.drain()
        raw = await reader.readline()
        writer.close()
        await writer.wait_closed()
        return json.loads(raw.decode("utf-8"))

    async def test_bridge_modes_and_holotable_lock_3mon(self) -> None:
        monitors = [
            {"name": "HEADLESS-3", "x": 0, "y": 200, "width": 1080, "height": 1920, "transform": 1, "activeWorkspace": {"id": 7}},
            {"name": "HEADLESS-2", "x": 1080, "y": 0, "width": 1920, "height": 1080, "transform": 0, "activeWorkspace": {"id": 4}},
            {"name": "HEADLESS-1", "x": 1080, "y": 1080, "width": 1920, "height": 1080, "transform": 2, "activeWorkspace": {"id": 1}},
        ]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_hypr = FakeHyprlandServer(tmp_path, monitors)
            await fake_hypr.start()

            ipc = HyprIPC(cmd_socket=fake_hypr.cmd_path, event_socket=fake_hypr.evt_path)
            daemon_sock = tmp_path / "daemon.sock"
            state_path = tmp_path / "state.json"
            daemon = AndorDaemon(
                hypr=ipc,
                socket_path=daemon_sock,
                state_path=state_path,
                roles_path=tmp_path / "nonexistent.json",
                notify_enabled=False,
            )
            await daemon.start()
            await asyncio.sleep(0.05)

            try:
                # 1. Switch to RADAR OPS
                resp = await self._send_daemon(daemon_sock, {"cmd": "mode", "value": "radar"})
                self.assertTrue(resp["ok"])
                self.assertEqual(resp["status"]["mode"], "radar")
                self.assertEqual(resp["status"]["color_hex"], "#D9383A")
                self.assertIn("keyword general:col.active_border rgba(D9383Aff)", fake_hypr.commands)
                self.assertIn("dispatch focusmonitor HEADLESS-2", fake_hypr.commands)
                self.assertIn("dispatch workspace 4", fake_hypr.commands)

                # 2. Activate HOLOTABLE LOCK
                lock_resp = await self._send_daemon(daemon_sock, {"cmd": "lock", "value": "on"})
                self.assertTrue(lock_resp["ok"])
                self.assertTrue(lock_resp["status"]["holo_lock"])
                self.assertEqual(lock_resp["status"]["locked_holo_ws"], 4)

                # 3. Switching to another Holotable workspace (5) must be blocked
                blocked = await self._send_daemon(daemon_sock, {"cmd": "ws", "value": 5})
                self.assertFalse(blocked["ok"])
                self.assertTrue(blocked["blocked"])
                self.assertEqual(blocked["reason"], "HOLOTABLE_LOCKED")

                # 4. Bridge Console workspace (2) must remain allowed
                ok_ws = await self._send_daemon(daemon_sock, {"cmd": "ws", "value": 2})
                self.assertTrue(ok_ws["ok"])
                self.assertIn("dispatch workspace 2", fake_hypr.commands)

                # 5. External Hyprland event trying to switch Holotable to WS 5 triggers revert to WS 4
                fake_hypr.commands.clear()
                await fake_hypr.emit_event("focusedmonv2>>HEADLESS-2,5")
                await asyncio.sleep(0.05)
                self.assertIn("dispatch workspace 4", fake_hypr.commands)

                # 6. New window opened on locked Holotable WS 4 gets redirected to Bridge WS 1
                fake_hypr.commands.clear()
                await fake_hypr.emit_event("openwindow>>deadbeef,4,foot,Terminal")
                await asyncio.sleep(0.05)
                self.assertIn("dispatch movetoworkspacesilent 1,address:0xdeadbeef", fake_hypr.commands)

                # 7. State persisted on disk (synced to 'web' after switching Bridge to WS 2)
                saved = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["mode"], "web")
                self.assertTrue(saved["holo_lock"])
            finally:
                await daemon.stop()
                await fake_hypr.stop()

    async def test_single_monitor_modes_and_holotable_lock_disabled(self) -> None:
        monitors = [
            {"name": "eDP-1", "x": 0, "y": 0, "width": 1366, "height": 768, "transform": 0, "activeWorkspace": {"id": 1}},
        ]

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_hypr = FakeHyprlandServer(tmp_path, monitors)
            await fake_hypr.start()

            ipc = HyprIPC(cmd_socket=fake_hypr.cmd_path, event_socket=fake_hypr.evt_path)
            daemon_sock = tmp_path / "daemon.sock"
            state_path = tmp_path / "state.json"
            # Pre-seed stale holo_lock=True from a previous 3-monitor session
            state_path.write_text(json.dumps({"mode": "intel", "holo_lock": True, "locked_holo_ws": 4}), encoding="utf-8")

            daemon = AndorDaemon(
                hypr=ipc,
                socket_path=daemon_sock,
                state_path=state_path,
                roles_path=tmp_path / "nonexistent.json",
                notify_enabled=False,
            )
            await daemon.start()
            await asyncio.sleep(0.05)

            try:
                # 1. Stale holo_lock must be cleared in single-monitor mode
                st_resp = await self._send_daemon(daemon_sock, {"cmd": "status"})
                self.assertTrue(st_resp["ok"])
                self.assertFalse(st_resp["status"]["multi_monitor"])
                self.assertFalse(st_resp["status"]["holo_lock"])
                self.assertIsNone(st_resp["status"]["workspaces"]["holo"])
                self.assertIsNone(st_resp["status"]["workspaces"]["data"])

                # 2. Modes anchor directly to WS 1/2/3 without focusmonitor
                for mode_id, expected_ws, expected_rgba in (
                    ("radar", 1, "rgba(D9383Aff)"),
                    ("web", 2, "rgba(F59E0Bff)"),
                    ("intel", 3, "rgba(06B6D4ff)"),
                ):
                    fake_hypr.commands.clear()
                    resp = await self._send_daemon(daemon_sock, {"cmd": "mode", "value": mode_id})
                    self.assertTrue(resp["ok"])
                    self.assertEqual(resp["status"]["mode"], mode_id)
                    self.assertIn(f"keyword general:col.active_border {expected_rgba}", fake_hypr.commands)
                    self.assertIn(f"dispatch workspace {expected_ws}", fake_hypr.commands)
                    self.assertFalse(any(c.startswith("dispatch focusmonitor") for c in fake_hypr.commands))

                # 3. Attempting to enable HOLOTABLE LOCK is a safe no-op in single-monitor mode
                lock_resp = await self._send_daemon(daemon_sock, {"cmd": "lock", "value": "on"})
                self.assertTrue(lock_resp["ok"])
                self.assertTrue(lock_resp["disabled"])
                self.assertEqual(lock_resp["reason"], "SINGLE_MONITOR")
                self.assertFalse(lock_resp["status"]["holo_lock"])

                # 4. Workspaces 4..6 and window moves remain completely unrestricted
                fake_hypr.commands.clear()
                ws5 = await self._send_daemon(daemon_sock, {"cmd": "ws", "value": 5})
                self.assertTrue(ws5["ok"])
                self.assertIn("dispatch workspace 5", fake_hypr.commands)

                mws4 = await self._send_daemon(daemon_sock, {"cmd": "move_ws", "value": 4})
                self.assertTrue(mws4["ok"])
                self.assertIn("dispatch movetoworkspace 4", fake_hypr.commands)

                # 5. External openwindow on WS 4 does not redirect windows
                fake_hypr.commands.clear()
                await fake_hypr.emit_event("openwindow>>deadbeef,4,foot,Terminal")
                await asyncio.sleep(0.05)
                self.assertFalse(any("movetoworkspacesilent" in c for c in fake_hypr.commands))

                # 6. Switching to Bridge WS 1/2/3 via Super+1/2/3 or Waybar click syncs mode, border, and state
                fake_hypr.commands.clear()
                ws1 = await self._send_daemon(daemon_sock, {"cmd": "ws", "value": 1})
                self.assertTrue(ws1["ok"])
                st1 = (await self._send_daemon(daemon_sock, {"cmd": "status"}))["status"]
                self.assertEqual(st1["mode"], "radar")
                self.assertEqual(st1["color_hex"], "#D9383A")
                self.assertIn("keyword general:col.active_border rgba(D9383Aff)", fake_hypr.commands)

                # External workspacev2 event (e.g., clicking WS 2 on Waybar) syncs to DEV FORGE
                fake_hypr.commands.clear()
                await fake_hypr.emit_event("workspacev2>>2,2")
                await asyncio.sleep(0.05)
                st2 = (await self._send_daemon(daemon_sock, {"cmd": "status"}))["status"]
                self.assertEqual(st2["mode"], "web")
                self.assertEqual(st2["color_hex"], "#F59E0B")
                self.assertIn("keyword general:col.active_border rgba(F59E0Bff)", fake_hypr.commands)

                # Duplicate workspacev2 for same mode does not re-apply border
                fake_hypr.commands.clear()
                await fake_hypr.emit_event("workspacev2>>2,2")
                await asyncio.sleep(0.05)
                self.assertFalse(any(c.startswith("keyword general:col.active_border") for c in fake_hypr.commands))

                # move_ws to WS 3 does not change active mode
                fake_hypr.commands.clear()
                mws3 = await self._send_daemon(daemon_sock, {"cmd": "move_ws", "value": 3})
                self.assertTrue(mws3["ok"])
                st_after_move = (await self._send_daemon(daemon_sock, {"cmd": "status"}))["status"]
                self.assertEqual(st_after_move["mode"], "web")
            finally:
                await daemon.stop()
                await fake_hypr.stop()

    async def test_hyprland_057_lua_dispatch_fallback(self) -> None:
        """Hyprland 0.57+ rejects legacy 'dispatch workspace N' and expects 'dispatch hl.dsp.*'."""
        monitors = [
            {"name": "eDP-1", "x": 0, "y": 0, "width": 1366, "height": 768, "transform": 0, "activeWorkspace": {"id": 1}},
        ]

        class LuaOnlyFakeHypr(FakeHyprlandServer):
            async def _on_cmd(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
                raw = (await reader.read()).decode("utf-8").strip()
                self.commands.append(raw)
                if raw == "j/monitors":
                    resp = json.dumps(self.monitors)
                elif raw.startswith("dispatch hl.dsp.") or raw.startswith("eval "):
                    resp = "ok"
                elif raw.startswith("dispatch ") or raw.startswith("keyword "):
                    resp = 'error: 3 [string "return hl.dispatch(...)"]:1: syntax error'
                else:
                    resp = "ok"
                writer.write(resp.encode("utf-8"))
                await writer.drain()
                writer.close()
                await writer.wait_closed()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_hypr = LuaOnlyFakeHypr(tmp_path, monitors)
            await fake_hypr.start()

            ipc = HyprIPC(cmd_socket=fake_hypr.cmd_path, event_socket=fake_hypr.evt_path)
            daemon_sock = tmp_path / "daemon.sock"
            daemon = AndorDaemon(
                hypr=ipc,
                socket_path=daemon_sock,
                state_path=tmp_path / "state.json",
                roles_path=tmp_path / "nonexistent.json",
                notify_enabled=False,
            )
            await daemon.start()
            await asyncio.sleep(0.05)
            try:
                fake_hypr.commands.clear()
                resp = await self._send_daemon(daemon_sock, {"cmd": "mode", "value": "web"})
                self.assertTrue(resp["ok"])
                self.assertIn("dispatch hl.dsp.focus({ workspace = 2 })", fake_hypr.commands)

                fake_hypr.commands.clear()
                mws = await self._send_daemon(daemon_sock, {"cmd": "move_ws", "value": 3})
                self.assertTrue(mws["ok"])
                self.assertIn("dispatch hl.dsp.window.move({ workspace = 3 })", fake_hypr.commands)
            finally:
                await daemon.stop()
                await fake_hypr.stop()

    async def test_mode_notification_without_hex_and_radar_app_notifications(self) -> None:
        monitors = [
            {"name": "eDP-1", "x": 0, "y": 0, "width": 1366, "height": 768, "transform": 0, "activeWorkspace": {"id": 2}},
        ]
        captured: list[tuple[str, str]] = []

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            fake_hypr = FakeHyprlandServer(tmp_path, monitors)
            await fake_hypr.start()

            ipc = HyprIPC(cmd_socket=fake_hypr.cmd_path, event_socket=fake_hypr.evt_path)
            daemon_sock = tmp_path / "daemon.sock"
            daemon = AndorDaemon(
                hypr=ipc,
                socket_path=daemon_sock,
                state_path=tmp_path / "state.json",
                roles_path=tmp_path / "nonexistent.json",
                notify_enabled=False,
            )
            daemon._notify = lambda title, body, urgency="low": captured.append((title, body))  # type: ignore[method-assign]
            await daemon.start()
            await asyncio.sleep(0.05)

            try:
                # 'dev' alias maps to 'web' (DEV FORGE) without hex in notification
                resp = await self._send_daemon(daemon_sock, {"cmd": "mode", "value": "dev"})
                self.assertTrue(resp["ok"])
                self.assertEqual(resp["status"]["mode_label"], "DEV FORGE")
                self.assertIn(("ANDOR MODE", "DEV FORGE"), captured)
                self.assertFalse(any("#" in body for _, body in captured))

                # Currently on WS 2 (DEV FORGE): opening TARIS/AIDRA (WS 1) and Chrome/Firefox (WS 3) notifies
                captured.clear()
                await fake_hypr.emit_event("openwindow>>abc1,1,br.mil.decea.icea.python3,TARIS 1.0")
                await fake_hypr.emit_event("openwindow>>abc1_dlg,1,br.mil.decea.icea.python3,Configurações")
                await fake_hypr.emit_event("openwindow>>abc2,1,chrome-127.0.0.1__-Default,Visualizador Radar")
                await fake_hypr.emit_event("openwindow>>abc3,3,google-chrome,Google Chrome")
                await fake_hypr.emit_event("openwindow>>abc4,3,firefox_firefox,Mozilla Firefox")
                # Opening PyCharm on WS 2 while already on WS 2 suppresses redundant toast
                await fake_hypr.emit_event("openwindow>>abc5,2,jetbrains-pycharm,PyCharm")
                await asyncio.sleep(0.05)
                self.assertEqual(captured.count(("RADAR OPS", "TARIS aberto no WS 1")), 1)
                self.assertEqual(captured.count(("RADAR OPS", "BOBAFETT aberto no WS 1")), 1)
                self.assertEqual(captured.count(("INTEL", "Chrome aberto no WS 3")), 1)
                self.assertEqual(captured.count(("INTEL", "Firefox aberto no WS 3")), 1)
                self.assertNotIn(("DEV FORGE", "PyCharm aberto no WS 2"), captured)

                # Switch to WS 3 (INTEL): opening Antigravity on WS 2 notifies
                captured.clear()
                await fake_hypr.emit_event("workspacev2>>3,3")
                await fake_hypr.emit_event("openwindow>>abc6,2,antigravity-app,Antigravity")
                await asyncio.sleep(0.05)
                self.assertEqual(captured, [("ANDOR MODE", "INTEL"), ("DEV FORGE", "Antigravity aberto no WS 2")])

                # Closing dialog keeps TARIS active; closing main window allows notifying on next launch
                captured.clear()
                await fake_hypr.emit_event("closewindow>>abc1_dlg")
                await fake_hypr.emit_event("openwindow>>abc1_dlg2,1,br.mil.decea.icea.python3,Outro Dialog")
                await asyncio.sleep(0.05)
                self.assertEqual(captured, [])

                await fake_hypr.emit_event("closewindow>>abc1_dlg2")
                await fake_hypr.emit_event("closewindow>>abc1")
                await fake_hypr.emit_event("openwindow>>abc7,1,br.mil.decea.icea.python3,TARIS 1.0")
                await asyncio.sleep(0.05)
                self.assertEqual(captured, [("RADAR OPS", "TARIS aberto no WS 1")])
            finally:
                await daemon.stop()
                await fake_hypr.stop()


if __name__ == "__main__":
    unittest.main()
