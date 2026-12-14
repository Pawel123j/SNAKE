"""Smoke test of the Windows player package on a Windows desktop.

Usage (on Windows, with Pillow 12.1 or newer):
    python scripts/windows_package_smoke.py snake-win-x64.zip --output wyniki

The script checks the zip with check_package.py, extracts it to a fresh
folder, hides any installed .NET from the game, starts win-x64/Snake.exe and
drives the real window with the keyboard: menu, difficulty choice, start,
movement, pause, resume, restart and closing the window. It saves screenshots,
app.log and result.json in the output folder. It exits non-zero on any failed
check, so CI never reports Windows as verified after a failed run.
"""
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

from PIL import Image, ImageChops, ImageGrab

from check_package import check_package
from smoke_gui import has_header, has_pause_title, has_square_cells

TITLE = "Elegant Snake"
LOGICAL = (660, 738)          # MainWindow.axaml; the Viewbox keeps this ratio.
BOARD = (18, 78, 18 + 624, 78 + 624)
MODE_BOX = (320, 32, 413, 56)
VK = {"1": 0x31, "M": 0x4D, "ENTER": 0x0D, "ESCAPE": 0x1B, "P": 0x50, "R": 0x52, "ALT": 0x12}
WM_KEYDOWN, WM_KEYUP, WM_CLOSE = 0x0100, 0x0101, 0x0010

user32 = ctypes.WinDLL("user32", use_last_error=True) if os.name == "nt" else None
if user32:
    # Explicit signatures: without them ctypes passes HWND/LPARAM as 32-bit int.
    H, U, W, L = wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    for name, args, res in [
        ("GetSystemMetrics", [ctypes.c_int], ctypes.c_int),
        ("GetWindowThreadProcessId", [H, ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD),
        ("IsWindowVisible", [H], wintypes.BOOL),
        ("GetWindowTextW", [H, wintypes.LPWSTR, ctypes.c_int], ctypes.c_int),
        ("GetClientRect", [H, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        ("GetWindowRect", [H, ctypes.POINTER(wintypes.RECT)], wintypes.BOOL),
        ("ClientToScreen", [H, ctypes.POINTER(wintypes.POINT)], wintypes.BOOL),
        ("ShowWindow", [H, ctypes.c_int], wintypes.BOOL),
        ("SetWindowPos", [H, H, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, U], wintypes.BOOL),
        ("SetForegroundWindow", [H], wintypes.BOOL),
        ("GetForegroundWindow", [], H),
        ("keybd_event", [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t], None),
        ("MapVirtualKeyW", [U, U], U),
        ("PostMessageW", [H, U, W, L], wintypes.BOOL),
    ]:
        function = getattr(user32, name)
        function.argtypes, function.restype = args, res


def screen_size():
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def find_window(pid):
    """Top-level visible window titled TITLE that belongs to our process."""
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(hwnd):
            buffer = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buffer, 256)
            if buffer.value == TITLE:
                found.append(hwnd)
        return True

    user32.EnumWindows(callback, 0)
    return found[0] if found else None


def client_box(hwnd):
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    origin = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(origin))
    return origin.x, origin.y, origin.x + rect.right, origin.y + rect.bottom


def fit_window(hwnd):
    """Place the window at the top left with the largest client area that fits."""
    outer = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(outer))
    left, top, right, bottom = client_box(hwnd)
    extra_w = (outer.right - outer.left) - (right - left)
    extra_h = (outer.bottom - outer.top) - (bottom - top)
    screen_w, screen_h = screen_size()
    scale = min(1.0, (screen_w - extra_w) / LOGICAL[0], (screen_h - extra_h - 8) / LOGICAL[1])
    width, height = round(LOGICAL[0] * scale), round(LOGICAL[1] * scale)
    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetWindowPos(hwnd, 0, 0, 0, width + extra_w, height + extra_h, 0x0004)  # SWP_NOZORDER
    return width, height


def focus(hwnd):
    # Windows only lets the foreground process hand focus over; pressing Alt
    # first is the documented way for automation to unlock SetForegroundWindow.
    user32.keybd_event(VK["ALT"], 0, 0, 0)
    user32.keybd_event(VK["ALT"], 0, 2, 0)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    return user32.GetForegroundWindow() == hwnd


def normalize(frame):
    """Map a client-area screenshot onto the 660x738 logical layout."""
    width, height = frame.size
    if (width, height) == LOGICAL:
        return frame
    scale = min(width / LOGICAL[0], height / LOGICAL[1])
    x = (width - LOGICAL[0] * scale) / 2
    y = (height - LOGICAL[1] * scale) / 2
    box = (round(x), round(y), round(x + LOGICAL[0] * scale), round(y + LOGICAL[1] * scale))
    return frame.crop(box).resize(LOGICAL, Image.Resampling.LANCZOS)


def changed_fraction(a, b, box=None):
    if box:
        a, b = a.crop(box), b.crop(box)
    diff = ImageChops.difference(a, b).convert("L").point(lambda v: 255 if v > 24 else 0)
    return diff.histogram()[255] / (diff.width * diff.height)


def is_blank(frame):
    colors = frame.getcolors(maxcolors=1 << 16)
    return colors is not None and len(colors) < 16


