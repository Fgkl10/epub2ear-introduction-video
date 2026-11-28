"""Record a Playwright page as a sharp 1920x1080 clip.

Playwright's own recordVideo is low bitrate, so this takes JPEG screenshots in a loop while the scene runs and
turns them into a constant-frame-rate MP4 with ffmpeg. A fake cursor is drawn because headless pages have none.
"""
from __future__ import annotations

import asyncio
import base64
import shutil
import subprocess
import time
from contextlib import asynccontextmanager
from pathlib import Path

from playwright.async_api import Page

CURSOR_JS = """
(() => {
  if (document.getElementById('__cursor')) return;
  const c = document.createElement('div');
  c.id = '__cursor';
  c.style.cssText = 'position:fixed;left:-50px;top:-50px;width:22px;height:22px;z-index:2147483647;pointer-events:none;'
    + 'background:url("data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 22 22%22>'
    + '<path d=%22M2 1 L2 18 L6.5 13.8 L9.6 20.5 L12.4 19.2 L9.4 12.7 L15.5 12.7 Z%22 fill=%22black%22 stroke=%22white%22 stroke-width=%221.4%22/></svg>") no-repeat;';
  document.documentElement.appendChild(c);
  addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', () => c.style.transform = 'scale(.85)', true);
  addEventListener('mouseup', () => c.style.transform = '', true);
})();
"""

# Anything that would show a pairing token or a real network address.
# The address is a bare text node in each #addrs button, so it is hidden by colour and the adapter name put back.
BLUR_CSS = ("#qr svg, #url, #addrin, .__blur { filter: blur(9px) !important; }"
            " #addrs .addr { color: transparent !important; text-shadow: 0 0 10px rgba(0,0,0,.6); }"
            " #addrs .addr .muted { color: #555 !important; text-shadow: none; }")


class Cursor:
    def __init__(self, page: Page):
        self.page, self.x, self.y = page, 960 / 1.25, 700 / 1.25

    async def move(self, x: float, y: float, steps: int = 28) -> None:
        for i in range(1, steps + 1):
            f = i / steps
            f = f * f * (3 - 2 * f)  # ease in-out
            await self.page.mouse.move(self.x + (x - self.x) * f, self.y + (y - self.y) * f)
            await asyncio.sleep(0.012)
        self.x, self.y = x, y

    async def to(self, selector: str) -> None:
        loc = self.page.locator(selector).first
        await loc.scroll_into_view_if_needed()
        box = await loc.bounding_box()
        await self.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

    async def click(self, selector: str, pause: float = 0.25) -> None:
        await self.to(selector)
        await asyncio.sleep(pause)
        await self.page.mouse.down()
        await asyncio.sleep(0.08)
        await self.page.mouse.up()


@asynccontextmanager
async def record(page: Page, out: Path, fps: int = 30):
    """Screenshot `page` until the block ends, then write `out` (an .mp4). Yields a dict for event marks."""
    frames_dir = out.with_suffix(".frames")
    shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True)
    stamps: list[float] = []
    marks: dict[str, float] = {}
    t0 = time.perf_counter()
    # Chrome's screencast sends a frame on every repaint, which is far faster than page.screenshot.
    cdp = await page.context.new_cdp_session(page)

    def on_frame(ev):
        stamps.append(time.perf_counter() - t0)
        (frames_dir / f"{len(stamps) - 1:05d}.jpg").write_bytes(base64.b64decode(ev["data"]))
        asyncio.ensure_future(cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]}))

    cdp.on("Page.screencastFrame", on_frame)
    await cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "maxWidth": 1920, "maxHeight": 1080,
                                            "everyNthFrame": 1})
    # a still page sends no frames, so nudge one out at the start
    await page.evaluate("document.documentElement.style.outline='0px solid transparent'")
    await asyncio.sleep(0.15)
    marks["__t0"] = t0
    try:
        yield marks
    finally:
        await asyncio.sleep(0.05)
        await cdp.send("Page.stopScreencast")
        await cdp.detach()
        end = time.perf_counter() - t0
        if not stamps:
            raise RuntimeError(f"{out.name}: the screencast sent no frames")
        lines = []
        for i, t in enumerate(stamps):
            nxt = stamps[i + 1] if i + 1 < len(stamps) else end
            lines += [f"file '{i:05d}.jpg'", f"duration {max(nxt - t, 0.001):.4f}"]
        lines.append(f"file '{len(stamps) - 1:05d}.jpg'")
        (frames_dir / "list.txt").write_text("\n".join(lines), encoding="utf-8")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt",
                        "-vf", f"fps={fps},scale=1920:1080:flags=lanczos,format=yuv420p", "-c:v", "libx264",
                        "-crf", "16", "-preset", "medium", str(out.resolve())], cwd=frames_dir, check=True)
        # event times relative to the clip start, for placing sounds later
        out.with_suffix(".marks").write_text(
            "\n".join(f"{k}\t{v - t0:.3f}" for k, v in marks.items() if k != "__t0"), encoding="utf-8")
        shutil.rmtree(frames_dir, ignore_errors=True)
        print(f"  {out.name}: {end:.1f} s, {len(stamps)} frames ({len(stamps) / max(end, 0.01):.0f} fps)")


async def slow_scroll(page: Page, px: float, seconds: float) -> None:
    """Scroll the window smoothly by `px` over `seconds` (wheel steps look choppy on video)."""
    await page.evaluate("""([px, ms]) => new Promise(done => {
      const y0 = scrollY, t0 = performance.now();
      const step = (t) => { const f = Math.min(1, (t - t0) / ms), e = f * f * (3 - 2 * f);
        scrollTo(0, y0 + px * e); f < 1 ? requestAnimationFrame(step) : done(); };
      requestAnimationFrame(step); })""", [px, seconds * 1000])


def mark(marks: dict, name: str) -> None:
    marks[name] = time.perf_counter()
