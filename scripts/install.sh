#!/usr/bin/env bash
# ANDOR — Idempotent Bootstrap Installer
# Supports Ubuntu 24.04 LTS (noble, notebook dev) and Ubuntu 26.04 LTS (resolute, target 3-mon PC).
# Never modifies or removes default GNOME sessions (ubuntu.desktop / ubuntu-wayland.desktop / gdm3).

set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

DRY_RUN=false
SKIP_PACKAGES=false

readonly CORE_PACKAGES=(
  hyprland
  hyprlock
  xdg-desktop-portal-hyprland
  xdg-desktop-portal-gtk
  xwayland
  waybar
  fuzzel
  foot
  mako-notifier
  wl-clipboard
  cliphist
  grim
  slurp
  mate-polkit
  wlr-randr
  fonts-jetbrains-mono
  fonts-ibm-plex
  python3
  jq
  socat
)

usage() {
  cat <<'EOF'
Usage: ./scripts/install.sh [OPTIONS]

Idempotent bootstrap installer for the ANDOR Wayland suite.

Options:
  --dry-run        Print all planned operations without modifying the system
  --skip-packages  Skip APT/PPA package installation (directories/checks only)
  -h, --help       Show this help message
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
      --skip-packages)
        SKIP_PACKAGES=true
        shift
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
    err "Do not run this script as root. Run as your normal user; sudo will be invoked only for APT/system steps."
    exit 1
  fi
}

detect_os() {
  if [[ ! -r /etc/os-release ]]; then
    err "/etc/os-release not found."
    exit 1
  fi
  # shellcheck disable=SC1091
  source /etc/os-release
  OS_ID="${ID:-unknown}"
  OS_VERSION="${VERSION_ID:-unknown}"
  OS_CODENAME="${VERSION_CODENAME:-unknown}"

  if [[ "${OS_ID}" != "ubuntu" ]]; then
    err "Unsupported OS: ${OS_ID} (${OS_VERSION}). ANDOR targets Ubuntu 24.04 (noble) and 26.04 (resolute)."
    exit 1
  fi

  case "${OS_CODENAME}" in
    noble|resolute)
      log "Detected Ubuntu ${OS_VERSION} (${OS_CODENAME})."
      ;;
    *)
      err "Unsupported Ubuntu codename: ${OS_CODENAME}. Supported: noble (24.04), resolute (26.04)."
      exit 1
      ;;
  esac
}

ppa_is_configured() {
  local needle="$1"
  grep -Rqs "${needle}" /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null
}

configure_repositories() {
  if [[ "${OS_CODENAME}" == "noble" || "${OS_CODENAME}" == "resolute" ]]; then
    if [[ "${OS_CODENAME}" == "resolute" ]]; then
      if ! grep -Rqs 'universe' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null; then
        run_cmd sudo add-apt-repository -y universe
      fi
    fi

    if ppa_is_configured "cppiber/hyprland"; then
      log "PPA ppa:cppiber/hyprland already configured (ensures Hyprland 0.57+ Lua parity)."
    else
      log "Ubuntu ${OS_VERSION} (${OS_CODENAME}): enabling ppa:cppiber/hyprland for Hyprland 0.57+ Lua parity."
      run_cmd sudo apt-get update
      run_cmd sudo apt-get install -y --no-install-recommends software-properties-common
      run_cmd sudo add-apt-repository -y ppa:cppiber/hyprland
    fi
  fi
}

