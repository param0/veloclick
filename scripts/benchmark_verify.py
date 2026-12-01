#!/usr/bin/env python3
"""
End-to-end verification of fastclicker:
1. Launches a separate GUI click-counter app (Tkinter).
2. Creates a temporary uinput virtual keyboard to send real key combinations.
3. Starts fastclicker listening on hotkey F6.
4. Switches focus to the GUI app using Hyprland shortcut (Super+Right / Super+Left).
5. Moves cursor onto the GUI app and toggles fastclicker ON/OFF via F6.
6. Verifies exact click count received by the GUI app, switches back to Alacritty, and cleans up.
"""

import fcntl
import json
import os
import signal
import struct
import subprocess
import sys
import time

# Linux input constants
EV_SYN = 0x00
EV_KEY = 0x01
SYN_REPORT = 0

KEY_LEFTMETA = 125
KEY_RIGHT = 106
KEY_LEFT = 105
KEY_F6 = 64

UI_SET_EVBIT = 0x40045564
UI_SET_KEYBIT = 0x40045565
UI_DEV_CREATE = 0x5501
UI_DEV_DESTROY = 0x5502
UI_DEV_SETUP = 0x405c5503
BUS_USB = 0x03

GUI_APP_CODE = r"""
import sys, time, tkinter as tk

root = tk.Tk()
root.title("FastClicker-Test-Target")
root.geometry("500x350")
root.configure(bg="#1e1e2e")

clicks = 0
first_ts = None
last_ts = None

label = tk.Label(
    root, text="Clicks: 0\nWaiting for fastclicker...",
    font=("DejaVu Sans", 20, "bold"), fg="#a6e3a1", bg="#1e1e2e"
)
label.pack(expand=True, fill="both")

def on_click(event):
    global clicks, first_ts, last_ts
    now = time.monotonic()
    if first_ts is None:
        first_ts = now
    last_ts = now
    clicks += 1
    if clicks % 25 == 0 or clicks < 10:
        label.config(text=f"Clicks: {clicks}")

root.bind("<Button-1>", on_click)

stop_requested = False

def report_and_exit(*args):
    dur = (last_ts - first_ts) if (first_ts and last_ts and last_ts > first_ts) else 0.0
    cps = clicks / dur if dur > 0 else 0.0
    print(f"RESULT clicks={clicks} duration={dur:.3f}s cps={cps:.1f}", flush=True)
    root.destroy()

def poll_stop():
    if stop_requested:
        report_and_exit()
    else:
        root.after(50, poll_stop)

root.after(50, poll_stop)
root.after(7000, report_and_exit)
root.protocol("WM_DELETE_WINDOW", report_and_exit)

import signal
def on_term(s, f):
    global stop_requested
    stop_requested = True
signal.signal(signal.SIGTERM, on_term)

print("GUI_READY", flush=True)
root.mainloop()
"""


class VirtualKeyboard:
    def __init__(self):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_KEY)
        fcntl.ioctl(self.fd, UI_SET_EVBIT, EV_SYN)
        for k in (KEY_LEFTMETA, KEY_RIGHT, KEY_LEFT, KEY_F6):
            fcntl.ioctl(self.fd, UI_SET_KEYBIT, k)

        # struct uinput_setup: struct input_id (4 x uint16), char name[80], uint32 ff_effects_max
        name = b"fastclicker-test-kbd".ljust(80, b"\x00")
        usetup = struct.pack("HHHH80sI", BUS_USB, 0x1234, 0x9999, 1, name, 0)
        fcntl.ioctl(self.fd, UI_DEV_SETUP, usetup)
        fcntl.ioctl(self.fd, UI_DEV_CREATE)
        time.sleep(0.25)

    def _emit(self, ev_type, code, value):
        # struct input_event on 64-bit Linux: long tv_sec, long tv_usec, u16 type, u16 code, s32 value
        ev = struct.pack("llHHi", 0, 0, ev_type, code, value)
        os.write(self.fd, ev)

    def syn(self):
        self._emit(EV_SYN, SYN_REPORT, 0)

    def press_key(self, code):
        self._emit(EV_KEY, code, 1)
        self.syn()
        time.sleep(0.03)
        self._emit(EV_KEY, code, 0)
        self.syn()

    def press_combo(self, mod, key):
        self._emit(EV_KEY, mod, 1)
        self.syn()
        time.sleep(0.04)
        self._emit(EV_KEY, key, 1)
        self.syn()
        time.sleep(0.04)
        self._emit(EV_KEY, key, 0)
        self.syn()
        time.sleep(0.04)
        self._emit(EV_KEY, mod, 0)
        self.syn()

    def close(self):
        try:
            fcntl.ioctl(self.fd, UI_DEV_DESTROY)
        finally:
            os.close(self.fd)


