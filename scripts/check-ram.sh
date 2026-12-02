#!/usr/bin/env bash
# ANDOR — Idle RAM Budget Auditor
# Reports both PSS (Proportional Set Size = real physical memory footprint) and RSS.
# Budget target: < 200 MB PSS for the full ANDOR graphical layer (excluding user apps).

set -euo pipefail

BUDGET_MB="${ANDOR_RAM_BUDGET_MB:-200}"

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
    if pid == my_pid or comm in ("sh", "bash", "ps"):
        continue
    args = parts[3] if len(parts) > 3 else comm
    matched = (
        comm in patterns
        or any(
            p in args
            for p in (
                "andor-daemon",
                "andor_daemon",
                "polkit-mate-authentication-agent-1",
                "xdg-desktop-portal",
            )
        )
    )
    if not matched or "check-ram.sh" in args:
        continue

    pss_kb = rss_kb
    try:
        with open(f"/proc/{pid}/smaps_rollup", "r", encoding="utf-8") as f:
            for sline in f:
                if sline.startswith("Pss:"):
                    pss_kb = int(sline.split()[1])
                    break
    except OSError:
        pass

    rows.append((pss_kb / 1024.0, rss_kb / 1024.0, pid, comm))

rows.sort(reverse=True)
total_pss = sum(r[0] for r in rows)
total_rss = sum(r[1] for r in rows)

print("=== ANDOR Layer RAM Audit (PSS = real shared-adjusted / RSS = raw) ===")
if not rows:
    print("No ANDOR layer processes currently running for this user.")
else:
    print(f"{'PID':>7}  {'PSS (MB)':>9}  {'RSS (MB)':>9}  {'PROCESS'}")
    for pss, rss, pid, comm in rows:
        print(f"{pid:>7}  {pss:>9.2f}  {rss:>9.2f}  {comm}")

print("-" * 54)
status = "PASS" if total_pss < budget_mb else "OVER BUDGET"
print(f"TOTAL PSS: {total_pss:.2f} MB / {budget_mb:.0f} MB  [{status}]  (raw RSS: {total_rss:.2f} MB)")
sys.exit(0 if total_pss < budget_mb else 1)
PY
