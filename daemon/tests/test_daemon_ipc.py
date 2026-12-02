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

                # 7. State persisted on disk
                saved = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["mode"], "radar")
                self.assertTrue(saved["holo_lock"])
            finally:
                await daemon.stop()
                await fake_hypr.stop()


if __name__ == "__main__":
    unittest.main()
