#!/usr/bin/env bash
# ANDOR — Idle RAM Budget Auditor (Target: < 200 MB RSS for the full ANDOR desktop layer)

set -euo pipefail

BUDGET_MB="${ANDOR_RAM_BUDGET_MB:-200}"

# Processes belonging to the ANDOR graphical layer (excluding user apps like IDE/browser)
readonly LAYER_PATTERNS=(
  "Hyprland"
  "start-hyprland"
  "waybar"
  "mako"
  "fuzzel"
  "polkit-mate-authentication-agent-1"
  "wl-paste"
  "cliphist"
  "andor-daemon"
  "xdg-desktop-portal"
  "xdg-desktop-portal-hyprland"
  "xdg-desktop-portal-gtk"
)

python3 - "${BUDGET_MB}" "${LAYER_PATTERNS[@]}" <<'PY'
import os
import subprocess
import sys

budget_mb = float(sys.argv[1])
patterns = set(sys.argv[2:])
uid = str(os.getuid())
my_pid = str(os.getpid())

out = subprocess.check_output(
    ["ps", "-u", uid, "-o", "pid=,rss=,comm=,args="],
    text=True,
)

rows = []
for line in out.splitlines():
    parts = line.strip().split(None, 3)
    if len(parts) < 3:
        continue
    pid, rss_kb, comm = parts[0], int(parts[1]), parts[2]
    if pid == my_pid:
        continue
    args = parts[3] if len(parts) > 3 else comm
    matched = (
        comm in patterns
        or any(p in args for p in ("andor-daemon", "andor_daemon", "polkit-mate-authentication-agent-1", "xdg-desktop-portal"))
    )
    if matched and "check-ram.sh" not in args:
        rows.append((rss_kb / 1024.0, pid, comm, args))

rows.sort(reverse=True)
total_mb = sum(r[0] for r in rows)

print("=== ANDOR Layer RAM Audit (RSS) ===")
if not rows:
    print("No ANDOR layer processes currently running for this user.")
else:
    print(f"{'PID':>7}  {'RSS (MB)':>9}  {'PROCESS'}")
    for mb, pid, comm, _ in rows:
        print(f"{pid:>7}  {mb:>9.2f}  {comm}")

print("-" * 40)
status = "PASS" if total_mb < budget_mb else "OVER BUDGET"
print(f"TOTAL: {total_mb:.2f} MB / {budget_mb:.0f} MB  [{status}]")
sys.exit(0 if total_mb < budget_mb else 1)
PY
