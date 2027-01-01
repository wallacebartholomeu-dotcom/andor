"""ANDOR asynchronous orchestration daemon (Bridge Modes + HOLOTABLE LOCK + IPC server)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from pathlib import Path
import signal
from typing import Any

from .diagnostics import DiagnosticsTracker
from .hypr_ipc import HyprIPC, HyprIPCError
from .hud import NEXT_MODE
from .modes import (
    BRIDGE_WS_TO_MODE,
    DEFAULT_MODE_ID,
    HOLO_WS_RANGE,
    LOCK_COLOR_HEX,
    MODES,
    MonitorRoles,
    resolve_monitor_roles,
    workspace_role,
)
from .telemetry import TelemetryCollector

LOG = logging.getLogger("andor-daemon")

# Window classes routed silently to dedicated mode workspaces (triggers mako toast on first window)
ROUTED_APPS: dict[str, tuple[str, str]] = {
    "br.mil.decea.icea.python3": ("RADAR OPS", "TARIS"),
    "chrome-127.0.0.1__-Default": ("RADAR OPS", "BOBAFETT"),
    "antigravity-app": ("DEV FORGE", "Antigravity"),
    "jetbrains-pycharm": ("DEV FORGE", "PyCharm"),
    "google-chrome": ("INTEL", "Chrome"),
    "firefox_firefox": ("INTEL", "Firefox"),
    "firefox": ("INTEL", "Firefox"),
}

MODE_ALIASES: dict[str, str] = {
    "dev": "web",
}


def default_socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/tmp/andor-{os.getuid()}")
    return Path(runtime) / "andor" / "daemon.sock"


def default_state_path() -> Path:
    state_home = os.environ.get("XDG_STATE_HOME", str(Path.home() / ".local" / "state"))
    return Path(state_home) / "andor" / "state.json"


def default_roles_path() -> Path:
    cfg_home = os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))
    return Path(cfg_home) / "andor" / "monitors.roles.json"


class AndorDaemon:
    """Core ANDOR daemon bridging Hyprland IPC, Bridge Modes, HOLOTABLE LOCK, and HUD."""

    def __init__(
        self,
        hypr: HyprIPC | None = None,
        socket_path: Path | None = None,
        state_path: Path | None = None,
        roles_path: Path | None = None,
        telemetry: TelemetryCollector | None = None,
        diagnostics: DiagnosticsTracker | None = None,
        notify_enabled: bool = True,
    ) -> None:
        self.hypr = hypr or HyprIPC()
        self.socket_path = socket_path or default_socket_path()
        self.state_path = state_path or default_state_path()
        self.roles_path = roles_path or default_roles_path()
        self.telemetry = telemetry or TelemetryCollector()
        self.diagnostics = diagnostics or DiagnosticsTracker(state_dir=self.state_path.parent)
        self.notify_enabled = notify_enabled

        self.mode_id: str = DEFAULT_MODE_ID
        self.holo_lock: bool = False
        self.locked_holo_ws: int = MODES[DEFAULT_MODE_ID].holo_ws
        self.roles: MonitorRoles = MonitorRoles()
        self.monitor_workspaces: dict[str, int] = {}

        self._server: asyncio.AbstractServer | None = None
        self._event_task: asyncio.Task[None] | None = None
        self._diagnostics_task: asyncio.Task[None] | None = None
        self._reverting_lock: bool = False
        self._open_routed_windows: dict[str, set[str]] = {}
        self._active_ws: int | None = None
        self.pid_path: Path = self.socket_path.with_suffix(".pid")
        self._load_state()

    def _claim_singleton_pid(self) -> None:
        """Terminate any stale previous andor-daemon instance to prevent duplicate RAM usage."""
        if not self.notify_enabled:
            return
        if self.pid_path.is_file():
            try:
                old_pid = int(self.pid_path.read_text(encoding="utf-8").strip())
                if old_pid != os.getpid():
                    os.kill(old_pid, signal.SIGTERM)
            except (ValueError, OSError):
                pass
        try:
            self.pid_path.parent.mkdir(parents=True, exist_ok=True)
            self.pid_path.write_text(f"{os.getpid()}\n", encoding="utf-8")
        except OSError:
            pass

    def _load_state(self) -> None:
        if not self.state_path.is_file():
            return
        try:
            data = json.loads(self.state_path.read_text(encoding="utf-8"))
            if data.get("mode") in MODES:
                self.mode_id = str(data["mode"])
            self.holo_lock = bool(data.get("holo_lock", False))
            if isinstance(data.get("locked_holo_ws"), int):
                self.locked_holo_ws = int(data["locked_holo_ws"])
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    def _save_state(self) -> None:
        try:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.state_path.with_suffix(".json.tmp")
            payload = {
                "mode": self.mode_id,
                "holo_lock": self.holo_lock,
                "locked_holo_ws": self.locked_holo_ws,
                "roles": self.roles.to_dict(),
            }
            tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
            tmp.replace(self.state_path)
        except OSError as exc:
            LOG.warning("Failed to persist state: %s", exc)

    def _notify(self, title: str, body: str, urgency: str = "low") -> None:
        if not self.notify_enabled:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self._run_notify(title, body, urgency))
        except RuntimeError:
            pass

    @staticmethod
    async def _run_notify(title: str, body: str, urgency: str) -> None:
        try:
            proc = await asyncio.create_subprocess_exec(
                "notify-send", "-u", urgency, "-t", "2000", title, body,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
        except OSError:
            pass

    def _signal_waybar(self) -> None:
        """Send SIGRTMIN+8 directly via /proc (no subprocess, no zombies)."""
        if not self.notify_enabled:
            return
        uid = os.getuid()
        sig = signal.SIGRTMIN + 8
        proc_root = Path("/proc")
        for entry in proc_root.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                if entry.stat().st_uid != uid:
                    continue
                if (entry / "comm").read_text(encoding="utf-8").strip() == "waybar":
                    os.kill(int(entry.name), sig)
            except OSError:
                continue

    async def refresh_monitors(self) -> MonitorRoles:
        try:
            monitors = await self.hypr.get_monitors()
        except HyprIPCError as exc:
            LOG.warning("Unable to query monitors: %s", exc)
            return self.roles

        self.roles = resolve_monitor_roles(monitors, self.roles_path)
        if not self.roles.is_multi_monitor() and self.holo_lock:
            self.holo_lock = False
        self.monitor_workspaces.clear()
        for mon in monitors:
            name = str(mon.get("name", ""))
            ws = mon.get("activeWorkspace") or {}
            ws_id = ws.get("id")
            if name and isinstance(ws_id, int):
                self.monitor_workspaces[name] = ws_id
                if mon.get("focused") or len(monitors) == 1:
                    self._active_ws = ws_id
        return self.roles

    def _current_bridge_ws(self) -> int:
        if self.roles.bridge and self.roles.bridge in self.monitor_workspaces:
            return self.monitor_workspaces[self.roles.bridge]
        return MODES[self.mode_id].bridge_ws

    def _current_holo_ws(self) -> int:
        if self.roles.holo and self.roles.holo in self.monitor_workspaces:
            return self.monitor_workspaces[self.roles.holo]
        return MODES[self.mode_id].holo_ws

    async def apply_mode(self, mode_id: str, force_holo: bool = False) -> dict[str, Any]:
        mode_key = mode_id.lower().strip()
        mode_key = MODE_ALIASES.get(mode_key, mode_key)
        if mode_key == "cycle":
            mode_key = NEXT_MODE.get(self.mode_id, DEFAULT_MODE_ID)
        if mode_key not in MODES:
            return {"ok": False, "error": f"Unknown mode '{mode_id}'. Valid: {', '.join(MODES)}, dev, cycle"}

        mode = MODES[mode_key]
        self.mode_id = mode.id
        await self.refresh_monitors()

        try:
            await self.hypr.set_active_border(mode.border_rgba)
            if self.roles.is_multi_monitor():
                if self.roles.data:
                    await self.hypr.dispatch("focusmonitor", self.roles.data)
                    await self.hypr.dispatch("workspace", str(mode.data_ws))
                if self.roles.holo and (not self.holo_lock or force_holo):
                    await self.hypr.dispatch("focusmonitor", self.roles.holo)
                    await self.hypr.dispatch("workspace", str(mode.holo_ws))
                    self.locked_holo_ws = mode.holo_ws
                if self.roles.bridge:
                    await self.hypr.dispatch("focusmonitor", self.roles.bridge)
                    await self.hypr.dispatch("workspace", str(mode.bridge_ws))
            else:
                # Single-screen laptop dev: switch to the mode's primary bridge workspace
                await self.hypr.dispatch("workspace", str(mode.bridge_ws))
            self._active_ws = mode.bridge_ws
        except HyprIPCError as exc:
            return {"ok": False, "error": str(exc)}

        self._save_state()
        self._signal_waybar()
        self._notify("ANDOR MODE", mode.label)
        return {"ok": True, "status": self.get_status()}

    async def set_holo_lock(self, action: str) -> dict[str, Any]:
        act = action.lower().strip()
        if act == "toggle":
            new_state = not self.holo_lock
        elif act in ("on", "true", "1"):
            new_state = True
        elif act in ("off", "false", "0"):
            new_state = False
        else:
            return {"ok": False, "error": f"Invalid lock action '{action}'. Use on|off|toggle."}

        await self.refresh_monitors()
        if not self.roles.is_multi_monitor():
            self.holo_lock = False
            self._save_state()
            self._signal_waybar()
            return {
                "ok": True,
                "disabled": True,
                "reason": "SINGLE_MONITOR",
                "status": self.get_status(),
            }

        self.holo_lock = new_state
        if self.holo_lock:
            self.locked_holo_ws = self._current_holo_ws()

        self._save_state()
        self._signal_waybar()
        label = f"LOCKED (WS {self.locked_holo_ws})" if self.holo_lock else "UNLOCKED"
        self._notify("HOLOTABLE", label, urgency="normal" if self.holo_lock else "low")
        return {"ok": True, "status": self.get_status()}

    def _is_blocked_by_holo_lock(self, ws_id: int) -> bool:
        if not self.holo_lock or not self.roles.is_multi_monitor():
            return False
        return ws_id in HOLO_WS_RANGE and ws_id != self.locked_holo_ws

    async def _sync_mode_for_bridge_ws(self, ws_id: int) -> bool:
        """Sync active Bridge Mode (border color, HUD label, state, toast) when switching to WS 1/2/3."""
        target_mode_id = BRIDGE_WS_TO_MODE.get(ws_id)
        if not target_mode_id or target_mode_id == self.mode_id:
            return False
        mode = MODES[target_mode_id]
        self.mode_id = mode.id
        try:
            await self.hypr.set_active_border(mode.border_rgba)
        except HyprIPCError as exc:
            LOG.warning("Failed to sync border for WS %s: %s", ws_id, exc)
        self._save_state()
        self._signal_waybar()
        self._notify("ANDOR MODE", mode.label)
        return True

    async def switch_workspace(self, ws_id: int, move_window: bool = False) -> dict[str, Any]:
        if not (1 <= ws_id <= 9):
            return {"ok": False, "error": f"Workspace must be 1..9, got {ws_id}"}

        if self._is_blocked_by_holo_lock(ws_id):
            self._notify(
                "HOLOTABLE LOCKED",
                f"Blocked workspace {ws_id} (locked on WS {self.locked_holo_ws}). Press Super+L to unlock.",
            )
            return {
                "ok": False,
                "blocked": True,
                "reason": "HOLOTABLE_LOCKED",
                "locked_holo_ws": self.locked_holo_ws,
            }

        # Also block moving windows into the locked Holotable workspace itself
        if move_window and self.holo_lock and self.roles.is_multi_monitor() and ws_id in HOLO_WS_RANGE:
            self._notify(
                "HOLOTABLE LOCKED",
                f"Blocked moving window to Holotable WS {ws_id}. Press Super+L to unlock.",
            )
            return {
                "ok": False,
                "blocked": True,
                "reason": "HOLOTABLE_LOCKED",
                "locked_holo_ws": self.locked_holo_ws,
            }

        dispatcher = "movetoworkspace" if move_window else "workspace"
        try:
            await self.hypr.dispatch(dispatcher, str(ws_id))
        except HyprIPCError as exc:
            return {"ok": False, "error": str(exc)}

        if not move_window:
            self._active_ws = ws_id
            synced = await self._sync_mode_for_bridge_ws(ws_id)
            if not synced:
                self._signal_waybar()
        else:
            self._signal_waybar()
        return {"ok": True, "workspace": ws_id, "action": dispatcher}

    def get_status(self) -> dict[str, Any]:
        mode = MODES[self.mode_id]
        multi = self.roles.is_multi_monitor()
        ws_by_role: dict[str, int | None] = {
            "bridge": self.monitor_workspaces.get(self.roles.bridge or "", mode.bridge_ws),
            "holo": (
                self.monitor_workspaces.get(self.roles.holo, self.locked_holo_ws if self.holo_lock else mode.holo_ws)
                if self.roles.holo
                else None
            ),
            "data": (
                self.monitor_workspaces.get(self.roles.data, mode.data_ws)
                if self.roles.data
                else None
            ),
        }
        return {
            "mode": mode.id,
            "mode_label": mode.label,
            "color_hex": mode.color_hex,
            "lock_color_hex": LOCK_COLOR_HEX,
            "holo_lock": self.holo_lock if multi else False,
            "locked_holo_ws": self.locked_holo_ws,
            "roles": self.roles.to_dict(),
            "workspaces": ws_by_role,
            "multi_monitor": multi,
        }

    async def handle_request(self, req: dict[str, Any]) -> dict[str, Any]:
        cmd = str(req.get("cmd", "")).strip().lower()
        if cmd == "mode":
            return await self.apply_mode(
                str(req.get("value", "")),
                force_holo=bool(req.get("force_holo", False)),
            )
        if cmd == "lock":
            return await self.set_holo_lock(str(req.get("value", "toggle")))
        if cmd == "ws":
            try:
                ws_id = int(req.get("value", 0))
            except (TypeError, ValueError):
                return {"ok": False, "error": "Invalid workspace id"}
            return await self.switch_workspace(ws_id, move_window=False)
        if cmd == "move_ws":
            try:
                ws_id = int(req.get("value", 0))
            except (TypeError, ValueError):
                return {"ok": False, "error": "Invalid workspace id"}
            return await self.switch_workspace(ws_id, move_window=True)
        if cmd == "status":
            await self.refresh_monitors()
            return {"ok": True, "status": self.get_status()}
        if cmd == "telemetry":
            snap = self.telemetry.snapshot()
            snap["battery"] = self.diagnostics.get_battery_snapshot()
            return {"ok": True, "telemetry": snap}
        if cmd == "reload_roles":
            await self.refresh_monitors()
            self._save_state()
            self._signal_waybar()
            return {"ok": True, "status": self.get_status()}
        return {"ok": False, "error": f"Unknown command: {cmd}"}

    async def _handle_client(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            raw = await asyncio.wait_for(reader.readline(), timeout=2.0)
            if not raw:
                return
            try:
                req = json.loads(raw.decode("utf-8"))
                resp = await self.handle_request(req)
            except json.JSONDecodeError:
                resp = {"ok": False, "error": "Malformed JSON request"}
            writer.write((json.dumps(resp) + "\n").encode("utf-8"))
            await writer.drain()
        except (asyncio.TimeoutError, OSError):
            pass
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass

    async def _handle_hypr_event(self, event_name: str, data: str) -> None:
        if event_name in ("monitoradded", "monitorremoved", "monitoraddedv2", "monitorremovedv2"):
            await self.refresh_monitors()
            self._save_state()
            self._signal_waybar()
            return

        if event_name in ("focusedmon", "focusedmonv2"):
            parts = data.split(",")
            if len(parts) >= 2:
                mon_name = parts[0]
                try:
                    ws_id = int(parts[1])
                except ValueError:
                    return
                self.monitor_workspaces[mon_name] = ws_id
                self._active_ws = ws_id
                await self._enforce_holo_lock_ws(mon_name, ws_id)
                self._signal_waybar()
            return

        if event_name in ("workspace", "workspacev2"):
            parts = data.split(",")
            try:
                ws_id = int(parts[0])
            except ValueError:
                return
            self._active_ws = ws_id
            if self.holo_lock and self.roles.is_multi_monitor() and ws_id in HOLO_WS_RANGE and ws_id != self.locked_holo_ws:
                await self._enforce_holo_lock_ws(self.roles.holo, ws_id)
            synced = await self._sync_mode_for_bridge_ws(ws_id)
            if not synced:
                self._signal_waybar()
            return

        if event_name == "closewindow":
            addr = data.strip()
            for addrs in self._open_routed_windows.values():
                addrs.discard(addr)
            return

        if event_name == "openwindow":
            # openwindow>>ADDRESS,WORKSPACENAME,WINDOWCLASS,WINDOWTITLE
            parts = data.split(",", 3)
            if len(parts) >= 3:
                addr, ws_str, win_class = parts[0], parts[1], parts[2]
                routed = ROUTED_APPS.get(win_class)
                if routed:
                    mode_label, app_label = routed
                    tracked = self._open_routed_windows.setdefault(win_class, set())
                    first_window = len(tracked) == 0
                    tracked.add(addr)
                    already_here = (
                        not self.roles.is_multi_monitor()
                        and self._active_ws is not None
                        and ws_str == str(self._active_ws)
                    )
                    if first_window and not already_here:
                        self._notify(mode_label, f"{app_label} aberto no WS {ws_str}")

                if self.holo_lock and self.roles.is_multi_monitor():
                    try:
                        ws_id = int(ws_str)
                    except ValueError:
                        return
                    if ws_id in HOLO_WS_RANGE:
                        target_ws = self._current_bridge_ws()
                        try:
                            await self.hypr.dispatch(
                                "movetoworkspacesilent",
                                f"{target_ws},address:0x{addr}",
                            )
                            self._notify(
                                "HOLOTABLE LOCKED",
                                f"Redirected new window to Bridge WS {target_ws}.",
                            )
                        except HyprIPCError as exc:
                            LOG.warning("Failed to redirect window %s: %s", addr, exc)

    async def _enforce_holo_lock_ws(self, mon_name: str | None, ws_id: int) -> None:
        if not self.holo_lock or not self.roles.is_multi_monitor() or self._reverting_lock:
            return
        is_holo_mon = mon_name is not None and mon_name == self.roles.holo
        is_holo_ws = workspace_role(ws_id) == "holo"
        if (is_holo_mon or is_holo_ws) and ws_id != self.locked_holo_ws:
            self._reverting_lock = True
            try:
                if self.roles.holo:
                    await self.hypr.dispatch("focusmonitor", self.roles.holo)
                await self.hypr.dispatch("workspace", str(self.locked_holo_ws))
                if self.roles.bridge:
                    await self.hypr.dispatch("focusmonitor", self.roles.bridge)
            except HyprIPCError as exc:
                LOG.warning("Failed to revert Holotable workspace: %s", exc)
            finally:
                self._reverting_lock = False

    async def _event_loop(self) -> None:
        async for event_name, data in self.hypr.events():
            try:
                await self._handle_hypr_event(event_name, data)
            except Exception as exc:  # pragma: no cover - defensive runtime guard
                LOG.exception("Error handling Hyprland event %s: %s", event_name, exc)

    async def _diagnostics_loop(self) -> None:
        """Background battery logger/alert + periodic kernel/DRM diagnostics harvester."""
        tick = 0
        while True:
            try:
                res = self.diagnostics.poll_battery()
                alert = res.get("alert")
                if alert:
                    title, body, urgency = alert
                    self._notify(title, body, urgency=urgency)
                    self._signal_waybar()
                if tick % 4 == 0:
                    await asyncio.to_thread(self.diagnostics.poll_kernel_diagnostics)
                tick += 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # pragma: no cover - defensive runtime guard
                LOG.warning("Diagnostics poll error: %s", exc)
            await asyncio.sleep(15.0)

    async def start(self) -> None:
        self.socket_path.parent.mkdir(parents=True, exist_ok=True)
        self._claim_singleton_pid()
        if self.socket_path.exists():
            self.socket_path.unlink()

        await self.refresh_monitors()
        try:
            await self.hypr.set_active_border(MODES[self.mode_id].border_rgba)
        except HyprIPCError as exc:
            LOG.warning("Initial border sync skipped: %s", exc)

        self._save_state()
        self._server = await asyncio.start_unix_server(
            self._handle_client,
            path=str(self.socket_path),
        )
        os.chmod(self.socket_path, 0o600)
        self._event_task = asyncio.create_task(self._event_loop())
        if self.notify_enabled:
            self._diagnostics_task = asyncio.create_task(self._diagnostics_loop())
        LOG.info("andor-daemon listening on %s (mode=%s)", self.socket_path, self.mode_id)

    async def stop(self) -> None:
        if self._diagnostics_task is not None:
            self._diagnostics_task.cancel()
            try:
                await self._diagnostics_task
            except asyncio.CancelledError:
                pass
            self._diagnostics_task = None

        if self._event_task is not None:
            self._event_task.cancel()
            try:
                await self._event_task
            except asyncio.CancelledError:
                pass
            self._event_task = None

        self.diagnostics.mark_clean_shutdown()

        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

        if self.socket_path.exists():
            try:
                self.socket_path.unlink()
            except OSError:
                pass
        if self.pid_path.exists():
            try:
                if self.pid_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                    self.pid_path.unlink()
            except OSError:
                pass

    async def serve_forever(self) -> None:
        await self.start()
        stop_event = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                pass
        try:
            await stop_event.wait()
        finally:
            await self.stop()


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("ANDOR_LOG_LEVEL", "INFO").upper(),
        format="[andor-daemon] %(levelname)s %(message)s",
    )
    daemon = AndorDaemon()
    asyncio.run(daemon.serve_forever())


if __name__ == "__main__":
    main()
