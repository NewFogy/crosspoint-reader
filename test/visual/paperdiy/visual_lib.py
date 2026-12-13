"""Helpers for the PaperDIY screenshot tests: a deterministic test book, a
simulator session runner, and image comparison with a readable diff."""

import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

from PIL import Image, ImageChops

PARAGRAPHS = [
    "The morning train left the harbour town slowly, and the passengers watched the grey water fall away behind them.",
    "Mara kept her notebook closed on her knee. She had promised herself she would not write until the first bridge, "
    "and the first bridge was still an hour away.",
    "Across the aisle a man in a green coat was sorting seeds into paper envelopes, labelling each one in careful "
    "block letters.",
    "When the conductor passed, he stopped and looked at the envelopes for a long moment, then said nothing and "
    "punched the tickets.",
    "By noon the fields had turned from wet black to pale gold, and the light came in flat and bright across the seats.",
]
BOOK_FILE = "morning-train.epub"


def build_epub(path):
    """Write the same book byte for byte every time (fixed timestamps)."""

    def chapter(number):
        body = "".join(f"<p>{p}</p>\n" for p in PARAGRAPHS * 4)
        return (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml"><head>'
            f"<title>Chapter {number}</title></head><body><h1>Chapter {number}</h1>\n{body}</body></html>"
        )

    with zipfile.ZipFile(path, "w") as archive:

        def add(name, data, method=zipfile.ZIP_DEFLATED):
            info = zipfile.ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = method
            archive.writestr(info, data)

        add("mimetype", "application/epub+zip", zipfile.ZIP_STORED)
        add(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
            "</rootfiles></container>",
        )
        items = "".join(
            f'<item id="c{n}" href="c{n}.xhtml" media-type="application/xhtml+xml"/>' for n in (1, 2, 3)
        )
        spine = "".join(f'<itemref idref="c{n}"/>' for n in (1, 2, 3))
        add(
            "OEBPS/content.opf",
            '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
            'unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<dc:identifier id=\"id\">visual-test-book</dc:identifier><dc:title>The Morning Train</dc:title>"
            "<dc:creator>Test Author</dc:creator><dc:language>en</dc:language></metadata><manifest>"
            '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
            f"{items}</manifest><spine>{spine}</spine></package>",
        )
        links = "".join(f'<li><a href="c{n}.xhtml">Chapter {n}</a></li>' for n in (1, 2, 3))
        add(
            "OEBPS/nav.xhtml",
            '<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml" '
            'xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body>'
            f'<nav epub:type="toc"><ol>{links}</ol></nav></body></html>',
        )
        for n in (1, 2, 3):
            add(f"OEBPS/c{n}.xhtml", chapter(n))


