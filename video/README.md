# Promo video pipeline

Builds both cuts described in `docs/`:

- **YouTube (English):** `shots.json` → `out/epub2ear-youtube-en.mp4` (1080p30, −14 LUFS), `.srt` and `.chapters.txt`
  (paste into the description).
- **Bilibili (Chinese):** `shots_zh.json` → `out/epub2ear-bilibili-zh.mp4`, `.srt`, `.chapters.txt`. Narration is
  `docs/vo_zh.txt` read by Kokoro `zm_yunxi`; the demo book is 鲁迅《呐喊》. Web page in 简体中文, phone in Chinese.

The epub2ear repo (`E:\Project\ebook-convert-to-audio`, or `EPUB2EAR_REPO`) is only read: its server and
`make_vo.py` run with `EBOOK_AUDIO_DATA=video/build/data`, no `.pyc` files and Hugging Face offline (`env.py`).

| File | What it does |
| --- | --- |
| `env.py` | Paths and the environment for running the app without writing into its repo |
| `capture_web.py` | Records the web page and GitHub pages (R02–R08, R12–R14, Mermaid) with headless Chromium |
| `edit_sigil.py` | Removes the "Imprint" chapter from the cleaned book and grabs Sigil before/after (its own window only) |
| `capture_phone.py` | Records the phone scenes (R08ph, R09–R11) on the emulator, English or Chinese (`--lang zh`) |
| `make_book_zh.py` | Makes the Chinese demo book (《呐喊》, Gutenberg #27166 → Simplified, editor's notes left out) |
| `load_book.py` | Uploads a book and converts some chapters through the API, without the web page |
| `phone.py` | adb helpers: taps, finding text on screen, `screenrecord` |
| `recorder.py` | Screencast recorder used for captures and cards; blurs the QR code and addresses |
| `cards/*.html` | The animated title, diagram and end cards (`zh-*` for Bilibili), the caption chips, and `todo.html` (placeholder); timings come from the URL |
| `shots.json`, `shots_zh.json` | The cuts: which clip or card plays when, the caption chips, anchored to narration sentences |
| `build.py` | Narration → cards → one file per shot → the final MP4, SRT and chapters (`--cut zh` for Bilibili) |
| `short/` | The short cuts (no voice): `short_en.json`/`short_zh.json` timelines, `short.html`/`.js`/`.css` page, `render.py`, `sound.py` |

## Build

```
python -m venv video\.venv
video\.venv\Scripts\python -m pip install playwright pillow numpy
video\.venv\Scripts\python -m playwright install chromium
video\.venv\Scripts\python video\build.py            # --vo to regenerate the narration, --only S05 to redo shots
video\.venv\Scripts\python video\build.py --cut zh   # the Bilibili cut
```

Recordings live in `video/build/caps` (English UI, and pages that look the same in both cuts: GitHub, Mermaid, R03a's
raw EPUB page) and `video/build/caps_zh` (Chinese UI). The Bilibili cut looks in `caps_zh` first, then `caps`; anything
in its `todo` list must be in `caps_zh`, or it is drawn as a placeholder.

`build.py` reuses the captures in `video/build/caps`. Change a line in `docs/vo_en.txt` → `build.py --vo`: cuts and
card timings follow the new sentence times, since `shots.json` anchors to sentences (`s2` = start of sentence 2).

## Re-recording the footage

1. Server, with its own data folder (the QR code points at the emulator's host address):
   `cd video\build\data` then
   `set EBOOK_AUDIO_DATA=%CD%& set PYTHONDONTWRITEBYTECODE=1& set HF_HUB_OFFLINE=1& <epub2ear>\.venv\Scripts\python -m desktop.server --port 8010 --advertise 10.0.2.2`
   Port 8010, not the app's default 8000, where someone may be running their own server with their own library
   (`EPUB2EAR_PORT` changes it). `capture_web.py` refuses to record if the server holds books other than the demo book.
2. Demo book: Standard Ebooks' *The Prince* (W. K. Marriott) in `video/build/book/`, unzipped to `book/unz/` for R03.
3. `capture_web.py` (all web scenes), then `edit_sigil.py`, then `capture_web.py --only R05b`. R07 converts
   chapter XII; afterwards approve the whole book on the page so the phone has something to play. For the Bilibili
   cut, restart the server with an empty data folder and run the same three with `--lang zh` (《呐喊》; the Sigil
   edit fixes the typo 「己逝」→「已逝」 in the preface). R03 and the GitHub pages are shared and recorded only in English.
4. Phone (AVD `promo`, API 34 AOSP image, no Google services): boot it, then `capture_phone.py`. It installs
   the APK, pairs by pasting the link from `/api/v1/info` (recording starts only after pairing: the link holds
   the token), downloads the book and records R08ph and R09–R11. It was assembled from steps that each worked
   when the first cut was made, but has not been run end to end yet.

## The Bilibili cut

Chinese phone shots, from scratch (server running as in step 1 below, emulator booted):

```
video\.venv\Scripts\python -I video\make_book_zh.py      # needs build/book_zh/dl/27166-0.txt from a Gutenberg mirror
video\.venv\Scripts\python video\load_book.py video\build\book_zh\nahan.epub --voice zf_001 --chapters 1-3
adb root & adb shell "setprop persist.sys.locale zh-Hans-CN; setprop ctl.restart zygote"
video\.venv\Scripts\python video\capture_phone.py --lang zh
```

The `promo` AVD keeps the Chinese system language. Before English takes, switch it back:
`adb root & adb shell "setprop persist.sys.locale en-US; setprop ctl.restart zygote"`.
While any placeholder is used (a recording in `todo` that doesn't exist yet), the output is named
`epub2ear-bilibili-zh-draft.*`. The phone's book was converted with
`zf_001` (the server lists only v1.1-zh voices once that model is installed); the narration is `zm_yunxi`. Neither is
heard in the cut, which has no app audio. The Chinese narration has been listened to and approved.

## Music

`make_music.py` composes the background music from sine waves and noise (no samples, nothing to license): D major,
90 BPM, pad, plucked arpeggio, bass, light drums, and a bell melody on the end screen. `build.py` renders it to the
cut's length, builds it up shot by shot (sparse for the story, fuller from "how it works" on), ducks it about 10 dB
under every sentence, and mixes it about 20 LU under the voice. `build.py --no-music` leaves it out;
`make_music.py preview.wav` renders a 60 s sample. It has been listened to and approved in both cuts.

## Short cuts (no voice)

Two fast teasers of about 50 s, told with kinetic type, music and sound effects, with no narration, ending on an
English credit line ("All of this was generated by Opus 5.5") in both cuts:
`out/epub2ear-youtube-short-en.mp4` and `out/epub2ear-bilibili-short-zh.mp4`. They are 1080p60, loudness-normalised
to −14 LUFS. They have their own small pipeline in `short/`; `build.py` and the long cuts are untouched.

```
video\.venv\Scripts\python video\short\render.py --cut en           # or --cut zh
video\.venv\Scripts\python video\short\render.py --cut en --sheet   # contact sheet + timing/readability report
video\.venv\Scripts\python video\short\render.py --cut en --preview # half size, 30 fps, into build/short/
video\.venv\Scripts\python video\short\render.py --cut en --audio-only  # re-make the sound on the last picture
```

- **Timeline.** `short_<cut>.json` lists scenes in beats at 124 BPM. It holds the copy (the Chinese copy is written
  for Bilibili, not translated) and the stills, which are frames of existing recordings extracted to
  `build/short/stills`. No server, emulator or new recording is needed.
- **Picture.** `short.js` builds every scene as paused Web Animations. `render.py` seeks the page to each frame's time,
  screenshots it and pipes it to ffmpeg, so cuts land exactly on the beat. Full-quality rendering takes a while (about
  0.3–0.5 s per frame).
- **Sound.** Every visual hit registers a cue. `sound.py` turns the cues into synthesized effects (hits, whooshes,
  glitches, a riser into the logo drop) over a groove that follows the scenes: intro, breakdown, drop, outro with bells.
  It is built from the same sine/noise helpers as `make_music.py`, so there is nothing to license.
- **Readability.** `--sheet` and every render warn when a line is on screen for less than 0.4 s + 0.25 s per word (or
  per 4.5 Chinese characters).
- **Not yet checked by ear or eye in motion.** The pacing and the sound mix need a human pass.

## Known gaps

- S08 doesn't show a camera scan: the emulator's virtual camera couldn't be aimed at the QR code, so the phone was
  paired by pasting the link off-camera. The cut shows the blurred QR code → the library appearing → the ZeroTier
  switch.
- The phone is an emulator: stock AOSP lock screen. In the YouTube cut an emulator notice ("Serial console enabled")
  is visible in the quick-settings shot (R11). `capture_phone.py` now opens quick settings directly, which keeps it
  out (the Chinese R11 is clean), but the English R11 hasn't been re-recorded.
- 《呐喊》's paragraphs are rebuilt from Gutenberg's hard-wrapped text; a paragraph that ends exactly at the wrap width
  runs into the next one (rare, and only visible in the player).
- In the Bilibili cut, the "cleaned" half of the S05 split (R03b) is the English book on the English page: the doc
  uses the English Standard Ebooks book for the footnote demo, and R03b is shared.
- The Sigil clips are stills of Sigil's window before and after the edit; the edit itself was scripted.
- The English narration has not been checked by ear yet. Words to listen for: ZXing, four-oh-one, de-Googled.
