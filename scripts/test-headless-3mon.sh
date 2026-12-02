#!/usr/bin/env bash
# ANDOR — Headless 3-Monitor Integration Test Harness (for 1-screen notebook validation)
# Creates 3 virtual HEADLESS-* outputs inside a live Hyprland session, validates:
#   - 3-monitor role mapping (DATAPAD / HOLOTABLE / BRIDGE CONSOLE)
#   - Bridge Mode switching (RADAR OPS / WEB FORGE / INTEL)
#   - HOLOTABLE LOCK blocking WS 5 while keeping Bridge WS 2 open
# Always cleans up virtual outputs and restores previous monitors.roles.json on exit.

set -euo pipefail

export PATH="${HOME}/.local/bin:${PATH}"

if [[ -z "${HYPRLAND_INSTANCE_SIGNATURE:-}" ]]; then
  printf '[ANDOR][ERR] Run this script inside an active Hyprland/ANDOR session.\n' >&2
  exit 1
fi

ROLES_FILE="${XDG_CONFIG_HOME:-${HOME}/.config}/andor/monitors.roles.json"
ROLES_BACKUP=""
CREATED_OUTPUTS=()

cleanup() {
  local rc=$?
  printf '\n[ANDOR][CLEANUP] Restoring single-screen notebook state...\n'
  for out in "${CREATED_OUTPUTS[@]}"; do
    hyprctl output remove "${out}" >/dev/null 2>&1 || true
  done
  if [[ -n "${ROLES_BACKUP}" && -f "${ROLES_BACKUP}" ]]; then
    mv -f "${ROLES_BACKUP}" "${ROLES_FILE}"
  else
    rm -f "${ROLES_FILE}"
  fi
  andor-ctl lock off >/dev/null 2>&1 || true
  andor-ctl reload-roles >/dev/null 2>&1 || true
  exit "${rc}"
}
trap cleanup EXIT

if [[ -f "${ROLES_FILE}" ]]; then
  ROLES_BACKUP="${ROLES_FILE}.test-backup-$$"
  cp -a "${ROLES_FILE}" "${ROLES_BACKUP}"
fi

get_headless_names() {
  hyprctl monitors -j | python3 -c '
import json, sys
for m in json.load(sys.stdin):
    if m.get("name", "").startswith("HEADLESS-"):
        print(m["name"])
'
}

printf '[ANDOR][TEST] Creating 3 virtual HEADLESS monitors...\n'
BEFORE="$(get_headless_names | sort)"
for _ in 1 2 3; do
  hyprctl output create headless >/dev/null
done
sleep 0.4
AFTER="$(get_headless_names | sort)"

while IFS= read -r name; do
  [[ -n "${name}" ]] && CREATED_OUTPUTS+=("${name}")
done < <(comm -13 <(printf '%s\n' "${BEFORE}") <(printf '%s\n' "${AFTER}"))

if [[ ${#CREATED_OUTPUTS[@]} -lt 3 ]]; then
  printf '[ANDOR][ERR] Expected 3 new HEADLESS outputs, got %d: %s\n' "${#CREATED_OUTPUTS[@]}" "${CREATED_OUTPUTS[*]:-none}" >&2
  exit 1
fi

MON_BRIDGE="${CREATED_OUTPUTS[0]}"
MON_HOLO="${CREATED_OUTPUTS[1]}"
MON_DATA="${CREATED_OUTPUTS[2]}"
printf '[ANDOR][TEST] Virtual outputs: BRIDGE=%s  HOLO=%s  DATA=%s\n' "${MON_BRIDGE}" "${MON_HOLO}" "${MON_DATA}"

mkdir -p "$(dirname -- "${ROLES_FILE}")"
cat > "${ROLES_FILE}" <<EOF
{
  "bridge": "${MON_BRIDGE}",
  "holo": "${MON_HOLO}",
  "data": "${MON_DATA}"
}
EOF

andor-ctl reload-roles >/dev/null

STATUS_JSON="$(andor-ctl status --json)"
python3 - "${STATUS_JSON}" "${MON_BRIDGE}" "${MON_HOLO}" "${MON_DATA}" <<'PY'
import json, sys
data = json.loads(sys.argv[1])
st = data["status"]
assert data["ok"] is True, data
assert st["multi_monitor"] is True, st
assert st["roles"]["bridge"] == sys.argv[2], st
assert st["roles"]["holo"] == sys.argv[3], st
assert st["roles"]["data"] == sys.argv[4], st
print("[ANDOR][PASS] 3-monitor roles recognized by andor-daemon.")
PY

for mode in radar web intel; do
  andor-ctl mode "${mode}" --json | python3 -c '
import json, sys
r = json.load(sys.stdin)
assert r["ok"] is True, r
st = r["status"]
print("[ANDOR][PASS] Mode switched: {} ({})".format(st["mode_label"], st["color_hex"]))
'
done

andor-ctl lock on >/dev/null
set +e
andor-ctl ws 5 >/dev/null 2>&1
LOCK_RC=$?
set -e
if [[ "${LOCK_RC}" -ne 2 ]]; then
  printf '[ANDOR][ERR] Expected exit code 2 (HOLOTABLE_LOCKED) for ws 5, got %d\n' "${LOCK_RC}" >&2
  exit 1
fi
printf '[ANDOR][PASS] HOLOTABLE LOCK blocked workspace 5 (exit 2).\n'

andor-ctl ws 2 >/dev/null
printf '[ANDOR][PASS] Bridge workspace 2 remained accessible while Holotable was locked.\n'

andor-ctl lock off >/dev/null
printf '[ANDOR][PASS] All 3-monitor headless checks passed.\n'
