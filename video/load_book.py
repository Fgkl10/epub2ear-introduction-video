"""Put a demo book into the running server through its API, without the web page: upload, wait for the cleaning,
approve some chapters, wait for the conversion. Used for the phone shots, which only need a converted book.

    video\\.venv\\Scripts\\python video\\load_book.py video\\build\\book_zh\\nahan.epub --voice zf_001 --chapters 1-3

The token is read from the server's data folder (video/build/data/server-token) and never printed.
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
import uuid
from pathlib import Path

from env import DATA, PORT

BASE = f"http://localhost:{PORT}/api/v1"


def call(method: str, path: str, body: bytes | None = None, ctype: str = "application/json") -> dict:
    token = (DATA / "server-token").read_text(encoding="utf-8").strip()
    req = urllib.request.Request(BASE + path, data=body, method=method,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": ctype})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def upload(path: Path, voice: str) -> str:
    b = uuid.uuid4().hex
    parts = [f'--{b}\r\nContent-Disposition: form-data; name="voice"\r\n\r\n{voice}\r\n'.encode(),
             f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
             f"Content-Type: application/epub+zip\r\n\r\n".encode() + path.read_bytes() + b"\r\n",
             f"--{b}--\r\n".encode()]
    return call("POST", "/drafts", b"".join(parts), f"multipart/form-data; boundary={b}")["draft_id"]


def chapters(spec: str | None) -> list[int] | None:
    if not spec:
        return None
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out += range(int(a), int(b or a) + 1)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("book", type=Path)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--chapters", help="1-based, e.g. 1-3 or 2,5 (default: all)")
    args = ap.parse_args()

    draft = upload(args.book, args.voice)
    while (d := call("GET", f"/drafts/{draft}"))["status"] in ("queued", "cleaning"):
        time.sleep(1)
    print(f"cleaned: {d['status']} {d.get('error') or ''}")
    job = call("POST", f"/drafts/{draft}/approve",
               json.dumps({"voice": args.voice, "chapters": chapters(args.chapters)}).encode())["job_id"]
    while (j := call("GET", f"/jobs/{job}"))["status"] in ("queued", "running"):
        print(f"\r  {j['done']}/{j['total']} sentences", end="", flush=True)
        time.sleep(3)
    print(f"\nconversion: {j['status']} {j.get('error') or ''}")


if __name__ == "__main__":
    main()