# Each session is a list of steps. A step is ("wait", pattern), ("key", name) or
# ("shot", name). Waiting on the screen text or an activity name keeps the
# scripts independent of how fast the host is.
READER_SESSION = [
    ("wait", "Entering activity: Home"),
    ("shot", "01-home"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*books"),
    ("shot", "02-files"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*morning-train"),
    ("shot", "03-books"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*notebook"),
    ("shot", "04-page-1"),
    ("key", "DOWN"),
    ("wait", "SCREEN:.*2/4"),
    ("shot", "05-page-2"),
]
SETTINGS_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("shot", "06-home-settings-selected"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Connectivity"),
    ("shot", "07-settings"),
]
# Home -> File Transfer -> Create Hotspot: the server screen with its address and idle note.
TRANSFER_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "Entering activity: NetworkModeSelection"),
    ("shot", "08-transfer-mode-choice"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Wi-Fi turns off"),
    ("shot", "09-transfer-running"),
]
# Home -> File Transfer on a low battery without USB power: the question before it starts.
LOW_BATTERY_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Battery is low"),
    ("shot", "10-low-battery-popup"),
]
# Open the book and its menu: the quick Flip screen row sits in it on the PaperDIY.
MENU_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*books"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*morning-train"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*notebook"),
    ("key", "ENTER"),
    ("wait", "Entering activity: EpubReaderMenu"),
    ("shot", "11-reader-menu"),
]
# Settings > Display: the Screen orientation row.
DISPLAY_SETTINGS_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Connectivity"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Screen orientation"),
    ("shot", "12-display-settings"),
]
# Settings > Controls: Reverse side keys and Key flash.
CONTROLS_SETTINGS_SESSION = [
    ("wait", "Entering activity: Home"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Connectivity"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "DOWN"),
    ("key", "ENTER"),
    ("wait", "SCREEN:.*Reverse side keys"),
    ("shot", "13-controls-settings"),
]
SESSIONS = {
    "reader": READER_SESSION,
    "settings": SETTINGS_SESSION,
    "transfer": TRANSFER_SESSION,
    "lowbattery": LOW_BATTERY_SESSION,
    "menu": MENU_SESSION,
    "displaysettings": DISPLAY_SETTINGS_SESSION,
    "controlssettings": CONTROLS_SETTINGS_SESSION,
}
# Extra simulator environment for the sessions that need a particular device state.
SESSION_ENV = {"lowbattery": {"CROSSPOINT_SIM_BATTERY": "15", "CROSSPOINT_SIM_USB": "0"}}
HTTP_PORT = 18095  # the simulator's web server; away from 8080, which other tools use
SETTLE_MS = 350  # let the renderer finish before a screenshot or the next key


def compile_script(steps, out_dir):
    """Turn steps into CROSSPOINT_SIM_INPUT_SCRIPT text. Times restart after each wait."""
    parts = []
    offset = 0
    for kind, value in steps:
        if kind == "wait":
            parts.append(f"{offset}:WAIT:{value}")
            offset = SETTLE_MS
        elif kind == "key":
            parts.append(f"{offset}:{value}")
            offset += SETTLE_MS
        elif kind == "shot":
            parts.append(f"{offset}:SHOT:{Path(out_dir) / (value + '.bmp')}")
            offset += SETTLE_MS
        else:
            raise ValueError(f"unknown step kind: {kind}")
    parts.append(f"{offset}:QUIT")
    return ";".join(parts)


def shots_in(steps):
    return [value for kind, value in steps if kind == "shot"]


def run_session(binary, steps, out_dir, timeout=180, extra_env=None):
    """Run one simulator process on a fresh SD folder and return the screenshot paths."""
    # The simulator runs in a temporary folder, so relative paths must be fixed first.
    out_dir = Path(out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    binary = Path(binary).resolve()
    with tempfile.TemporaryDirectory(prefix="paperdiy-sd-") as sd:
        books = Path(sd) / "books"
        books.mkdir()
        build_epub(books / BOOK_FILE)
        env = dict(
            os.environ,
            SDL_VIDEODRIVER="dummy",
            CROSSPOINT_SIM_SD=sd,
            CROSSPOINT_SIM_HTTP_PORT=str(HTTP_PORT),
            CROSSPOINT_SIM_SCREEN_TEXT="1",
            CROSSPOINT_SIM_RANDOM_SEED="1",  # the hotspot password is on one of the screens
            CROSSPOINT_SIM_INPUT_SCRIPT=compile_script(steps, out_dir),
        )
        env.update(extra_env or {})
        result = subprocess.run(
            [str(binary)], cwd=sd, env=env, capture_output=True, text=True, timeout=timeout, check=False
        )
    log = out_dir / "simulator.log"
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"simulator exited with {result.returncode}; see {log}")
    shots = [out_dir / f"{name}.bmp" for name in shots_in(steps)]
    missing = [s.name for s in shots if not s.is_file()]
    if missing:
        raise RuntimeError(f"missing screenshots {missing}; see {log}")
    return shots


def load_rgb(path):
    with Image.open(path) as image:
        return image.convert("RGB")


def compare(actual, golden, max_diff_pixels=0):
    """Return (ok, message, diff_image). diff_image is None when the sizes match and nothing differs."""
    if actual.size != golden.size:
        return False, f"size {actual.size} differs from golden {golden.size}", None
    # Compare every channel: converting to luma first would round a one-level
    # change in a single channel down to nothing.
    red, green, blue = ImageChops.difference(actual, golden).split()
    difference = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    differing = sum(1 for value in difference.getdata() if value)
    if differing <= max_diff_pixels:
        return True, f"{differing} differing pixels", None
    # Mark differing pixels in red over a faded copy of the golden image.
    faded = Image.blend(golden, Image.new("RGB", golden.size, "white"), 0.6)
    mask = difference.point(lambda v: 255 if v else 0)
    marked = Image.composite(Image.new("RGB", golden.size, (255, 0, 0)), faded, mask)
    return False, f"{differing} differing pixels (allowed {max_diff_pixels})", marked