def run(zip_path, output):
    output.mkdir(parents=True, exist_ok=True)
    checks = []

    def passed(name, **details):
        checks.append({"check": name, **details})
        print(f"OK  {name} {details if details else ''}")

    manifest = check_package(zip_path, "win-x64")
    passed("package-contents", files=manifest["files"])

    extract = output / "player"
    with zipfile.ZipFile(zip_path) as archive:
        archive.extractall(extract)
    exe = extract / "win-x64" / "Snake.exe"
    assert exe.is_file(), "Snake.exe missing after extraction"

    # The package is self-contained. Hide the runner's .NET so that a
    # framework-dependent build could not pass this test by accident.
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if "dotnet" not in p.lower())
    missing = str(output / "no-dotnet")
    env.update({"DOTNET_ROOT": missing, "DOTNET_ROOT_X64": missing,
                "DOTNET_MULTILEVEL_LOOKUP": "0",
                "DOTNET_BUNDLE_EXTRACT_BASE_DIR": str(output / "bundle")})

    screenshots = []
    keys = []
    method = None
    with (output / "app.log").open("w") as log:
        proc = subprocess.Popen([str(exe)], cwd=exe.parent, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 60   # first start extracts native libraries
            while not (hwnd := find_window(proc.pid)):
                assert proc.poll() is None, f"Snake.exe exited with {proc.returncode} before showing a window"
                assert time.monotonic() < deadline, "No 'Elegant Snake' window appeared within 60 s"
                time.sleep(0.25)
            passed("window-created", pid=proc.pid)

            client = fit_window(hwnd)
            time.sleep(0.5)
            method = "SendInput" if focus(hwnd) else "PostMessage"

            def key(name):
                nonlocal method
                code = VK[name]
                if method == "SendInput" and user32.GetForegroundWindow() != hwnd and not focus(hwnd):
                    method = "PostMessage"
                if method == "SendInput":
                    user32.keybd_event(code, 0, 0, 0)
                    user32.keybd_event(code, 0, 2, 0)
                else:
                    scan = user32.MapVirtualKeyW(code, 0)
                    user32.PostMessageW(hwnd, WM_KEYDOWN, code, 1 | (scan << 16))
                    user32.PostMessageW(hwnd, WM_KEYUP, code, 1 | (scan << 16) | (0xC0 << 24))
                keys.append(name)
                time.sleep(0.05)

            def raw_frame():
                return ImageGrab.grab(bbox=client_box(hwnd)).convert("RGB")

            def frame():
                return normalize(raw_frame())

            def alive():
                assert proc.poll() is None, f"Snake.exe exited with {proc.returncode}"

            def wait_frame(matches, reason, timeout=8):
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    current = frame()
                    if matches(current):
                        return current
                    alive()
                    time.sleep(0.05)
                save("failure", frame())
                raise AssertionError(reason)

            def save(name, image):
                image.save(output / f"{name}.png")
                screenshots.append(name)

            # Menu: real pixels, square grid cells and the HUD.
            deadline = time.monotonic() + 10
            while True:
                raw = raw_frame()
                if not is_blank(raw) and has_square_cells(raw):
                    break
                alive()
                assert time.monotonic() < deadline, "Window stayed blank or the grid did not render"
                time.sleep(0.1)
            save("ready", raw)
            assert has_header(normalize(raw)), "HUD text did not render"
            passed("rendered-menu", client=list(raw.size))

            # Stop the food pulse so that only game state changes the picture.
            key("M")
            time.sleep(0.3)
            before = frame()
            key("1")
            menu = wait_frame(lambda im: changed_fraction(im, before, MODE_BOX) > 0.02,
                              "Difficulty label did not change after key 1 (keyboard not delivered?)")
            save("menu-easy", menu)
            passed("keyboard-difficulty", input=method)

            # Easy wraps around the walls, so the round cannot end during the test.
            key("ENTER")
            first = wait_frame(lambda im: changed_fraction(im, menu, BOARD) > 0.002, "Enter did not start the game")
            moving = wait_frame(lambda im: changed_fraction(im, first, BOARD) > 0.0005, "Snake did not move")
            save("playing", moving)
            passed("game-started-and-moving")

            key("ESCAPE")
            paused = wait_frame(has_pause_title, "Pause title did not render")
            time.sleep(0.6)
            still = frame()
            assert changed_fraction(still, paused, BOARD) < 0.0005, "Board changed while paused"
            save("paused", still)
            passed("pause-freezes-board")

            key("P")
            resumed = wait_frame(lambda im: not has_pause_title(im), "P did not resume")
            wait_frame(lambda im: changed_fraction(im, resumed, BOARD) > 0.0005, "Snake did not move after resume")
            passed("resume")

            key("R")
            time.sleep(0.5)
            alive()
            restarted = frame()
            assert has_header(restarted), "HUD missing after restart"
            save("restarted", restarted)
            passed("restart")

            # Closing the window must end the process cleanly.
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            code = proc.wait(timeout=15)
            assert code == 0, f"Snake.exe exited with {code} after closing the window"
            passed("clean-exit", exit_code=code)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)

    log_text = (output / "app.log").read_text(errors="replace")
    assert "Unhandled exception" not in log_text, "Unhandled exception in app.log"

    result = {
        "package": manifest,
        "windows": sys.getwindowsversion()._asdict() if hasattr(sys, "getwindowsversion") else None,
        "screen": list(screen_size()),
        "client_size": list(client),
        "input_method": method,
        "dotnet_hidden": True,
        "keys_sent": keys,
        "checks": checks,
        "screenshots": screenshots,
        "limitations": "GitHub Actions windows-latest runner, not a physical PC; sound and the scoreboard file are not checked.",
    }
    (output / "result.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    print("Windows package: window, rendering, keyboard, pause, restart and exit checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("zip", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name != "nt":
        sys.exit("This test needs a Windows desktop session.")
    if hasattr(ctypes, "windll"):
        # Physical pixels, so window and screenshot coordinates agree.
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except OSError:
            user32.SetProcessDPIAware()
    run(args.zip.resolve(), args.output.resolve())
