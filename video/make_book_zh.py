"""Make the Bilibili cut's demo book: Lu Xun's 呐喊 (public domain) as a Simplified-Chinese EPUB.

Source: Project Gutenberg #27166 (Traditional Chinese plain text, from a Gutenberg mirror), downloaded into
video/build/book_zh/dl/27166-0.txt. That edition adds a later editor's notes (注釋) after each story and note markers
in the text; both are left out (the notes aren't Lu Xun's, and the doc asks for the original text only). The text is
converted to Simplified Chinese with OpenCC (t2s), and the hard-wrapped lines are joined back into paragraphs.

    video\\.venv\\Scripts\\python -I video\\make_book_zh.py   ->  video/build/book_zh/nahan.epub
"""
from __future__ import annotations

import html
import re
import sys
import unicodedata
import uuid
import zipfile
from pathlib import Path

import opencc

HERE = Path(__file__).resolve().parent
SRC = HERE / "build" / "book_zh" / "dl" / "27166-0.txt"
OUT = HERE / "build" / "book_zh" / "nahan.epub"

# The book's order (the Gutenberg file has them shuffled); the first is the preface.
TITLES = ["《吶喊》自序", "狂人日記", "孔乙己", "藥", "明天", "一件小事", "頭發的故事", "風波", "故鄉", "阿Q正傳",
          "端午節", "白光", "兔和貓", "鴨的喜劇", "社戲"]
MARKERS = re.compile(r"[぀-ヿ□]")  # mis-encoded note numbers (ヾゝゞ…) and boxes



def stories(text: str) -> dict[str, list[str]]:
    body = text.split("*** START OF THIS PROJECT GUTENBERG EBOOK NA HAN ***")[1].split("*** END OF")[0]
    lines = body.splitlines()
    heads = {}
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s in TITLES and s not in heads:
            if s == "《吶喊》自序" and i + 2 < len(lines) and lines[i + 2].strip() == s:
                continue  # the first of two copies of the preface heading
            heads[s] = i
    missing = [t for t in TITLES if t not in heads]
    if missing:
        sys.exit(f"titles not found: {missing}")
    order = sorted(heads.items(), key=lambda kv: kv[1])
    out = {}
    for k, (title, start) in enumerate(order):
        end = order[k + 1][1] if k + 1 < len(order) else len(lines)
        chunk = lines[start + 1:end]
        cut = next((j for j, ln in enumerate(chunk) if ln.strip().rstrip("︰:").endswith("注釋")), len(chunk))
        out[title] = chunk[:cut]
    return out


def width(s: str) -> int:
    """Display width, as the source was wrapped: CJK characters count two columns."""
    return sum(2 if unicodedata.east_asian_width(c) in "WFA" else 1 for c in s)


def paragraphs(chunk: list[str]) -> list[str]:
    rows = [MARKERS.sub("", ln.strip()) for ln in chunk]
    rows = [r for r in rows if r]
    widths = [width(r) for r in rows]
    full = max(set(widths), key=widths.count) if widths else 0  # most lines are full (wrapped) lines
    paras, cur = [], ""
    for r in rows:
        cur += r
        if width(r) < full - 4:  # first lines are 4 columns shorter (indent); anything shorter ends a paragraph
            paras.append(cur)
            cur = ""
    if cur:
        paras.append(cur)
    return paras


def xhtml(title: str, paras: list[str]) -> str:
    body = "\n".join(f"<p>{html.escape(p)}</p>" for p in paras)
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
            f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="zh-Hans" lang="zh-Hans"><head>'
            f"<title>{html.escape(title)}</title></head><body>\n<h1>{html.escape(title)}</h1>\n{body}\n</body></html>\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    cc = opencc.OpenCC("t2s")
    raw = SRC.read_text(encoding="utf-8-sig").replace("︰", "：")
    parts = stories(raw)
    chapters = []
    for t in TITLES:
        title = cc.convert(t)
        paras = [cc.convert(p) for p in paragraphs(parts[t])]
        chapters.append((title, paras))
        print(f"{title}: {len(paras)} paragraphs, {sum(map(len, paras))} chars")

    book_id = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'gutenberg-27166-zh-hans')}"
    items = "".join(f'<item id="c{i}" href="c{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(len(chapters)))
    spine = "".join(f'<itemref idref="c{i}"/>' for i in range(len(chapters)))
    nav_li = "".join(f'<li><a href="c{i}.xhtml">{html.escape(t)}</a></li>' for i, (t, _) in enumerate(chapters))
    opf = (f'<?xml version="1.0" encoding="utf-8"?>\n<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
           f'unique-identifier="id" xml:lang="zh-Hans"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="id">{book_id}</dc:identifier><dc:title>呐喊</dc:title><dc:creator>鲁迅</dc:creator>'
           f'<dc:language>zh-Hans</dc:language><meta property="dcterms:modified">2026-11-29T00:00:00Z</meta>'
           f'</metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           f"{items}</manifest><spine>{spine}</spine></package>\n")
    nav = (f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
           f'xmlns:epub="http://www.idpf.org/2007/ops" lang="zh-Hans"><head><title>目录</title></head><body>'
           f'<nav epub:type="toc"><h1>目录</h1><ol>{nav_li}</ol></nav></body></html>\n')
    container = ('<?xml version="1.0"?>\n<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                 "</rootfiles></container>\n")
    with zipfile.ZipFile(OUT, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, compress_type=zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, compress_type=zipfile.ZIP_DEFLATED)
        for i, (t, paras) in enumerate(chapters):
            z.writestr(f"OEBPS/c{i}.xhtml", xhtml(t, paras), compress_type=zipfile.ZIP_DEFLATED)
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