install_packages() {
  configure_repositories
  log "Updating APT package index..."
  run_cmd sudo apt-get update

  local to_install=()
  local missing_candidates=()

  for pkg in "${CORE_PACKAGES[@]}"; do
    if dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q "install ok installed"; then
      continue
    fi
    if [[ "$DRY_RUN" == true ]]; then
      to_install+=("$pkg")
    else
      local cand
      cand="$(apt-cache policy "$pkg" 2>/dev/null | awk '/Candidate:/ {print $2}')"
      if [[ -z "${cand}" || "${cand}" == "(none)" ]]; then
        missing_candidates+=("$pkg")
      else
        to_install+=("$pkg")
      fi
    fi
  done

  if [[ ${#missing_candidates[@]} -gt 0 ]]; then
    warn "Packages without APT candidate on ${OS_CODENAME}: ${missing_candidates[*]}"
    warn "Aborting before partial installation so you can review repository availability."
    exit 1
  fi

  if [[ ${#to_install[@]} -eq 0 ]]; then
    log "All required ANDOR base packages are already installed."
  else
    log "Installing ${#to_install[@]} package(s): ${to_install[*]}"
    run_cmd sudo apt-get install -y --no-install-recommends "${to_install[@]}"
  fi
}

backup_if_exists() {
  local target="$1"
  if [[ -e "$target" && ! -L "$target" ]]; then
    local backup="${target}.backup-${TIMESTAMP}"
    log "Backing up existing ${target} -> ${backup}"
    run_cmd mv "$target" "$backup"
  fi
}

prepare_user_dirs() {
  local dirs=(
    "${HOME}/.config/andor"
    "${HOME}/.local/state/andor"
    "${HOME}/.local/bin"
  )
  for d in "${dirs[@]}"; do
    if [[ ! -d "$d" ]]; then
      log "Creating directory: $d"
      run_cmd mkdir -p "$d"
    fi
  done
}

verify_gnome_intact() {
  local intact=true
  for f in /usr/share/wayland-sessions/ubuntu.desktop /usr/share/wayland-sessions/ubuntu-wayland.desktop; do
    if [[ -f "$f" ]]; then
      log "GNOME fallback verified intact: $f"
    else
      warn "Expected GNOME session file not found: $f"
      intact=false
    fi
  done
  [[ "$intact" == true ]] || warn "Verify display manager session entries manually."
}

verify_binaries() {
  if [[ "$DRY_RUN" == true ]]; then
    log "Dry-run mode: skipping post-install binary version checks."
    return 0
  fi

  log "Verifying installed versions:"
  local hypr_bin=""
  if command -v Hyprland >/dev/null 2>&1; then
    hypr_bin="Hyprland"
  elif command -v hyprland >/dev/null 2>&1; then
    hypr_bin="hyprland"
  fi
  if [[ -n "$hypr_bin" ]]; then
    local hver
    hver="$("$hypr_bin" --version 2>&1 | head -n 1 || true)"
    printf '  - %-10s %s\n' "$hypr_bin" "${hver}"
  else
    warn "Binary not found in PATH: Hyprland/hyprland"
  fi

  local bins=(waybar fuzzel foot mako)
  for b in "${bins[@]}"; do
    if command -v "$b" >/dev/null 2>&1; then
      local ver=""
      case "$b" in
        waybar)
          ver="$(waybar -v 2>&1 | grep -i 'waybar' | tail -n 1 || true)"
          ;;
        mako)
          ver="mako-notifier $(dpkg-query -W -f='${Version}' mako-notifier 2>/dev/null || echo 'installed')"
          ;;
        *)
          ver="$("$b" --version 2>&1 | head -n 1 || true)"
          ;;
      esac
      printf '  - %-10s %s\n' "$b" "${ver}"
    else
      warn "Binary not found in PATH: $b"
    fi
  done
}

main() {
  parse_args "$@"
  check_not_root
  detect_os

  log "Repo root: ${REPO_ROOT} (dry-run=${DRY_RUN}, skip-packages=${SKIP_PACKAGES})"

  if [[ "$SKIP_PACKAGES" == false ]]; then
    install_packages
  else
    log "Skipping package installation (--skip-packages)."
  fi

  prepare_user_dirs
  verify_gnome_intact
  verify_binaries

  log "Bootstrap step complete."
}

main "$@"
