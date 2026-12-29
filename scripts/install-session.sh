#!/usr/bin/env bash
# ANDOR — Idempotent Session & Config Installer (Milestone 1.2)
# - Masks conflicting user systemd units (waybar, mako, foot-server) so GNOME stays 100% clean
# - Links ~/.config/andor/hypr and ~/.config/xdg-desktop-portal/hyprland-portals.conf (with timestamped backup)
# - Installs /usr/local/bin/andor-session and /usr/share/wayland-sessions/andor.desktop (additive only)

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

DRY_RUN=false
USER_ONLY=false
PROFILE=""

readonly MASKED_USER_UNITS=(
  waybar.service
  mako.service
  foot-server.service
  foot-server.socket
)

usage() {
  cat <<'EOF'
Usage: ./scripts/install-session.sh [OPTIONS]

Installs the additive ANDOR Wayland session (GDM3) and links user configs safely.

Options:
  --dry-run             Show planned actions without modifying user or system files
  --user-only           Only apply user-scope masks and config symlinks (no sudo)
  --profile <name>      Set active profile in ~/.config/andor/profile (default: laptop-dev if unset)
  -h, --help            Show this help message
EOF
}

log()  { printf '[ANDOR] %s\n' "$*"; }
warn() { printf '[ANDOR][WARN] %s\n' "$*" >&2; }
err()  { printf '[ANDOR][ERR] %s\n' "$*" >&2; }

