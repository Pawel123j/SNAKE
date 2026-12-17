# Elegant Snake

[Polski](README.md) · **English**

[![CI](https://github.com/Pawel123j/SNAKE/actions/workflows/ci.yml/badge.svg)](https://github.com/Pawel123j/SNAKE/actions/workflows/ci.yml)

Elegant Snake is a desktop game built with C# and Avalonia. Fill the last free square on a 26 × 26 board to win. Three difficulty levels change how the edges and obstacles work, and the game saves your high scores between sessions.

![A game in progress on Linux](docs/screenshots/gameplay.png)

## Download and play

Get a self-contained package from [Releases](https://github.com/Pawel123j/SNAKE/releases). Both packages include the .NET runtime.

- **Linux x64** — Run `unzip snake-linux-x64.zip && ./linux-x64/Snake`. The package was tested on a clean Ubuntu 24.04 system with X11.
- **Windows x64** — Extract `snake-win-x64.zip` and run `win-x64\Snake.exe`. Automated checks run on GitHub's `windows-latest` runner (Windows Server 2025). A manual run on a physical Windows PC is still pending.

Each archive contains one executable (`Snake.exe` or `Snake`) and may include `Snake.pdb` for debugging. Scores live in the user data directory (`%APPDATA%\ElegantSnake` on Windows), so moving or removing the extracted folder preserves your records.

Download `SHA256SUMS.txt` with your archive. On Linux, run the following command in the download directory.

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
```

On Windows, compare the hash from PowerShell with the entry in `SHA256SUMS.txt`.

```powershell
Get-FileHash snake-win-x64.zip -Algorithm SHA256
```

To verify the build provenance with the GitHub CLI, run `gh attestation verify snake-win-x64.zip --repo Pawel123j/SNAKE`. Substitute `snake-linux-x64.zip` for the Linux package.

## Controls

| Key | Action |
| --- | --- |
| Arrow keys or `WASD` | Move |
| `1` / `2` / `3` | Select Easy, Normal or Hard in the menu |
| `Enter` or `Space` | Start a new game |
| `P` or `Esc` | Pause or resume |
| `R` | Restart |
| `M` | Toggle reduced motion |

On Easy, crossing an edge brings you back on the opposite side. Hard adds obstacles. Food is worth 5, 10 or 30 points.

## Run from source

Install the **.NET 10 SDK (LTS)** and run these commands from the repository root.

```bash
dotnet run
dotnet test tests/SnakeGame.Tests/SnakeGame.Tests.csproj -c Release
dotnet build Snake.csproj -c Release
```

The window is resizable. An Avalonia `Viewbox` scales the board and score display together while preserving their aspect ratio. The GUI test checks grid spacing at 660 × 738, 400 × 450 and 800 × 450. Score updates use atomic file writes.

## Screenshots and GUI tests

These screenshots come from the running game under Linux X11/Xvfb.

| Screenshot | What to look for |
| --- | --- |
| [Gameplay](docs/screenshots/gameplay.png) | The board during a round |
| [Food collected](docs/screenshots/food-collected.png) | The score reaches 10 after eating |
| [Game over](docs/screenshots/game-over.png) | The final score and saved record |
| [After a restart](docs/screenshots/best-score-after-restart.png) | A new process reloads the record |
| [Small window](docs/screenshots/small-window.png) | The board at 400 × 450 |

[smoke_gui.py](scripts/smoke_gui.py) checks difficulty selection, whether the snake stays still during a pause, resuming, restarting and window scaling. [scored_gui.py](scripts/scored_gui.py) steers the snake to food and compares the final score with both the saved file and the record shown after relaunch.

After a Release build on Linux, install Python, Pillow 12.1 or later, Xvfb, xauth, xdotool and Tesseract. Each scenario uses its own score directory.

```bash
demo_dir=$(mktemp -d)
xvfb-run -a python scripts/smoke_gui.py --output "$demo_dir/smoke"
xvfb-run -a python scripts/scored_gui.py --output "$demo_dir/scored"
```

## How releases are built

The [Release workflow](.github/workflows/release.yml) builds and checks both single-file packages on pull requests and pushes to `main`.

- [check_package.py](scripts/check_package.py) verifies the archive layout, binary format and architecture. It expects a Windows x64 GUI executable or an executable Linux x86-64 ELF file, plus optional debug symbols. Loose libraries fail the check.
- [clean_linux_package_test.sh](scripts/clean_linux_package_test.sh) runs the GUI in Xvfb inside a clean Ubuntu 24.04 container without a separate .NET installation.
- [windows_package_smoke.py](scripts/windows_package_smoke.py) runs on the Windows desktop with the installed .NET runtime hidden. It checks the window, grid, score display, keyboard difficulty selection, movement, pause, resume, restart and a clean exit. The `windows-package-test` artifact includes screenshots, `app.log` and `result.json`.

For maintainers, a version tag triggers publication. For example, `git tag v0.1.0-beta.1 && git push origin v0.1.0-beta.1` creates a prerelease because the tag contains a hyphen. Both packages must pass their tests before the workflow publishes `snake-win-x64.zip`, `snake-linux-x64.zip` and `SHA256SUMS.txt`.

## What has been tested

The recorded Linux run used .NET SDK 10.0.404. All 44 xUnit tests and both GUI scenarios passed. Separate rounds saved and restored scores of 5, 10 and 30 points. The machine had no audio device.

The Windows package smoke test covers launch and gameplay. It leaves score persistence, the game-over screen and audio untested on Windows. Sound playback is implemented only on Windows.

## Code map

| Path | Responsibility |
| --- | --- |
| [SnakeGame.cs](SnakeGame.cs) | Movement, collisions, food and the win condition |
| [GameControl.cs](GameControl.cs) and [GameRenderer.cs](GameRenderer.cs) | Input, game loop and rendering |
| [Scoreboard.cs](Scoreboard.cs) | Loading scores and saving them atomically |
| [tests/SnakeGame.Tests](tests/SnakeGame.Tests/) | Logic tests and a regression test for a full board |
| [scripts](scripts/) | GUI automation and package checks |

© 2026 Paweł Jankowicz. All rights reserved. Use, copying, modification or distribution of the code requires the author's written permission. See [LICENSE](LICENSE).
