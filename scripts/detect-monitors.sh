#!/usr/bin/env bash
# ANDOR — Physical 3-Monitor Discovery & Calibration Tool
# Maps physical outputs (DP-*, HDMI-*, etc.) to logical roles:
#   - BRIDGE CONSOLE (bottom landscape, transform=2 / 180 deg inverted)
#   - HOLOTABLE      (top landscape,    transform=0)
#   - DATAPAD        (left portrait,    transform=1 or 3 / 90 or 270 deg, independent scale)
#
# Generates (never versioned in Git):
#   ~/.config/andor/monitors.local.lua
#   ~/.config/andor/monitors.roles.json

set -euo pipefail

DRY_RUN=false
NON_INTERACTIVE=false
APPLY_PROFILE=false
FROM_JSON=""
OUT_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/andor"
BRIDGE_ARG=""
HOLO_ARG=""
DATA_ARG=""
BRIDGE_TRANSFORM=""
BRIDGE_MODE="preferred"
HOLO_MODE="preferred"
DATA_MODE="preferred"
DATA_TRANSFORM="1"
DATA_SCALE="1"
DATA_ALIGN="bottom"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

usage() {
  cat <<'EOF'
Usage: ./scripts/detect-monitors.sh [OPTIONS]

Discovers connected monitors via hyprctl and generates ANDOR 3-monitor calibration files.

Options:
  --dry-run                Print generated Lua and JSON configs without writing files
  --non-interactive        Auto-assign roles from geometry or explicit flags without prompts
  --from-json <file>       Read monitor list from JSON file instead of running hyprctl
  --output-dir <dir>       Target directory (default: ~/.config/andor)
  --bridge <name>          Explicit output name for BRIDGE CONSOLE (bottom primary)
  --holo <name>            Explicit output name for HOLOTABLE (top landscape)
  --data <name>            Explicit output name for DATAPAD (left portrait)
  --bridge-transform <0-3> Rotation for BRIDGE CONSOLE (default: keep current transform, usually 0)
  --bridge-mode <mode>     Mode or modeline for BRIDGE CONSOLE (default: preferred)
  --holo-mode <mode>       Mode or modeline for HOLOTABLE (default: preferred)
  --data-mode <mode>       Mode or modeline for DATAPAD (default: preferred)
  --data-transform <1|3>   Portrait rotation for DATAPAD: 1=90 deg (default), 3=270 deg
  --data-scale <num>       Independent Wayland scale for DATAPAD (default: 1)
  --data-align <bottom|center> Vertical alignment of DATAPAD relative to right stack (default: bottom)
  --apply                  Set ~/.config/andor/profile to 'bridge-3mon' and reload Hyprland
  -h, --help               Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)          DRY_RUN=true; shift ;;
    --non-interactive)  NON_INTERACTIVE=true; shift ;;
    --apply)            APPLY_PROFILE=true; shift ;;
    --from-json)        FROM_JSON="$2"; shift 2 ;;
    --output-dir)       OUT_DIR="$2"; shift 2 ;;
    --bridge)           BRIDGE_ARG="$2"; shift 2 ;;
    --holo)             HOLO_ARG="$2"; shift 2 ;;
    --data)             DATA_ARG="$2"; shift 2 ;;
    --bridge-transform) BRIDGE_TRANSFORM="$2"; shift 2 ;;
    --bridge-mode)      BRIDGE_MODE="$2"; shift 2 ;;
    --holo-mode)        HOLO_MODE="$2"; shift 2 ;;
    --data-mode)        DATA_MODE="$2"; shift 2 ;;
    --data-transform)   DATA_TRANSFORM="$2"; shift 2 ;;
    --data-scale)       DATA_SCALE="$2"; shift 2 ;;
    --data-align)       DATA_ALIGN="$2"; shift 2 ;;
    -h|--help)          usage; exit 0 ;;
    *)                  printf '[ANDOR][ERR] Unknown option: %s\n' "$1" >&2; usage; exit 1 ;;
  esac
done

python3 - \
  "${DRY_RUN}" "${NON_INTERACTIVE}" "${APPLY_PROFILE}" "${FROM_JSON}" "${OUT_DIR}" \
  "${BRIDGE_ARG}" "${HOLO_ARG}" "${DATA_ARG}" "${BRIDGE_TRANSFORM}" \
  "${BRIDGE_MODE}" "${HOLO_MODE}" "${DATA_MODE}" \
  "${DATA_TRANSFORM}" "${DATA_SCALE}" "${DATA_ALIGN}" "${TIMESTAMP}" <<'PY'
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

(
    dry_run_s,
    non_inter_s,
    apply_s,
    from_json,
    out_dir_s,
    bridge_arg,
    holo_arg,
    data_arg,
    bridge_transform_s,
    bridge_mode,
    holo_mode,
    data_mode,
    data_transform_s,
    data_scale_s,
    data_align,
    timestamp,
) = sys.argv[1:]

