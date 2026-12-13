# M5Stack PaperDIY (K159)

Status: experimental. The firmware builds and its host tests pass, but panel
orientation, key order, charging, battery readout and the power button, lock and status LED
behavior described below have not been checked on a device yet. See [the SDK notes](../freeink-sdk/docs/m5stack-paperdiy-support.md)
for the full pin map, the pinned references and the list of open hardware checks.
Every hardware fact in the code or in these docs names its source or is marked UNSOURCED; the facts table is in the SDK notes.

## Build and flash

```sh
pio run -e paperdiy                 # firmware.bin and firmware.factory.bin in .pio/build/paperdiy/
pio run -e paperdiy -t upload       # flash over USB
```

The env uses the ESP32-S3-WROOM-1 N16R8 module (16 MB flash, 8 MB octal PSRAM), the
`dio_opi` Arduino variant, and M5GFX 0.3.1 or newer for the parallel panel.

Keep a copy of the factory image before the first flash. The board has native USB;
hold the power button for at least 5 seconds to enter download mode (the power chip's long press: 2 s from the factory, 4 s with this firmware; M5PM1 datasheet, BTN_CFG 0x49).

## First flash checklist

Record each result (what you saw, the date, the firmware version) so the unverified items in the SDK
notes can be closed. Until an item has a result here, treat the behavior it covers as unconfirmed.

1. Serial log (115200 baud, USB CDC) shows the `paperdiy` board, PSRAM size, and the SD card mounting.
2. The first screen draws. Note the orientation (landscape, upright or upside down) and any clipped edges.
3. Key A and key B: confirm which physical key is previous and which is next.
4. Page through an EPUB in each reading orientation. Look for ghosting after repeated fast refreshes.
5. Power button: a click locks and unlocks, a 3 s hold sleeps (the LED stays on while held), and a fast double click does not cut the power. Hold it longer and note when the device resets into download mode (the serial port changes) and how long that took. The firmware moves that delay from the chip's 2 s default to 4 s (M5PM1 datasheet, BTN_CFG 0x49), so the 3 s sleep hold should end first. Note the real time.
6. The red LED: it flashes on a key press, twice on a key press while locked, and a key tick appears at each hold mark.
7. A power click while the device is off turns it on and resumes the book. After sleep the panel still shows the page that was on it (no sleep screen is drawn).
8. Orientation: Settings > Display > Screen orientation and the book menu's Flip screen turn the picture 180 degrees without a restart and without tearing, the keys trade places with it, and Reverse side keys trades them once more.
9. Plug in USB with the battery low: the charge indicator should show charging, and the percentage should rise over time.
10. Shut down on battery, then on USB. On USB the board should stay running and wake on either key.
11. Read the battery voltage at full charge and near empty and compare with the reported percentage.
12. Short taps: tap each side key and the power button briskly, 20 times each. Count any that are lost. The power button is read every 40 ms through the PM1 (`BUTTON_SAMPLE_MS`, an engineering choice, not a chip figure), so a very short click can fall between two reads.
13. Sleep while USB is connected: hold the power button for 3 s. With USB the chip cannot cut power, so the board naps in light sleep and looks at the power button and both side keys every 100 ms (`lib/hal/UsbWake.h`). A power click, and a side key, must wake it within about 0.5 s and start the firmware afresh with the screen still showing its page. Note the current draw while it naps, and that charging continues.
14. Radio-off current: measure the battery current with Wi-Fi off, in the reader and asleep, and compare with the 41 mA typical figure in the spec.
15. File Transfer on the device: upload an EPUB from a phone browser and from a computer, over Join Network and over Create Hotspot. Check the WebSocket upload, the page's progress, and that the session ends by itself 5 minutes after the last request.
16. No restart: end three File Transfer sessions in a row. The device must not restart. Read the "Wi-Fi session ended without a restart" log line each time and note the free and largest free heap. A falling number across sessions is a leak to chase.
17. Update end to end: install a published release from the Updates screen, then try an image with no board tag and an image for another board. Both must be refused.
18. Browser flasher: run the `Flasher site` workflow, open the page in Chrome, and recover a board with it.
19. Flash space: after the build, check the app slot size against the partition table (the spec says 81% used, about 1.2 MB left).
20. Registers: copy the `[PM1] ...` serial line printed once after boot (registers 0x04, 0x05, 0x06, 0x12, 0x48 to 0x4A) into the facts table in the SDK notes, and the `[PWR] power button released after N ms` lines for a click, a 3 s hold and a long hold past the chip's download hold.
21. Rollback: install an update whose first boot is made to crash (for example a test build that calls `abort()` at the start of `setup()`). The device must come back on the old firmware after the next reset, and a good update must stay.
22. Download mode recovery: the firmware turns off the PM1's single-click reset and its double-click power-off, so check how to get out of an accidental download mode. Hold the power button for 6 s, then try a click, a double click and another long hold, and note which brings the board back. Also read `BTN_CFG1` in the `[PM1]` line: it should show the long-press field at 4 s (0x18 set).
23. Long holds during a busy moment: hold the power button for 3 s during a page turn, during a book's first open (indexing) and during File Transfer. Sleep must win each time, and the `[PWR] ... released after N ms` line must show the real time. The chip's own download hold is 4 s, only 1 s after the sleep mark, so a main loop that stalls for a second could let a user reach it.
24. USB nap details: while sleeping on USB, confirm the screen keeps its page, the wake does not show the boot splash (the nap marks its restart as a power button wake), and charging continues.

## Controls

The default layout is turned 180 degrees from the factory one: the power button is at
the top and the side keys are on the right. You can change this at any time:

- **Settings > Display > Screen orientation**: power button on top or on the bottom. The
  screen turns 180 degrees and the two side keys trade places with it, so the key nearer
  the power button is always "up".
- **Settings > Controls > Reverse side keys**: trades the two keys once more, if they turn out
  to be wired the other way round.
- **In a book: menu > Flip screen** is the quick way to do the same thing as Screen
  orientation without leaving the page.

The choice is saved. `-DPAPERDIY_FLIPPED=0` makes the factory layout the default instead.
The screen turns while the device runs (no restart); the first flash checks that this works
on the panel. Which physical key is which is still to be confirmed on the device
(checklist item 3). Everything in this section is the intended behavior and none of it is
confirmed on a device yet. The host and simulator tests cover the logic; checklist items
5 to 8 confirm the power button, lock, LED and orientation parts on the hardware.

There are two states, on and off. Sleep is the same as off: power is cut, the panel keeps
the page that was showing (no sleep screen is drawn, so there are no sleep screen
settings), and a power click brings the last book back.

Power button:

| Input | Action |
|---|---|
| Click while off | Turns on and resumes the book (the board's own behavior). |
| Click while on | Lock on or off. A locked device ignores the side keys. |
| Hold about 3 s | Sleep now. |
| Locked for 3 min | Sleep. A running File Transfer or update delays it, but by 15 min at most from the lock. |
| Unlocked, no key for 15 min | Sleep (the usual auto-sleep setting, 15 min by default on this board). |

Side keys (the top key is the one nearer the power button):

| Key | Tap | Hold (about 0.65 s) | Long hold (about 1.65 s) |
|---|---|---|---|
| Top | up, left, previous page | back | main menu |
| Bottom | down, right, next page | select (in a book: the reader menu) | the screen's long-press action (in a book too: it waits the full 1.0 s after the 0.65 s hold, `src/activities/reader/ReaderTimings.h`) |

An action fires when the key is released, and how long it was held picks which one.
Waking from sleep is always unlocked.

The power button actions in Settings (short and double press) are hidden on this board,
because the button locks and sleeps. Holding both side keys for about 0.65 s still counts
as a power hold, kept from the first version as a spare sleep route; it is hidden while
locked. The screenshot shortcut (power and the bottom key together) is not available.

Who puts the device to sleep, and what holds it back:

| What | After | Blocked by | Cap on the block |
|---|---|---|---|
| Power button hold | 3 s | nothing (a hold always sleeps) | none |
| Lock timer (device locked) | 3 min | a running File Transfer, update, or other screen that asks to stay awake | the 3 minutes count from its end, and the device sleeps 15 min after the lock at the latest, blocked or not |
| Idle timer (device unlocked, no key) | 15 min by default (a setting) | File Transfer running, an update or download, the Wi-Fi list while it scans or connects, a book sync | a File Transfer or Calibre session ends by itself after 5 min with no request, after 30 min of one transfer, and after 1 hour in all |
| Both side keys held 0.65 s | at once | the lock (the combination is hidden while locked) | none (kept from the first version as a spare route) |

The upstream power-button short-press and double-click code in `src/main.cpp` never sees the PaperDIY power
button: the input layer hides it and turns it into a lock click or a hold (`HalGPIO::wasPowerClicked`). Those upstream
branches stay for the other boards.

Status LED (one red LED, on or off only):

- one flash for each accepted key press, and a short tick when a hold mark is crossed;
- on while the power button is held, with a dark notch at the 3 s mark;
- two flashes for a key pressed while locked.

The power button is wired only to the M5PM1 power chip. The firmware samples its held
level every 40 ms. The chip's own double-click power-off is turned off so two quick
clicks are two clicks. Its long-hold download mode is kept, but the firmware moves its
delay from the chip's 2 s default to the 4 s maximum, so the 3 s sleep hold ends first. The first
flash checklist measures this. Sleep itself takes a few seconds
after the 3 s mark (it saves the position and shuts things down; nothing is drawn), so let go
when the LED dips at the mark instead of waiting for anything to change on the screen.

## What differs from other boards

- No touch: navigation is button-only.
- The panel supply, charger status and power button are behind the PM1.
- M5Stack lists no RTC (not yet confirmed on the schematic), so the clock is set over
  the network and time-dependent features need a sync first.
- Small battery (140 mAh) against a typical draw of about 41 mA (peaks near 161 mA),
  per M5Stack's specs: keep Wi-Fi sessions short.

## Wi-Fi and battery

The battery is small, so the radio stays off unless you start a sync.

- **Nothing connects in the background.** The `paperdiy` envs set
  `CROSSPOINT_NO_BACKGROUND_NETWORK`, which turns off the join CrossPoint can do on the
  way into sleep (plugin delivery, queued reading-position sync). Wi-Fi comes on only when
  you open File Transfer, the OPDS browser, Calibre Wireless, the update screen or a
  similar screen.
- **File Transfer closes itself.** It shows the address (and a QR code) and turns Wi-Fi off
  after 5 minutes with no activity. Any request to the device, and any upload in progress,
  keeps it open. The browser page also pings the device while a batch of uploads is
  being prepared or sent, so a long EPUB conversion in the browser does not end the session.
  An open tab with nothing running sends nothing, so it never keeps Wi-Fi on.
  Change the limit with `-DCROSSPOINT_SYNC_IDLE_MS=<milliseconds>`; 0 turns it off.
- **A low battery asks first.** Below 20% on battery power (not on USB), every way into Wi-Fi asks
  "Battery is low" with Cancel first, and the owner may go on: File Transfer (Home), Settings > Connectivity >
  Wi-Fi Networks, Check for Updates, the OPDS catalog, KOReader sync and sign-in, clock sync, font download,
  Calibre Connect and the loan time sync in a book. They share `Activity::startWifiSelectionForResult`
  (`src/activities/Activity.cpp`). This is the same 20% line that blocks a firmware update, and it applies to
  every board built from this fork. Create Hotspot is covered by the File Transfer question.
- **The hotspot is protected.** Create Hotspot used to be an open network. It is now WPA2 with a password made
  fresh for each session and shown on the screen next to the network name, and the Wi-Fi QR code carries it, so
  joining is still one scan (`src/network/HotspotCredentials.h`). The device web page can change Wi-Fi and sync
  passwords over plain HTTP, so an open network would have let anyone in range read them.
- **Other web sites cannot use the device.** A page open in your phone's browser can try three things: read
  the device's answers (upstream CrossPoint allows this to every site; the PaperDIY turns it off,
  `CROSSPOINT_NO_CROSS_ORIGIN`, `src/network/CorsPolicy.h`), send it a form post or a WebSocket upload, or
  reach it under the page's own name (DNS rebinding). The server refuses the last two by checking the Host,
  Origin and Sec-Fetch-Site headers that the browser adds and a page cannot change
  (`src/network/RequestOriginPolicy.h`, `test/web_origin_e2e.py`). The device's own pages, WebDAV clients and
  curl are not affected; a web app from another site that used the upstream API will not work. A page served
  from another device's address on the same LAN looks like a device page to the WebSocket check; that is not
  covered.
- **The Bluetooth page turner is off until you turn it on.** It is not Wi-Fi, but it is a radio too. A fresh
  settings file has it off (`lib/BlePageTurner`, `Config::enabled`). Only that module can start the Bluetooth stack
  (`test/test_radio_policy_guard.py` checks it), it stops looking for a remote after 30 s with no connection,
  and sleep stops it first (`bleturner::beforeSleep` in `src/main.cpp`). Turn it on in Settings > Bluetooth Page Turner.
- **Join Network is the default**, so the device uses your home Wi-Fi. Create Hotspot is the
  other choice on the same screen.
- The OPDS browser has no timer of its own. It only blocks auto-sleep while it is loading or
  downloading; a settled list goes to sleep after the normal auto-sleep time (15 minutes by
  default on this board), which turns the radio off.
- **The device does not restart after a session.** When a session ends the firmware turns
  the radio off and carries on; upstream CrossPoint restarts here to defragment memory on its
  smaller boards. The PaperDIY has 8 MB of PSRAM, but whether the internal heap stays healthy
  over many sessions is UNSOURCED until the first flash (checklist item 16). The only restart
  left is after an installed update.

## Typing and setup from a phone

The PaperDIY has two side keys and no touch, and the on-screen keyboard needs Left and Right keys, so you
cannot type on the device (`src/util/TextEntryCapability.h`). Anything that needs text is done on the device's
own web page, from a phone or a computer:

1. Open File Transfer > Create Hotspot. The screen shows the network name, its password and a QR code that
   joins it, then the page address and a QR code for that.
2. Join the network from your phone (scan the first QR code), then open the page (scan the second).
3. The Settings page has Wi-Fi Networks (add your home Wi-Fi and its password), OPDS Servers, CrossPoint Sync
   (the KOReader sync server, user name and password), and every other setting, including Key flash and
   Screen orientation. Passwords are never sent back to the page. The Files page renames, moves and deletes files.

If you pick a secured Wi-Fi network on the device, it offers to start the hotspot so you can add the password
from your phone; save the network there, end the session, and open the screen you wanted again. The pages
fit a phone (checked at 360 and 390 px wide) and a computer (`test/web_layout_e2e.py`). There is no keyboard
route on the device for other text, such as a new OPDS server name or a search: use the page.

## Getting books onto the device

1. **SD card:** copy files to `/books`.
2. **File Transfer web page:** open the address shown on the screen and drop files on the
   page. It uploads one file at a time with progress, and lists every file with its state (waiting,
   sending, saved, or failed with the reason). A file that takes longer than 30 s plus its size at
   4 KB/s is stopped as a timeout. The page treats a timeout like a lost connection: the files after it in the
   batch are marked failed too, and every failed file can be retried. The device ends a transfer
   that has kept Wi-Fi on for 30 minutes (`src/network/SyncSession.h`), so a stuck client cannot
   hold the radio on.
3. **OPDS:** File Transfer > OPDS Browser, for Calibre-Web, Komga, Kavita and similar servers.

## Updates

- OTA checks our fork's GitHub Releases (`NewFogy/crosspoint-reader`, set per env by
  `CROSSPOINT_RELEASE_REPO` in `platformio.ini`) and installs the asset named
  `crosspoint-<version>-paperdiy.bin`. It refuses an image built for another board and an
  image with no board tag; the board tag comes from the build flag
  (`src/network/FirmwareBoardTag.cpp`, tested in `test/firmware_board_tag`). It also hashes the
  download while it writes, and refuses the image before it can boot when the size or the SHA-256
  differs from the release (GitHub's `digest` field for the asset), or when the release lists no
  digest (`src/network/ImageIntegrity.h`). Each install logs the release tag, the asset host (never
  a path or token), both sizes and both hashes. The SD card update has no release to compare with
  and keeps the checks the image carries itself.
- **What the checks protect against.** Downloads use TLS without certificate checks (`setInsecure()`, as in
  upstream CrossPoint; the owner kept it on purpose, 2026-12-12). So a hostile network could pose as the server.
  The board tag, the size check and the SHA-256 check catch a wrong board, a damaged or cut-off download and a
  mixed-up file. They do not stop an attacker who controls the network, because that attacker can serve a fake
  image with a matching hash. Signed images are a later step if you want them.
- **Rollback.** The ESP32-S3 Arduino core is built with the bootloader's app rollback on
  (`framework-arduinoespressif32-libs/esp32s3/sdkconfig`, `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE=y`), but
  the core marks a new image good at the very start of boot. The PaperDIY builds delay that mark until the
  end of `setup()` (`src/util/BootConfirm.h`, `src/main.cpp`), so an image that crashes before it shows its
  first screen goes back to the old one at the next reset. A crash after that point is not caught. That the
  bootloader on the board really reverts is UNSOURCED until the first flash (checklist item 21).
- An install is refused below 20% battery unless USB power is connected
  (`src/network/UpdatePolicy.h`).
- **Browser flasher** for a first install or recovery: on each release the
  `Flasher site` workflow publishes a page to GitHub Pages that writes the full factory image over
  USB with Chrome or Edge. Pages must be enabled for the repository with GitHub Actions as its
  source. `scripts/flasher/build_site.py` refuses anything that is not a full factory image,
  because an app-only image written at offset 0 would leave the board unbootable.

## Desktop simulator and screenshot tests

CI checks out the simulator at one exact commit (`ref:` in `.github/workflows/quality.yml`), and every GitHub
Action is pinned to a commit hash with its release tag in a comment (`test/test_workflow_pins.py`). A tag can be
moved by its owner; a hash cannot. After you change the simulator, push it, then put its new commit in that
`ref:`. To update an Action, look up the commit of its new tag and change the hash and the comment together.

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
when held; the simulator exposes those four logical buttons directly, plus `P` for the
power button (see Controls).

## Tests and checks

```sh
# SDK board code (see freeink-sdk/docs/m5stack-paperdiy-support.md)
python3 freeink-sdk/libs/hardware/BoardConfig/test/host/run_paperdiy_boot.py
sh freeink-sdk/libs/hardware/InputManager/test/host/run_paperdiy.sh
sh freeink-sdk/libs/hardware/BoardPaperDIY/test/host/run_config.sh
sh freeink-sdk/libs/hardware/InputManager/test/host/run_press_timeline.sh
sh freeink-sdk/libs/hardware/InputManager/test/host/run_power_button_tracker.sh

# repository guards and the screenshot harness
python3 -m unittest discover -s test/quality_guards -p 'test_*.py'
python3 -m unittest discover -s test/visual/paperdiy -p 'test_*.py'
python3 -m unittest discover -s test/flasher -p 'test_*.py'
python3 test/test_remote_button_input.py
python3 test/test_paperdiy_build_policy.py
python3 test/test_paperdiy_controls_wiring.py
node --test test/files_page_keepalive.test.js

# host tests for the update, network and session rules (ctest, from test/)
ctest --test-dir build/test -R "ReleaseSource|NetworkPolicy|UpdatePolicy|BatteryPolicy|SyncSession|SyncStartPolicy|PaperDiyControls|ImageIntegrity|ReleaseVersion|UpdateLog|HotspotCredentials|UsbWake|ReaderTimings|StatusLed|ProtectedPaths|CorsPolicy|RequestOrigin"

# screenshots and the idle timeout end to end (need the simulator builds)
python3 test/visual/paperdiy/run_visual.py
pio run -e simulator_paperdiy_idle && python3 test/sync_session_e2e.py
python3 test/paperdiy_controls_e2e.py && python3 test/low_battery_sync_e2e.py
python3 test/paperdiy_orientation_e2e.py && python3 test/web_settings_e2e.py && python3 test/ws_upload_e2e.py
python3 test/web_origin_e2e.py
pip install playwright && playwright install chromium && python3 test/web_layout_e2e.py
```

Three upstream functions carry a `complexity-allow: <reason>` marker: the reader's menu switch
(`onReaderMenuConfirm`), its More panel switch (`activateMoreRow`) and the main `loop()`. They were already
over the complexity limit before this fork, and the PaperDIY adds one `case` (Flip screen) to the two switches
and its controls hook to the loop. The owner approved the override for exactly these, so the fork's changes to
upstream files stay small and easy to rebase. Every other function stays under the gate.

Local checks run through pre-commit:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements-quality.txt
.venv/bin/pre-commit install --hook-type pre-commit --hook-type commit-msg
```

They cover the commit message format, tool-attribution scanning, formatting and
complexity limits.

What each check covers, and what it does not:

- **clang-tidy** runs on the code the host tests build (the pure logic headers and their tests). Code that only
  builds for the device or the simulator is not analysed; the run prints how many changed files that was. That code
  is covered by the compiler's warnings in the real firmware build, the simulator end-to-end tests and the guard tests.
- **Complexity** is a ratchet: a function over the limit may not get worse, and a new one may not start over it. Three
  upstream functions carry an approved override (above).
- **Sources** (`scripts/quality/check_sources.py`): every hardware constant names a source or says UNSOURCED.
- **Commit messages** get the strict form in history (no merge exemption, `#` lines count as content).
- The SDK and simulator copies of the quality scripts are made by `scripts/quality/sync_quality_tools.py`. CI adds sanitizer builds of the host tests and clang-tidy
(`.github/workflows/quality.yml`).
