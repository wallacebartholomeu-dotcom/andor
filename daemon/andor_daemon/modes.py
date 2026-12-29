"""Bridge Modes, workspace ranges, and logical monitor role resolution."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any


BRIDGE_WS_RANGE = range(1, 4)   # 1, 2, 3
HOLO_WS_RANGE = range(4, 7)     # 4, 5, 6
DATA_WS_RANGE = range(7, 10)    # 7, 8, 9


@dataclass(frozen=True)
class BridgeMode:
    id: str
    label: str
    color_hex: str
    border_rgba: str
    bridge_ws: int
    holo_ws: int
    data_ws: int
    description: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


MODES: dict[str, BridgeMode] = {
    "radar": BridgeMode(
        id="radar",
        label="RADAR OPS",
        color_hex="#D9383A",
        border_rgba="rgba(D9383Aff)",
        bridge_ws=1,
        holo_ws=4,
        data_ws=7,
        description="ASTERIX viewer on Holotable; 50/50 code + UDP tcpdump on Bridge; specs/logs on Datapad.",
    ),
    "web": BridgeMode(
        id="web",
        label="DEV FORGE",
        color_hex="#F59E0B",
        border_rgba="rgba(F59E0Bff)",
        bridge_ws=2,
        holo_ws=5,
        data_ws=8,
        description="Google Antigravity & PyCharm on Bridge; browser preview/DevTools on Holotable; docs/terminal on Datapad.",
    ),
    "intel": BridgeMode(
        id="intel",
        label="INTEL",
        color_hex="#06B6D4",
        border_rgba="rgba(06B6D4ff)",
        bridge_ws=3,
        holo_ws=6,
        data_ws=9,
        description="Telemetry on Holotable; internet/intranet on Bridge; sheets/references on Datapad.",
    ),
}

DEFAULT_MODE_ID = "intel"
LOCK_COLOR_HEX = "#F97316"
BRIDGE_WS_TO_MODE: dict[int, str] = {m.bridge_ws: m.id for m in MODES.values()}


@dataclass
class MonitorRoles:
    bridge: str | None = None
    holo: str | None = None
    data: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {"bridge": self.bridge, "holo": self.holo, "data": self.data}

    def is_multi_monitor(self) -> bool:
        return self.holo is not None or self.data is not None

    def role_for_monitor(self, name: str | None) -> str | None:
        if not name:
            return None
        if name == self.bridge:
            return "bridge"
        if name == self.holo:
            return "holo"
        if name == self.data:
            return "data"
        return None


def workspace_role(ws_id: int) -> str | None:
    if ws_id in BRIDGE_WS_RANGE:
        return "bridge"
    if ws_id in HOLO_WS_RANGE:
        return "holo"
    if ws_id in DATA_WS_RANGE:
        return "data"
    return None


def resolve_monitor_roles(
    monitors: list[dict[str, Any]],
    roles_file: Path | None = None,
) -> MonitorRoles:
    """Resolve logical roles (bridge, holo, data) from explicit file or monitor geometry."""
    active = [m for m in monitors if not m.get("disabled", False)]
    active_names = {str(m.get("name", "")) for m in active}

    if roles_file and roles_file.is_file():
        try:
            raw = json.loads(roles_file.read_text(encoding="utf-8"))
            bridge = raw.get("bridge") if raw.get("bridge") in active_names else None
            holo = raw.get("holo") if raw.get("holo") in active_names else None
            data = raw.get("data") if raw.get("data") in active_names else None
            if bridge or holo or data:
                if bridge is None and active:
                    used = {n for n in (holo, data) if n}
                    for m in active:
                        if m["name"] not in used:
                            bridge = str(m["name"])
                            break
                return MonitorRoles(bridge=bridge, holo=holo, data=data)
        except (OSError, json.JSONDecodeError, TypeError):
            pass

    if not active:
        return MonitorRoles()

    if len(active) == 1:
        return MonitorRoles(bridge=str(active[0]["name"]))

    if len(active) == 2:
        # Stack heuristic: lower y = holo (top), higher y = bridge (bottom)
        ordered = sorted(active, key=lambda m: (int(m.get("y", 0)), int(m.get("x", 0))))
        return MonitorRoles(holo=str(ordered[0]["name"]), bridge=str(ordered[1]["name"]))

    # 3+ monitors:
    # Leftmost (or portrait transform 1/3) = DATAPAD
    # Right stack: top (min y) = HOLOTABLE, bottom (max y) = BRIDGE CONSOLE
    def _is_portrait(mon: dict[str, Any]) -> bool:
        transform = int(mon.get("transform", 0))
        return transform in (1, 3) or int(mon.get("height", 0)) > int(mon.get("width", 0))

    portrait = [m for m in active if _is_portrait(m)]
    if portrait:
        data_mon = min(portrait, key=lambda m: int(m.get("x", 0)))
    else:
        data_mon = min(active, key=lambda m: int(m.get("x", 0)))

    remaining = [m for m in active if m["name"] != data_mon["name"]]
    stack = sorted(remaining, key=lambda m: (int(m.get("y", 0)), int(m.get("x", 0))))

    holo_mon = stack[0]
    bridge_mon = stack[-1]
    return MonitorRoles(
        bridge=str(bridge_mon["name"]),
        holo=str(holo_mon["name"]),
        data=str(data_mon["name"]),
    )
