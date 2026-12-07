"""Check the real Linux game window on an isolated X11 display."""
import argparse
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import time

from PIL import Image, ImageChops, ImageGrab


def has_square_cells(frame):
    # Four grid lines in each direction near the top left, clear of the menu.
    width, height = frame.size
    scale = min(width / 660, height / 738)
    pitch = 24 * scale
    board_x = (width - 660 * scale) / 2 + 18 * scale
    board_y = (height - 738 * scale) / 2 + 78 * scale
    region = frame.convert("L").crop((
        round(board_x + 0.5 * pitch), round(board_y + 0.5 * pitch),
        round(board_x + 4.5 * pitch), round(board_y + 4.5 * pitch),
    ))
    for tile in (region, region.transpose(Image.Transpose.TRANSPOSE)):
        # Median brightness suppresses the randomly placed fruit.
        profile = [median(tile.getpixel((x, y)) for y in range(tile.height))
                   for x in range(tile.width)]
        for index in range(4):
            center = round((index + 0.5) * pitch)
            peak = max(profile[center - 2:center + 3])
            if peak < max(profile[center - 4], profile[center + 4]) + 2:
                return False
    return True


def head_row(frame):
    # This round starts upwards in column 8. Sample away from the head's eyes.
    for row in range(10):
        red, green, blue = frame.getpixel((18 + 24 * 8 + 8, 78 + 24 * row + 10))
        if green > 185 and green > red + 22 and green >= blue:
            return row
    return None


def has_header(frame):
    header = frame.crop((20, 15, 145, 55))
    return sum(min(pixel) > 180 for pixel in header.get_flattened_data()) > 100


def has_pause_title(frame):
    title = frame.crop((270, 346, 390, 395))
    return sum(min(pixel) > 200 for pixel in title.get_flattened_data()) > 100


def run_smoke(output, app=None):
    repo = Path(__file__).resolve().parents[1]
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ | {"XDG_CONFIG_HOME": str(output / "config"), "XDG_CACHE_HOME": str(output / "cache")}
    assert env.get("DISPLAY"), "Run on an isolated X11 display"
    search = ["xdotool", "search", "--name", "^Elegant Snake$"]

    def find_window():
        result = subprocess.run(search, env=env, capture_output=True, text=True, timeout=3)
        return result.stdout.splitlines()[-1] if result.returncode == 0 else None

    assert not find_window(), "A Snake window is already open on this display"
    keys = []
    screenshots = []
    with (output / "app.log").open("w") as log:
        # --app tests a published player package instead of the dotnet build.
        command = [str(app)] if app else ["dotnet", str(repo / "bin/Release/net10.0/Snake.dll")]
        proc = subprocess.Popen(command, cwd=app.parent if app else repo, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 12
            while not (window := find_window()):
                assert proc.poll() is None, f"Snake exited with {proc.returncode}"
                assert time.monotonic() < deadline, "No game window appeared"
                time.sleep(0.1)

            def xdotool(*args):
                return subprocess.run(["xdotool", *args], env=env, text=True, timeout=3,
                                      capture_output=True, check=True).stdout

            def key(name):
                xdotool("key", "--window", window, name)
                keys.append(name)

            def frame():
                geometry = xdotool("getwindowgeometry", "--shell", window)
                fields = dict(line.split("=") for line in geometry.splitlines())
                x, y, w, h = (int(fields[name]) for name in ("X", "Y", "WIDTH", "HEIGHT"))
                return ImageGrab.grab(bbox=(x, y, x + w, y + h), xdisplay=env["DISPLAY"]).convert("RGB")

            def wait_frame(matches, reason):
                deadline = time.monotonic() + 6
                while time.monotonic() < deadline:
                    current = frame()
                    if matches(current):
                        return current
                    assert proc.poll() is None, f"Snake exited with {proc.returncode}"
                    time.sleep(0.015)
                raise AssertionError(reason)

            def save(name, current):
                current.save(output / (name + ".png"))
                screenshots.append(name)

            default_size = (660, 738)
            for size, name in [(default_size, "ready"), ((400, 450), "small-window"), ((800, 450), "wide-window")]:
                xdotool("windowsize", "--sync", window, *map(str, size))
                current = wait_frame(lambda im: im.size == size and has_square_cells(im),
                                     f"Grid lines did not match square cells at {size}")
                save(name, current)
                if name == "small-window":
                    header = current.crop((10, 10, 100, 45))
                    assert sum(min(rgb) > 180 for rgb in header.get_flattened_data()) > 20, "HUD text disappeared"

            xdotool("windowsize", "--sync", window, *map(str, default_size))
            current = wait_frame(lambda im: im.size == default_size and has_header(im), "HUD did not render")
            mode_box = (320, 32, 413, 56)
            for digit, name in [("1", "easy"), ("2", "normal"), ("3", "hard")]:
                previous_mode = current.crop(mode_box)
                key(digit)
                current = wait_frame(lambda im: ImageChops.difference(im.crop(mode_box), previous_mode).getbbox(),
                                     f"Difficulty label did not change for {name}")
                save("menu-" + name, current)

            key("2")
            key("Up")
            wait_frame(lambda im: head_row(im) in range(4, 8), "Snake did not move up")
            key("Escape")
            paused = wait_frame(has_pause_title, "Pause title did not render")
            row = head_row(paused)
            assert row is not None, "Paused head was not visible"
            save("paused", paused)
            key("Left")
            for _ in range(4):
                time.sleep(0.12)
                assert head_row(frame()) == row, "Snake moved during pause"
            key("p")
            wait_frame(lambda im: head_row(im) is not None and head_row(im) < row,
                       "Snake did not continue upwards after resume")

            # The top wall ends the round. The overlay title is centered below the HUD.
            title_box = (210, 252, 450, 302)
            def has_game_over_title(im):
                return sum(min(pixel) > 200 for pixel in im.crop(title_box).get_flattened_data()) > 100

            ended = wait_frame(has_game_over_title, "Game Over title did not render")
            save("game-over", ended)
            key("r")
            wait_frame(lambda im: not has_game_over_title(im), "Restart did not dismiss Game Over")
            key("Escape")
            save("restarted-paused", wait_frame(has_pause_title, "Restarted round did not pause"))
            for name in ["ready", "paused", "game-over", "restarted-paused"]:
                with Image.open(output / (name + ".png")) as saved:
                    assert has_header(saved), f"HUD text did not render during {name}"
            assert proc.poll() is None, "Game exited during restart"
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=10)

    result = {"window_created": True, "small_window": [400, 450], "wide_window": [800, 450],
              "paused_head_row": row, "keys_sent": keys, "alive_after_restart": True,
              "screenshots": screenshots, "limitations": "Linux X11 only; Windows and audio are unverified."}
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Snake window, grid, keyboard, pause and restart checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--app", type=Path, help="published Snake executable to test")
    args = parser.parse_args()
    run_smoke(args.output.resolve(), args.app.resolve() if args.app else None)
