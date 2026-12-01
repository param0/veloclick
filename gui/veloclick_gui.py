#!/usr/bin/env python3
"""
FastClicker GUI — Clean Material You (MD3) on GTK4 + Libadwaita
- Mouse: LMB, RMB, MMB, Scroll Up, Scroll Down, single/double, fixed point
- Keyboard: Tap (with custom hold sec), Hold, Key Combos, Text/Spam (+ Enter, EN & RU)
- Macro: multi-step chains (keys with hold sec, text, mouse clicks/scroll, delays)
- System tray (StatusNotifierItem + DBusMenu) & Material You customization
"""

import glob
import io
import json
import math
import os
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import wave

SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from i18n import LANGUAGES, set_language, tr  # noqa: E402
from theme import PALETTES, build_css, get_pill_colors  # noqa: E402
from tray import TrayController  # noqa: E402

CONFIG_DIR = os.path.expanduser("~/.config/veloclick")
CONFIG_PATH = os.path.join(CONFIG_DIR, "config.json")
LEGACY_CONFIG_PATH = os.path.expanduser("~/.config/fastclicker/config.json")
MACRO_SCRIPT_PATH = os.path.join(CONFIG_DIR, "macro.fc")
APP_ID = "io.github.param0.veloclick"
IS_HYPRLAND = bool(os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"))

KEY_NAMES = {
    1: "Esc", 2: "1", 3: "2", 4: "3", 5: "4", 6: "5", 7: "6", 8: "7", 9: "8", 10: "9", 11: "0",
    12: "-", 13: "=", 14: "Backspace", 15: "Tab",
    16: "Q", 17: "W", 18: "E", 19: "R", 20: "T", 21: "Y", 22: "U", 23: "I", 24: "O", 25: "P",
    26: "[", 27: "]", 28: "Enter", 29: "Left Ctrl",
    30: "A", 31: "S", 32: "D", 33: "F", 34: "G", 35: "H", 36: "J", 37: "K", 38: "L",
    39: ";", 40: "'", 41: "`", 42: "Left Shift", 43: "\\",
    44: "Z", 45: "X", 46: "C", 47: "V", 48: "B", 49: "N", 50: "M", 51: ",", 52: ".", 53: "/",
    54: "Right Shift", 55: "Num *", 56: "Left Alt", 57: "Space", 58: "CapsLock",
    59: "F1", 60: "F2", 61: "F3", 62: "F4", 63: "F5", 64: "F6",
    65: "F7", 66: "F8", 67: "F9", 68: "F10", 69: "NumLock", 70: "ScrollLock",
    71: "Num 7", 72: "Num 8", 73: "Num 9", 74: "Num -",
    75: "Num 4", 76: "Num 5", 77: "Num 6", 78: "Num +",
    79: "Num 1", 80: "Num 2", 81: "Num 3", 82: "Num 0", 83: "Num .",
    87: "F11", 88: "F12", 97: "Right Ctrl", 100: "Right Alt",
    102: "Home", 103: "Up", 104: "PageUp", 105: "Left", 106: "Right",
    107: "End", 108: "Down", 109: "PageDown", 110: "Insert", 111: "Delete", 119: "Pause",
    272: "Mouse Left", 273: "Mouse Right", 274: "Mouse Middle",
    275: "Mouse 4", 276: "Mouse 5",
}

MOD_CTRL = 1 << 0
MOD_ALT = 1 << 1
MOD_SHIFT = 1 << 2
MOD_SUPER = 1 << 3

MOD_KEYCODES = {
    29: MOD_CTRL, 97: MOD_CTRL,
    56: MOD_ALT, 100: MOD_ALT,
    42: MOD_SHIFT, 54: MOD_SHIFT,
    125: MOD_SUPER, 126: MOD_SUPER,
}

# Physical keycode mapping for EN (QWERTY) and RU (ЙЦУКЕН) characters -> (keycode, shift_bool)
CHAR_TO_KEY = {
    # Digits & punctuation (US)
    "1": (2, False), "2": (3, False), "3": (4, False), "4": (5, False), "5": (6, False),
    "6": (7, False), "7": (8, False), "8": (9, False), "9": (10, False), "0": (11, False),
    "-": (12, False), "=": (13, False), " ": (57, False), "\n": (28, False), "\t": (15, False),
    "!": (2, True), "@": (3, True), "#": (4, True), "$": (5, True), "%": (6, True),
    "^": (7, True), "&": (8, True), "*": (9, True), "(": (10, True), ")": (11, True),
    "_": (12, True), "+": (13, True), "[": (26, False), "]": (27, False),
    ";": (39, False), "'": (40, False), ",": (51, False), ".": (52, False), "/": (53, False),
    "?": (53, True), ":": (39, True), '"': (40, True),
    # Latin lowercase
    "q": (16, False), "w": (17, False), "e": (18, False), "r": (19, False), "t": (20, False),
    "y": (21, False), "u": (22, False), "i": (23, False), "o": (24, False), "p": (25, False),
    "a": (30, False), "s": (31, False), "d": (32, False), "f": (33, False), "g": (34, False),
    "h": (35, False), "j": (36, False), "k": (37, False), "l": (38, False),
    "z": (44, False), "x": (45, False), "c": (46, False), "v": (47, False), "b": (48, False),
    "n": (49, False), "m": (50, False),
    # Russian ЙЦУКЕН lowercase (works when RU layout is active)
    "й": (16, False), "ц": (17, False), "у": (18, False), "к": (19, False), "е": (20, False),
    "н": (21, False), "г": (22, False), "ш": (23, False), "щ": (24, False), "з": (25, False),
    "х": (26, False), "ъ": (27, False),
    "ф": (30, False), "ы": (31, False), "в": (32, False), "а": (33, False), "п": (34, False),
    "р": (35, False), "о": (36, False), "л": (37, False), "д": (38, False),
    "ж": (39, False), "э": (40, False), "ё": (41, False),
    "я": (44, False), "ч": (45, False), "с": (46, False), "м": (47, False), "и": (48, False),
    "т": (49, False), "ь": (50, False), "б": (51, False), "ю": (52, False),
}

MOUSE_LABELS = {
    "left": "ЛКМ",
    "right": "ПКМ",
    "middle": "СКМ",
    "scroll-up": "Колесо ↑",
    "scroll-down": "Колесо ↓",
}

PROFILE_KEYS = (
    "interval_value", "interval_unit", "jitter_ms",
    "action_type", "button", "target_key_code", "target_key_mod",
    "kbd_mode", "kbd_hold_sec", "spam_text", "spam_enter",
    "double_click", "limit_mode", "duration_sec", "max_clicks",
    "pos_mode", "pos_x", "pos_y",
    "win_lock_mode", "win_lock_addr",
    "hotkey_code", "hotkey_mod", "trigger_mode",
    "macro_steps",
)
HOTKEY_KEYS = ("hotkey_code", "hotkey_mod", "trigger_mode")

DEFAULT_MACRO_STEPS = [
    {"kind": "text", "text": "да", "enter": True},
    {"kind": "wait", "sec": 0.5},
]

DEFAULT_PROFILES = {
    "Быстрый клик": {
        "interval_value": 10.0, "interval_unit": "ms", "jitter_ms": 0.0,
        "action_type": "mouse", "button": "left", "target_key_code": 57, "target_key_mod": 0,
        "kbd_mode": "tap", "kbd_hold_sec": 0.0, "spam_text": "да", "spam_enter": True,
        "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
        "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
        "hotkey_code": 64, "hotkey_mod": 0, "trigger_mode": "toggle",
        "macro_steps": DEFAULT_MACRO_STEPS,
    },
    "Быстрый скролл": {
        "interval_value": 15.0, "interval_unit": "ms", "jitter_ms": 0.0,
        "action_type": "mouse", "button": "scroll-down", "target_key_code": 57, "target_key_mod": 0,
        "kbd_mode": "tap", "kbd_hold_sec": 0.0, "spam_text": "да", "spam_enter": True,
        "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
        "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
        "hotkey_code": 64, "hotkey_mod": 0, "trigger_mode": "toggle",
        "macro_steps": DEFAULT_MACRO_STEPS,
    },
    "Спам «да» + Enter": {
        "interval_value": 0.5, "interval_unit": "s", "jitter_ms": 0.0,
        "action_type": "keyboard", "button": "left", "target_key_code": 57, "target_key_mod": 0,
        "kbd_mode": "text", "kbd_hold_sec": 0.0, "spam_text": "да", "spam_enter": True,
        "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 50,
        "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
        "hotkey_code": 64, "hotkey_mod": 0, "trigger_mode": "toggle",
        "macro_steps": DEFAULT_MACRO_STEPS,
    },
    "Авто-бег (W)": {
        "interval_value": 10.0, "interval_unit": "ms", "jitter_ms": 0.0,
        "action_type": "keyboard", "button": "left", "target_key_code": 17, "target_key_mod": 0,
        "kbd_mode": "hold", "kbd_hold_sec": 0.0, "spam_text": "да", "spam_enter": True,
        "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
        "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
        "hotkey_code": 64, "hotkey_mod": 0, "trigger_mode": "toggle",
        "macro_steps": DEFAULT_MACRO_STEPS,
    },
}

DEFAULT_CONFIG = {
    "interval_value": 10.0,
    "interval_unit": "ms",     # ms | s | min
    "jitter_ms": 0.0,
    "action_type": "mouse",    # mouse | keyboard | macro
    "button": "left",          # left | right | middle | scroll-up | scroll-down
    "target_key_code": 57,     # KEY_SPACE
    "target_key_mod": 0,
    "kbd_mode": "tap",         # tap | hold | text
    "kbd_hold_sec": 0.0,       # 0 = instant tap; >0 = hold N seconds per tap
    "spam_text": "да",
    "spam_enter": True,
    "double_click": False,
    "limit_mode": "infinite",  # infinite | seconds | clicks
    "duration_sec": 10.0,
    "max_clicks": 500,
    "pos_mode": "cursor",      # cursor | fixed
    "pos_x": 960,
    "pos_y": 540,
    "hotkey_code": 64,         # KEY_F6
    "hotkey_mod": 0,
    "trigger_mode": "toggle",  # toggle | hold
    "win_lock_mode": "auto",   # off | auto | specific
    "win_lock_addr": "",       # "address:0x..." when specific
    "macro_steps": DEFAULT_MACRO_STEPS,
    # Appearance
    "palette": "slate",
    "theme_mode": "dark",
    "ui_scale": 1.0,
    "corner_radius": 22,
    "density": "normal",
    "window_opacity": 1.0,
    "glass_mode": False,
    # Behavior
    "language": "auto",
    "global_hotkey": False,
    "close_to_tray": True,
    "auto_arm": True,
    "notify_on_toggle": False,
    "sound_on_toggle": False,
    # Profiles
    "active_profile": "Быстрый клик",
    "profiles": {},
}

UNIT_PRESETS = {
    "ms": [("100 мс", 100.0), ("20 мс", 20.0), ("10 мс", 10.0), ("2 мс", 2.0), ("1 мс", 1.0), ("MAX", 0.0)],
    "s": [("0.5 с", 0.5), ("1 с", 1.0), ("2 с", 2.0), ("5 с", 5.0), ("10 с", 10.0), ("30 с", 30.0)],
    "min": [("0.5 м", 0.5), ("1 м", 1.0), ("2 м", 2.0), ("5 м", 5.0), ("10 м", 10.0), ("30 м", 30.0)],
}


def find_fastclicker_bin() -> str:
    candidates = [
        os.path.expanduser("~/.local/bin/veloclick"),
        "/usr/local/bin/veloclick",
        "/usr/bin/veloclick",
        os.path.join(os.path.dirname(SCRIPT_DIR), "veloclick"),
        os.path.join(SCRIPT_DIR, "veloclick"),
        shutil.which("veloclick") or "",
        os.path.expanduser("~/.local/bin/fastclicker"),
        shutil.which("fastclicker") or "",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return "veloclick"


def key_label(code: int, mod_mask: int = 0) -> str:
    parts = []
    if mod_mask & MOD_CTRL:
        parts.append("Ctrl")
    if mod_mask & MOD_ALT:
        parts.append("Alt")
    if mod_mask & MOD_SHIFT:
        parts.append("Shift")
    if mod_mask & MOD_SUPER:
        parts.append("Super")
    parts.append(KEY_NAMES.get(code, f"Key #{code}"))
    return " + ".join(parts)


def mod_mask_to_codes(mod_mask: int) -> list[int]:
    out = []
    if mod_mask & MOD_CTRL:
        out.append(29)
    if mod_mask & MOD_ALT:
        out.append(56)
    if mod_mask & MOD_SHIFT:
        out.append(42)
    if mod_mask & MOD_SUPER:
        out.append(125)
    return out


def text_to_script_lines(text: str, press_enter: bool = False) -> list[str]:
    lines = []
    for ch in text:
        low = ch.lower()
        is_upper = (ch != low) and ch.isalpha()
        mapping = CHAR_TO_KEY.get(ch) or CHAR_TO_KEY.get(low)
        if not mapping:
            continue
        code, need_shift = mapping
        if is_upper:
            need_shift = True
        if need_shift:
            lines.append(f"KEY 42+{code} 18")
        else:
            lines.append(f"KEY {code} 18")
        lines.append("WAIT 12")
    if press_enter:
        lines.append("KEY 28 20")
    return lines


def interval_to_ms(value: float, unit: str) -> float:
    if value <= 0.0:
        return 0.0
    if unit == "s":
        return value * 1000.0
    if unit == "min":
        return value * 60000.0
    return value


def build_default_profiles() -> tuple[str, dict]:
    spam_w = tr("default_spam_word")
    macro_def = [{"kind": "text", "text": spam_w, "enter": True}, {"kind": "wait", "sec": 0.5}]
    p1 = tr("prof_fast_click")
    p2 = tr("prof_fast_scroll")
    p3 = tr("prof_text_spam")
    p4 = tr("prof_auto_run")
    profs = {
        p1: {
            "interval_value": 10.0, "interval_unit": "ms", "jitter_ms": 0.0,
            "action_type": "mouse", "button": "left", "target_key_code": 57, "target_key_mod": 0,
            "kbd_mode": "tap", "kbd_hold_sec": 0.0, "spam_text": spam_w, "spam_enter": True,
            "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
            "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
            "hotkey_code": 64, "hotkey_mod": 0, "trigger_mode": "toggle",
            "macro_steps": macro_def,
        },
        p2: {
            "interval_value": 15.0, "interval_unit": "ms", "jitter_ms": 0.0,
            "action_type": "mouse", "button": "scroll-down", "target_key_code": 57, "target_key_mod": 0,
            "kbd_mode": "tap", "kbd_hold_sec": 0.0, "spam_text": spam_w, "spam_enter": True,
            "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
            "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
            "hotkey_code": 65, "hotkey_mod": 0, "trigger_mode": "toggle",
            "macro_steps": macro_def,
        },
        p3: {
            "interval_value": 0.5, "interval_unit": "s", "jitter_ms": 0.0,
            "action_type": "keyboard", "button": "left", "target_key_code": 57, "target_key_mod": 0,
            "kbd_mode": "text", "kbd_hold_sec": 0.0, "spam_text": spam_w, "spam_enter": True,
            "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 50,
            "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
            "hotkey_code": 66, "hotkey_mod": 0, "trigger_mode": "toggle",
            "macro_steps": macro_def,
        },
        p4: {
            "interval_value": 10.0, "interval_unit": "ms", "jitter_ms": 0.0,
            "action_type": "keyboard", "button": "left", "target_key_code": 17, "target_key_mod": 0,
            "kbd_mode": "hold", "kbd_hold_sec": 0.0, "spam_text": spam_w, "spam_enter": True,
            "double_click": False, "limit_mode": "infinite", "duration_sec": 10.0, "max_clicks": 500,
            "pos_mode": "cursor", "pos_x": 960, "pos_y": 540,
            "hotkey_code": 67, "hotkey_mod": 0, "trigger_mode": "toggle",
            "macro_steps": macro_def,
        },
    }
    return p1, profs


def load_config() -> dict:
    set_language("auto")
    cfg = dict(DEFAULT_CONFIG)
    first_name, def_profs = build_default_profiles()
    cfg["active_profile"] = first_name
    cfg["spam_text"] = tr("default_spam_word")
    cfg["profiles"] = def_profs
    path = CONFIG_PATH if os.path.isfile(CONFIG_PATH) else (LEGACY_CONFIG_PATH if os.path.isfile(LEGACY_CONFIG_PATH) else None)
    if path:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    if "interval_ms" in data and "interval_value" not in data:
                        data["interval_value"] = data["interval_ms"]
                        data["interval_unit"] = "ms"
                    profs = data.pop("profiles", None)
                    cfg.update(data)
                    if isinstance(profs, dict) and profs:
                        # Ensure every profile has its own hotkey fields (migration safety)
                        for pname, pdata in profs.items():
                            if isinstance(pdata, dict):
                                pdata.setdefault("hotkey_code", 64)
                                pdata.setdefault("hotkey_mod", 0)
                                pdata.setdefault("trigger_mode", "toggle")
                        cfg["profiles"] = profs
        except Exception:
            pass
    return cfg


def save_config(cfg: dict) -> None:
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def get_screen_size() -> tuple[int, int]:
    # 1. Native GDK4 (works on GNOME, KDE, Sway, Hyprland, X11, XFCE, i3)
    try:
        disp = Gdk.Display.get_default()
        if disp:
            mons = disp.get_monitors()
            n = mons.get_n_items()
            if n > 0:
                max_x, max_y = 0, 0
                for i in range(n):
                    m = mons.get_item(i)
                    geo = m.get_geometry()
                    sf = m.get_scale_factor() or 1
                    max_x = max(max_x, (geo.x + geo.width) * sf)
                    max_y = max(max_y, (geo.y + geo.height) * sf)
                if max_x > 0 and max_y > 0:
                    return int(max_x), int(max_y)
    except Exception:
        pass
    # 2. Hyprland fallback
    if IS_HYPRLAND:
        try:
            out = subprocess.check_output(["hyprctl", "monitors", "-j"], text=True, timeout=1.5)
            monitors = json.loads(out)
            if monitors:
                max_x = max(int(m.get("x", 0) + m.get("width", 1920)) for m in monitors)
                max_y = max(int(m.get("y", 0) + m.get("height", 1080)) for m in monitors)
                return max_x, max_y
        except Exception:
            pass
    return 1920, 1080


def get_cursor_pos() -> tuple[int, int] | None:
    # 1. Hyprland
    if IS_HYPRLAND:
        try:
            out = subprocess.check_output(["hyprctl", "cursorpos"], text=True, timeout=1.0).strip()
            parts = out.split(",")
            if len(parts) == 2:
                return int(parts[0].strip()), int(parts[1].strip())
        except Exception:
            pass
    # 2. X11 / XWayland via xdotool
    if shutil.which("xdotool"):
        try:
            out = subprocess.check_output(["xdotool", "getmouselocation"], text=True, timeout=1.0)
            x = int(out.split("x:")[1].split()[0])
            y = int(out.split("y:")[1].split()[0])
            return x, y
        except Exception:
            pass
    # 3. X11 / XWayland fallback via tkinter
    try:
        out = subprocess.check_output(
            [sys.executable, "-c", "import tkinter as tk; r=tk.Tk(); r.withdraw(); print(r.winfo_pointerx(), r.winfo_pointery())"],
            text=True, timeout=1.5, stderr=subprocess.DEVNULL,
        ).strip()
        parts = out.split()
        if len(parts) == 2:
            return int(parts[0]), int(parts[1])
    except Exception:
        pass
    return None


def _hypr_ipc(cmd: str) -> str:
    sig = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    xdg = os.environ.get("XDG_RUNTIME_DIR")
    if not sig or not xdg:
        return ""
    sock_path = os.path.join(xdg, "hypr", sig, ".socket.sock")
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            s.connect(sock_path)
            s.sendall(cmd.encode("utf-8"))
            chunks = []
            while True:
                data = s.recv(8192)
                if not data:
                    break
                chunks.append(data)
            return b"".join(chunks).decode("utf-8", errors="replace")
    except Exception:
        return ""


def get_hypr_windows() -> list[tuple[str, str]]:
    if not IS_HYPRLAND:
        return []
    res = []
    try:
        out = _hypr_ipc("j/clients")
        if not out:
            return []
        for c in json.loads(out):
            addr = c.get("address", "")
            cls = c.get("class", "") or "window"
            title = c.get("title", "") or cls
            if cls in (APP_ID, "io.github.fastclicker"):
                continue
            if addr:
                short = title if len(title) <= 34 else title[:33] + "…"
                res.append((f"address:{addr}", f"[{cls}] {short}"))
    except Exception:
        pass
    return res


def play_tone_async(freq_hz: float = 880.0, duration_s: float = 0.055):
    player = shutil.which("pw-play") or shutil.which("paplay")
    if not player:
        return

    def worker():
        try:
            rate = 22050
            n = int(rate * duration_s)
            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(rate)
                frames = bytearray()
                for i in range(n):
                    env = 0.5 * (1.0 - math.cos(2.0 * math.pi * i / max(1, n - 1)))
                    sample = int(9000 * env * math.sin(2.0 * math.pi * freq_hz * i / rate))
                    frames += struct.pack("<h", sample)
                wf.writeframes(frames)
            subprocess.run(
                [player, "-"],
                input=buf.getvalue(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.0,
            )
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True).start()


def send_notification_async(title: str, body: str):
    if not shutil.which("notify-send"):
        return
    try:
        subprocess.Popen(
            ["notify-send", "-a", "VeloClick", "-i", "veloclick", "-t", "1500", title, body],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass


def capture_evdev_key(
    stop_event: threading.Event,
    accept_lmb: bool = False,
    keyboard_only: bool = False,
) -> tuple[int, int] | None:
    fds = []
    for path in sorted(glob.glob("/dev/input/event*")):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
            fds.append(fd)
        except OSError:
            pass
    if not fds:
        return None

    for fd in fds:
        try:
            while os.read(fd, 24 * 16):
                pass
        except OSError:
            pass

    ev_fmt = "llHHi"
    ev_size = struct.calcsize(ev_fmt)
    held_mods = 0

    try:
        while not stop_event.is_set():
            readable, _, _ = select.select(fds, [], [], 0.08)
            for fd in readable:
                try:
                    data = os.read(fd, ev_size * 16)
                except OSError:
                    continue
                for offset in range(0, len(data) - ev_size + 1, ev_size):
                    _, _, ev_type, code, value = struct.unpack_from(ev_fmt, data, offset)
                    if ev_type != 1:
                        continue
                    if code in MOD_KEYCODES:
                        if value in (1, 2):
                            held_mods |= MOD_KEYCODES[code]
                        elif value == 0:
                            held_mods &= ~MOD_KEYCODES[code]
                        continue
                    if value == 1:
                        if code == 1:
                            return None
                        if keyboard_only and 272 <= code <= 280:
                            continue
                        if not accept_lmb and code in (272, 273):
                            continue
                        return (code, held_mods)
    finally:
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
    return None


_ALL_SLIDERS: list["SlidingSegmented"] = []
_CURRENT_PILL_COLORS = get_pill_colors()


def _cairo_round_rect(cr, x: float, y: float, w: float, h: float, r: float):
    r = max(0.0, min(r, w / 2.0, h / 2.0))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    cr.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    cr.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


class SlidingSegmented(Gtk.Overlay):
    """Liquid Glass + Material 3 Expressive segmented control with spring-animated sliding pill."""

    def __init__(self, items: list[tuple[str, str]], initial_key: str, on_change, css_class: str = "md3-segmented"):
        super().__init__()
        self.add_css_class(css_class)
        self.keys: list[str] = [k for k, _ in items]
        self.buttons: dict[str, Gtk.ToggleButton] = {}
        self._anim = None
        self._pos = 0.0
        self._vel = 0.0

        self.canvas = Gtk.DrawingArea()
        self.canvas.set_can_target(False)
        self.canvas.set_hexpand(True)
        self.canvas.set_vexpand(True)
        self.canvas.set_draw_func(self._on_draw)
        self.set_child(self.canvas)

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        row.set_homogeneous(True)
        first_btn = None
        for idx, (key, label) in enumerate(items):
            btn = Gtk.ToggleButton(label=label)
            btn.set_hexpand(True)
            if first_btn is None:
                first_btn = btn
            else:
                btn.set_group(first_btn)
            if key == initial_key:
                btn.set_active(True)
                self._pos = float(idx)
            btn.connect("toggled", self._on_toggled, key, on_change)
            row.append(btn)
            self.buttons[key] = btn

        self.add_overlay(row)
        self.set_measure_overlay(row, True)
        _ALL_SLIDERS.append(self)

    def _visible_keys(self) -> list[str]:
        return [k for k in self.keys if self.buttons[k].get_visible()]

    def _on_toggled(self, btn, key: str, on_change):
        if not btn.get_active():
            return
        vis = self._visible_keys()
        if key in vis:
            target_idx = float(vis.index(key))
            self._animate_to(target_idx)
        on_change(key)

    def _animate_to(self, target: float):
        if abs(target - self._pos) < 0.001:
            self._pos = target
            self._vel = 0.0
            self.canvas.queue_draw()
            return
        if self._anim is not None:
            self._anim.pause()
        spring = Adw.SpringParams.new(0.95, 1.0, 260.0)
        start = self._pos
        span = max(0.001, abs(target - start))

        def on_val(v):
            self._pos = v
            # Smooth analytical bell curve for liquid stretch (no dt jitter)
            prog = max(0.0, min(1.0, abs(v - start) / span))
            self._vel = math.sin(prog * math.pi)
            self.canvas.queue_draw()

        target_cb = Adw.CallbackAnimationTarget.new(on_val)
        self._anim = Adw.SpringAnimation.new(self, start, target, spring, target_cb)
        self._anim.connect("done", lambda _a: (setattr(self, "_vel", 0.0), self.canvas.queue_draw()))
        self._anim.play()

    def sync_position(self):
        vis = self._visible_keys()
        for idx, k in enumerate(vis):
            if self.buttons[k].get_active():
                self._pos = float(idx)
                break
        self._vel = 0.0
        self.canvas.queue_draw()

    def _on_draw(self, _area, cr, width: int, height: int):
        vis = self._visible_keys()
        n = len(vis)
        if n <= 0 or width <= 2 or height <= 2:
            return
        slot_w = width / float(n)
        pos = max(0.0, min(float(n - 1), self._pos))
        # Subtle, jitter-free liquid stretch during travel
        stretch = self._vel * slot_w * 0.08
        px = pos * slot_w - stretch * 0.5
        pw = slot_w + stretch
        px = max(0.5, min(width - pw - 0.5, px))
        py = 0.5
        ph = max(2.0, height - 1.5)
        rad = ph / 2.0

        cols = _CURRENT_PILL_COLORS
        # Soft drop shadow
        sr, sg, sb, sa = cols["shadow"]
        cr.set_source_rgba(sr, sg, sb, sa)
        _cairo_round_rect(cr, px, py + 1.5, pw, ph, rad)
        cr.fill()

        # Tonal / glass fill
        fr, fg, fb, fa = cols["fill"]
        cr.set_source_rgba(fr, fg, fb, fa)
        _cairo_round_rect(cr, px, py, pw, ph, rad)
        cr.fill()

        # Top specular rim highlight (Liquid Glass sheen)
        rr, rg, rb, ra = cols["rim"]
        cr.set_source_rgba(rr, rg, rb, ra)
        cr.set_line_width(1.0)
        _cairo_round_rect(cr, px + 0.5, py + 0.5, pw - 1.0, ph - 1.0, max(1.0, rad - 0.5))
        cr.stroke()


def make_segmented(items: list[tuple[str, str]], initial_key: str, on_change, css_class: str = "md3-segmented"):
    seg = SlidingSegmented(items, initial_key, on_change, css_class=css_class)
    return seg, seg.buttons


def wrap_revealer(child: Gtk.Widget, revealed: bool = False) -> Gtk.Revealer:
    rev = Gtk.Revealer()
    rev.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
    rev.set_transition_duration(210)
    rev.set_reveal_child(revealed)
    rev.set_child(child)
    return rev


class M3EGroup(Gtk.Box):
    """Material 3 Expressive grouped tiles container (22px outer / 6px inner corners, 3px gap)."""

    def __init__(self, title: str | None = None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        if title:
            lbl = Gtk.Label(label=title, xalign=0)
            lbl.add_css_class("md3-group-title")
            self.append(lbl)
        self.tiles_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.append(self.tiles_box)
        self.tiles: list[Gtk.Box] = []
        self._revealers: dict[Gtk.Box, Gtk.Revealer] = {}

    def add_tile(self, orientation=Gtk.Orientation.VERTICAL, spacing: int = 6, revealable: bool = False) -> Gtk.Box:
        tile = Gtk.Box(orientation=orientation, spacing=spacing)
        tile.add_css_class("m3e-item")
        tile.set_margin_bottom(3)
        if revealable:
            rev = wrap_revealer(tile, revealed=True)
            self.tiles_box.append(rev)
            self._revealers[tile] = rev
        else:
            self.tiles_box.append(tile)
        self.tiles.append(tile)
        self.sync_corners()
        return tile

    def set_tile_visible(self, tile: Gtk.Box, visible: bool):
        rev = self._revealers.get(tile)
        if rev is not None:
            if rev.get_reveal_child() != visible:
                rev.set_reveal_child(visible)
        else:
            tile.set_visible(visible)

    def _is_tile_shown(self, tile: Gtk.Box) -> bool:
        rev = self._revealers.get(tile)
        if rev is not None:
            return rev.get_reveal_child()
        return tile.get_visible()

    def sync_corners(self):
        visible = [t for t in self.tiles if self._is_tile_shown(t)]
        n = len(visible)
        for t in self.tiles:
            want = None
            if n == 1 and t is visible[0]:
                want = "single"
            elif n > 1:
                if t is visible[0]:
                    want = "first"
                elif t is visible[-1]:
                    want = "last"
            for cls in ("first", "last", "single"):
                has = t.has_css_class(cls)
                if cls == want and not has:
                    t.add_css_class(cls)
                elif cls != want and has:
                    t.remove_css_class(cls)


def make_sep() -> Gtk.Box:
    sep = Gtk.Box()
    sep.add_css_class("md3-sep")
    return sep


class FastClickerWindow(Adw.ApplicationWindow):
    def __init__(self, app: "FastClickerApp"):
        super().__init__(application=app, title="VeloClick")
        self.app = app
        self.cfg = load_config()
        set_language(self.cfg.get("language", "auto"))
        self.procs: dict[str, subprocess.Popen] = {}
        self.active_profiles: set[str] = set()
        self.capture_stop: threading.Event | None = None
        self._restart_timer_id: int | None = None
        self._suppress_signals = False
        self._force_quit = False
        self.is_armed = False
        self.is_clicking = False
        self.current_page = "main"
        self._draft_macro_key = 17  # W
        self._draft_macro_mod = 0

        # Allow free window resizing by user (mouse edges / Win+RMB)
        self.set_resizable(True)
        self.set_size_request(340, 420)
        self.add_css_class("md3-window")
        self._apply_theme(resize_window=True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.set_content(root)

        # HeaderBar
        header = Adw.HeaderBar()
        header.add_css_class("md3-header")

        self.nav_btn = Gtk.Button(icon_name="emblem-system-symbolic")
        self.nav_btn.add_css_class("md3-icon-btn")
        self.nav_btn.set_tooltip_text(tr("settings_tip"))
        self.nav_btn.connect("clicked", self._on_toggle_settings_page)
        header.pack_start(self.nav_btn)

        self.tray_hide_btn = Gtk.Button(icon_name="window-minimize-symbolic")
        self.tray_hide_btn.add_css_class("md3-icon-btn")
        self.tray_hide_btn.set_tooltip_text(tr("minimize_tray_tip"))
        self.tray_hide_btn.connect("clicked", lambda _b: self.hide_to_tray())
        header.pack_end(self.tray_hide_btn)

        self.header_title = Gtk.Label(label="VeloClick")
        self.header_title.add_css_class("md3-title")
        header.set_title_widget(self.header_title)
        root.append(header)

        # Animated Stack: main <-> settings
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(260)
        self.stack.set_vexpand(True)
        root.append(self.stack)

        self.stack.add_named(self._build_main_page(), "main")
        self.stack.add_named(self._build_settings_page(), "settings")
        self.stack.set_visible_child_name("main")

        # Footer
        self.footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.footer.set_margin_start(14)
        self.footer.set_margin_end(14)
        self.footer.set_margin_top(6)
        self.footer.set_margin_bottom(12)

        self.action_btn = Gtk.Button()
        self.action_btn.add_css_class("md3-primary-btn")
        self.action_btn.set_hexpand(True)
        self.action_btn.connect("clicked", self._on_toggle_arm)
        self.footer.append(self.action_btn)
        root.append(self.footer)

        self._rebuild_profile_chips()
        self._rebuild_preset_chips()
        self._rebuild_macro_list()
        self._update_cps_badge()
        self._update_visibility()
        self._update_ui_state()

        self.tray = TrayController({
            "toggle_window": self.toggle_window_visibility,
            "is_window_visible": self.get_visible,
            "toggle_arm": lambda: self._on_toggle_arm(None),
            "get_status_info": self._get_tray_status_info,
            "get_profiles": self._get_tray_profiles,
            "select_profile": self.apply_profile,
            "set_quick_interval": self._set_quick_interval,
            "set_quick_action": self._set_quick_action,
            "restart_app": self.restart_completely,
            "quit_app": self.quit_completely,
        })

        GLib.idle_add(self.set_focus, None)
        GLib.timeout_add(120, self._float_and_center_in_hyprland)
        if self.cfg.get("auto_arm", True):
            GLib.idle_add(self._start_backend)

        self.connect("close-request", self._on_close_request)

    def _float_and_center_in_hyprland(self):
        if not IS_HYPRLAND:
            return False
        try:
            out = subprocess.check_output(["hyprctl", "clients", "-j"], text=True, timeout=1.0)
            win = next((c for c in json.loads(out) if c.get("class") == APP_ID), None)
            if not win or win.get("floating"):
                return False
            addr = f"address:{win['address']}"
            scale = float(self.cfg.get("ui_scale", 1.0))
            w = int(round(460 * scale))
            h = min(int(round(840 * scale)), 980)
            lua = (
                f'hl.dispatch(hl.dsp.window.float({{ floating = true, window = "{addr}" }})); '
                f'hl.dispatch(hl.dsp.window.resize({{ x = {w}, y = {h}, window = "{addr}" }})); '
                f'hl.dispatch(hl.dsp.window.center())'
            )
            subprocess.run(["hyprctl", "eval", lua], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1.0)
        except Exception:
            pass
        return False

    # ---------------- HELPERS ----------------

    def _make_group(self, title: str | None = None) -> tuple[Gtk.Box, Gtk.Box]:
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        if title:
            lbl = Gtk.Label(label=title, xalign=0)
            lbl.add_css_class("md3-group-title")
            wrap.append(lbl)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.add_css_class("md3-card")
        wrap.append(card)
        return wrap, card

    # ---------------- MAIN PAGE ----------------

    def _build_main_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_overlay_scrolling(True)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_start(16)
        body.set_margin_end(16)
        body.set_margin_top(4)
        body.set_margin_bottom(12)
        scroll.set_child(body)

        self._m3e_groups: list[M3EGroup] = []

        # 1. Hero Status Card
        self.status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.status_bar.add_css_class("md3-status-bar")

        self.status_dot = Gtk.Box()
        self.status_dot.add_css_class("md3-dot")
        self.status_dot.set_valign(Gtk.Align.CENTER)
        self.status_bar.append(self.status_dot)

        status_text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        status_text_box.set_hexpand(True)
        self.status_title = Gtk.Label(label=tr("st_stopped"), xalign=0)
        self.status_title.add_css_class("md3-status-title")
        self.status_sub = Gtk.Label(label="", xalign=0)
        self.status_sub.add_css_class("md3-status-sub")
        status_text_box.append(self.status_title)
        status_text_box.append(self.status_sub)
        self.status_bar.append(status_text_box)

        stats_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        stats_box.set_valign(Gtk.Align.CENTER)
        self.clicks_lbl = Gtk.Label(label="0", xalign=1)
        self.clicks_lbl.add_css_class("md3-counter")
        self.timer_lbl = Gtk.Label(label=f"0.0 {tr('sec_short')}", xalign=1)
        self.timer_lbl.add_css_class("md3-status-sub")
        self.timer_lbl.add_css_class("md3-mono")
        stats_box.append(self.clicks_lbl)
        stats_box.append(self.timer_lbl)
        self.status_bar.append(stats_box)

        reset_btn = Gtk.Button(icon_name="view-refresh-symbolic")
        reset_btn.add_css_class("md3-icon-btn")
        reset_btn.set_valign(Gtk.Align.CENTER)
        reset_btn.set_tooltip_text(tr("reset_counter_tip"))
        reset_btn.connect("clicked", self._on_reset_counter)
        self.status_bar.append(reset_btn)
        body.append(self.status_bar)

        # 2. Profiles pill strip
        prof_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prof_scroll = Gtk.ScrolledWindow()
        prof_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        prof_scroll.set_propagate_natural_height(True)
        prof_scroll.set_hexpand(True)
        self.profiles_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prof_scroll.set_child(self.profiles_box)
        prof_row.append(prof_scroll)

        add_prof_btn = Gtk.Button(icon_name="list-add-symbolic")
        add_prof_btn.add_css_class("md3-chip")
        add_prof_btn.set_tooltip_text(tr("save_profile_tip"))
        add_prof_btn.connect("clicked", self._on_save_profile_prompt)
        prof_row.append(add_prof_btn)

        self.del_prof_btn = Gtk.Button(icon_name="user-trash-symbolic")
        self.del_prof_btn.add_css_class("md3-chip")
        self.del_prof_btn.set_tooltip_text(tr("del_profile_tip"))
        self.del_prof_btn.connect("clicked", self._on_delete_profile)
        prof_row.append(self.del_prof_btn)
        body.append(prof_row)

        self.new_prof_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.new_prof_entry = Gtk.Entry()
        self.new_prof_entry.add_css_class("md3-entry")
        self.new_prof_entry.set_placeholder_text(tr("profile_placeholder"))
        self.new_prof_entry.set_hexpand(True)
        self.new_prof_entry.connect("activate", self._on_confirm_save_profile)
        self.new_prof_row.append(self.new_prof_entry)
        save_ok = Gtk.Button(label=tr("save"))
        save_ok.add_css_class("md3-tonal-btn")
        save_ok.connect("clicked", self._on_confirm_save_profile)
        self.new_prof_row.append(save_ok)
        save_cancel = Gtk.Button(icon_name="window-close-symbolic")
        save_cancel.add_css_class("md3-icon-btn")
        save_cancel.connect("clicked", lambda _b: self.new_prof_rev.set_reveal_child(False))
        self.new_prof_row.append(save_cancel)
        self.new_prof_rev = wrap_revealer(self.new_prof_row, revealed=False)
        body.append(self.new_prof_rev)

        # 3. Mode navigation capsule
        tabs_box, self.action_type_buttons = make_segmented(
            [("mouse", tr("tab_mouse")), ("keyboard", tr("tab_keyboard")), ("macro", tr("tab_macro"))],
            self.cfg.get("action_type", "mouse"),
            self._on_action_type_changed,
            css_class="md3-tabs",
        )
        body.append(tabs_box)

        # Mode stack (Mouse / Keyboard / Macro) — crisp switch under spring-animated tab pill
        self.mode_stack = Gtk.Stack()
        self.mode_stack.set_transition_type(Gtk.StackTransitionType.NONE)
        self.mode_stack.set_vhomogeneous(False)
        self.mode_stack.set_interpolate_size(False)
        body.append(self.mode_stack)

        # --- MOUSE M3E GROUP ---
        self.mouse_group = M3EGroup(tr("grp_mouse"))
        self._m3e_groups.append(self.mouse_group)

        t_mbtn = self.mouse_group.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        cur_btn = self.cfg.get("button", "left")
        main_btn = "middle" if cur_btn in ("middle", "scroll-up", "scroll-down") else cur_btn
        seg_mbtn, self.mouse_main_buttons = make_segmented(
            [("left", tr("btn_left")), ("right", tr("btn_right")), ("middle", tr("btn_middle"))],
            main_btn,
            self._on_main_mouse_button_changed,
        )
        t_mbtn.append(seg_mbtn)

        # Shown ONLY when Middle mouse button is selected (animated)
        self.middle_action_tile = self.mouse_group.add_tile(Gtk.Orientation.VERTICAL, spacing=6, revealable=True)
        mid_lbl = Gtk.Label(label=tr("middle_action"), xalign=0)
        mid_lbl.add_css_class("md3-field-hint")
        self.middle_action_tile.append(mid_lbl)
        mid_init = cur_btn if cur_btn in ("middle", "scroll-up", "scroll-down") else "middle"
        seg_mid, self.middle_mode_buttons = make_segmented(
            [("middle", tr("mid_click")), ("scroll-up", tr("scroll_up")), ("scroll-down", tr("scroll_down"))],
            mid_init,
            self._on_middle_mode_changed,
        )
        self.middle_action_tile.append(seg_mid)

        self.mouse_type_wrap = self.mouse_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12, revealable=True)
        lbl_type = Gtk.Label(label=tr("click_type"), xalign=0)
        lbl_type.add_css_class("md3-field-label")
        lbl_type.set_hexpand(True)
        self.mouse_type_wrap.append(lbl_type)
        seg_type, self.click_type_buttons = make_segmented(
            [("single", tr("single")), ("double", tr("double"))],
            "double" if self.cfg["double_click"] else "single",
            self._on_click_type_changed,
        )
        seg_type.set_size_request(210, -1)
        self.mouse_type_wrap.append(seg_type)

        t_pos = self.mouse_group.add_tile(Gtk.Orientation.VERTICAL, spacing=8)
        seg_pos, self.pos_mode_buttons = make_segmented(
            [("cursor", tr("pos_cursor")), ("fixed", tr("pos_fixed"))],
            self.cfg["pos_mode"],
            self._on_pos_mode_changed,
        )
        t_pos.append(seg_pos)

        self.coords_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sw, sh = get_screen_size()
        for axis, key_name, limit in [("X", "pos_x", sw), ("Y", "pos_y", sh)]:
            lbl_a = Gtk.Label(label=axis)
            lbl_a.add_css_class("md3-field-hint")
            self.coords_row.append(lbl_a)
            adj = Gtk.Adjustment(value=self.cfg[key_name], lower=0, upper=max(limit - 1, 3840), step_increment=1, page_increment=50)
            sp = Gtk.SpinButton(adjustment=adj, climb_rate=1.0, digits=0)
            sp.add_css_class("md3-spin")
            sp.set_width_chars(5)
            sp.connect("value-changed", self._on_setting_changed)
            self.coords_row.append(sp)
            if axis == "X":
                self.x_spin = sp
            else:
                self.y_spin = sp
        self.pick_btn = Gtk.Button(label=tr("pick_point"))
        self.pick_btn.add_css_class("md3-tonal-btn")
        self.pick_btn.set_hexpand(True)
        self.pick_btn.connect("clicked", self._on_pick_point)
        self.coords_row.append(self.pick_btn)
        self.coords_rev = wrap_revealer(self.coords_row, revealed=False)
        t_pos.append(self.coords_rev)
        self.mode_stack.add_named(self.mouse_group, "mouse")

        # --- KEYBOARD M3E GROUP ---
        self.kbd_group = M3EGroup(tr("grp_keyboard"))
        self._m3e_groups.append(self.kbd_group)

        t_km = self.kbd_group.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        seg_kmode, self.kbd_mode_buttons = make_segmented(
            [("tap", tr("kbd_tap")), ("hold", tr("kbd_hold")), ("text", tr("kbd_text"))],
            self.cfg.get("kbd_mode", "tap"),
            self._on_kbd_mode_changed,
        )
        t_km.append(seg_kmode)

        self.kbd_key_wrap = self.kbd_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12, revealable=True)
        lbl_tkey = Gtk.Label(label=tr("key_or_combo"), xalign=0)
        lbl_tkey.add_css_class("md3-field-label")
        lbl_tkey.set_hexpand(True)
        self.kbd_key_wrap.append(lbl_tkey)
        self.target_key_btn = Gtk.Button(
            label=key_label(self.cfg.get("target_key_code", 57), self.cfg.get("target_key_mod", 0))
        )
        self.target_key_btn.add_css_class("md3-tonal-btn")
        self.target_key_btn.add_css_class("md3-mono")
        self.target_key_btn.set_size_request(136, -1)
        self.target_key_btn.connect("clicked", self._on_bind_target_key)
        self.kbd_key_wrap.append(self.target_key_btn)

        self.kbd_hold_sec_wrap = self.kbd_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12, revealable=True)
        hsec_lbl_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        hsec_lbl_box.set_hexpand(True)
        l1 = Gtk.Label(label=tr("hold_sec_label"), xalign=0)
        l1.add_css_class("md3-field-label")
        l2 = Gtk.Label(label=tr("hold_sec_hint"), xalign=0)
        l2.add_css_class("md3-field-hint")
        hsec_lbl_box.append(l1)
        hsec_lbl_box.append(l2)
        self.kbd_hold_sec_wrap.append(hsec_lbl_box)
        self.kbd_hold_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.cfg.get("kbd_hold_sec", 0.0), lower=0.0, upper=300.0, step_increment=0.1, page_increment=1.0),
            climb_rate=1.0, digits=2,
        )
        self.kbd_hold_spin.add_css_class("md3-spin")
        self.kbd_hold_spin.set_width_chars(6)
        self.kbd_hold_spin.connect("value-changed", self._on_setting_changed)
        self.kbd_hold_sec_wrap.append(self.kbd_hold_spin)

        self.kbd_text_wrap = self.kbd_group.add_tile(Gtk.Orientation.VERTICAL, spacing=8, revealable=True)
        self.spam_entry = Gtk.Entry()
        self.spam_entry.add_css_class("md3-entry")
        self.spam_entry.set_placeholder_text(tr("spam_placeholder"))
        self.spam_entry.set_text(self.cfg.get("spam_text", "да"))
        self.spam_entry.connect("changed", self._on_setting_changed)
        self.kbd_text_wrap.append(self.spam_entry)

        enter_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_ent = Gtk.Label(label=tr("spam_enter"), xalign=0)
        lbl_ent.add_css_class("md3-field-label")
        lbl_ent.set_hexpand(True)
        self.spam_enter_sw = Gtk.Switch()
        self.spam_enter_sw.add_css_class("md3-switch")
        self.spam_enter_sw.set_active(bool(self.cfg.get("spam_enter", True)))
        self.spam_enter_sw.set_valign(Gtk.Align.CENTER)
        self.spam_enter_sw.connect("state-set", self._on_spam_enter_toggled)
        enter_row.append(lbl_ent)
        enter_row.append(self.spam_enter_sw)
        self.kbd_text_wrap.append(enter_row)
        self.mode_stack.add_named(self.kbd_group, "keyboard")

        # --- MACRO M3E GROUP ---
        self.macro_group = M3EGroup(tr("grp_macro"))
        self._m3e_groups.append(self.macro_group)

        t_mlist = self.macro_group.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        self.macro_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        t_mlist.append(self.macro_list_box)

        t_madd = self.macro_group.add_tile(Gtk.Orientation.VERTICAL, spacing=8)

        # Row 1: Key + hold sec + add button
        add_k_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.macro_key_pick_btn = Gtk.Button(label=key_label(self._draft_macro_key, self._draft_macro_mod))
        self.macro_key_pick_btn.add_css_class("md3-chip")
        self.macro_key_pick_btn.add_css_class("md3-mono")
        self.macro_key_pick_btn.set_size_request(76, -1)
        self.macro_key_pick_btn.connect("clicked", self._on_pick_macro_key)
        add_k_row.append(self.macro_key_pick_btn)

        self.macro_hold_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0.05, lower=0.01, upper=300.0, step_increment=0.1, page_increment=1.0),
            climb_rate=1.0, digits=2,
        )
        self.macro_hold_spin.add_css_class("md3-spin")
        self.macro_hold_spin.set_width_chars(5)
        self.macro_hold_spin.set_tooltip_text(tr("hold_sec_label"))
        add_k_row.append(self.macro_hold_spin)

        btn_add_k = Gtk.Button(label=tr("add_key"))
        btn_add_k.add_css_class("md3-tonal-btn")
        btn_add_k.set_hexpand(True)
        btn_add_k.connect("clicked", self._on_add_macro_key)
        add_k_row.append(btn_add_k)
        t_madd.append(add_k_row)

        # Row 2: Text + Enter
        add_t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.macro_text_entry = Gtk.Entry()
        self.macro_text_entry.add_css_class("md3-entry")
        self.macro_text_entry.set_placeholder_text(tr("macro_text_ph"))
        self.macro_text_entry.set_hexpand(True)
        add_t_row.append(self.macro_text_entry)
        btn_add_t = Gtk.Button(label=tr("add_text_enter"))
        btn_add_t.add_css_class("md3-tonal-btn")
        btn_add_t.connect("clicked", lambda _b: self._on_add_macro_text(True))
        add_t_row.append(btn_add_t)
        t_madd.append(add_t_row)

        # Row 3: Mouse actions (3 even pill chips)
        add_m_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        add_m_row.set_homogeneous(True)
        for lbl, mbtn in [(tr("add_lmb"), "left"), (tr("add_rmb"), "right"), (tr("add_scroll"), "scroll-down")]:
            b = Gtk.Button(label=lbl)
            b.add_css_class("md3-chip")
            b.connect("clicked", lambda _b, mb=mbtn: self._on_add_macro_mouse(mb))
            add_m_row.append(b)
        t_madd.append(add_m_row)

        # Row 4: Wait / Pause (clean separate row so nothing overflows)
        add_w_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        lbl_w = Gtk.Label(label=tr("sec_colon"), xalign=0)
        lbl_w.add_css_class("md3-field-hint")
        add_w_row.append(lbl_w)
        self.macro_wait_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=0.5, lower=0.05, upper=300.0, step_increment=0.1, page_increment=1.0),
            climb_rate=1.0, digits=2,
        )
        self.macro_wait_spin.add_css_class("md3-spin")
        self.macro_wait_spin.set_width_chars(6)
        add_w_row.append(self.macro_wait_spin)
        btn_add_w = Gtk.Button(label=tr("add_wait"))
        btn_add_w.add_css_class("md3-tonal-btn")
        btn_add_w.set_hexpand(True)
        btn_add_w.connect("clicked", self._on_add_macro_wait)
        add_w_row.append(btn_add_w)
        t_madd.append(add_w_row)
        self.mode_stack.add_named(self.macro_group, "macro")
        self.mode_stack.set_visible_child_name(self.cfg.get("action_type", "mouse"))

        # --- BACKGROUND WINDOW LOCK M3E GROUP ---
        self.win_lock_group = M3EGroup(tr("grp_bg_win"))
        self._m3e_groups.append(self.win_lock_group)
        t_wl = self.win_lock_group.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        seg_wl, self.win_lock_buttons = make_segmented(
            [("off", tr("wl_off")), ("auto", tr("wl_auto")), ("specific", tr("wl_specific"))],
            self.cfg.get("win_lock_mode", "auto"),
            self._on_win_lock_mode_changed,
        )
        t_wl.append(seg_wl)
        self.win_lock_hint = Gtk.Label(label=tr("wl_hint"), xalign=0, wrap=True)
        self.win_lock_hint.add_css_class("md3-field-hint")
        t_wl.append(self.win_lock_hint)

        self.win_picker_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._win_items: list[tuple[str, str]] = []
        self.win_dropdown = Gtk.DropDown.new_from_strings([tr("wl_refresh_ph")])
        self.win_dropdown.set_hexpand(True)
        self.win_dropdown.connect("notify::selected", self._on_win_dropdown_changed)
        self.win_picker_row.append(self.win_dropdown)
        refresh_win_btn = Gtk.Button(icon_name="view-refresh-symbolic")
        refresh_win_btn.add_css_class("md3-chip")
        refresh_win_btn.connect("clicked", lambda _b: self._refresh_window_list())
        self.win_picker_row.append(refresh_win_btn)
        self.win_picker_rev = wrap_revealer(self.win_picker_row, revealed=False)
        t_wl.append(self.win_picker_rev)
        self.win_lock_rev = wrap_revealer(self.win_lock_group, revealed=False)
        body.append(self.win_lock_rev)

        # --- INTERVAL M3E GROUP ---
        self.speed_group = M3EGroup(tr("grp_interval"))
        self._m3e_groups.append(self.speed_group)

        t_int = self.speed_group.add_tile(Gtk.Orientation.VERTICAL, spacing=8)
        unit_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.unit_seg, self.unit_buttons = make_segmented(
            [("ms", tr("unit_ms")), ("s", tr("unit_s")), ("min", tr("unit_min"))],
            self.cfg.get("interval_unit", "ms"),
            self._on_unit_changed,
        )
        self.unit_seg.set_size_request(156, -1)
        unit_row.append(self.unit_seg)

        self.cps_badge = Gtk.Label(label="100 CPS")
        self.cps_badge.add_css_class("md3-cps-badge")
        self.cps_badge.set_valign(Gtk.Align.CENTER)
        self.cps_badge.set_hexpand(True)
        self.cps_badge.set_halign(Gtk.Align.CENTER)
        unit_row.append(self.cps_badge)

        self.interval_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.cfg["interval_value"], lower=0.0, upper=60000.0, step_increment=1.0, page_increment=10.0),
            climb_rate=1.0, digits=1,
        )
        self.interval_spin.add_css_class("md3-spin")
        self.interval_spin.set_width_chars(6)
        self.interval_spin.connect("value-changed", self._on_interval_changed)
        unit_row.append(self.interval_spin)
        t_int.append(unit_row)

        self.preset_chips_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        t_int.append(self.preset_chips_row)

        self.jitter_wrap = self.speed_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12, revealable=True)
        lbl_jit = Gtk.Label(label=tr("jitter_label"), xalign=0)
        lbl_jit.add_css_class("md3-field-label")
        lbl_jit.set_hexpand(True)
        self.jitter_wrap.append(lbl_jit)
        self.jitter_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.cfg["jitter_ms"], lower=0.0, upper=10000.0, step_increment=1.0, page_increment=10.0),
            climb_rate=1.0, digits=1,
        )
        self.jitter_spin.add_css_class("md3-spin")
        self.jitter_spin.set_width_chars(6)
        self.jitter_spin.connect("value-changed", self._on_setting_changed)
        self.jitter_wrap.append(self.jitter_spin)
        self.speed_rev = wrap_revealer(self.speed_group, revealed=True)
        body.append(self.speed_rev)

        # --- DURATION & HOTKEY M3E GROUP ---
        dh_group = M3EGroup(tr("grp_dur_hk"))
        self._m3e_groups.append(dh_group)

        t_lim = dh_group.add_tile(Gtk.Orientation.VERTICAL, spacing=8)
        self.limit_seg, self.limit_buttons = make_segmented(
            [("infinite", tr("lim_inf")), ("seconds", tr("lim_sec")), ("clicks", tr("lim_cnt"))],
            self.cfg["limit_mode"],
            self._on_limit_mode_changed,
        )
        t_lim.append(self.limit_seg)

        self.sec_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_sec = Gtk.Label(label=tr("stop_after_sec"), xalign=0)
        lbl_sec.add_css_class("md3-field-label")
        lbl_sec.set_hexpand(True)
        self.sec_row.append(lbl_sec)
        self.sec_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.cfg["duration_sec"], lower=0.1, upper=86400.0, step_increment=1.0, page_increment=10.0),
            climb_rate=1.0, digits=1,
        )
        self.sec_spin.add_css_class("md3-spin")
        self.sec_spin.set_width_chars(6)
        self.sec_spin.connect("value-changed", self._on_setting_changed)
        self.sec_row.append(self.sec_spin)
        self.sec_rev = wrap_revealer(self.sec_row, revealed=False)
        t_lim.append(self.sec_rev)

        self.cnt_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_cnt = Gtk.Label(label=tr("repeat_count"), xalign=0)
        lbl_cnt.add_css_class("md3-field-label")
        lbl_cnt.set_hexpand(True)
        self.cnt_row.append(lbl_cnt)
        self.cnt_spin = Gtk.SpinButton(
            adjustment=Gtk.Adjustment(value=self.cfg["max_clicks"], lower=1, upper=10000000, step_increment=10, page_increment=100),
            climb_rate=1.0, digits=0,
        )
        self.cnt_spin.add_css_class("md3-spin")
        self.cnt_spin.set_width_chars(6)
        self.cnt_spin.connect("value-changed", self._on_setting_changed)
        self.cnt_row.append(self.cnt_spin)
        self.cnt_rev = wrap_revealer(self.cnt_row, revealed=False)
        t_lim.append(self.cnt_rev)

        t_hk = dh_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_hk = Gtk.Label(label=tr("hotkey_label"), xalign=0)
        lbl_hk.add_css_class("md3-field-label")
        lbl_hk.set_hexpand(True)
        t_hk.append(lbl_hk)
        self.hotkey_btn = Gtk.Button(label=key_label(self.cfg["hotkey_code"], self.cfg.get("hotkey_mod", 0)))
        self.hotkey_btn.add_css_class("md3-tonal-btn")
        self.hotkey_btn.add_css_class("md3-mono")
        self.hotkey_btn.set_size_request(136, -1)
        self.hotkey_btn.connect("clicked", self._on_bind_hotkey)
        t_hk.append(self.hotkey_btn)

        t_act = dh_group.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_mode = Gtk.Label(label=tr("activation_label"), xalign=0)
        lbl_mode.add_css_class("md3-field-label")
        lbl_mode.set_hexpand(True)
        t_act.append(lbl_mode)
        seg_mode, self.trigger_mode_buttons = make_segmented(
            [("toggle", tr("trig_toggle")), ("hold", tr("trig_hold"))],
            self.cfg["trigger_mode"],
            self._on_trigger_mode_changed,
        )
        seg_mode.set_size_request(210, -1)
        t_act.append(seg_mode)
        body.append(dh_group)

        return scroll

    # ---------------- SETTINGS PAGE ----------------

    def _build_settings_page(self) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_overlay_scrolling(True)

        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        body.set_margin_start(16)
        body.set_margin_end(16)
        body.set_margin_top(4)
        body.set_margin_bottom(16)
        scroll.set_child(body)

        pal_grp = M3EGroup(tr("grp_color_theme"))
        t_sw = pal_grp.add_tile(Gtk.Orientation.HORIZONTAL, spacing=10)
        t_sw.set_halign(Gtk.Align.FILL)
        swatch_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        swatch_row.set_halign(Gtk.Align.CENTER)
        swatch_row.set_hexpand(True)

        self.swatch_buttons: dict[str, Gtk.Button] = {}
        for key, info in PALETTES.items():
            btn = Gtk.Button()
            btn.add_css_class("md3-swatch")
            btn.set_tooltip_text(info["name"])
            prov = Gtk.CssProvider()
            prov.load_from_string(f"button {{ background-color: {info['swatch']}; background-image: none; }}")
            btn.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
            if key == self.cfg.get("palette", "slate"):
                btn.add_css_class("selected")
            btn.connect("clicked", lambda _b, k=key: self._on_palette_changed(k))
            swatch_row.append(btn)
            self.swatch_buttons[key] = btn
        t_sw.append(swatch_row)

        t_th = pal_grp.add_tile(Gtk.Orientation.VERTICAL, spacing=4)
        seg_theme, _ = make_segmented(
            [("dark", tr("th_dark")), ("amoled", tr("th_amoled")), ("light", tr("th_light"))],
            self.cfg.get("theme_mode", "dark"),
            self._on_theme_mode_changed,
        )
        t_th.append(seg_theme)

        t_gl = pal_grp.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12)
        gl_lbl = Gtk.Label(label=tr("glass_label"), xalign=0)
        gl_lbl.add_css_class("md3-field-label")
        gl_lbl.set_hexpand(True)
        gl_sw = Gtk.Switch()
        gl_sw.add_css_class("md3-switch")
        gl_sw.set_active(bool(self.cfg.get("glass_mode", False)))
        gl_sw.set_valign(Gtk.Align.CENTER)
        gl_sw.connect("state-set", self._on_glass_mode_changed)
        t_gl.append(gl_lbl)
        t_gl.append(gl_sw)

        t_op = pal_grp.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        lbl_op = Gtk.Label(label=tr("opacity_label"), xalign=0)
        lbl_op.add_css_class("md3-field-hint")
        t_op.append(lbl_op)
        seg_op, _ = make_segmented(
            [("1.0", "100%"), ("0.92", "92%"), ("0.85", "85%"), ("0.75", "75%"), ("0.65", "65%")],
            str(self.cfg.get("window_opacity", 1.0)),
            self._on_opacity_changed,
        )
        t_op.append(seg_op)
        body.append(pal_grp)

        lay_grp = M3EGroup(tr("grp_scale_geo"))
        t_sc = lay_grp.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        lbl_sc = Gtk.Label(label=tr("scale_label"), xalign=0)
        lbl_sc.add_css_class("md3-field-hint")
        t_sc.append(lbl_sc)
        seg_scale, _ = make_segmented(
            [("0.85", "85%"), ("0.95", "95%"), ("1.0", "100%"), ("1.1", "110%"), ("1.2", "120%")],
            str(self.cfg.get("ui_scale", 1.0)),
            self._on_scale_changed,
        )
        t_sc.append(seg_scale)

        t_rad = lay_grp.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        lbl_rad = Gtk.Label(label=tr("radius_label"), xalign=0)
        lbl_rad.add_css_class("md3-field-hint")
        t_rad.append(lbl_rad)
        seg_rad, _ = make_segmented(
            [("14", tr("rad_mild")), ("22", tr("rad_soft")), ("28", tr("rad_max"))],
            str(self.cfg.get("corner_radius", 22)),
            self._on_radius_changed,
        )
        t_rad.append(seg_rad)

        t_den = lay_grp.add_tile(Gtk.Orientation.VERTICAL, spacing=6)
        lbl_den = Gtk.Label(label=tr("density_label"), xalign=0)
        lbl_den.add_css_class("md3-field-hint")
        t_den.append(lbl_den)
        seg_den, _ = make_segmented(
            [("compact", tr("den_compact")), ("normal", tr("den_normal")), ("comfortable", tr("den_comf"))],
            self.cfg.get("density", "normal"),
            self._on_density_changed,
        )
        t_den.append(seg_den)
        body.append(lay_grp)

        beh_grp = M3EGroup(tr("grp_behavior"))

        # Language selector tile
        t_lang = beh_grp.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12)
        lbl_lang = Gtk.Label(label=tr("lang_label"), xalign=0)
        lbl_lang.add_css_class("md3-field-label")
        lbl_lang.set_hexpand(True)
        t_lang.append(lbl_lang)
        lang_labels = [name for _, name in LANGUAGES]
        lang_codes = [code for code, _ in LANGUAGES]
        self.lang_dropdown = Gtk.DropDown.new_from_strings(lang_labels)
        cur_lang = self.cfg.get("language", "auto")
        self.lang_dropdown.set_selected(lang_codes.index(cur_lang) if cur_lang in lang_codes else 0)
        self.lang_dropdown.connect("notify::selected", self._on_language_changed)
        t_lang.append(self.lang_dropdown)

        for label, cfg_key in [
            (tr("opt_global_hk"), "global_hotkey"),
            (tr("opt_close_tray"), "close_to_tray"),
            (tr("opt_auto_arm"), "auto_arm"),
            (tr("opt_notify"), "notify_on_toggle"),
            (tr("opt_sound"), "sound_on_toggle"),
        ]:
            tile = beh_grp.add_tile(Gtk.Orientation.HORIZONTAL, spacing=12)
            lbl = Gtk.Label(label=label, xalign=0)
            lbl.add_css_class("md3-field-label")
            lbl.set_hexpand(True)
            sw = Gtk.Switch()
            sw.add_css_class("md3-switch")
            sw.set_active(bool(self.cfg.get(cfg_key, False)))
            sw.set_valign(Gtk.Align.CENTER)
            sw.connect("state-set", lambda _w, state, k=cfg_key: self._on_bool_setting(k, state))
            tile.append(lbl)
            tile.append(sw)
        body.append(beh_grp)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.set_homogeneous(True)
        btn_row.set_margin_top(6)

        restart_btn = Gtk.Button(label=tr("btn_restart_app"))
        restart_btn.add_css_class("md3-tonal-btn")
        restart_btn.connect("clicked", lambda _b: self.restart_completely())
        btn_row.append(restart_btn)

        reset_all_btn = Gtk.Button(label=tr("btn_reset_all"))
        reset_all_btn.add_css_class("md3-primary-btn")
        reset_all_btn.add_css_class("stop")
        reset_all_btn.connect("clicked", lambda _b: self.reset_all_settings())
        btn_row.append(reset_all_btn)
        body.append(btn_row)

        return scroll

    # ---------------- MACRO LIST ----------------

    def _rebuild_macro_list(self):
        while child := self.macro_list_box.get_first_child():
            self.macro_list_box.remove(child)
        steps = self.cfg.get("macro_steps", [])
        if not steps:
            empty = Gtk.Label(label=tr("macro_empty"), xalign=0)
            empty.add_css_class("md3-field-hint")
            self.macro_list_box.append(empty)
            return

        m_labels = {
            "left": tr("btn_left"),
            "right": tr("btn_right"),
            "middle": tr("btn_middle"),
            "scroll-up": tr("scroll_up"),
            "scroll-down": tr("scroll_down"),
        }
        for idx, st in enumerate(steps):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            row.add_css_class("md3-step-row")

            kind = st.get("kind")
            if kind == "key":
                kn = key_label(int(st.get("code", 57)), int(st.get("mod", 0)))
                sec = float(st.get("sec", 0.05))
                desc = tr("step_key", i=idx + 1, k=kn, s=sec)
            elif kind == "text":
                t = st.get("text", "")
                ent = " + Enter" if st.get("enter", True) else ""
                desc = tr("step_text", i=idx + 1, t=t, e=ent)
            elif kind == "mouse":
                mb = m_labels.get(st.get("button", "left"), st.get("button", "left"))
                desc = tr("step_mouse", i=idx + 1, b=mb)
            else:
                sec = float(st.get("sec", 0.5))
                desc = tr("step_wait", i=idx + 1, s=sec)

            lbl = Gtk.Label(label=desc, xalign=0)
            lbl.add_css_class("md3-field-label")
            lbl.set_hexpand(True)
            lbl.set_ellipsize(3)
            row.append(lbl)

            if idx > 0:
                up = Gtk.Button(icon_name="go-up-symbolic")
                up.add_css_class("md3-icon-btn")
                up.connect("clicked", lambda _b, i=idx: self._move_macro_step(i, -1))
                row.append(up)
            if idx < len(steps) - 1:
                dn = Gtk.Button(icon_name="go-down-symbolic")
                dn.add_css_class("md3-icon-btn")
                dn.connect("clicked", lambda _b, i=idx: self._move_macro_step(i, 1))
                row.append(dn)

            rm = Gtk.Button(icon_name="window-close-symbolic")
            rm.add_css_class("md3-icon-btn")
            rm.connect("clicked", lambda _b, i=idx: self._remove_macro_step(i))
            row.append(rm)
            self.macro_list_box.append(row)

    def _move_macro_step(self, idx: int, delta: int):
        steps = self.cfg.setdefault("macro_steps", [])
        ni = idx + delta
        if 0 <= ni < len(steps):
            steps[idx], steps[ni] = steps[ni], steps[idx]
            self._rebuild_macro_list()
            self._on_setting_changed()

    def _remove_macro_step(self, idx: int):
        steps = self.cfg.setdefault("macro_steps", [])
        if 0 <= idx < len(steps):
            steps.pop(idx)
            self._rebuild_macro_list()
            self._on_setting_changed()

    def _on_pick_macro_key(self, _btn):
        self._cancel_capture()
        self.macro_key_pick_btn.set_label(tr("press_key"))
        self.capture_stop = threading.Event()
        ev = self.capture_stop

        def worker():
            time.sleep(0.15)
            res = capture_evdev_key(ev, accept_lmb=False, keyboard_only=True)

            def done():
                if res is not None:
                    self._draft_macro_key, self._draft_macro_mod = res
                self.macro_key_pick_btn.set_label(key_label(self._draft_macro_key, self._draft_macro_mod))

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    def _on_add_macro_key(self, _btn):
        self.cfg.setdefault("macro_steps", []).append({
            "kind": "key",
            "code": self._draft_macro_key,
            "mod": self._draft_macro_mod,
            "sec": round(self.macro_hold_spin.get_value(), 2),
        })
        self._rebuild_macro_list()
        self._on_setting_changed()

    def _on_add_macro_text(self, press_enter: bool):
        txt = self.macro_text_entry.get_text()
        if not txt:
            return
        self.cfg.setdefault("macro_steps", []).append({
            "kind": "text",
            "text": txt,
            "enter": press_enter,
        })
        self.macro_text_entry.set_text("")
        self._rebuild_macro_list()
        self._on_setting_changed()

    def _on_add_macro_mouse(self, button: str):
        self.cfg.setdefault("macro_steps", []).append({"kind": "mouse", "button": button})
        self._rebuild_macro_list()
        self._on_setting_changed()

    def _on_add_macro_wait(self, _btn):
        self.cfg.setdefault("macro_steps", []).append({
            "kind": "wait",
            "sec": round(self.macro_wait_spin.get_value(), 2),
        })
        self._rebuild_macro_list()
        self._on_setting_changed()

    # ---------------- THEME & SCALE ----------------

    def _apply_theme(self, resize_window: bool = False):
        mode = self.cfg.get("theme_mode", "dark")
        style_mgr = Adw.StyleManager.get_default()
        style_mgr.set_color_scheme(
            Adw.ColorScheme.FORCE_LIGHT if mode == "light" else Adw.ColorScheme.FORCE_DARK
        )

        global _CURRENT_PILL_COLORS
        scale = float(self.cfg.get("ui_scale", 1.0))
        pal_key = self.cfg.get("palette", "slate")
        op = float(self.cfg.get("window_opacity", 1.0))
        glass = bool(self.cfg.get("glass_mode", False))
        _CURRENT_PILL_COLORS = get_pill_colors(pal_key, mode, op, glass)
        css = build_css(
            palette_key=pal_key,
            theme_mode=mode,
            scale=scale,
            radius=int(self.cfg.get("corner_radius", 22)),
            density=self.cfg.get("density", "normal"),
            opacity=op,
            glass_mode=glass,
        )
        self.app.update_css(css)
        for sl in _ALL_SLIDERS:
            sl.canvas.queue_draw()

        if resize_window:
            w = int(round(470 * scale))
            h = int(round(820 * scale))
            self.set_default_size(w, min(h, 980))

    def _on_palette_changed(self, key: str):
        self.cfg["palette"] = key
        for k, btn in self.swatch_buttons.items():
            if k == key:
                btn.add_css_class("selected")
            else:
                btn.remove_css_class("selected")
        save_config(self.cfg)
        self._apply_theme()

    def _on_theme_mode_changed(self, key: str):
        self.cfg["theme_mode"] = key
        save_config(self.cfg)
        self._apply_theme()

    def _on_glass_mode_changed(self, _sw, state: bool):
        self.cfg["glass_mode"] = bool(state)
        save_config(self.cfg)
        self._apply_theme()
        return False

    def _on_opacity_changed(self, key: str):
        try:
            self.cfg["window_opacity"] = float(key)
        except ValueError:
            return
        save_config(self.cfg)
        self._apply_theme()

    def _on_scale_changed(self, key: str):
        try:
            self.cfg["ui_scale"] = float(key)
        except ValueError:
            return
        save_config(self.cfg)
        self._apply_theme(resize_window=True)

    def _on_radius_changed(self, key: str):
        try:
            self.cfg["corner_radius"] = int(key)
        except ValueError:
            return
        save_config(self.cfg)
        self._apply_theme()

    def _on_density_changed(self, key: str):
        self.cfg["density"] = key
        save_config(self.cfg)
        self._apply_theme()

    def _on_bool_setting(self, key: str, state: bool):
        self.cfg[key] = bool(state)
        save_config(self.cfg)
        if key == "global_hotkey" and self.is_armed and not self.is_clicking:
            self._stop_backend(wait=False)
            self._start_backend()
        return False

    def _on_language_changed(self, dropdown, _pspec):
        idx = dropdown.get_selected()
        if 0 <= idx < len(LANGUAGES):
            code = LANGUAGES[idx][0]
            if code != self.cfg.get("language", "auto"):
                self.cfg["language"] = code
                save_config(self.cfg)
                set_language(code)
                GLib.idle_add(self.app.reopen_window)

    def _on_toggle_settings_page(self, _btn):
        if self.current_page == "main":
            self.current_page = "settings"
            self.stack.set_visible_child_name("settings")
            self.header_title.set_label(tr("settings_title"))
            self.nav_btn.set_icon_name("go-previous-symbolic")
            self.footer.set_visible(False)
        else:
            self.current_page = "main"
            self.stack.set_visible_child_name("main")
            self.header_title.set_label("VeloClick")
            self.nav_btn.set_icon_name("emblem-system-symbolic")
            self.footer.set_visible(True)

    # ---------------- PROFILES ----------------

    def _rebuild_profile_chips(self):
        while child := self.profiles_box.get_first_child():
            self.profiles_box.remove(child)
        active = self.cfg.get("active_profile", "")
        profs = self.cfg.get("profiles", {})
        for pname in profs.keys():
            chip = Gtk.Button(label=pname)
            chip.add_css_class("md3-chip")
            if pname == active:
                chip.add_css_class("active-chip")
            chip.connect("clicked", lambda _b, n=pname: self.apply_profile(n))
            self.profiles_box.append(chip)
        self.del_prof_btn.set_sensitive(len(profs) > 1 and active in profs)

    def _on_save_profile_prompt(self, _btn):
        self.new_prof_rev.set_reveal_child(True)
        self.new_prof_entry.set_text("")
        self.new_prof_entry.grab_focus()

    def _on_confirm_save_profile(self, *_args):
        name = self.new_prof_entry.get_text().strip()
        if not name:
            self.new_prof_rev.set_reveal_child(False)
            return
        self._sync_cfg_from_widgets()
        snap = {k: self.cfg[k] for k in PROFILE_KEYS if k in self.cfg}
        self.cfg.setdefault("profiles", {})[name] = snap
        self.cfg["active_profile"] = name
        save_config(self.cfg)
        self.new_prof_rev.set_reveal_child(False)
        self._rebuild_profile_chips()
        self.tray.refresh()

    def _on_delete_profile(self, _btn):
        active = self.cfg.get("active_profile", "")
        profs = self.cfg.get("profiles", {})
        if active in profs and len(profs) > 1:
            del profs[active]
            self.apply_profile(next(iter(profs.keys())))

    def apply_profile(self, name: str):
        profs = self.cfg.get("profiles", {})
        if name not in profs:
            return
        self._suppress_signals = True
        try:
            self.cfg["active_profile"] = name
            keep_global_hk = bool(self.cfg.get("global_hotkey", False))
            pdata = profs[name]
            for k in PROFILE_KEYS:
                if keep_global_hk and k in HOTKEY_KEYS:
                    continue
                if k in pdata:
                    self.cfg[k] = pdata[k]
                elif k in HOTKEY_KEYS:
                    self.cfg[k] = DEFAULT_CONFIG[k]

            unit = self.cfg.get("interval_unit", "ms")
            if unit in self.unit_buttons:
                self.unit_buttons[unit].set_active(True)
            self.interval_spin.set_value(float(self.cfg.get("interval_value", 10.0)))
            self.jitter_spin.set_value(float(self.cfg.get("jitter_ms", 0.0)))

            at = self.cfg.get("action_type", "mouse")
            if at in self.action_type_buttons:
                self.action_type_buttons[at].set_active(True)
            btn = self.cfg.get("button", "left")
            if btn in ("middle", "scroll-up", "scroll-down"):
                self.mouse_main_buttons["middle"].set_active(True)
                self.middle_mode_buttons[btn].set_active(True)
            elif btn in self.mouse_main_buttons:
                self.mouse_main_buttons[btn].set_active(True)
            self.click_type_buttons["double" if self.cfg.get("double_click", False) else "single"].set_active(True)

            km = self.cfg.get("kbd_mode", "tap")
            if km in self.kbd_mode_buttons:
                self.kbd_mode_buttons[km].set_active(True)
            self.target_key_btn.set_label(key_label(self.cfg.get("target_key_code", 57), self.cfg.get("target_key_mod", 0)))
            self.kbd_hold_spin.set_value(float(self.cfg.get("kbd_hold_sec", 0.0)))
            self.spam_entry.set_text(str(self.cfg.get("spam_text", "да")))
            self.spam_enter_sw.set_active(bool(self.cfg.get("spam_enter", True)))

            lm = self.cfg.get("limit_mode", "infinite")
            if lm in self.limit_buttons:
                self.limit_buttons[lm].set_active(True)
            self.sec_spin.set_value(float(self.cfg.get("duration_sec", 10.0)))
            self.cnt_spin.set_value(int(self.cfg.get("max_clicks", 500)))

            pm = self.cfg.get("pos_mode", "cursor")
            if pm in self.pos_mode_buttons:
                self.pos_mode_buttons[pm].set_active(True)
            self.x_spin.set_value(int(self.cfg.get("pos_x", 960)))
            self.y_spin.set_value(int(self.cfg.get("pos_y", 540)))

            self.hotkey_btn.set_label(key_label(self.cfg["hotkey_code"], self.cfg.get("hotkey_mod", 0)))
            tm = self.cfg.get("trigger_mode", "toggle")
            if tm in self.trigger_mode_buttons:
                self.trigger_mode_buttons[tm].set_active(True)
        finally:
            self._suppress_signals = False

        self._rebuild_preset_chips()
        self._rebuild_profile_chips()
        self._rebuild_macro_list()
        self._update_cps_badge()
        self._update_visibility()
        self._on_setting_changed()

    # ---------------- PRESETS & VISIBILITY ----------------

    def _rebuild_preset_chips(self):
        while child := self.preset_chips_row.get_first_child():
            self.preset_chips_row.remove(child)
        unit = self.cfg.get("interval_unit", "ms")
        u_lbl = tr("unit_ms") if unit == "ms" else (tr("unit_s") if unit == "s" else tr("unit_min"))
        vals = [100.0, 20.0, 10.0, 2.0, 1.0, 0.0] if unit == "ms" else [0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
        for val in vals:
            label = "MAX" if val == 0.0 else f"{int(val) if val == int(val) else val} {u_lbl}"
            chip = Gtk.Button(label=label)
            chip.add_css_class("md3-chip")
            chip.set_hexpand(True)
            chip.connect("clicked", lambda _b, v=val: self.interval_spin.set_value(v))
            self.preset_chips_row.append(chip)

    def _update_cps_badge(self):
        val = self.interval_spin.get_value()
        unit = self.cfg.get("interval_unit", "ms")
        ms = interval_to_ms(val, unit)
        if ms <= 0.0:
            self.cps_badge.set_label("2000 CPS")
        else:
            cps = 1000.0 / ms
            if cps >= 100:
                self.cps_badge.set_label(f"{cps:.0f} CPS")
            elif cps >= 1.0:
                self.cps_badge.set_label(f"{cps:.1f} CPS")
            else:
                self.cps_badge.set_label(f"{60000.0 / ms:.1f} {tr('per_min')}")

    def _animate_fade_in(self, widget: Gtk.Widget):
        old = getattr(self, "_tab_fade_anim", None)
        if old is not None:
            old.pause()
        widget.set_opacity(0.0)
        fade_tgt = Adw.PropertyAnimationTarget.new(widget, "opacity")
        fade_anim = Adw.TimedAnimation.new(widget, 0.0, 1.0, 175, fade_tgt)
        fade_anim.set_easing(Adw.Easing.EASE_OUT_CUBIC)
        self._tab_fade_anim = fade_anim
        fade_anim.play()

    def _update_visibility(self):
        at = self.cfg.get("action_type", "mouse")
        is_mouse = at == "mouse"
        is_kbd = at == "keyboard"
        is_macro = at == "macro"
        km = self.cfg.get("kbd_mode", "tap")
        is_kbd_hold = is_kbd and km == "hold"
        is_kbd_text = is_kbd and km == "text"
        cur_btn = self.cfg.get("button", "left")

        tab_changed = self.mode_stack.get_visible_child_name() != at
        if tab_changed:
            # Avoid conflicting opposing height animations while switching top-level tabs
            self.win_lock_rev.set_transition_duration(0)
            self.speed_rev.set_transition_duration(0)
            self.speed_group._revealers[self.jitter_wrap].set_transition_duration(0)
            self.mode_stack.set_visible_child_name(at)
            child = self.mode_stack.get_visible_child()
            if child is not None:
                self._animate_fade_in(child)

        # Every conditional tile animates smoothly via Gtk.Revealer
        self.mouse_group.set_tile_visible(self.middle_action_tile, cur_btn in ("middle", "scroll-up", "scroll-down"))
        self.mouse_group.set_tile_visible(self.mouse_type_wrap, cur_btn not in ("scroll-up", "scroll-down"))
        self.coords_rev.set_reveal_child(self.cfg.get("pos_mode") == "fixed")

        self.kbd_group.set_tile_visible(self.kbd_key_wrap, km != "text")
        self.kbd_group.set_tile_visible(self.kbd_hold_sec_wrap, km == "tap")
        self.kbd_group.set_tile_visible(self.kbd_text_wrap, km == "text")

        self.win_lock_rev.set_reveal_child(IS_HYPRLAND and (is_kbd or is_macro))
        wl_mode = self.cfg.get("win_lock_mode", "auto")
        self.win_lock_hint.set_visible(wl_mode == "auto")
        self.win_picker_rev.set_reveal_child(wl_mode == "specific")
        if IS_HYPRLAND and wl_mode == "specific" and not self._win_items:
            self._refresh_window_list()

        self.speed_rev.set_reveal_child(not is_kbd_hold)
        self.speed_group.set_tile_visible(self.jitter_wrap, not is_macro and not is_kbd_text)

        if tab_changed:
            self.win_lock_rev.set_transition_duration(200)
            self.speed_rev.set_transition_duration(200)
            self.speed_group._revealers[self.jitter_wrap].set_transition_duration(200)

        self.limit_buttons["clicks"].set_visible(not is_kbd_hold)
        if is_kbd_hold and self.cfg["limit_mode"] == "clicks":
            self.cfg["limit_mode"] = "infinite"
            self.limit_buttons["infinite"].set_active(True)
        self.limit_seg.sync_position()

        lm = self.cfg["limit_mode"]
        self.sec_rev.set_reveal_child(lm == "seconds")
        self.cnt_rev.set_reveal_child((not is_kbd_hold) and lm == "clicks")

        for g in self._m3e_groups:
            g.sync_corners()

    def _update_ui_state(self, refresh_tray: bool = True):
        hk = key_label(self.cfg["hotkey_code"], self.cfg.get("hotkey_mod", 0))
        self.status_bar.remove_css_class("armed")
        self.status_bar.remove_css_class("active")
        self.status_dot.remove_css_class("armed")
        self.status_dot.remove_css_class("active")
        self.action_btn.remove_css_class("stop")

        if self.is_clicking:
            self.status_bar.add_css_class("active")
            self.status_dot.add_css_class("active")
            if self.active_profiles:
                names = ", ".join(sorted(self.active_profiles))
                self.status_title.set_label(names)
            else:
                self.status_title.set_label(tr("st_clicking"))
            action_word = tr("word_release") if self.cfg["trigger_mode"] == "hold" else tr("word_press")
            self.status_sub.set_label(tr("st_active_sub", w=action_word, hk=hk))
            self.action_btn.set_label(tr("btn_stop"))
            self.action_btn.add_css_class("stop")
        elif self.is_armed:
            self.status_bar.add_css_class("armed")
            self.status_dot.add_css_class("armed")
            if len(self.procs) > 1 and not self.cfg.get("global_hotkey", False):
                profs = self.cfg.get("profiles", {})
                hks = []
                for pname in self.procs.keys():
                    pd = profs.get(pname, {})
                    hks.append(key_label(int(pd.get("hotkey_code", 64)), int(pd.get("hotkey_mod", 0))))
                hk_summary = ", ".join(hks[:4])
                self.status_title.set_label(tr("st_ready", hk=hk_summary))
            else:
                self.status_title.set_label(tr("st_ready", hk=hk))
            mode_hint = tr("act_hold") if self.cfg["trigger_mode"] == "hold" else tr("act_press")
            self.status_sub.set_label(tr("st_ready_sub", act=mode_hint, hk=hk))
            self.action_btn.set_label(tr("btn_disable"))
            self.action_btn.add_css_class("stop")
        else:
            self.status_title.set_label(tr("st_stopped"))
            self.status_sub.set_label(tr("st_stopped_sub", hk=hk))
            self.action_btn.set_label(tr("btn_enable", hk=hk))

        if refresh_tray and hasattr(self, "tray"):
            self.tray.refresh()

    # ---------------- CALLBACKS ----------------

    def _sync_cfg_from_widgets(self):
        self.cfg["interval_value"] = round(self.interval_spin.get_value(), 2)
        self.cfg["jitter_ms"] = round(self.jitter_spin.get_value(), 1)
        self.cfg["kbd_hold_sec"] = round(self.kbd_hold_spin.get_value(), 2)
        self.cfg["spam_text"] = self.spam_entry.get_text()
        self.cfg["duration_sec"] = round(self.sec_spin.get_value(), 1)
        self.cfg["max_clicks"] = int(self.cnt_spin.get_value())
        self.cfg["pos_x"] = int(self.x_spin.get_value())
        self.cfg["pos_y"] = int(self.y_spin.get_value())
        active = self.cfg.get("active_profile", "")
        profs = self.cfg.get("profiles", {})
        if active and active in profs:
            profs[active] = {k: self.cfg[k] for k in PROFILE_KEYS if k in self.cfg}
        save_config(self.cfg)

    def _on_unit_changed(self, unit: str):
        if self._suppress_signals:
            return
        self.cfg["interval_unit"] = unit
        self._rebuild_preset_chips()
        self._update_cps_badge()
        self._on_setting_changed()

    def _on_interval_changed(self, _spin):
        if self._suppress_signals:
            return
        self._update_cps_badge()
        self._on_setting_changed()

    def _on_action_type_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["action_type"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_kbd_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["kbd_mode"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_spam_enter_toggled(self, _sw, state: bool):
        if self._suppress_signals:
            return False
        self.cfg["spam_enter"] = bool(state)
        self._on_setting_changed()
        return False

    def _on_main_mouse_button_changed(self, key: str):
        if self._suppress_signals:
            return
        if key == "middle":
            # Keep previously selected middle action (middle / scroll-up / scroll-down)
            active_mid = "middle"
            for mk, mb in self.middle_mode_buttons.items():
                if mb.get_active():
                    active_mid = mk
                    break
            self.cfg["button"] = active_mid
        else:
            self.cfg["button"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_middle_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["button"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_click_type_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["double_click"] = (key == "double")
        self._on_setting_changed()

    def _on_limit_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["limit_mode"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_pos_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["pos_mode"] = key
        self._update_visibility()
        self._on_setting_changed()

    def _on_trigger_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["trigger_mode"] = key
        self._on_setting_changed()

    def _on_win_lock_mode_changed(self, key: str):
        if self._suppress_signals:
            return
        self.cfg["win_lock_mode"] = key
        if key == "specific":
            self._refresh_window_list()
        self._update_visibility()
        self._on_setting_changed()

    def _refresh_window_list(self):
        self._win_items = get_hypr_windows()
        labels = [lbl for _, lbl in self._win_items] if self._win_items else [tr("wl_no_windows")]
        prev_suppress = self._suppress_signals
        self._suppress_signals = True
        try:
            self.win_dropdown.set_model(Gtk.StringList.new(labels))
            cur_addr = self.cfg.get("win_lock_addr", "")
            sel_idx = 0
            for idx, (addr, _) in enumerate(self._win_items):
                if addr == cur_addr:
                    sel_idx = idx
                    break
            self.win_dropdown.set_selected(sel_idx)
            if self._win_items:
                self.cfg["win_lock_addr"] = self._win_items[sel_idx][0]
        finally:
            self._suppress_signals = prev_suppress

    def _on_win_dropdown_changed(self, dropdown, _pspec):
        if self._suppress_signals:
            return
        idx = dropdown.get_selected()
        if 0 <= idx < len(self._win_items):
            self.cfg["win_lock_addr"] = self._win_items[idx][0]
            self._on_setting_changed()

    def _on_reset_counter(self, _btn):
        self.clicks_lbl.set_label("0")
        self.timer_lbl.set_label(f"0.0 {tr('sec_short')}")

    def _on_setting_changed(self, *_args):
        if self._suppress_signals:
            return
        # Update light UI state immediately; defer disk I/O, D-Bus & backend restart so animations stay 100% smooth
        self._update_ui_state(refresh_tray=False)
        if self._restart_timer_id is not None:
            GLib.source_remove(self._restart_timer_id)
        self._restart_timer_id = GLib.timeout_add(340, self._apply_settings_debounced)

    def _apply_settings_debounced(self):
        self._restart_timer_id = None
        self._sync_cfg_from_widgets()
        if self.is_armed and not self.is_clicking:
            self._stop_backend(wait=False)
            self._start_backend()
        elif hasattr(self, "tray"):
            self.tray.refresh()
        return False

    # ---------------- TRAY CALLBACKS ----------------

    def _get_tray_status_info(self) -> dict:
        hk = key_label(self.cfg["hotkey_code"], self.cfg.get("hotkey_mod", 0))
        summary = tr("tray_status_active") if self.is_clicking else (tr("st_ready", hk=hk) if self.is_armed else tr("st_stopped"))
        return {"armed": self.is_armed, "clicking": self.is_clicking, "summary": summary}

    def _get_tray_profiles(self) -> list[tuple[str, bool]]:
        active = self.cfg.get("active_profile", "")
        return [(name, name == active) for name in self.cfg.get("profiles", {}).keys()]

    def _set_quick_interval(self, value: float, unit: str):
        self._suppress_signals = True
        try:
            self.cfg["interval_unit"] = unit
            self.cfg["interval_value"] = value
            if unit in self.unit_buttons:
                self.unit_buttons[unit].set_active(True)
            self.interval_spin.set_value(value)
        finally:
            self._suppress_signals = False
        self._rebuild_preset_chips()
        self._update_cps_badge()
        self._on_setting_changed()

    def _set_quick_action(self, action_type: str, sub: str):
        self._suppress_signals = True
        try:
            self.cfg["action_type"] = action_type
            self.action_type_buttons[action_type].set_active(True)
            if action_type == "mouse":
                self.cfg["button"] = sub
                if sub in ("middle", "scroll-up", "scroll-down"):
                    self.mouse_main_buttons["middle"].set_active(True)
                    self.middle_mode_buttons[sub].set_active(True)
                elif sub in self.mouse_main_buttons:
                    self.mouse_main_buttons[sub].set_active(True)
            elif action_type == "keyboard" and sub in self.kbd_mode_buttons:
                self.cfg["kbd_mode"] = sub
                self.kbd_mode_buttons[sub].set_active(True)
        finally:
            self._suppress_signals = False
        self._update_visibility()
        self._on_setting_changed()

    def hide_to_tray(self):
        self.set_visible(False)
        self.tray.refresh()

    def toggle_window_visibility(self):
        if self.get_visible():
            self.set_visible(False)
        else:
            self.present()
        self.tray.refresh()

    def reset_all_settings(self):
        for p in (CONFIG_PATH, LEGACY_CONFIG_PATH):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
        self.restart_completely()

    def restart_completely(self):
        self._force_quit = True
        self._cancel_capture()
        self._stop_backend(wait=True)
        self.tray.close()
        subprocess.Popen(
            [sys.executable, os.path.realpath(__file__)],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.app.quit()

    def quit_completely(self):
        self._force_quit = True
        self._cancel_capture()
        self._stop_backend(wait=True)
        self.tray.close()
        self.app.quit()

    # ---------------- EVDEV CAPTURE ----------------

    def _cancel_capture(self):
        if self.capture_stop:
            self.capture_stop.set()
            self.capture_stop = None

    def _on_bind_target_key(self, _btn):
        self._cancel_capture()
        was_armed = self.is_armed
        if was_armed:
            self._stop_backend(wait=False)

        self.target_key_btn.set_label(tr("press_key"))
        self.target_key_btn.add_css_class("capturing")
        self.capture_stop = threading.Event()
        ev = self.capture_stop

        def worker():
            time.sleep(0.15)
            res = capture_evdev_key(ev, accept_lmb=False, keyboard_only=True)

            def done():
                self.target_key_btn.remove_css_class("capturing")
                if res is not None:
                    code, mod_mask = res
                    self.cfg["target_key_code"] = code
                    self.cfg["target_key_mod"] = mod_mask
                    save_config(self.cfg)
                self.target_key_btn.set_label(
                    key_label(self.cfg.get("target_key_code", 57), self.cfg.get("target_key_mod", 0))
                )
                self._update_ui_state()
                if was_armed:
                    self._start_backend()

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    def _on_bind_hotkey(self, _btn):
        self._cancel_capture()
        was_armed = self.is_armed
        if was_armed:
            self._stop_backend(wait=False)

        self.hotkey_btn.set_label(tr("press_key"))
        self.hotkey_btn.add_css_class("capturing")
        self.capture_stop = threading.Event()
        ev = self.capture_stop

        def worker():
            time.sleep(0.15)
            res = capture_evdev_key(ev, accept_lmb=False)

            def done():
                self.hotkey_btn.remove_css_class("capturing")
                if res is not None:
                    code, mod_mask = res
                    self.cfg["hotkey_code"] = code
                    self.cfg["hotkey_mod"] = mod_mask
                    self._sync_cfg_from_widgets()
                self.hotkey_btn.set_label(key_label(self.cfg["hotkey_code"], self.cfg.get("hotkey_mod", 0)))
                self._update_ui_state()
                if was_armed:
                    self._start_backend()

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    def _on_pick_point(self, _btn):
        self._cancel_capture()
        self.pick_btn.set_label(tr("picking_point"))
        self.pick_btn.add_css_class("capturing")
        self.capture_stop = threading.Event()
        ev = self.capture_stop

        def worker():
            time.sleep(0.25)
            res = capture_evdev_key(ev, accept_lmb=True)
            pos = get_cursor_pos() if res is not None else None

            def done():
                self.pick_btn.remove_css_class("capturing")
                self.pick_btn.set_label(tr("pick_point"))
                if pos is not None:
                    self._suppress_signals = True
                    self.x_spin.set_value(pos[0])
                    self.y_spin.set_value(pos[1])
                    self._suppress_signals = False
                    self._on_setting_changed()

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    # ---------------- BACKEND CONTROL ----------------

    def _write_script_file(self, lines: list[str], tag: str = "default") -> str:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        safe_tag = "".join(c if c.isalnum() else "_" for c in tag)[:32] or "default"
        path = os.path.join(CONFIG_DIR, f"macro_{safe_tag}.fc")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        return path

    def _build_cmd_for(self, pcfg: dict, profile_name: str) -> list[str]:
        at = pcfg.get("action_type", "mouse")
        km = pcfg.get("kbd_mode", "tap")
        is_kbd = at == "keyboard"
        is_kbd_hold = is_kbd and km == "hold"
        is_kbd_text = is_kbd and km == "text"
        is_macro = at == "macro"
        ms = interval_to_ms(float(pcfg.get("interval_value", 10.0)), pcfg.get("interval_unit", "ms"))

        cmd = [
            find_fastclicker_bin(),
            "--status-lines",
            "--interval-ms", f"{ms:.3f}",
            "--hotkey", str(pcfg.get("hotkey_code", 64)),
            "--mod", str(pcfg.get("hotkey_mod", 0)),
            "--mode", pcfg.get("trigger_mode", "toggle"),
        ]

        if is_kbd_text:
            lines = text_to_script_lines(str(pcfg.get("spam_text", "")), bool(pcfg.get("spam_enter", True)))
            if not lines:
                lines = ["WAIT 100"]
            cmd += ["--script", self._write_script_file(lines, profile_name)]
        elif is_macro:
            lines = []
            for st in pcfg.get("macro_steps", []):
                k = st.get("kind")
                if k == "key":
                    codes = mod_mask_to_codes(int(st.get("mod", 0))) + [int(st.get("code", 57))]
                    combo = "+".join(str(c) for c in codes)
                    hold_ms = max(10.0, float(st.get("sec", 0.05)) * 1000.0)
                    lines.append(f"KEY {combo} {hold_ms:.1f}")
                    lines.append("WAIT 15")
                elif k == "text":
                    lines.extend(text_to_script_lines(str(st.get("text", "")), bool(st.get("enter", True))))
                elif k == "mouse":
                    lines.append(f"MOUSE {st.get('button', 'left')} 20")
                    lines.append("WAIT 15")
                elif k == "wait":
                    lines.append(f"WAIT {max(0.0, float(st.get('sec', 0.5)) * 1000.0):.1f}")
            if not lines:
                lines = ["WAIT 100"]
            cmd += ["--script", self._write_script_file(lines, profile_name)]
        elif is_kbd:
            cmd += ["--target-key", str(pcfg.get("target_key_code", 57))]
            if pcfg.get("target_key_mod", 0):
                cmd += ["--target-mod", str(pcfg["target_key_mod"])]
            if is_kbd_hold:
                cmd.append("--hold-press")
            elif float(pcfg.get("kbd_hold_sec", 0.0)) > 0.0:
                cmd += ["--hold-ms", f"{float(pcfg['kbd_hold_sec']) * 1000.0:.1f}"]
        else:
            btn = pcfg.get("button", "left")
            cmd += ["--button", btn]
            if pcfg.get("double_click", False) and not btn.startswith("scroll"):
                cmd.append("--double")
            if pcfg.get("pos_mode", "cursor") == "fixed":
                sw, sh = get_screen_size()
                cmd += ["--screen", f"{sw},{sh}", "--pos", f"{pcfg.get('pos_x', 960)},{pcfg.get('pos_y', 540)}"]

        if IS_HYPRLAND and (is_kbd or is_macro):
            wl_mode = pcfg.get("win_lock_mode", "auto")
            if wl_mode == "auto":
                cmd += ["--target-window", "auto"]
            elif wl_mode == "specific" and pcfg.get("win_lock_addr"):
                cmd += ["--target-window", pcfg["win_lock_addr"]]

        if (not is_kbd_hold) and (not is_macro) and (not is_kbd_text) and float(pcfg.get("jitter_ms", 0.0)) > 0:
            cmd += ["--jitter-ms", str(pcfg["jitter_ms"])]
        lm = pcfg.get("limit_mode", "infinite")
        if lm == "seconds":
            cmd += ["--duration", str(pcfg.get("duration_sec", 10.0))]
        elif (not is_kbd_hold) and lm == "clicks":
            cmd += ["--count", str(pcfg.get("max_clicks", 500))]
        return cmd

    def _start_backend(self):
        if self.procs:
            return
        self._sync_cfg_from_widgets()

        # Build list of (profile_name, profile_cfg) to arm simultaneously
        targets: list[tuple[str, dict]] = []
        active_name = self.cfg.get("active_profile", "VeloClick")

        if self.cfg.get("global_hotkey", False):
            targets.append((active_name, dict(self.cfg)))
        else:
            # Active profile always gets priority on its hotkey
            used_hotkeys: set[tuple[int, int]] = set()
            act_hk = (int(self.cfg.get("hotkey_code", 64)), int(self.cfg.get("hotkey_mod", 0)))
            used_hotkeys.add(act_hk)
            targets.append((active_name, dict(self.cfg)))

            for pname, pdata in self.cfg.get("profiles", {}).items():
                if pname == active_name or not isinstance(pdata, dict):
                    continue
                hk_pair = (int(pdata.get("hotkey_code", 64)), int(pdata.get("hotkey_mod", 0)))
                if hk_pair in used_hotkeys:
                    continue  # avoid duplicate conflict on same hotkey
                used_hotkeys.add(hk_pair)
                merged = dict(DEFAULT_CONFIG)
                merged.update(pdata)
                targets.append((pname, merged))

        started_any = False
        for pname, pcfg in targets:
            cmd = self._build_cmd_for(pcfg, pname)
            try:
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1
                )
            except Exception as e:
                if not started_any:
                    self.status_title.set_label(tr("err_launch"))
                    self.status_sub.set_label(str(e))
                continue

            self.procs[pname] = proc
            started_any = True

            def reader(proc_ref=proc, prof_name=pname):
                assert proc_ref.stdout is not None
                for raw in proc_ref.stdout:
                    line = raw.strip()
                    if not line:
                        continue
                    if line == "STATUS ACTIVE":
                        GLib.idle_add(self._set_clicking_state, prof_name, True)
                    elif line == "STATUS PAUSED":
                        GLib.idle_add(self._set_clicking_state, prof_name, False)
                    elif line.startswith("STATS "):
                        parts = line.split()
                        if len(parts) >= 3:
                            GLib.idle_add(self._set_stats, parts[1], parts[2])
                GLib.idle_add(self._on_backend_exited, prof_name, proc_ref)

            threading.Thread(target=reader, daemon=True).start()

        if started_any:
            self.is_armed = True
            self.is_clicking = False
            self.active_profiles.clear()
            self.clicks_lbl.set_label("0")
            self.timer_lbl.set_label(f"0.0 {tr('sec_short')}")
            self._update_ui_state()

    def _stop_backend(self, wait: bool = False):
        if self._restart_timer_id is not None:
            GLib.source_remove(self._restart_timer_id)
            self._restart_timer_id = None
        procs = list(self.procs.values())
        self.procs.clear()
        self.active_profiles.clear()
        self.is_armed = False
        self.is_clicking = False
        if procs:
            def _reap_all(plist: list[subprocess.Popen]):
                for p in plist:
                    if p.poll() is None:
                        try:
                            p.send_signal(signal.SIGINT)
                        except Exception:
                            pass
                for p in plist:
                    if p.poll() is None:
                        try:
                            p.wait(timeout=1.0)
                        except Exception:
                            try:
                                p.kill()
                                p.wait(timeout=0.4)
                            except Exception:
                                pass
            if wait:
                _reap_all(procs)
            else:
                threading.Thread(target=_reap_all, args=(procs,), daemon=True).start()
        self._update_ui_state()

    def _set_clicking_state(self, prof_name: str, active: bool):
        if prof_name not in self.procs:
            return
        was_in = prof_name in self.active_profiles
        if active:
            self.active_profiles.add(prof_name)
        else:
            self.active_profiles.discard(prof_name)

        if was_in != active:
            if self.cfg.get("sound_on_toggle", False):
                play_tone_async(980.0 if active else 560.0, 0.055)
            if self.cfg.get("notify_on_toggle", False):
                state_word = tr("notif_started") if active else tr("notif_paused")
                send_notification_async("VeloClick", f"{prof_name} — {state_word}")

        self.is_clicking = len(self.active_profiles) > 0
        self._update_ui_state()

    def _set_stats(self, clicks_str: str, elapsed_str: str):
        if not self.procs:
            return
        self.clicks_lbl.set_label(clicks_str)
        try:
            self.timer_lbl.set_label(f"{float(elapsed_str):.1f} {tr('sec_short')}")
        except ValueError:
            pass

    def _on_backend_exited(self, prof_name: str, proc_ref):
        if self.procs.get(prof_name) is proc_ref:
            del self.procs[prof_name]
            self.active_profiles.discard(prof_name)
            if not self.procs:
                self.is_armed = False
                self.is_clicking = False
            else:
                self.is_clicking = len(self.active_profiles) > 0
            self._update_ui_state()

    def _on_toggle_arm(self, _btn):
        if self.is_armed:
            self._stop_backend(wait=False)
        else:
            self._start_backend()

    def _on_close_request(self, _win):
        if (not self._force_quit) and self.cfg.get("close_to_tray", True):
            self.hide_to_tray()
            return True
        self._cancel_capture()
        self._stop_backend(wait=True)
        self.tray.close()
        return False


class FastClickerApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.css_provider: Gtk.CssProvider | None = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.css_provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            self.css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    def update_css(self, css_str: str):
        if self.css_provider:
            self.css_provider.load_from_string(css_str)

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = FastClickerWindow(self)
        win.present()

    def reopen_window(self):
        old = self.props.active_window
        if old:
            old._force_quit = True
            old._cancel_capture()
            old._stop_backend(wait=True)
            old.tray.close()
            _ALL_SLIDERS.clear()
            old.destroy()
        new_win = FastClickerWindow(self)
        new_win.present()
        new_win._on_toggle_settings_page(None)
        return False


def main():
    app = FastClickerApp()
    sys.exit(app.run(sys.argv))


if __name__ == "__main__":
    main()
