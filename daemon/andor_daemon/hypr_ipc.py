"""Asynchronous Hyprland UNIX socket IPC client (.socket.sock and .socket2.sock)."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any, AsyncIterator


class HyprIPCError(RuntimeError):
    """Raised when Hyprland IPC communication fails."""


class HyprIPC:
    """Async client for Hyprland request socket (.socket.sock) and event stream (.socket2.sock)."""

    def __init__(
        self,
        cmd_socket: Path | None = None,
        event_socket: Path | None = None,
        timeout: float = 2.0,
    ) -> None:
        self._cmd_socket = cmd_socket
        self._event_socket = event_socket
        self.timeout = timeout

    @staticmethod
    def discover_sockets() -> tuple[Path, Path]:
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR")
        sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
        if not runtime_dir or not sig:
            raise HyprIPCError(
                "XDG_RUNTIME_DIR and HYPRLAND_INSTANCE_SIGNATURE must be set inside Hyprland."
            )
        base = Path(runtime_dir) / "hypr" / sig
        return base / ".socket.sock", base / ".socket2.sock"

    @property
    def cmd_socket(self) -> Path:
        if self._cmd_socket is None:
            self._cmd_socket, self._event_socket = self.discover_sockets()
        return self._cmd_socket

    @property
    def event_socket(self) -> Path:
        if self._event_socket is None:
            self._cmd_socket, self._event_socket = self.discover_sockets()
        return self._event_socket

    async def raw_command(self, payload: str) -> str:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(str(self.cmd_socket)),
                timeout=self.timeout,
            )
        except OSError as exc:
            raise HyprIPCError(f"Failed to connect to {self.cmd_socket}: {exc}") from exc

        try:
            writer.write(payload.encode("utf-8"))
            await writer.drain()
            writer.write_eof()
            data = await asyncio.wait_for(reader.read(), timeout=self.timeout)
            return data.decode("utf-8", errors="replace").strip()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def json_command(self, command: str) -> Any:
        raw = await self.raw_command(f"j/{command}")
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError as exc:
            raise HyprIPCError(f"Invalid JSON from Hyprland '{command}': {raw[:120]}") from exc

    @staticmethod
    def _to_lua_dispatch(dispatcher: str, arg: str) -> str | None:
        """Translate legacy Hyprland dispatchers to Hyprland 0.57+ Lua hl.dsp.* expressions."""
        if dispatcher == "workspace":
            ws = int(arg) if arg.isdigit() else json.dumps(arg)
            return f"hl.dsp.focus({{ workspace = {ws} }})"
        if dispatcher == "focusmonitor":
            return f"hl.dsp.focus({{ monitor = {json.dumps(arg)} }})"
        if dispatcher == "movetoworkspace":
            ws = int(arg) if arg.isdigit() else json.dumps(arg)
            return f"hl.dsp.window.move({{ workspace = {ws} }})"
        if dispatcher == "movetoworkspacesilent":
            if "," in arg:
                ws_part, win_part = arg.split(",", 1)
                ws = int(ws_part) if ws_part.isdigit() else json.dumps(ws_part)
                return f"hl.dsp.window.move({{ workspace = {ws}, silent = true, window = {json.dumps(win_part)} }})"
            ws = int(arg) if arg.isdigit() else json.dumps(arg)
            return f"hl.dsp.window.move({{ workspace = {ws}, silent = true }})"
        return None

    async def dispatch(self, dispatcher: str, arg: str = "") -> str:
        cmd = f"dispatch {dispatcher} {arg}".strip()
        resp = await self.raw_command(cmd)
        if resp.lower().startswith("ok"):
            return resp
        lua_expr = self._to_lua_dispatch(dispatcher, arg)
        if lua_expr:
            return await self.raw_command(f"dispatch {lua_expr}")
        return resp

    async def keyword(self, key: str, value: str) -> str:
        return await self.raw_command(f"keyword {key} {value}")

    async def eval_lua(self, code: str) -> str:
        return await self.raw_command(f"eval {code}")

    async def batch(self, commands: list[str]) -> str:
        if not commands:
            return "ok"
        joined = ";".join(commands)
        return await self.raw_command(f"[[BATCH]]{joined}")

    async def set_active_border(self, border_rgba: str) -> str:
        """Set active window border color; supports both keyword and Hyprland 0.57+ Lua eval."""
        resp = await self.keyword("general:col.active_border", border_rgba)
        if resp.lower().startswith("ok"):
            return resp
        lua = f'hl.config({{ general = {{ col = {{ active_border = "{border_rgba}" }} }} }})'
        return await self.eval_lua(lua)

    async def get_monitors(self) -> list[dict[str, Any]]:
        result = await self.json_command("monitors")
        return result if isinstance(result, list) else []

    async def get_workspaces(self) -> list[dict[str, Any]]:
        result = await self.json_command("workspaces")
        return result if isinstance(result, list) else []

    async def get_active_workspace(self) -> dict[str, Any]:
        result = await self.json_command("activeworkspace")
        return result if isinstance(result, dict) else {}

    async def events(self) -> AsyncIterator[tuple[str, str]]:
        """Yield (event_name, event_data) pairs from .socket2.sock with auto-reconnect."""
        while True:
            writer: asyncio.StreamWriter | None = None
            try:
                reader, writer = await asyncio.open_unix_connection(str(self.event_socket))
                while True:
                    line = await reader.readline()
                    if not line:
                        break
                    decoded = line.decode("utf-8", errors="replace").rstrip("\r\n")
                    if ">>" in decoded:
                        event_name, event_data = decoded.split(">>", 1)
                        yield event_name, event_data
            except asyncio.CancelledError:
                raise
            except OSError:
                await asyncio.sleep(1.0)
            finally:
                if writer is not None:
                    writer.close()
                    try:
                        await writer.wait_closed()
                    except OSError:
                        pass