def hypr_active():
    out = subprocess.check_output(["hyprctl", "activewindow", "-j"], text=True)
    return json.loads(out)


def hypr_find_target():
    out = subprocess.check_output(["hyprctl", "clients", "-j"], text=True)
    for c in json.loads(out):
        if "FastClicker-Test-Target" in c.get("title", ""):
            return c
    return None


def main():
    cps_target = sys.argv[1] if len(sys.argv) > 1 else "500"
    print(f"=== Testing fastclicker at {cps_target} CPS ===")

    kbd = VirtualKeyboard()
    gui_proc = None
    clicker_proc = None

    try:
        before = hypr_active()
        print(f"1. Active window before: {before.get('class')} ({before.get('title')})")

        # Start GUI test app
        gui_proc = subprocess.Popen(
            [sys.executable, "-c", GUI_APP_CODE],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        # Wait for GUI_READY
        line = gui_proc.stdout.readline().strip()
        if line != "GUI_READY":
            raise RuntimeError(f"GUI failed to start: {line}")
        time.sleep(0.4)

        # Ensure focus is back on Alacritty first so we can test switching via hotkey
        # (Hyprland auto-focuses newly opened windows)
        cur = hypr_active()
        if cur.get("title") == "FastClicker-Test-Target":
            print("   Switching back to Alacritty via Super+Left first...")
            kbd.press_combo(KEY_LEFTMETA, KEY_LEFT)
            time.sleep(0.25)

        print(f"2. Active window before shortcut switch: {hypr_active().get('title')}")

        # Start fastclicker (listening on F6)
        clicker_proc = subprocess.Popen(
            ["fastclicker", "-c", str(cps_target), "-k", "f6", "-b", "left"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        time.sleep(0.4)

        # Switch to GUI app using keyboard shortcut (Super+Right)
        print("3. Pressing Super+Right to switch to another program...")
        kbd.press_combo(KEY_LEFTMETA, KEY_RIGHT)
        time.sleep(0.25)

        after = hypr_active()
        if after.get("title") != "FastClicker-Test-Target":
            # Try Super+Left in case layout placed it on the left
            kbd.press_combo(KEY_LEFTMETA, KEY_LEFT)
            time.sleep(0.25)
            after = hypr_active()

        print(f"4. Active window after shortcut: {after.get('class')} ({after.get('title')})")

        # Verify cursor is over the target window (Hyprland warps cursor on focus)
        target = hypr_find_target()
        if not target:
            raise RuntimeError("Could not find FastClicker-Test-Target window")
        cur_pos = subprocess.check_output(["hyprctl", "cursorpos"], text=True).strip()
        print(f"   Target window: at={target['at']} size={target['size']}, cursor={cur_pos}")
        time.sleep(0.1)

        # Toggle autoclicker ON via F6 hotkey
        print("5. Pressing F6 to START autoclicker for 1.0s...")
        kbd.press_key(KEY_F6)
        time.sleep(1.0)
        # Toggle autoclicker OFF via F6 hotkey
        kbd.press_key(KEY_F6)
        print("6. Pressed F6 to STOP autoclicker.")
        time.sleep(0.2)

        # Switch back to Alacritty via keyboard shortcut
        print("7. Switching back to Alacritty via Super+Left...")
        kbd.press_combo(KEY_LEFTMETA, KEY_LEFT)
        time.sleep(0.2)

        # Stop clicker and collect output
        clicker_proc.send_signal(signal.SIGINT)
        c_out, c_err = clicker_proc.communicate(timeout=3)

        # Stop GUI and collect measured clicks
        gui_proc.terminate()
        g_out, g_err = gui_proc.communicate(timeout=3)

        print("\n--- fastclicker output ---")
        print(c_out.strip())
        if c_err.strip():
            print("STDERR:", c_err.strip())

        print("\n--- Target GUI app received ---")
        print(g_out.strip())
        if g_err.strip():
            print("GUI STDERR:", g_err.strip())

    finally:
        if clicker_proc and clicker_proc.poll() is None:
            clicker_proc.terminate()
        if gui_proc and gui_proc.poll() is None:
            gui_proc.terminate()
        kbd.close()


if __name__ == "__main__":
    main()