run_cmd() {
  if [[ "$DRY_RUN" == true ]]; then
    printf '[DRY-RUN] %s\n' "$*"
  else
    "$@"
  fi
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --dry-run)
        DRY_RUN=true
        shift
        ;;
      --user-only)
        USER_ONLY=true
        shift
        ;;
      --profile)
        [[ $# -ge 2 ]] || { err "--profile requires a value"; exit 1; }
        PROFILE="$2"
        shift 2
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        err "Unknown option: $1"
        usage
        exit 1
        ;;
    esac
  done
}

check_not_root() {
  if [[ "${EUID}" -eq 0 ]]; then
    err "Do not run as root. Run as your normal user; sudo is invoked only for /usr/local/bin and /usr/share/wayland-sessions."
    exit 1
  fi
}

link_with_backup() {
  local src="$1"
  local dst="$2"
  local parent
  parent="$(dirname -- "$dst")"

  if [[ ! -d "$parent" ]]; then
    run_cmd mkdir -p "$parent"
  fi

  if [[ -L "$dst" ]]; then
    local current
    current="$(readlink -f "$dst" || true)"
    if [[ "$current" == "$src" ]]; then
      log "Link already up to date: ${dst} -> ${src}"
      return 0
    fi
    log "Updating symlink: ${dst} -> ${src}"
    run_cmd ln -sfn "$src" "$dst"
    return 0
  fi

  if [[ -e "$dst" ]]; then
    local backup="${dst}.backup-${TIMESTAMP}"
    log "Backing up existing ${dst} -> ${backup}"
    run_cmd mv "$dst" "$backup"
  fi

  log "Linking ${dst} -> ${src}"
  run_cmd ln -s "$src" "$dst"
}

mask_conflicting_user_units() {
  log "Masking APT-enabled Wayland user units so GNOME (X11/Wayland) is never affected:"
  for unit in "${MASKED_USER_UNITS[@]}"; do
    local state
    state="$(systemctl --user is-enabled "$unit" 2>/dev/null || true)"
    if [[ "$state" == "masked" ]]; then
      log "  - ${unit}: already masked"
    else
      log "  - ${unit}: masking at user scope (~/.config/systemd/user/)"
      run_cmd systemctl --user mask --now "$unit" 2>/dev/null || run_cmd systemctl --user mask "$unit"
    fi
  done
}

setup_user_configs() {
  run_cmd mkdir -p "${HOME}/.config/andor" "${HOME}/.local/state/andor" "${HOME}/.local/bin" "${HOME}/.config/xdg-desktop-portal"

  link_with_backup "${REPO_ROOT}/config/hypr" "${HOME}/.config/andor/hypr"
  link_with_backup "${REPO_ROOT}/config/xdg-desktop-portal/hyprland-portals.conf" \
                   "${HOME}/.config/xdg-desktop-portal/hyprland-portals.conf"
  link_with_backup "${REPO_ROOT}/config/fuzzel/fuzzel.ini" "${HOME}/.config/fuzzel/fuzzel.ini"
  link_with_backup "${REPO_ROOT}/config/foot/foot.ini" "${HOME}/.config/foot/foot.ini"
  link_with_backup "${REPO_ROOT}/config/mako/config" "${HOME}/.config/mako/config"
  link_with_backup "${REPO_ROOT}/config/waybar/config.jsonc" "${HOME}/.config/waybar/config.jsonc"
  link_with_backup "${REPO_ROOT}/config/waybar/style.css" "${HOME}/.config/waybar/style.css"
  link_with_backup "${REPO_ROOT}/daemon/bin/andor-daemon" "${HOME}/.local/bin/andor-daemon"
  link_with_backup "${REPO_ROOT}/daemon/bin/andor-ctl" "${HOME}/.local/bin/andor-ctl"
  link_with_backup "${REPO_ROOT}/scripts/andor-hud" "${HOME}/.local/bin/andor-hud"
  link_with_backup "${REPO_ROOT}/scripts/andor-lock" "${HOME}/.local/bin/andor-lock"
  link_with_backup "${REPO_ROOT}/scripts/andor-osd" "${HOME}/.local/bin/andor-osd"
  link_with_backup "${REPO_ROOT}/scripts/andor-power" "${HOME}/.local/bin/andor-power"
  link_with_backup "${REPO_ROOT}/scripts/andor-ssh" "${HOME}/.local/bin/andor-ssh"
  link_with_backup "${REPO_ROOT}/scripts/andor-http-test" "${HOME}/.local/bin/andor-http-test"
  link_with_backup "${REPO_ROOT}/scripts/andor-http-test-server" "${HOME}/.local/bin/andor-http-test-server"
  link_with_backup "${REPO_ROOT}/scripts/andor-vpn" "${HOME}/.local/bin/andor-vpn"
  link_with_backup "${REPO_ROOT}/scripts/andor-reload" "${HOME}/.local/bin/andor-reload"
  link_with_backup "${REPO_ROOT}/scripts/check-ram.sh" "${HOME}/.local/bin/andor-check-ram"

  local profile_file="${HOME}/.config/andor/profile"
  if [[ -n "$PROFILE" ]]; then
    log "Setting active profile to '${PROFILE}' in ${profile_file}"
    if [[ "$DRY_RUN" == true ]]; then
      printf '[DRY-RUN] printf "%s\\n" > %s\n' "$PROFILE" "$profile_file"
    else
      printf '%s\n' "$PROFILE" > "$profile_file"
    fi
  elif [[ ! -f "$profile_file" ]]; then
    log "Initializing default profile 'laptop-dev' in ${profile_file}"
    if [[ "$DRY_RUN" == true ]]; then
      printf '[DRY-RUN] printf "laptop-dev\\n" > %s\n' "$profile_file"
    else
      printf 'laptop-dev\n' > "$profile_file"
    fi
  else
    log "Keeping existing profile: $(cat "$profile_file")"
  fi
}

install_system_session() {
  log "Installing additive GDM3 Wayland session files (GNOME sessions untouched):"
  run_cmd sudo install -m 0755 "${REPO_ROOT}/scripts/andor-session" /usr/local/bin/andor-session
  run_cmd sudo install -m 0644 "${REPO_ROOT}/session/andor.desktop" /usr/share/wayland-sessions/andor.desktop
}

verify_config_and_gnome() {
  local conf="${REPO_ROOT}/config/hypr/andor.lua"
  if [[ "$DRY_RUN" == false && -r "${HOME}/.config/andor/hypr/andor.lua" ]]; then
    conf="${HOME}/.config/andor/hypr/andor.lua"
  fi

  if command -v Hyprland >/dev/null 2>&1; then
    log "Validating Hyprland config: ${conf}"
    if Hyprland --verify-config -c "$conf" >/dev/null 2>&1; then
      log "Hyprland --verify-config: OK"
    else
      err "Hyprland --verify-config FAILED for ${conf}!"
      Hyprland --verify-config -c "$conf" || true
      exit 1
    fi
  else
    warn "Hyprland binary not found; skipping --verify-config."
  fi

  for f in /usr/share/wayland-sessions/ubuntu.desktop /usr/share/wayland-sessions/ubuntu-wayland.desktop; do
    if [[ -f "$f" ]]; then
      log "GNOME fallback verified intact: $f"
    else
      warn "Expected GNOME session not found: $f"
    fi
  done

  if [[ -r /etc/gdm3/custom.conf ]] && grep -Eq '^[[:space:]]*WaylandEnable[[:space:]]*=[[:space:]]*false' /etc/gdm3/custom.conf; then
    warn "GDM3 has 'WaylandEnable=false' in /etc/gdm3/custom.conf — Wayland sessions (including ANDOR) will be hidden until WaylandEnable is commented out or set to true and gdm3 is restarted."
  fi
}

main() {
  parse_args "$@"
  check_not_root

  log "Repo root: ${REPO_ROOT} (dry-run=${DRY_RUN}, user-only=${USER_ONLY})"
  mask_conflicting_user_units
  setup_user_configs
  if [[ "$USER_ONLY" == false ]]; then
    install_system_session
  else
    log "Skipping system session installation (--user-only)."
  fi
  verify_config_and_gnome

  log "Session setup complete. Select 'ANDOR' on the GDM3 login screen."
}

main "$@"