dry_run = dry_run_s == "true"
non_interactive = non_inter_s == "true"
apply_profile = apply_s == "true"
out_dir = Path(out_dir_s)

if data_transform_s not in ("1", "3"):
    print(f"[ANDOR][ERR] --data-transform must be 1 (90°) or 3 (270°), got: {data_transform_s}", file=sys.stderr)
    sys.exit(1)
data_transform = int(data_transform_s)

if bridge_transform_s and bridge_transform_s not in ("0", "1", "2", "3"):
    print(f"[ANDOR][ERR] --bridge-transform must be 0..3, got: {bridge_transform_s}", file=sys.stderr)
    sys.exit(1)

if data_align not in ("bottom", "center"):
    print(f"[ANDOR][ERR] --data-align must be 'bottom' or 'center', got: {data_align}", file=sys.stderr)
    sys.exit(1)

try:
    data_scale = float(data_scale_s)
    if data_scale <= 0:
        raise ValueError
except ValueError:
    print(f"[ANDOR][ERR] Invalid --data-scale: {data_scale_s}", file=sys.stderr)
    sys.exit(1)

if from_json:
    monitors = json.loads(Path(from_json).read_text(encoding="utf-8"))
else:
    try:
        raw = subprocess.check_output(["hyprctl", "monitors", "-j"], text=True, timeout=3.0)
        monitors = json.loads(raw)
    except Exception as exc:
        print(f"[ANDOR][ERR] Failed to query 'hyprctl monitors -j': {exc}", file=sys.stderr)
        print("[ANDOR][ERR] Run inside Hyprland or pass --from-json <file> for offline calibration.", file=sys.stderr)
        sys.exit(1)

active = [m for m in monitors if not m.get("disabled", False)]
if not active:
    print("[ANDOR][ERR] No active monitors detected.", file=sys.stderr)
    sys.exit(1)

by_name = {m["name"]: m for m in active}

print("[ANDOR] Detected active monitors:")
for idx, m in enumerate(active, start=1):
    desc = m.get("description") or f"{m.get('make', '')} {m.get('model', '')}".strip()
    print(
        f"  [{idx}] {m['name']:<12} {m.get('width', 0)}x{m.get('height', 0)}"
        f"@{m.get('refreshRate', 60):.0f}Hz  pos=({m.get('x', 0)},{m.get('y', 0)})"
        f"  transform={m.get('transform', 0)}  {desc}"
    )

def pick_heuristic():
    if len(active) == 1:
        return active[0]["name"], None, None
    if len(active) == 2:
        ordered = sorted(active, key=lambda m: (int(m.get("y", 0)), int(m.get("x", 0))))
        return ordered[1]["name"], ordered[0]["name"], None
    portrait = [m for m in active if int(m.get("transform", 0)) in (1, 3) or int(m.get("height", 0)) > int(m.get("width", 0))]
    data_m = min(portrait, key=lambda m: int(m.get("x", 0))) if portrait else min(active, key=lambda m: int(m.get("x", 0)))
    rest = [m for m in active if m["name"] != data_m["name"]]
    stack = sorted(rest, key=lambda m: (int(m.get("y", 0)), int(m.get("x", 0))))
    return stack[-1]["name"], stack[0]["name"], data_m["name"]

def ask_choice(role_label: str, default_name: str | None) -> str | None:
    prompt_def = default_name or "none"
    while True:
        ans = input(f"Select {role_label} (index, output name, or 'none') [{prompt_def}]: ").strip()
        if not ans:
            return default_name
        if ans.lower() == "none":
            return None
        if ans.isdigit():
            i = int(ans) - 1
            if 0 <= i < len(active):
                return active[i]["name"]
        if ans in by_name:
            return ans
        print("  Invalid selection. Try again.")

h_bridge, h_holo, h_data = pick_heuristic()
bridge_name = bridge_arg or h_bridge
holo_name = holo_arg or h_holo
data_name = data_arg or h_data

if not non_interactive and sys.stdin.isatty():
    print("\n--- ANDOR 3-Monitor Role Assignment ---")
    bridge_name = ask_choice("BRIDGE CONSOLE (bottom primary, inverted 180°)", bridge_name)
    holo_name = ask_choice("HOLOTABLE (top landscape, 0°)", holo_name)
    data_name = ask_choice("DATAPAD (left portrait, 90°/270°)", data_name)
    if data_name:
        t_ans = input(f"DATAPAD rotation (1=90°, 3=270°) [{data_transform}]: ").strip()
        if t_ans in ("1", "3"):
            data_transform = int(t_ans)
        s_ans = input(f"DATAPAD Wayland scale [{data_scale}]: ").strip()
        if s_ans:
            try:
                val = float(s_ans)
                if val > 0:
                    data_scale = val
            except ValueError:
                pass

