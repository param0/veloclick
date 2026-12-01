<div align="center">

<img src="assets/veloclick.svg" width="96" height="96" alt="VeloClick Icon"/>

# VeloClick

**Ultra-fast, kernel-level Linux autoclicker, key presser & macro tool for Wayland and X11.**

Built with a zero-dependency C (`uinput` + `evdev`) engine and a native GTK4 / Libadwaita **Material 3 Expressive** GUI.

![Linux](https://img.shields.io/badge/Platform-Linux%20(Wayland%20%2F%20X11)-283852?style=flat-square)
![C](https://img.shields.io/badge/Engine-C%20(uinput%20%2B%20evdev)-191D24?style=flat-square)
![GTK4](https://img.shields.io/badge/GUI-GTK4%20%2B%20Libadwaita-283852?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-191D24?style=flat-square)

</div>

---

## Why VeloClick?

Most Linux autoclickers rely on X11-only tools (`xdotool`, `XTest`) that break on Wayland, drop clicks at high speeds, or fail to register global hotkeys in fullscreen games.

**VeloClick** operates directly at the Linux kernel input layer (`/dev/uinput` + `/dev/input/event*`):

- **Works everywhere**: native Wayland (**Hyprland**, **Sway**, **GNOME**, **KDE Plasma**), XWayland, X11 (**i3**, **XFCE**, **Cinnamon**), browsers, Steam / Wine / Proton, and fullscreen games.
- **Extreme speed & drift-free precision**: written in pure C (`-O3`) using `clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME)`. Verified at **2000+ CPS with 0% dropped clicks** and ~0% idle CPU usage.
- **Rootless after setup**: runs as a regular user without `sudo` once `/dev/uinput` permissions are configured.
- **Global hotkeys anywhere**: listens to physical `evdev` devices directly, so toggle/hold hotkeys (single keys, mouse side buttons, or combos like `Ctrl+F6`) work from any window or workspace.
- **Background window targeting (Hyprland)**: lock auto-run (`Hold W`), text spam, or macros to a specific window via Hyprland IPC (`hl.dsp.send_key_state`) while you freely work in another window.

### Verified Speed Benchmark (Wayland / Hyprland)

Measured end-to-end across `uinput → kernel → libinput → Hyprland → target GUI application`:

| Target Speed | Sent by `veloclick` | Received by GUI App | Actual CPS | Dropped |
| :--- | :---: | :---: | :---: | :---: |
| **500 CPS** (`2.0 ms`) | 513 | **513** | **500.8 CPS** | **0%** |
| **2000 CPS** (`0.5 ms`) | 2055 | **2055** | **2001.2 CPS** | **0%** |

---

## Features

- **Mouse**:
  - Left, Right, Middle click, plus high-speed **Scroll Up / Scroll Down** (`REL_WHEEL` + `REL_WHEEL_HI_RES`, shown under Middle button).
  - Single or Double click.
  - Interval in **ms**, **seconds**, or **minutes** with live CPS readout and optional random jitter (`±ms`).
  - Click under cursor or at a **fixed screen coordinate `(X, Y)`** with interactive on-screen picker.
- **Keyboard**:
  - **Tap** (single key or combo like `Ctrl+V`, with configurable per-press hold duration in seconds).
  - **Continuous Hold** (auto-run / crouch with ~0% CPU and guaranteed key release on stop).
  - **Text / Spam** (supports both Latin and Cyrillic layouts, optional automatic `Enter`).
- **Macros**:
  - Multi-step action chains combining keys/combos with custom hold times, text + Enter, mouse clicks/scroll, and delays.
- **Profiles & System Tray**:
  - Built-in and custom user profiles with auto-save.
  - Per-profile hotkeys by default, with an optional **Global hotkey for all profiles** toggle.
  - Native D-Bus tray (`StatusNotifierItem` + `DBusMenu`) with quick-settings menu and close-to-tray support.
- **Material 3 Expressive + Liquid Glass GUI**:
  - 6 Material You palettes (`Slate`, `Sage`, `Terracotta`, `Amber`, `Lavender`, `Mono`).
  - `Dark`, `AMOLED`, and `Light` themes.
  - **Liquid Glass** mode + window opacity control (`65%`–`100%`), UI scaling (`85%`–`120%`), corner softness, and density.

---

## Quick Install

### One-line installer (Arch / CachyOS / Debian / Ubuntu / Fedora / openSUSE)

```bash
curl -fsSL https://raw.githubusercontent.com/param0/veloclick/main/install.sh | bash
```

The installer automatically installs required packages (`gcc`, `gtk4`, `libadwaita`, `python-gobject`), compiles the C engine, installs `veloclick` and `veloclick-gui` to `~/.local/bin`, adds a desktop launcher, and configures `/dev/uinput` + `input` group permissions.

> **Note:** If you were newly added to the `input` group, log out and log back in once so global hotkeys and `/dev/uinput` take effect.

---

## Manual Installation (Build from Source)

### 1. Install dependencies

**Arch Linux / CachyOS / EndeavourOS / Manjaro:**
```bash
sudo pacman -S --needed gcc make python python-gobject gtk4 libadwaita
```

**Debian / Ubuntu / Linux Mint / Pop!_OS:**
```bash
sudo apt update
sudo apt install -y gcc make python3 python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
```

**Fedora / Nobara:**
```bash
sudo dnf install -y gcc make python3 python3-gobject gtk4 libadwaita
```

### 2. Clone, build & install

```bash
git clone https://github.com/param0/veloclick.git
cd veloclick
make install
```

### 3. Enable rootless `/dev/uinput` & global hotkeys

```bash
sudo usermod -aG input "$USER"
sudo install -m 644 assets/99-veloclick-uinput.rules /etc/udev/rules.d/99-veloclick-uinput.rules
sudo modprobe uinput
sudo udevadm control --reload-rules && sudo udevadm trigger /dev/uinput
```
*(Log out and back in once after adding yourself to the `input` group.)*

---

## Usage

### GUI
Launch **VeloClick** from your application launcher (rofi, wofi, fuzzel, GNOME, KDE, etc.) or run:
```bash
veloclick-gui
```

### CLI (`veloclick`)
The C engine can also be used standalone in scripts or terminals:

```bash
# 100 CPS left click, toggle with F6
veloclick -c 100 -k f6

# 500 CPS right click while holding Mouse4
veloclick -c 500 -b right -k mouse4 -m hold

# Fast scroll down every 15ms, toggle with F7
veloclick -i 15 -b scroll-down -k f7

# Hold 'W' (keycode 17) continuously, locked to the active Hyprland window on F6
veloclick --target-key 17 --hold-press --target-window auto -k f6

# Fixed coordinate clicking (X=960, Y=540) for 10 seconds
veloclick -c 200 --pos 960,540 --screen 1920,1080 -d 10
```

---

## Uninstall

```bash
./uninstall.sh
```

## License

[MIT](LICENSE)
