"""Layout check of the device's web pages in a real browser, from a phone to a desktop width.

    export CROSSPOINT_SIM_DIR=/path/to/crosspoint-simulator
    pio run -e simulator_paperdiy_idle
    pip install playwright && playwright install chromium
    python3 test/web_layout_e2e.py          # screenshots go to $WEB_LAYOUT_ARTIFACTS if it is set

The firmware runs in the simulator and serves its own pages, so what is checked is what the device
sends. For each page at each size: nothing makes the page scroll sideways, nothing sticks out past the
screen (except inside a box that scrolls on purpose), every button and input is at least 40 px tall on the
phone sizes, and nothing is loaded from another host (the device may have no internet in hotspot mode).
Skipped when Playwright or the simulator binary is missing.
"""

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import web_settings_e2e  # noqa: E402
from sim_required import skip_unless_built  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sync_playwright = None

PAGES = ["/", "/files", "/settings", "/fonts", "/plugins", "/plugins-run"]
# (width, height): two phones, a tablet, a laptop.
SIZES = [(360, 740), (390, 844), (768, 1024), (1280, 800)]
PHONE_MAX_WIDTH = 500
MIN_TAP_HEIGHT_PX = 40  # a fingertip target; Apple and Material both ask for about 44 to 48

MEASURE = """
() => {
  const width = window.innerWidth;
  const scrollsOnPurpose = (el) => {
    for (let node = el.parentElement; node; node = node.parentElement) {
      const overflowX = getComputedStyle(node).overflowX;
      if (overflowX === 'auto' || overflowX === 'scroll') return true;
    }
    return false;
  };
  const visible = (el) => {
    const box = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  };
  const label = (el) => `${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}${el.className && el.className.baseVal === undefined ? '.' + String(el.className).split(' ')[0] : ''}`;
  const wide = [];
  const small = [];
  for (const el of document.body.querySelectorAll('*')) {
    if (!visible(el)) continue;
    const box = el.getBoundingClientRect();
    if (box.right > width + 1 && !scrollsOnPurpose(el)) wide.push(`${label(el)} right=${Math.round(box.right)}`);
    if (el.matches('button, select, input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file])')
        && box.height < __MIN__) {
      small.push(`${label(el)} height=${Math.round(box.height)}`);
    }
  }
  return {
    scrollWidth: document.documentElement.scrollWidth,
    innerWidth: width,
    wide: wide.slice(0, 8),
    small: small.slice(0, 8),
  };
}
""".replace("__MIN__", str(MIN_TAP_HEIGHT_PX))


@unittest.skipUnless(sync_playwright, "pip install playwright && playwright install chromium")
@skip_unless_built(web_settings_e2e.binary_path(), "build env:simulator_paperdiy_idle first")
class WebLayoutE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.device = web_settings_e2e.Device()
        if not cls.device.wait_until_serving():
            cls.device.close()
            raise AssertionError("the web server did not come up")
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()
        cls.base = f"http://127.0.0.1:{web_settings_e2e.PORT}"
        cls.artifacts = Path(os.environ["WEB_LAYOUT_ARTIFACTS"]) if os.environ.get("WEB_LAYOUT_ARTIFACTS") else None
        if cls.artifacts:
            cls.artifacts.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        cls.device.close()

    def open(self, route, width, height):
        context = self.browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        page = context.new_page()
        outside = []
        page.on("request", lambda r: outside.append(r.url) if not r.url.startswith((self.base, "data:", "blob:")) else None)
        page.goto(self.base + route, wait_until="load")
        page.wait_for_timeout(600)  # the pages fill their lists after load
        return context, page, outside

    def test_every_page_fits_every_screen(self):
        problems = []
        for route in PAGES:
            for width, height in SIZES:
                context, page, outside = self.open(route, width, height)
                try:
                    measured = page.evaluate(MEASURE)
                    name = f"{route.strip('/') or 'home'}-{width}x{height}"
                    if self.artifacts:
                        page.screenshot(path=str(self.artifacts / f"{name}.png"), full_page=True)
                    if measured["scrollWidth"] > measured["innerWidth"]:
                        problems.append(f"{name}: scrolls sideways ({measured['scrollWidth']} > {measured['innerWidth']})")
                    if measured["wide"]:
                        problems.append(f"{name}: sticks out: {measured['wide']}")
                    if width <= PHONE_MAX_WIDTH and measured["small"]:
                        problems.append(f"{name}: too small to tap: {measured['small']}")
                    if outside:
                        problems.append(f"{name}: loads from outside the device: {outside[:3]}")
                finally:
                    context.close()
        self.assertEqual(problems, [], "\n" + "\n".join(problems))


if __name__ == "__main__":
    unittest.main()
