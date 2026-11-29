"""Record the PC-side screen captures (R02-R08 PC half, R12-R14, the Mermaid page) with a headless browser.

The epub2ear server must already be running with EBOOK_AUDIO_DATA=video/build/data (see README). Scenes run in
order and build on each other's state, but any one can be re-run with --only, e.g. --only R06,R12.

    video\\.venv\\Scripts\\python video\\capture_web.py                 # all web scenes
    video\\.venv\\Scripts\\python video\\capture_web.py --only R05b     # after editing the book in Sigil
    video\\.venv\\Scripts\\python video\\capture_web.py --lang zh       # the Bilibili cut: 简体中文 page, 《呐喊》

A cleaned book waits on the Convert tab ("Ready to convert"), where its Review button is (D-049).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import urllib.request

from playwright.async_api import Page, async_playwright

from env import BOOK, BUILD, CAPS, CAPS_ZH, PORT
from recorder import BLUR_CSS, CURSOR_JS, Cursor, mark, record, slow_scroll

BASE = f"http://localhost:{PORT}"
API = f"{BASE}/api/v1"
# Per language: the page's language, the demo book, its voice, the chapter shown and converted, where clips go.
LANGS = {
    "en": dict(ui="en", locale="en-US", caps=CAPS, book=BOOK, match="prince", title="prince", voice_lang="en", voice="af_heart",
               chapter="Mercenar", edit="the-prince"),  # chapter XII, the one with the most endnote markers
    "zh": dict(ui="zh-Hans", locale="zh-CN", caps=CAPS_ZH, book=BUILD / "book_zh" / "nahan.epub", match="nahan", title="呐喊",
               voice_lang="zh", voice="zm_010", chapter="孔乙己", edit="nahan"),
}
L = LANGS["en"]
EDIT_DIR = BUILD / "edit"
NOTES_CSS = ('a[epub\\:type~="noteref"], a[href*="endnotes"] { outline: 3px solid #e0322b; outline-offset: 2px;'
             ' background: rgba(224,50,43,.12); }  body { max-width: 760px; margin: 40px auto; font-size: 22px; }')


def api(path: str, method: str = "GET"):
    with urllib.request.urlopen(urllib.request.Request(API + path, method=method)) as r:
        return json.loads(r.read() or b"null")


def the_draft() -> dict | None:
    drafts = [d for d in api("/drafts") if L["match"] in d["file"].lower()]
    return drafts[0] if drafts else None


async def wait_api(check, timeout: float = 600, every: float = 0.5):
    for _ in range(int(timeout / every)):
        v = check()
        if v:
            return v
        await asyncio.sleep(every)
    raise TimeoutError("server state never reached")


async def page_setup(page: Page) -> None:
    await page.add_init_script(f"""
      document.addEventListener('DOMContentLoaded', () => {{
        const s = document.createElement('style'); s.textContent = {json.dumps(BLUR_CSS)};
        document.head.appendChild(s);
        {CURSOR_JS}
      }});
      try {{ localStorage.setItem('ebookAudioLang', '{L["ui"]}'); localStorage.setItem('ebookAudioVoiceLang', '{L["voice_lang"]}');
            localStorage.setItem('ebookAudioVoices', JSON.stringify({{{L["voice_lang"]}: '{L["voice"]}'}})); }} catch (e) {{}}
    """)
    page.on("dialog", lambda d: asyncio.ensure_future(d.accept()))


async def home(page: Page, tab: str) -> None:
    await page.goto(f"{BASE}/#{tab}")
    await page.wait_for_selector("#qr svg")
    await page.wait_for_timeout(600)


async def open_review(page: Page, cur: Cursor) -> None:
    # the Review button is on the Convert tab: under "Ready to convert", or "Converting & converted" once approved
    await home(page, "convert")
    button = f'[data-review="{the_draft()["id"]}"]'
    await page.wait_for_selector(button)
    await page.wait_for_timeout(800)  # the lists re-render once after loading; a click measured before that misses
    await cur.click(button)
    try:
        await page.wait_for_selector("#rvchapters div", timeout=5000)
    except Exception:
        await page.click(button)
        await page.wait_for_selector("#rvchapters div")
    await page.wait_for_timeout(500)


async def demo_chapter(page: Page) -> str:
    return f'#rvchapters div:has-text("{L["chapter"]}")'


# ---------------------------------------------------------------- scenes
async def r02(page: Page, cur: Cursor):
    """Clean tab: pick The Prince, press Clean, wait for the review state."""
    if the_draft():
        raise SystemExit("A draft of the book already exists; discard it on the page (or delete video/build/data) first.")
    await home(page, "clean")
    async with record(page, L["caps"] / "R02.mp4"):
        await page.wait_for_timeout(800)
        await cur.click("#file")
        await page.set_input_files("#file", str(L["book"]))
        await page.wait_for_timeout(700)
        await cur.click("#go")
        await wait_api(lambda: (d := the_draft()) and d["status"] == "review")
        await page.wait_for_timeout(1500)
        await cur.click('a[data-tab="convert"]')  # the cleaned book waits there, with a count on the tab
        await page.wait_for_timeout(2500)


async def r04(page: Page, cur: Cursor):
    """Review page: the report, the "check by hand" list, one chapter opened."""
    await home(page, "convert")
    async with record(page, L["caps"] / "R04.mp4"):
        await page.wait_for_timeout(600)
        await cur.click(f'[data-review="{the_draft()["id"]}"]')
        await page.wait_for_selector("#rvchapters div")
        await page.wait_for_timeout(1500)
        await slow_scroll(page, 700, 1.6)
        await cur.click(await demo_chapter(page))
        await page.wait_for_timeout(800)
        await page.locator("#rvtext").scroll_into_view_if_needed()
        await page.wait_for_timeout(3000)


async def r03(page: Page, cur: Cursor):
    """Before / after: the original chapter with its note markers boxed, then the cleaned text."""
    src = BUILD / "book" / "unz" / "epub" / "text" / "chapter-12.xhtml"
    if not src.exists():
        raise SystemExit(f"Unzip the book first: {src} is missing (see README).")
    await page.goto(src.as_uri())
    await page.add_style_tag(content=NOTES_CSS)
    await page.wait_for_timeout(500)
    async with record(page, CAPS / "R03a.mp4"):
        await slow_scroll(page, 700, 7.5)
    await open_review(page, cur)
    await page.locator(await demo_chapter(page)).click()
    await page.wait_for_timeout(800)
    await page.locator("#rvtext").scroll_into_view_if_needed()
    await page.add_style_tag(content="#rvtext { font-size: 22px; max-width: 760px; margin: 0 auto; }")
    async with record(page, CAPS / "R03b.mp4"):
        await slow_scroll(page, 700, 7.5)


async def r05a(page: Page, cur: Cursor):
    """Download the cleaned .std.epub (the Sigil part is recorded separately)."""
    await open_review(page, cur)
    EDIT_DIR.mkdir(parents=True, exist_ok=True)
    async with record(page, L["caps"] / "R05a.mp4"):
        await page.wait_for_timeout(600)
        async with page.expect_download() as dl:
            await cur.click("#rvdownload button")
        await (await dl.value).save_as(EDIT_DIR / f"{L['edit']}.std.epub")
        await page.wait_for_timeout(1200)


async def r05b(page: Page, cur: Cursor):
    """Upload the edited book; the page reloads the review with the edit in it."""
    edited = EDIT_DIR / f"{L['edit']}.edited.std.epub"
    if not edited.exists():
        raise SystemExit(f"{edited} is missing: run edit_sigil.py first.")
    await open_review(page, cur)
    async with record(page, L["caps"] / "R05b.mp4"):
        await page.wait_for_timeout(600)
        async with page.expect_file_chooser() as fc:
            await cur.click("#rvupload")
        await (await fc.value).set_files(str(edited))
        await page.wait_for_timeout(1500)
        await page.mouse.wheel(0, 200)
        await page.wait_for_timeout(2500)


async def r06(page: Page, cur: Cursor):
    """Convert tab: language and voice pickers, then the ▶ voice preview (its audio is saved next to the clip)."""
    sample = L["caps"] / "R06.sample.wav"
    with urllib.request.urlopen(f"{API}/voices/{L['voice']}/sample") as r:  # also warms the model before recording
        sample.write_bytes(r.read())
    await home(page, "convert")
    async with record(page, L["caps"] / "R06.mp4") as marks:
        await page.wait_for_timeout(700)
        await cur.click("#stdvoicelang")
        await page.select_option("#stdvoicelang", L["voice_lang"])
        await page.wait_for_timeout(500)
        await cur.click("#stdvoice")
        await page.select_option("#stdvoice", L["voice"])
        await page.wait_for_timeout(700)
        await cur.click('.hear[data-for="#stdvoice"]')
        await page.wait_for_function("document.querySelector('.hear[data-for=\"#stdvoice\"]').textContent === '■'")
        mark(marks, "sample")
        await page.wait_for_function("document.querySelector('.hear[data-for=\"#stdvoice\"]').textContent === '▶'",
                                     timeout=60000)
        await page.wait_for_timeout(600)


async def r07(page: Page, cur: Cursor):
    """Tick one chapter, approve, cancel halfway, approve again: the progress resumes."""
    await open_review(page, cur)
    async with record(page, L["caps"] / "R07.mp4"):
        await page.wait_for_timeout(600)
        await cur.click("#rvnone")
        await page.wait_for_timeout(400)
        await cur.click(f'{await demo_chapter(page)} input.pick')
        await page.wait_for_timeout(600)
        await cur.click("#rvapprove")
        await page.wait_for_selector("#jobs .bar")
        await wait_api(lambda: any(j["status"] == "running" and j["total"] and j["done"] / j["total"] > 0.35
                                   for j in api("/jobs")))
        await cur.click("[data-canceljob]")
        await wait_api(lambda: the_draft()["status"] == "review")
        await page.wait_for_timeout(1500)
        await cur.click('a[data-tab="convert"]')
        await page.wait_for_timeout(600)
        await cur.click(f'[data-review="{the_draft()["id"]}"]')
        await page.wait_for_selector("#rvchapters div")
        await page.wait_for_timeout(800)
        await cur.click("#rvapprove")
        await wait_api(lambda: the_draft()["status"] == "done")
        await page.wait_for_timeout(2500)


async def r08(page: Page, cur: Cursor):
    """The QR code (blurred), then Other addresses -> the ZeroTier address: the QR code changes."""
    await home(page, "clean")
    async with record(page, L["caps"] / "R08pc.mp4"):
        await cur.to("#qr")
        await page.wait_for_timeout(1500)
        await cur.click(".addrbox summary")
        await page.wait_for_timeout(900)
        await cur.click('#addrs .addr:has-text("ZeroTier")')
        await page.wait_for_timeout(2500)


async def r12(page: Page, cur: Cursor):
    """The OpenAPI docs page with one route expanded."""
    await page.goto(f"{BASE}/docs")
    await page.wait_for_selector(".opblock-summary")
    await page.wait_for_timeout(1000)
    async with record(page, L["caps"] / "R12.mp4"):
        await page.wait_for_timeout(800)
        await cur.click('.opblock-summary:has-text("/api/v1/books")')
        await page.wait_for_timeout(3500)


async def r13(page: Page, cur: Cursor):
    """GitHub Actions (green) and the APK on the Releases page."""
    await page.goto("https://github.com/Fgkl10/epub2ear/actions")
    await page.wait_for_timeout(3000)
    async with record(page, CAPS / "R13a.mp4"):
        await page.wait_for_timeout(1000)
        await slow_scroll(page, 250, 1.5)
        await page.wait_for_timeout(2000)
    await page.goto("https://github.com/Fgkl10/epub2ear/releases")
    await page.wait_for_timeout(3000)
    async with record(page, CAPS / "R13b.mp4"):
        await page.wait_for_timeout(800)
        apk = page.locator('a[href$=".apk"]')
        if not await apk.count():  # assets are folded on older releases
            await page.locator("summary:has-text('Assets')").first.click()
            await page.wait_for_timeout(1200)
        if await apk.count():
            await cur.to('a[href$=".apk"]')
        await page.wait_for_timeout(3000)


async def r14(page: Page, cur: Cursor):
    """The repo page, the cursor moves to Star."""
    await page.goto("https://github.com/Fgkl10/epub2ear")
    await page.wait_for_timeout(3000)
    async with record(page, CAPS / "R14.mp4"):
        await page.wait_for_timeout(1500)
        # stop just left of Star: hovering it shows GitHub's "You must be signed in" tooltip
        box = await page.locator(':is(a,button):has-text("Star"):visible').first.bounding_box()
        await cur.move(box["x"] - 14, box["y"] + box["height"] / 2)
        await page.wait_for_timeout(3500)


async def mermaid(page: Page, cur: Cursor):
    """A Mermaid workflow diagram from desktop/docs/, rendered by GitHub."""
    await page.goto("https://github.com/Fgkl10/epub2ear/blob/master/desktop/docs/workflow.md")
    await page.wait_for_timeout(6000)
    async with record(page, CAPS / "MER.mp4"):
        await page.locator("section[data-type='mermaid'], .markdown-body iframe, .mermaid").first.scroll_into_view_if_needed()
        await page.wait_for_timeout(1000)
        await slow_scroll(page, 400, 3)
        await page.wait_for_timeout(1000)


SCENES = {"R02": r02, "R04": r04, "R03": r03, "R05a": r05a, "R05b": r05b, "R06": r06, "R07": r07,
          "R08": r08, "R12": r12, "R13": r13, "R14": r14, "MER": mermaid}
DEFAULT = ["R02", "R04", "R03", "R05a", "R06", "R07", "R08", "R12", "R13", "R14", "MER"]  # R05b after Sigil
ZH_SCENES = {"R02", "R04", "R05a", "R06", "R07", "R08", "R12"}


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", choices=list(LANGS), default="en")
    ap.add_argument("--only", help=f"comma-separated scenes: {', '.join(SCENES)}")
    ap.add_argument("--headed", action="store_true", help="show the browser window")
    args = ap.parse_args()
    global L
    L = LANGS[args.lang]
    # R03 (the footnote split) and the GitHub pages are shared: the Bilibili cut uses the English ones
    names = args.only.split(",") if args.only else [n for n in DEFAULT if args.lang == "en" or n in ZH_SCENES]
    # never record someone else's library: everything on this server must be the demo book
    other = [d["file"] for d in api("/drafts") if L["match"] not in d["file"].lower()]
    other += [b["title"] for b in api("/books") if L["title"] not in b["title"].lower()]
    if other and any(n in names for n in ("R02", "R04", "R05a", "R05b", "R06", "R07", "R08")):
        raise SystemExit(f"The server on port {PORT} has other books ({', '.join(other[:3])}): is it yours? "
                         "Start one with EBOOK_AUDIO_DATA=video/build/data, or set EPUB2EAR_PORT.")
    L["caps"].mkdir(parents=True, exist_ok=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=not args.headed)
        ctx = await browser.new_context(viewport={"width": 1536, "height": 864}, device_scale_factor=1.25,
                                        locale=L["locale"], color_scheme="light", accept_downloads=True)
        for name in names:
            page = await ctx.new_page()
            await page_setup(page)
            print(f"{name} ...")
            await SCENES[name](page, Cursor(page))
            await page.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
