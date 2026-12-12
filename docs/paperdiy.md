# M5Stack PaperDIY (K159)

Status: experimental. The firmware builds and its host tests pass, but panel
orientation, key order, charging and battery readout have not been checked on a
device yet. See [the SDK notes](../freeink-sdk/docs/m5stack-paperdiy-support.md)
for the full pin map and the list of open hardware checks.

## Build and flash

```sh
pio run -e paperdiy                 # firmware.bin and firmware.factory.bin in .pio/build/paperdiy/
pio run -e paperdiy -t upload       # flash over USB
```

The env uses the ESP32-S3-WROOM-1 N16R8 module (16 MB flash, 8 MB octal PSRAM), the
`dio_opi` Arduino variant, and M5GFX 0.3.1 or newer for the parallel panel.

Keep a copy of the factory image before the first flash. The board has native USB;
hold the power button until the red LED blinks to enter download mode.

## First flash checklist

Record each result so the unverified items in the SDK notes can be closed.

1. Serial log (115200 baud, USB CDC) shows the `paperdiy` board, PSRAM size, and the SD card mounting.
2. The first screen draws. Note the orientation (landscape, upright or upside down) and any clipped edges.
3. Key A and key B: confirm which physical key is previous and which is next.
4. Page through an EPUB in each reading orientation. Look for ghosting after repeated fast refreshes.
5. Power button click, both-keys hold, and the PM1's own double-click power-off.
6. Plug in USB with the battery low: the charge indicator should show charging, and the percentage should rise over time.
7. Shut down on battery, then on USB. On USB the board should stay running and wake on either key.
8. Read the battery voltage at full charge and near empty and compare with the reported percentage.

## Controls

| Input | Action |
|---|---|
| Key A, tap | previous page / up |
| Key B, tap | next page / down |
| Key A, hold | back |
| Key B, hold | confirm / menu |
| Both keys, hold | power |
| Power button, click | the short-press power action (default: shut down) |

The power button is wired only to the M5PM1 power chip. The firmware polls it and
treats a click as a one-tick press. Shutdown asks the PM1 to cut power; if USB keeps
the board running, either key wakes it from deep sleep.

## What differs from other boards

- No touch: navigation is button-only.
- The panel supply, charger status and power button are behind the PM1.
- M5Stack lists no RTC (not yet confirmed on the schematic), so the clock is set over
  the network and time-dependent features need a sync first.
- Small battery (140 mAh) against a typical draw of about 41 mA (peaks near 161 mA),
  per M5Stack's specs: keep Wi-Fi sessions short.

## Updates

OTA looks for a release asset tagged `paperdiy` and refuses an image built for
another board. The tag comes from the build flag, so every env is labelled
automatically (`src/network/FirmwareBoardTag.cpp`).

## Desktop simulator and screenshot tests

The firmware runs on a desktop in an SDL window, so layout, fonts, menus and book
pages can be checked without the device. It does not model e-paper refresh,
waveforms, ghosting, the PM1 power chip or Wi-Fi; those need the hardware.

```sh
brew install sdl2                       # or: apt install libsdl2-dev libssl-dev
git clone -b feat/paperdiy https://github.com/NewFogy/crosspoint-simulator ../crosspoint-simulator
export CROSSPOINT_SIM_DIR=$PWD/../crosspoint-simulator
pio run -e simulator_paperdiy           # Linux: simulator_paperdiy_linux
.pio/build/simulator_paperdiy/program   # opens the window; keys: arrows, Enter, Esc, P
```

`test/visual/paperdiy/run_visual.py` drives the simulator through scripted sessions
(home, file browser, a test book with a page turn, settings) and compares each
screenshot with `test/visual/paperdiy/golden/*.png`. A mismatch leaves
`<name>.actual.png` and a red `<name>.diff.png` in the artifacts folder.
After a deliberate UI change, run it with `--update`, look at the new images, and
commit them. The harness has its own tests in `test_visual_lib.py`.

On a device the two side keys give Up and Down when tapped and Back and Confirm
when held; the simulator exposes those four logical buttons directly.

## Tests and checks

```sh
# SDK board code (see freeink-sdk/docs/m5stack-paperdiy-support.md)
python3 freeink-sdk/libs/hardware/BoardConfig/test/host/run_paperdiy_boot.py
sh freeink-sdk/libs/hardware/InputManager/test/host/run_paperdiy.sh
sh freeink-sdk/libs/hardware/BoardPaperDIY/test/host/run_config.sh

# repository guards and the screenshot harness
python3 -m unittest discover -s test/quality_guards -p 'test_*.py'
python3 -m unittest discover -s test/visual/paperdiy -p 'test_*.py'
python3 test/test_remote_button_input.py

# screenshots (needs the simulator build above)
python3 test/visual/paperdiy/run_visual.py
```

Local checks run through pre-commit:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements-quality.txt
.venv/bin/pre-commit install --hook-type pre-commit --hook-type commit-msg
```

They cover the commit message format, tool-attribution scanning, formatting and
complexity limits. CI adds sanitizer builds of the host tests and clang-tidy
(`.github/workflows/quality.yml`).