def dims_landscape(mon: dict, mode_str: str = "preferred") -> tuple[int, int]:
    m_res = re.match(r"^\s*(\d+)x(\d+)", mode_str)
    if m_res:
        w, h = int(m_res.group(1)), int(m_res.group(2))
        return (max(w, h), min(w, h))
    m_ml = re.match(r"^\s*modeline\s+[\d.]+\s+(\d+)\s+\d+\s+\d+\s+\d+\s+(\d+)", mode_str)
    if m_ml:
        w, h = int(m_ml.group(1)), int(m_ml.group(2))
        return (max(w, h), min(w, h))
    w = int(mon.get("width", 1920))
    h = int(mon.get("height", 1080))
    return (max(w, h), min(w, h))

# Compute aligned coordinates for smooth cursor traversal between DATAPAD and right stack
holo_w, holo_h = dims_landscape(by_name[holo_name], holo_mode) if holo_name and holo_name in by_name else (1920, 1080)
bridge_w, bridge_h = dims_landscape(by_name[bridge_name], bridge_mode) if bridge_name and bridge_name in by_name else (1920, 1080)

if data_name and data_name in by_name:
    raw_dw, raw_dh = dims_landscape(by_name[data_name], data_mode)
    # Portrait swaps width/height and divides by independent scale
    data_logical_w = round(raw_dh / data_scale)
    data_logical_h = round(raw_dw / data_scale)
    stack_h = (holo_h if holo_name else 0) + bridge_h
    if data_align == "bottom":
        data_y = max(0, stack_h - data_logical_h)
    else:
        data_y = max(0, (stack_h - data_logical_h) // 2)
    stack_x = data_logical_w
else:
    data_y = 0
    stack_x = 0

holo_y = 0
bridge_y = holo_h if holo_name else 0

lua_lines = [
    "-- Auto-generated by scripts/detect-monitors.sh (machine-specific; never commit to Git)",
    "",
]

if data_name and data_name in by_name:
    lua_lines += [
        "-- DATAPAD (left portrait)",
        "hl.monitor({",
        f'    output = "{data_name}",',
        f"    mode = {json.dumps(data_mode)},",
        f'    position = "0x{data_y}",',
        f"    scale = {data_scale:g},",
        f"    transform = {data_transform},",
        "})",
        "",
    ]

if holo_name and holo_name in by_name:
    lua_lines += [
        "-- HOLOTABLE (top landscape)",
        "hl.monitor({",
        f'    output = "{holo_name}",',
        f"    mode = {json.dumps(holo_mode)},",
        f'    position = "{stack_x}x{holo_y}",',
        "    scale = 1,",
        "    transform = 0,",
        "})",
        "",
    ]

if bridge_name and bridge_name in by_name:
    if bridge_transform_s:
        bridge_transform = int(bridge_transform_s)
    else:
        cur_t = int(by_name[bridge_name].get("transform", 0))
        bridge_transform = cur_t if cur_t in (0, 1, 2, 3) else 0
    lua_lines += [
        f"-- BRIDGE CONSOLE (bottom primary, transform={bridge_transform})",
        "hl.monitor({",
        f'    output = "{bridge_name}",',
        f"    mode = {json.dumps(bridge_mode)},",
        f'    position = "{stack_x}x{bridge_y}",',
        "    scale = 1,",
        f"    transform = {bridge_transform},",
        "})",
        "",
    ]

roles_obj = {"bridge": bridge_name, "holo": holo_name, "data": data_name}
lua_lines += [
    "return {",
    f'    bridge = {json.dumps(bridge_name) if bridge_name else "nil"},',
    f'    holo = {json.dumps(holo_name) if holo_name else "nil"},',
    f'    data = {json.dumps(data_name) if data_name else "nil"},',
    "}",
    "",
]

lua_content = "\n".join(lua_lines)
roles_content = json.dumps(roles_obj, indent=2) + "\n"

lua_path = out_dir / "monitors.local.lua"
roles_path = out_dir / "monitors.roles.json"
profile_path = out_dir / "profile"

if dry_run:
    print(f"\n[DRY-RUN] Would write {lua_path}:")
    print(lua_content)
    print(f"[DRY-RUN] Would write {roles_path}:")
    print(roles_content)
    if apply_profile:
        print(f"[DRY-RUN] Would set {profile_path} -> bridge-3mon")
    sys.exit(0)

out_dir.mkdir(parents=True, exist_ok=True)
for target, content in ((lua_path, lua_content), (roles_path, roles_content)):
    if target.exists():
        backup = target.with_name(f"{target.name}.backup-{timestamp}")
        shutil.copy2(target, backup)
        print(f"[ANDOR] Backed up {target} -> {backup}")
    target.write_text(content, encoding="utf-8")
    print(f"[ANDOR] Wrote {target}")

if apply_profile:
    profile_name = "bridge-3mon" if (holo_name or data_name) else "laptop-dev"
    profile_path.write_text(profile_name + "\n", encoding="utf-8")
    print(f"[ANDOR] Active profile set to '{profile_name}' in {profile_path}")
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        subprocess.run(["andor-reload"], check=False)

print("[ANDOR] Monitor calibration complete.")
PY
