# epub2ear promo video script (YouTube, English)

Nov 28, 2026 · @Fengkuang10

## Overview

A 3.5-minute developer-facing intro that ends by sending viewers to the GitHub repo to star it and try it. It reuses the Bilibili cut's screen recordings (R01–R14 in that doc's recording list), recorded with the web page and the app switched to English.

| Item | Plan |
| --- | --- |
| Length | About 3:20 of narration, about 3:30 with the end screen (11 shots + end screen) |
| Audience | Developers and self-hosters; privacy and de-Googled-phone crowd |
| Voice | Kokoro `af_heart` (the project's default English voice). Alternatives: `am_michael` (US male), `bm_george` (UK male) |
| Demo book | A public-domain English EPUB from Standard Ebooks with plenty of endnotes, so the footnote cleanup shows. Not the copyrighted books in `samples/` |
| Format | 16:9, 1080p. Burned-in captions optional; upload the narration as an SRT instead |

**How it differs from the Bilibili cut:** it opens cold on the finished product and tells the origin story second, because YouTube viewers decide in the first few seconds. It leans harder on "no cloud, no subscription, no Google Play", spells out the tech stack, and drops the like-coin-favorite ask in favour of a plain star-and-try call to action and an end screen.

## Storyboard

Timings are estimates at Kokoro speed 1.0 (about 150 words a minute); cut the picture to the generated audio. Recording ids (R01…) refer to the recording list in the Bilibili doc.

### S01 Cold open (0:00–0:13)

- **Picture:** Phone player full screen, the highlight moving sentence by sentence (R09). Press the power button: lock-screen controls keep playing (R10). Hard cut to the title card on "No Google Play".
- **Narration:** Nobody recorded this audiobook. My own PC made it, and my phone reads it to me, one highlighted sentence at a time. No cloud. No subscription. No Google Play.
- **On screen:** "No cloud · No subscription · No Google Play"

### S02 Why I built it (0:13–0:28)

- **Picture:** B-roll of a stack of books and a dense page on a monitor. A mock subscription card with a price on it (your own mock-up, not a real app's screenshot).
- **Narration:** I read every day, but my eyes can't handle hours of paper or screens. So I wanted to listen instead. The good reading apps want a subscription, audiobooks cost money, and free human-read books are rare.
- **On screen:** "Good apps: subscription · Audiobooks: paid · Free human narration: rare"

### S03 The footnote problem (0:28–0:40)

- **Picture:** A public-domain page with note markers, a running header and a page number boxed in red (R03, left half). Record-scratch sound on the quote.
- **Narration:** And almost every text-to-speech app reads the footnotes out loud. You're deep in a chapter, and suddenly: "note three, see page one hundred and twenty." Immersion gone.
- **On screen:** "…note 3, see p. 120…" with a red strike-through

### S04 What it is (0:40–0:56)

- **Picture:** Title "epub2ear", with "EPUB → ear" underneath. An animated version of the README's "How it works" diagram: PC (clean → review → Kokoro TTS → library) → Wi-Fi or VPN → Android app. Optional 2-second insert of `epub2ear-server` starting in a terminal (R01).
- **Narration:** So I built epub2ear. A small Python server on your PC cleans the book and synthesizes it with Kokoro, an open-weight speech model with eighty-two million parameters. An Android app downloads the result and plays it offline.
- **On screen:** "PC: clean + synthesize" · "Phone: play offline" · "PDF and TXT work too" · "Kokoro-82M, Apache-2.0"

### S05 Cleaning (0:56–1:15)

- **Picture:** The Clean tab, an EPUB dropped in (R02). Split screen: the original page with notes on the left, the cleaned chapter text on the right with the markers gone (R03).
- **Narration:** Cleaning comes first. Drop in an EPUB, a PDF or a text file, and scanned PDFs go through OCR. Headers, footers, page numbers and footnote markers are stripped, footnote paragraphs are removed, and chapters are cut only at real headings. When in doubt, it cuts fewer.
- **On screen:** "EPUB · PDF · TXT · scanned PDF (OCR)" · a checklist ticking off "note markers / footnotes / headers / page numbers"

### S06 Review and Sigil (1:15–1:30)

- **Picture:** The review page: report, "Check by hand" list, one chapter expanded (R04). Then download, one fix in Sigil, save, upload, the page shows "edited" (R05 at 2×).
- **Narration:** Nothing converts until you've reviewed it. You get a report of what was removed and what needs a human look, plus the text of every chapter. If something is wrong, download the cleaned EPUB, fix it in Sigil, and upload it back.
- **On screen:** "Review before convert" · "Sigil: open-source EPUB editor"

### S07 Converting (1:30–1:45)

- **Picture:** The Convert tab: language and voice dropdowns, ▶ preview with audio (R06). Tick one chapter, Approve & convert, Cancel halfway, approve again, the progress resumes (R07, sped up).
- **Narration:** Then pick a language and a voice, and preview it with one click. Convert one chapter to test it, and add the rest later. Cancel any time: finished sentences are cached, so the next run picks up where it stopped.
- **On screen:** "English + Chinese voices" · "Cancel → resume"

### S08 Pairing and ZeroTier (1:45–2:03)

- **Picture:** Close-up of the QR code on the PC page, the phone scans it, the library appears (R08). Then "Other addresses" on the page, click the ZeroTier address, the QR code changes. **Blur the QR code and the addresses before publishing:** the code holds your access token.
- **Narration:** Pairing the phone takes one QR code. It carries the server's address and an access token, and without the token the API answers four-oh-one. My router isolates Wi-Fi clients, so I use ZeroTier. Pick the VPN address, scan again, done.
- **On screen:** "QR = address + token" · "401 without it" · "AP isolation? Use a VPN"

### S09 Listening (2:03–2:26)

- **Picture:** The player: the highlight follows the voice, tap a later sentence to jump, change the text size (R09). Lock the phone, controls on the lock screen (R10). Open the sleep timer and pick "End of chapter".
- **Narration:** In the player, the sentence being read is highlighted. Each sentence is synthesized on its own, so the timestamps are exact by construction, with no forced alignment. Tap any sentence to jump to it. You get lock-screen controls, background playback, variable speed, and a sleep timer that fades out at the end of a chapter.
- **On screen:** A small diagram: sentence → TTS → start\_ms / end\_ms → book.json. "No forced alignment"

### S10 For developers (2:26–2:54)

- **Picture:** Quick cuts: the phone in airplane mode still playing (R11) → `localhost:8000/docs` with one route expanded (R12) → GitHub Actions all green and the APK on the Releases page (R13) → a Mermaid diagram in `desktop/docs/`.
- **Narration:** A few things for developers. Everything runs locally, and your books never leave your devices. The app uses no Google services. QR scanning is the ZXing library, so it runs on de-Googled phones. The backend is FastAPI with an OpenAPI spec, and the web page uses nothing but that API. On every pull request, GitHub Actions runs more than two hundred tests and builds a signed APK.
- **On screen:** "Python · FastAPI · OpenAPI" · "Kotlin · Jetpack Compose · Media3" · "ZXing, no Play Services" · "CI: pytest + Android tests → signed APK"

### S11 Call to action (2:54–3:10)

- **Picture:** The GitHub repo page, the cursor moves to Star (R14).
- **Narration:** It's open source under the MIT license, and the link is in the description. If you want to listen to your books without paying for them, give it a star, try it out, and open an issue if something breaks. Thanks for watching.
- **On screen:** `github.com/Fgkl10/epub2ear`

### S12 End screen (3:10–3:25)

- **Picture:** Static card with the project name, the repo URL and a slot for YouTube's end-screen elements (a subscribe button and one video). Quiet music, no narration. YouTube needs at least 5 seconds here; 15 is comfortable.

## Title, description and tags

**Title (pick one):**

1. I Built a Free, Offline Audiobook Maker (It Skips the Footnotes)
2. Turn Any Ebook into an Audiobook on Your Own PC: Kokoro TTS + Android, No Cloud
3. My Eyes Can't Read for Hours, So I Built This Open-Source Audiobook Pipeline

**Thumbnail text:** "EBOOK → AUDIOBOOK" large, "offline · free · no Google" small, over a close-up of the highlighted sentence in the player.

**Description:**

```
I read every day, but my eyes can't handle hours of paper or screens. So I built epub2ear: it turns EPUB, PDF and TXT books into audiobooks on your own PC with the open-weight Kokoro-82M speech model, and an Android app plays them offline with the current sentence highlighted.

GitHub: https://github.com/Fgkl10/epub2ear
APK: the Releases page of the repo

What it does
- Fully local and free (MIT). No cloud, no account, your books never leave your devices
- Cleans books first: strips footnote markers, footnotes, headers, footers and page numbers; splits chapters at real headings; OCR for scanned PDFs
- Review before converting; fix anything in Sigil and upload it back
- English and Chinese books, voice previews, convert one chapter or all, cancel and resume
- Pair the phone with a QR code; works over ZeroTier if your router isolates Wi-Fi clients
- Android player: sentence highlighting, tap to seek, lock-screen controls, sleep timer, speed control
- No Google services: runs on de-Googled phones, Android 8.0+
- FastAPI backend with an OpenAPI spec; CI runs the tests and builds a signed APK

Chapters
0:00 Demo
0:15 Why I built it
0:29 The footnote problem
0:41 How it works
0:58 Cleaning
1:19 Review and Sigil
1:35 Converting
1:50 Pairing the phone
2:08 Listening
2:31 For developers
3:01 Try it

Demo book: a public-domain edition from Standard Ebooks. Narration generated with Kokoro.

#opensource #tts #audiobooks
```

These times are from the rendered cut (`video/build.py` writes them to `out/epub2ear-youtube-en.chapters.txt`); update them if the edit changes. YouTube needs the first one at 0:00, at least three chapters, and each at least 10 seconds long.

**Tags:** epub2ear, ebook to audiobook, text to speech, Kokoro TTS, open source, self-hosted, offline, Android app, FastAPI, Python, Kotlin, Jetpack Compose, audiobook, EPUB, de-Googled, accessibility

**Pinned comment:**

```
Repo: https://github.com/Fgkl10/epub2ear
The PC side is tested on Windows; an NVIDIA GPU makes conversion much faster. Scanned Chinese PDFs aren't supported yet.
What would you want next? Tell me here or open an issue.
```

## Voiceover

The narration lives in `docs/vo_en.txt` next to this script, word for word the same as the storyboard above except that the name is spelled "e-pub to ear" so Kokoro says it right, one line per shot. `make_vo.py` in the same folder turns it into `S01.wav` … `S11.wav` using the project's own Kokoro backend, plus a `durations.txt`.

```
<repo>\.venv\Scripts\python make_vo.py vo_en.txt --voice af_heart --out vo_en
<repo>\.venv\Scripts\python make_vo.py vo_en.txt --voice af_heart --out vo_en --only S08   # redo one shot
```

| Option | Suggestion |
| --- | --- |
| `--voice` | `af_heart` (default). Try `am_michael` or `bm_george` with the voice preview on the Convert tab first |
| `--speed` | 1.0; 1.05 if the cut feels slow |
| `--pause` | Gap between sentences, 0.3 s by default |
| `--timings` | Also write `S01.json` … with each sentence's start and end, used for the captions and cuts |

The script has run on the real Kokoro model (`af_heart`, 3:11 of narration for S01–S11), but nobody has listened to the result yet, so listen to the whole track once. Words to check: "ZXing", "four-oh-one", "de-Googled". If Kokoro trips on one, rewrite that phrase in `vo_en.txt` (for example "the open-source ZXing library" → "an open-source QR library") and keep the original wording in the captions.

**Recording your own voice later:** record shot by shot and save each take under the same name (`S01.wav` …). Swap the files on the timeline and nudge the picture to fit. Your own reading will likely run slower, so expect about 4 minutes in total, still inside the 3–5 minute target. A mix also works: your own voice for the story in S01–S03, Kokoro for the rest, with a caption in S04 saying "From here on, the voice is Kokoro". Update "Narration generated with Kokoro" in the description to match.
