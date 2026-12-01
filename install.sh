#!/usr/bin/env bash
set -euo pipefail

REPO_URL="https://github.com/param0/veloclick.git"
BOLD="\033[1m"
GREEN="\033[0;32m"
YELLOW="\033[0;33m"
CYAN="\033[0;36m"
RESET="\033[0m"

info() { echo -e "${CYAN}${BOLD}[VeloClick]${RESET} $*"; }
ok()   { echo -e "${GREEN}${BOLD}[OK]${RESET} $*"; }
warn() { echo -e "${YELLOW}${BOLD}[!]${RESET} $*"; }

# 1. Detect package manager & install dependencies
install_deps() {
    if command -v pacman &>/dev/null; then
        info "Detected Arch-based distro (pacman). Installing dependencies..."
        sudo pacman -S --needed --noconfirm gcc make python python-gobject gtk4 libadwaita
    elif command -v apt-get &>/dev/null; then
        info "Detected Debian/Ubuntu-based distro (apt). Installing dependencies..."
        sudo apt-get update
        sudo apt-get install -y gcc make python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
    elif command -v dnf &>/dev/null; then
        info "Detected Fedora-based distro (dnf). Installing dependencies..."
        sudo dnf install -y gcc make python3 python3-gobject gtk4 libadwaita
    elif command -v zypper &>/dev/null; then
        info "Detected openSUSE (zypper). Installing dependencies..."
        sudo zypper install -y gcc make python3 python3-gobject gtk4 libadwaita typelib-1_0-Gtk-4_0 typelib-1_0-Adw-1
    else
        warn "Unknown package manager. Please ensure gcc, make, python3, pygobject, gtk4, and libadwaita are installed."
    fi
}

# 2. Resolve source directory (local checkout or curl | bash remote install)
SRC_DIR=""
CLEANUP_DIR=""
if [[ -f "./src/veloclick.c" && -f "./Makefile" ]]; then
    SRC_DIR="$(pwd)"
else
    if ! command -v git &>/dev/null; then
        warn "git is required for remote installation."
        exit 1
    fi
    CLEANUP_DIR="$(mktemp -d)"
    info "Cloning VeloClick from ${REPO_URL}..."
    git clone --depth 1 "$REPO_URL" "$CLEANUP_DIR"
    SRC_DIR="$CLEANUP_DIR"
fi

trap '[[ -n "$CLEANUP_DIR" ]] && rm -rf "$CLEANUP_DIR"' EXIT

if [[ "${1:-}" != "--no-deps" ]]; then
    install_deps
fi

# 3. Build & install to ~/.local
info "Building & installing VeloClick..."
make -C "$SRC_DIR" install

# 4. Configure rootless /dev/uinput and input group if needed
NEED_RELOGIN=0
if ! id -nG "$USER" | grep -qw "input"; then
    info "Adding user '$USER' to the 'input' group (for global evdev hotkeys)..."
    sudo usermod -aG input "$USER"
    NEED_RELOGIN=1
fi

if [[ ! -w /dev/uinput ]]; then
    info "Configuring udev rule for rootless /dev/uinput access..."
    sudo install -m 644 "$SRC_DIR/assets/99-veloclick-uinput.rules" /etc/udev/rules.d/99-veloclick-uinput.rules
    sudo modprobe uinput 2>/dev/null || true
    sudo udevadm control --reload-rules && sudo udevadm trigger /dev/uinput 2>/dev/null || true
    NEED_RELOGIN=1
fi

ok "VeloClick installed successfully!"
echo ""
echo -e "  Launch GUI:  ${BOLD}veloclick-gui${RESET}  (or open 'VeloClick' from your app launcher)"
echo -e "  Launch CLI:  ${BOLD}veloclick --help${RESET}"
if [[ "$NEED_RELOGIN" -eq 1 ]]; then
    echo ""
    warn "Group/udev permissions were updated. Please log out and log back in (or reboot) once for /dev/uinput & global hotkeys to take effect."
fi
