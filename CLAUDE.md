# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

The repo ships **two** CLI tools built on a shared FFmpeg / yt-dlp / uploader
stack, plus a video series that reuses the uploader:

- **`yt-audio-filter`** — original tool. Removes background music from MP4 videos using Facebook's Demucs AI model. Accepts a local file or a YouTube URL, preserves vocals, remuxes losslessly.
- **`yt-quran-overlay`** — added in feat/quran-overlay + feat/surah-input. Combines a YouTube visual (e.g. Toy Factory cartoons) with a separate Quran recitation audio, loops the visual to match audio length, applies EBU R128 loudnorm, overlays a channel logo, and optionally uploads to YouTube with a templated description. Three invocation modes (see "yt-quran-overlay tool" section below).
- **`elifba/`** — the Elif-Ba series: animated lessons teaching the Arabic letters to three-year-olds, rendered from HTML/JS with Diyanet's recordings, following the printed Diyanet Elif-Ba (see "Elif-Ba videos" below and `elifba/README.md`).

## Working on this repo

**All lessons learned live in one file, [docs/lessons-learned.md](docs/lessons-learned.md):**
Part I is how to make videos of premium quality (every series), Part II the
notes per series (Elif-Ba, Surah Nuh), Part III the incident log. Three rules:

1. **Before debugging** a failure that looks familiar (downloads failing, 360p,
   bot blocks, upload limits), read the matching entry first. **Before starting
   or changing any video**, read Part I and the series' notes.
2. **After fixing** anything that took more than one wrong guess, add an entry:
   symptom → what was tried → root cause → fix → rule → guarding tests. Link it
   from the CLAUDE.md section it touches.
3. **Keep it current yourself, unasked.** At the end of every task that taught
   something (an owner's correction, a new standing rule, a fix, a technique
   that worked or failed), update the file in the same commit and say in the
   reply what was added. The owner should never have to ask for it.

When downloads break, the order is: **update yt-dlp** (`pip install -U yt-dlp
yt-dlp-ejs`), then read its verbose log, then ask about cookies. Don't wait out
an error you haven't explained. See the 2026-11-21 entry.

**Published renders and their caches are deleted from disk** (owner, 2026-12-29: "every video
unnecessary needs to go out"). Before deleting one, keep its fingerprint
(`gecko_overlap.save_fingerprint`), and check every new pick against
`--published state/fingerprints/*.npz` plus whatever is still in `output/`.

When a premise changes (e.g. "sources are 360p"), grep the code, the
`.claude/commands/` workflows and this file for it, and update every copy.

**Making or changing any video** (Elif-Ba in `elifba/`, the Surah Nuh leaf film
in `nuh/`, or a new one): one workflow, `/premium-video`, with `/nuh-improve` as
its review loop for the leaf film. Part I of the lessons file is its rulebook;
the non-negotiables:

- **The owner's eye and standing rules come before any reviewer's score.** Show
  stills early; what they point at is the top fix. A change that breaks one of
  their rules is reverted at any score.
- **Iteration speed decides quality.** Render in code, check every fix on
  full-resolution before/after crops of the named frames, and review with two
  fresh critics per round (mean of two, a tie under 0.25 keeps the newer).
- **A finding two reviews repeat is a bug until a 4x still proves otherwise.**
  Never explain an artefact away as physics.
- **Never point-sample a light smaller than a sample**, and check every
  silhouette against the surface it sits on.
- **No film in git; a short preview or stills before any full render; no full
  render and no upload without the owner's OK.**
- **For Islamic and children's content:** only human recordings, no faces or
  figures, nothing a viewer could misread as part of a letter, every glyph
  checked as rendered.

## Development Commands

Standard for the toolchain: `pip install -e .`, `black src/`, `mypy src/`,
`pytest`. Config lives in `pyproject.toml`. The non-obvious ones:

### yt-quran-overlay invocation

```bash
# Manual mode — explicit URLs
yt-quran-overlay --video-url URL --audio-url URL --metadata meta.json [--upload]

# Discovery mode — pick pairs from two channels (duration-matched, state-tracked)
yt-quran-overlay --video-channel @toyfactorycartoon \
                 --audio-channel @QuranHadeesIndia \
                 --count 1 --metadata meta.json [--upload]

# Surah mode — name one or more surahs (canonical names OR direct URLs)
yt-quran-overlay --surah Al-Fatiha \
                 --surah https://www.youtube.com/watch?v=0VIXkx8oSJM \
                 --surah An-Nas \
                 --audio-channel @QuranHadeesIndia \
                 --video-channel @toyfactorycartoon \
                 --metadata meta.json [--upload] [--upscale]
```

## External Dependencies

- **FFmpeg**: Auto-detected from bundled location (`ffmpeg-*/bin/`) or system PATH. Required for audio extraction and video remuxing.
- **yt-dlp**: Required for YouTube URL support. Installed automatically with package.
- **PyTorch with CUDA** (optional): For GPU acceleration, install from https://pytorch.org
- **Google API Client** (optional): For YouTube upload feature. Install with `pip install -e ".[upload]"`
- **pywinauto** (optional, Windows only): For GUI automation fallback when bot detection blocks downloads. Install with `pip install pywinauto`
- **YoutubeDownloader.exe** (optional): GUI application for manual/automated downloads. Get from https://github.com/Tyrrrz/YoutubeDownloader

## Architecture

### Input Flow

The CLI ([cli.py](src/yt_audio_filter/cli.py)) detects whether input is a YouTube URL or local file:
- **YouTube URL**: Downloads video to cache directory via download fallback chain, processes it
- **Local file**: Processes directly

### YouTube Download Fallback Chain

The new `yt-quran-overlay` tool uses an application-less chain in
`youtube.download_stream()`:

1. **pytubefix client cascade** (ANDROID_VR → IOS → ANDROID → MWEB → TV → WEB) — pure Python, no external runtimes
2. **yt-dlp**, default clients first (1080p since 2026-11-21), then the `tv_embedded`/`ios`/`web_embedded`/`android` cascade, and a `bestvideo / bestaudio / 18 / b` format fallback. Combined formats are post-stripped with FFmpeg `-c copy` to yield a clean stream-only file.

**Both** tools now use this chain. `cli.py` calls
`youtube.download_video_with_metadata()`, a thin wrapper that runs
`download_stream(mode="video+audio")` and adds a `VideoMetadata` shape on top
for the auto-SEO upload path. The old Invidious/Piped/Cobalt/YTDownloader.exe
chain in `download_youtube_video()` is no longer reached from either CLI;
`--cookies-from-browser` / `--proxy` / `--gui-downloader-path` are still
accepted for backwards compatibility but ignored.

### Optional: bgutil PO Token provider (advanced)

The [bgutil-ytdlp-pot-provider](https://github.com/Brainicism/bgutil-ytdlp-pot-provider) plugin exposes more
yt-dlp formats by supplying gvs PO Tokens. The plugin is wired in via
`download_stream()`'s extractor args (`youtubepot-bgutilscript: script_path:
__disabled__` skips the slow Deno cold-start; the HTTP plugin auto-uses a
server on `127.0.0.1:4416` if running).

**Setup (one-time):**
```bash
pip install bgutil-ytdlp-pot-provider           # the plugin (auto-loaded by yt-dlp)
git clone https://github.com/Brainicism/bgutil-ytdlp-pot-provider.git ~/bgutil-ytdlp-pot-provider
cd ~/bgutil-ytdlp-pot-provider/server
npm install && npx tsc                           # build TypeScript → build/main.js
```

**Run server (foreground or via your service manager of choice):**
```bash
node ~/bgutil-ytdlp-pot-provider/server/build/main.js
```

**Current limitation (April 2026):** PO Tokens unlock the *format list* (1080p
appears) but the unlocked formats are SABR-streamed by YouTube (yt-dlp
issue [#12482](https://github.com/yt-dlp/yt-dlp/issues/12482)) — actual
downloads return `403 Forbidden` or empty fragments. So the server
currently provides no real benefit for our content mix; keep it stopped
until yt-dlp ships SABR support. Documented for forward compatibility.

### SABR investigation summary (April 2026)

For heavily-protected content (e.g. Toy Factory cartoons), here is the
empirically-tested state of available downloaders. None bypass SABR:

| Approach | Result |
|----------|--------|
| `yt-dlp` default | Format 18 (360p) only; 1080p formats exist but download returns 403 |
| `yt-dlp + bgutil PO Token (HTTP server)` | Same as above; tokens unlock *listing*, not download |
| `pytubefix` (ANDROID_VR / IOS / WEB / TV / MWEB cascade) | Bot-detected on every client for protected videos |
| `Invidious` public instances | Ecosystem effectively dead; only 1 instance with API and it returns 403 |
| `Cobalt v11` self-hosted (Docker), no cookies | Extracts metadata but tunnel returns 0-byte content silently |
| `Cobalt v11` self-hosted with Firefox cookies | `error.api.youtube.api_error` on every URL — Google rejects cookies from container IP |
| `Cobalt v11` + `YOUTUBE_SESSION_SERVER` (bgutil) | Format extraction succeeds (1080p h264 filename), tunnel still returns 0 bytes — SABR blocks the actual stream even with PO Tokens |

**Fixed 2026-11-21: real 1080p downloads work again.** yt-dlp 2026.10.26 with
yt-dlp-ejs 0.8.0 downloads full 1080p with its *default* clients — MhouG7GgFYE
(7:28) and the 46-minute XgdI4wbLcOw (766 MB) came down complete, no 403. So
`YTDLP_CLIENT_ATTEMPTS` now tries `None` first, with the pinned cascade behind it.
Two things had to line up, and both can rot again:

- **yt-dlp must be current.** 2025.12.08 failed the player's n challenge ("found
  0 n function possibilities" from Deno), which silently hides every adaptive
  format. When downloads suddenly drop to 360p or vanish, `pip install -U yt-dlp
  yt-dlp-ejs` first.
- **The pinned clients got bot-blocked** ("Sign in to confirm you're not a bot")
  for the whole connection after a morning of downloads, while the defaults on
  the new yt-dlp were not. Browser cookies (`--cookies-from-browser firefox`)
  also got past it but were not needed, and they tie downloads to the owner's
  Google account — don't wire them in without asking.

An HD source skips Real-ESRGAN (`upscale._already_hd`): sharpening 1080p 2x
would build 4K for hours. A 1080p source is then copied, not re-encoded, so
music-removal output is real 1080p. `youtube.warn_if_ytdlp_stale` warns when
yt-dlp is over 21 days old. The full incident, and what *not* to do next time,
is in [docs/lessons-learned.md](docs/lessons-learned.md).

The section below is the history of the wall, kept so the `--test` trap isn't
rediscovered.

**Re-measured 2026-08-30 — unchanged, and the retest has a trap in it.**
With yt-dlp's *default* clients, `yt-dlp -F` now lists 1080p (137/399) and
`yt-dlp -f 137 --test` even succeeds. Both are misleading: `--test` stops after
10 KB and YouTube serves the first range request. A real download of the same
format returns `403 Forbidden`, sometimes at once and sometimes after ~10 MB.
Confirmed across nine sources from this channel, with and without the bgutil
plugin. `youtube.YTDLP_CLIENT_ATTEMPTS` therefore keeps the pinned
`tv_embedded/ios/web_embedded/android` cascade **first** — it is what returns
bytes — with the defaults behind it as a fallback. Move `None` to the front on
the day yt-dlp ships SABR; nothing else needs to change. pytubefix is dead as a
path in the meantime: every client raises on current YouTube.

The realistic path forward is to wait for yt-dlp's native SABR support
(active development on [#12482](https://github.com/yt-dlp/yt-dlp/issues/12482))
or accept format 18 (360p combined) for the heavily-protected subset of
videos. The discovery pipeline gracefully skips pairs that fail and
moves on, so the channel never blocks on a single bad pair.

CLI arguments for bot detection bypass:
- `--cookies-from-browser firefox` - Extract authentication cookies from Firefox
- `--proxy socks5://127.0.0.1:1080` - Route downloads through SOCKS5/HTTP proxy
- `--gui-downloader-path C:\path\to\YoutubeDownloader.exe` - Specify GUI app path

See [GUI_AUTOMATION.md](GUI_AUTOMATION.md) for detailed documentation.


## yt-quran-overlay tool

Separate pipeline from the legacy music-removal tool. Reuses the FFmpeg,
YouTube download, and upload infrastructure but adds its own CLI, pipeline,
and extras (audio concat, upscale, channel discovery, surah resolution).

### Invocation modes

Three modes, detected by which args are set (mutually exclusive):

| Mode | Trigger | What it does |
|------|---------|--------------|
| **manual** | `--video-url` + `--audio-url` | Render one video against the given pair. |
| **discovery** | `--video-channel` + `--audio-channel` (+ `--count N`) | Pull N pairs from two channels, rank by duration, skip already-processed pairs via `state/processed_pairs.json`, render each. |
| **surah** | `--surah ...` (+ channels) | Each `--surah` is either a canonical name resolved against the audio channel OR a direct YouTube URL (override for surahs the channel doesn't carry). Audios concatenated in order; longest visual from the video channel is looped to cover it. |

### Render pipeline

1. Download visual video-only stream (`cache/video_<id>.mp4`) — see "Download chain" below.
2. Download audio-only stream per surah (`cache/audio_<id>.webm` or `.m4a`).
3. (Surah mode only) Concat audios via `audio_concat.concat_audio`. Tries concat-demuxer `-c copy`; on failure falls through to `filter_complex` AAC re-encode. Cached at `cache/concat_<joined_ids>.m4a`.
4. (Optional, `--upscale`) Real-ESRGAN upscale the visual at x2 (360p → 720p), cached at `cache/upscaled_<video_id>.mp4`. First run for a given visual is slow (~14 fps GPU throughput); subsequent runs reuse the cache instantly.
5. Render via `ffmpeg_overlay.render_overlay()`: two-pass EBU R128 loudnorm on audio, `-stream_loop -1` on the visual, optional PNG logo overlay at 15% width, NVENC h264 (cq=19, preset p5) when available, libx264 (crf=18, preset medium) otherwise. Output bounded by `-t <audio_duration>` so it stops at the recitation end.
6. (Optional, `--upload`) Upload via `upload_with_explicit_metadata()` with title/description rendered from the metadata `string.Template` using auto-extracted vars.

### Metadata template

`examples/metadata-surah-arrahman.json` is the reference. Title and
description use `string.Template` with `$var` placeholders. Variables are
merged from `description_vars` (user-provided, wins on conflict) plus
auto-extracted fields:

- `$detected_surah` — canonical surah name (or `" + "`-joined list in surah mode)
- `$surah_tag` — PascalCase tag (e.g. `AtTin`), joined concatenation in multi-surah
- `$surah_count` — number of surahs (surah mode only)
- `$reciter`, `$reciter_tag` — from `detect_reciter()` on the audio title; fall back to the audio uploader's channel name
- `$audio_title`, `$audio_channel`, `$audio_uploader` — raw YouTube fields

**Guard:** if the template references `$detected_surah` but no surah was matched, the pipeline aborts before upload to prevent publishing a broken title.

### Resolver insights (surah mode)

`surah_resolver.resolve_surahs()` scores each candidate video by
`(n_surahs_detected_in_title ASC, duration ASC, channel_order ASC)`. This
beats compilations with standalones: e.g. `"Surah An Naas - Salim Bahanan"`
(1 surah, 66 s) beats `"Juz 30 - Surah Adh Dhuha - Surah An Naas"`
(2 surahs, 1290 s) even when the compilation is newer on the channel.
Without this scoring we once produced a 24-minute output where 3 was
expected.

When a surah isn't on the channel at all (e.g. Al-Ikhlas/Al-Falaq on
@QuranHadeesIndia), pass the YouTube URL directly as the `--surah` value.
The resolver detects URL-vs-name per item and mixes them in the user's
order.

### Download chain (shared by both tools)

`youtube.download_stream()` is the application-less path:

1. **pytubefix client cascade** (ANDROID_VR → IOS → ANDROID → MWEB → TV → WEB) — pure Python, no external runtimes. Delivers 160 kbps Opus audio for most videos.
2. **yt-dlp fallback**, default clients first (real 1080p since 2026-11-21), then the `tv_embedded/ios/web_embedded/android` cascade, and `bestvideo[ext=mp4]/bestvideo/18/b` format fallback. Format 18 is combined 360p mp4; post-downloaded, FFmpeg strips to the requested stream via `-c copy` when possible.

No YTDownloader.exe, no Docker, no Node.js server required in the default path.

The music-removal CLI reaches the same chain via
`download_video_with_metadata()` — see "YouTube Download Fallback Chain" above.

### Upscale (optional, `--upscale`)

Real-ESRGAN via `realesrgan-ncnn-vulkan` binary (Vulkan — zero Python deps,
self-contained). Model: `realesr-animevideov3-x2` (cartoon-tuned, 2×
upscale → 720p from 360p source). Binary location:
`tools/realesrgan/realesrgan-ncnn-vulkan.exe` (gitignored; download once
from https://github.com/xinntao/Real-ESRGAN/releases).

Pipeline: extract frames (PNG) with FFmpeg → batch upscale → reassemble
at original FPS with the same encoder args as the main render (NVENC
when available).

**Render resolution defaults to 1280×720 when `--upscale` is set** (else
1920×1080). This matches the x2 upscale target and avoids a second scale
that would discard detail. Override with `--resolution 1920x1080` if you
want 1080p output (render will upscale the 720p upscaled source back up).
A visual taller than the asked resolution lifts the render to its own height,
capped at 1080p (`ffmpeg_overlay.resolution_for_source`), so a 1080p source is
never shrunk to 720p. See [docs/lessons-learned.md](docs/lessons-learned.md).

**Two cache names, and they are not interchangeable:**

| File | Has audio? | Built by | For |
|---|---|---|---|
| `cache/upscaled_<id>.mp4` | **no** | `get_or_create_upscaled` | overlay visuals (sound comes from the recitation) |
| `cache/sharp_<id>.mp4` | yes | `get_or_create_sharpened` | music removal (Demucs needs the original audio) |

`upscale_video()` rebuilds the picture from PNG frames, so what it writes is
silent. `upscale_preserving_audio()` wraps it and copies the source's audio
back on with `-map 0:v:0 -map 1:a? -c copy`. The `?` is load-bearing: a source
with no audio stream is legal, and a hard map would abort the render over it.
Handing the *overlay* cache file to music removal publishes a silent episode,
which is why the names differ.

**Long sources are chunked, not refused.** `MAX_UPSCALE_FRAMES = 10_000` still
bounds one pass — that is peak disk, since every frame is written twice as PNG.
Anything longer is split into `UPSCALE_CHUNK_SECONDS` (60 s) chunks with
`-c copy -f segment`, upscaled one at a time, and rejoined with the concat
demuxer. Peak disk stays at one chunk; only the clock still bounds it, via
`MAX_TOTAL_UPSCALE_FRAMES = 200_000` (~4 h of GPU at ~14 fps; a 25-minute
episode is ~37,000 frames).

Frame count is preserved exactly through split → upscale → concat, which is
what keeps the audio muxed on afterwards in sync. Verified end to end: a 507-
frame clip comes back as 507 frames at 1280×720 with its audio intact. The one
real caveat is a genuinely variable-frame-rate source — reassembly is at a
constant `avg_frame_rate`, so VFR input would be retimed. These cartoons are
all CFR.

Sharpening stays best-effort regardless: a machine with no Vulkan GPU, or a
source past the total budget, emits an `upscale-skipped` event and falls back
to a plain scale rather than failing the item.

### yt-studio output quality

**Since 2026-11-21 most sources arrive at 1080p** (see the SABR section): those
are used as they are, at 1080p, with no sharpening. Everything below applies to
sources that still come down at 360p.

**Default: sharpened 720p.** `DEFAULT_HEIGHT = 720` and `--upscale` is on
unless `--no-upscale` says otherwise.

The reasoning, because "we lowered the default from 1080p" looks wrong at a
glance: sources arrive at 640×360 (the SABR wall leaves only format 18), so a
1080p render was 360p stretched threefold — not recovered detail. Real-ESRGAN
reconstructs instead, and the cartoon model is 2×, landing a 360p source on
exactly 720p. Rendering that at 1080 would add a second, interpolating scale on
top and give back part of what the GPU time bought.

`MIN_HEIGHT = 720` is a hard floor enforced by `clamp_height()` — `--height
360` silently becomes 720 — because YouTube picks its encoding ladder from the
uploaded resolution, and below 720p that actively hurts.

`--no-upscale` is minutes instead of most of an hour per episode, at the cost
of interpolated detail. `--height 1080` still works if you want it.

Sharpening runs **before** music removal — see the table above for why.

### Thumbnails and the source-id round trip

Uploads carry the **source video's own thumbnail**, fetched from YouTube's CDN
(`i.ytimg.com/vi/<id>/maxresdefault.jpg`, falling back through `sddefault` and
`hqdefault`). Without it YouTube picks a frame from the middle of the episode,
which for a cartoon is an unreadable smear of motion.
`uploader.apply_source_thumbnail` runs at the end of `upload_to_youtube` and
swallows every failure — the video is already public by then.

**YouTube rate-limits thumbnails per channel.** About ten set back to back
earns `429 uploadRateLimitExceeded`; the window is undocumented. Hence
`set_thumbnail(..., strict=True)`, which lets a batch caller tell a temporary
429 from a permanent 403, and `scripts/backfill_thumbnails.py`, which paces
itself, backs off, and records each success to `state/thumbnail_backfill.json`
so a rerun resumes rather than restarting.

**The `Original:` line is load-bearing.** `_extract_source_video_id` recovers
which source an upload came from by reading `Original: https://youtube.com/watch?v=<id>`
back out of its description, and `get_uploaded_source_ids` — the duplicate
check the whole workflow depends on — is built entirely on that. For a long
time `generate_seo_description` wrote only `📺 From: <channel>` and no URL, so
every music-removal upload was invisible to it: 60 of 83 videos on the channel
have no recoverable source, and the only thing preventing a republish was
`state/workflow_sources.json`, which is local to one machine while the user
runs several. Fixed, but it does not apply retroactively — those 60 stay
untraceable, which also bounds what the thumbnail backfill can reach.

If you ever change the description template, keep that line and keep
`tests/test_thumbnails.py::test_the_description_records_the_source_video`
passing. It is the round trip, not decoration.

### NVENC GPU encoding

`ffmpeg_overlay._video_encoder_args()` auto-detects NVENC via
`ffmpeg.check_nvenc_available()`. When present: `h264_nvenc` with
`preset=p5 tune=hq rc=vbr cq=19 b:v=0` (≈ libx264 `crf 18-19` quality).
Otherwise: libx264 `medium/crf=18`. Same detection is reused in
`upscale.py` for the frame reassembly step.

### Memory gotchas

- **Discovery mode vs manual mode upload defaults.** Discovery is a production content pipeline; when the user invokes it, `--upload` is expected. Manual mode is for smoke testing; don't pass `--upload` unless the user explicitly asks ("upload this", "push it to the channel").
- **Surah detector short-name boundaries.** Short surah names (Qaf, Sad, Hud, Yunus, Saba, Fatir, Nuh, Abasa) use `(?<![a-z])X(?![a-z])` instead of `\b` because `_` (underscore) is a word character in regex — titles like `"Surah Al Qaf__Salim Bahanan"` broke `\b` boundaries.
- **bgutil script-mode cold start.** The `bgutil-ytdlp-pot-provider` plugin, if installed, auto-runs a Deno script per PO-token request. First invocation downloads npm deps and times out at 15 s. `download_stream()` and `yt_metadata.fetch_yt_metadata()` neutralize this by passing `youtubepot-bgutilscript: script_path: __disabled__` in `extractor_args`.

## Quran Studio (Vercel + local worker) — the current UI

The hosted replacement for the Streamlit app. Same three modes, but the UI
lives on Vercel (always up, reachable from anywhere) and the compute stays on
the user's PC.

```
Vercel (web/)                      Local PC (worker/)
Next.js Studio UI                  worker.py polls for jobs
/api/jobs        create      ◄──── claims via /api/worker/claim
/api/jobs/:id    poll status ◄──── posts /api/worker/progress
/api/worker/*    worker API  ◄──── posts /api/worker/complete
Upstash Redis    job records        runs the EXISTING pipeline unchanged
                                    rendered MP4 stays on this disk
```

**Rendered files never leave the worker.** The Studio reports a finished
render's name, size, and path on that machine and nothing more — no player, no
download. Uploading to YouTube is how a render becomes watchable anywhere
else. (A Vercel Blob preview used to exist; its free tier ran out twice in one
week, and the preview was not worth paying for.)

The worker only makes **outbound** HTTPS calls — no inbound ports, no tunnel,
works behind NAT, and keeps the residential IP that stops YouTube bot
detection from blocking downloads.

**Why not run it all on Vercel:** no GPU (NVENC / Real-ESRGAN / Demucs CUDA),
250 MB function bundle limit (PyTorch alone is ~800 MB), no persistent
filesystem for the multi-GB `cache/`, and an execution ceiling far below a
real render.

### Layout

| Path | Role |
|------|------|
| `web/lib/types.ts` | **Authoritative job contract.** Mirrored in `worker/contract.py` — change both together. JSON is camelCase, Python is snake_case; convert at the boundary. |
| `web/lib/jobs.ts` | Redis job store: create / claim / progress / complete / cancel / upload-requeue. Search jobs are `rpush`ed so they jump ahead of renders. |
| `web/lib/auth.ts` | Password → HMAC-signed session cookie for users; static `x-worker-token` header for the worker. |
| `web/data/*.json` | Surahs, reciters, presets, channels baked in at build time. **Generated — never hand-edit.** Run `python scripts/sync_web_data.py`. |
| `web/scripts/dev-redis.mjs` | In-memory Upstash-REST stand-in for local dev. Test fixture only. |
| `worker/handlers.py` | Dispatches each job kind to the existing pipeline functions. Always passes `upload=False` — uploads are a separate, explicitly user-triggered step. `deliver_render` records the finished file in the sidecar store and reports its `localPath`. |
| `worker/identity.py` | Stable per-machine `workerId`, derived from hostname + machine GUID and persisted to `worker/state/worker_id.txt` so a restart keeps it. |
| `worker/discovery.py` | Loopback-only `GET /whoami` on port 7717. Lets the browser work out which worker shares its machine. |

### Invocation

```bash
# frontend (see docs/DEPLOY.md for the full setup)
cd web && npm run dev

# worker
worker\run_worker.bat
```

Setup, secrets, and deployment: [docs/DEPLOY.md](docs/DEPLOY.md).

### Gotchas

- **Nothing uploads to YouTube automatically.** A render just lands on the
  worker's disk; publishing requires the explicit "Upload to YouTube" button,
  which re-queues the job with `uploadRequested=true` and reuses that file.
- **`JobResult.localPath` is the upload gate.** `requestUpload` in
  `web/lib/jobs.ts` only re-queues a `done` job whose result carries a
  `localPath`, because that is the one field meaning "a file exists". Gate on
  anything looser and `search`/`probe` jobs — which finish `done` with nothing
  on disk — become uploadable. It is a worker-filesystem path, so the UI shows
  it as plain text and never as a link.
- **Search runs on the worker**, not Vercel — yt-dlp cannot run in a
  serverless function. The UI polls a `kind: "search"` job.
- **Search picks must reach the catalog.** The frontend sends the whole
  `CatalogVideo`; the worker calls `cartoon_search.add_pick_to_catalog` before
  rendering, because `overlay_pipeline._resolve_visual_video` only resolves ids
  present in `list_videos()`.
- **YouTube OAuth stays machine-local** (`~/.yt-audio-filter/`). The hosted UI
  never sees those credentials.
- **`metadataPath` is a path on the worker's filesystem**, not an upload.
- **Work runs where you opened the page.** Several machines can each run a
  worker. The Studio probes `http://127.0.0.1:7717/whoami`; a hit means that
  worker is on the same machine, and jobs are tagged with its `workerId` so
  only it can claim them. A worker that pops someone else's targeted job
  pushes it back with `rpush`, not `lpush` — `rpop` takes from the tail, so
  `lpush` would bury it behind every pending render.
- **Chrome blocks the discovery probe without a preflight header.** Private
  Network Access rules stop a public HTTPS page reaching loopback unless the
  `OPTIONS` response carries `Access-Control-Allow-Private-Network: true`.
  Miss it and the probe fails silently and everything falls back to "any
  machine".

## Elif-Ba videos (`elifba/`)

YouTube videos teaching the Arabic letters to **three-year-olds**. YouTube only —
the HTML/JS is a rendering engine, not a web app. Fuller notes: `elifba/README.md`.
Work on it with `/premium-video`; its lessons (and every other video's) are in
`docs/lessons-learned.md` Part I–III, kept current there.

```bash
python -m elifba.fetch_audio                     # Diyanet recordings -> elifba/audio/ (gitignored; run from PowerShell)
python -m elifba.spelling                        # when each letter is said in ders 2's spelled words -> data/spelling.json
python -m elifba.render harekeler                # -> output/elifba/elifba_harekeler.mp4
python -m elifba.render harekeler --stills 15,50 # a few PNG frames, to check a look
python -m elifba.render harekeler --thumbnail    # -> output/elifba/elifba_harekeler_thumb.jpg
```

| File | Role |
|---|---|
| `curriculum.py` | Diyanet's 13-unit Elif-Ba course, ported, with the recording for every tile |
| `storyboard.py` | `LESSONS` -> timed scenes, audio placements, beats, chapters |
| `engine/` | `seek(t)` draws any frame on one canvas as a pure function of time |
| `spelling.py` | Times each letter name inside ders 2's spelled-word recordings (committed as `data/spelling.json`) |
| `render.py` | Playwright + system Edge steps frames into NVENC; audio mixed in numpy |

**Lessons follow the printed Diyanet Elif-Ba (2024)**, the owner's reference PDF:

| Ders | `lesson` | Content | Length | Published |
|---|---|---|---|---|
| 1 | `harfler` | every letter, named twice with pauses | 4:54 | `gcoG1JJR3M0` |
| 2 | `kelime` | each letter at the start / middle / end of three words, spelled by Diyanet | 11:39 | `zdntEhp7eKU` |
| 3 | `harekeler` | every letter with fetha, kesra, damme together (اَ اِ اُ) | 4:47 | `bYrLiQX15Mk` |
| 4 | `okuma` | reading words: three fetha syllables on three tulips, said one by one, slide together into the joined word, read whole | 4:45 | `wRwwPBl34wI` |
| 1b | `karisik` | every letter again, shuffled (no alphabet neighbours side by side): 3 s of silence to name it, then Diyanet says it once | 4:19 | `qFJ9_XT1epQ` |
| 3b | `karisik_hareke` | every letter once with one hareke (10 fetha, 9 kesra, 9 damme), shuffled like 1b: 3 s of silence, then Diyanet's syllable | 3:58 | `zzhI0SOHXZQ` |
| 3b paper | `karisik_hareke --style paper --voice b` | 16 letters (5 fetha, 6 kesra, 5 damme) painted by the 3D brush, then said, 3 s, said again; voice B | 4:58 | `N7cRWyYhb6w` |
| 1, 1b, 4 paper | `harfler_1/_2`, `karisik_1/_2`, `yazilis` (`--style paper --voice b`) | the same lessons with the 3D brush, in parts under five minutes; `yazilis` is ders 4's words written, then said syllable by syllable while the brush points | 3:08–4:58 | `Sa3QzY6vfOQ`, `Swjf7ES4ZT4`; `fRhndGcQBBo`, `aJuThPGSSy8`; ders 4 removed 2026-12-26 |
| 2 paper | `kelime --style paper --voice b` | the letter painted, then painted into its three words (the rest stands in ink); the brush points at each letter as it is named | 11:38 | `isNA6iuXNKA` |
| 3 paper | `harekeler_1/_2 --style paper --voice b` | three letters in ink; the brush adds fetha, kesra, damme, each said as it is painted, then all three again | 4:40 each | removed 2026-12-29 (mispronounced) |
| 4, 5 paper, human voice | `yazilis`, `harekeli --style paper` (no `--voice`) | ten words; ten rows and اَمِنَ سُبُلَ. The TTS mispronounced them | 4:41, 4:51 |`wEdPxFzNzkI`, `hZu_dzT1Ih4` |
| 3 paper, human voice | `harekeler_p1/_p2/_p3 --style paper` (no `--voice`) | ders 3 again with Diyanet's recordings, which are longer: three parts | 3:58, 3:40, 3:36 | `ZLQhsQc3Pj0`, `YBWzqAIVYew`, `ByEb1KTQwL4` |
| 5 paper, TTS | `harekeli --style paper --voice b` | the ten rows, then اَمِنَ سُبُلَ وَطُبِعَ | 4:53 | removed 2026-12-26 (words wrong) |
| 5 | `harekeli` | ten rows of three syllables, each row a fetha, a kesra and a damme; then Diyanet's five short-hareke words with a kesra or damme, built like ders 4 | 3:23 | – |
| – | `fetha` | fetha only, the web course's order — **not part of the series** | 4:11 | – |

**The numbers videos are not Elif-Ba** (owner, 2026-12-24) and were made again from scratch on
2026-12-25: see "Counting films (`counting/`)" below. The old ten-frame lessons
(`getallen|numbers|sayilar`) still render here, to `output/numbers/`, but are superseded.

Ders 4 follows the owner's call (2026-11-16) that reading words comes before
cezm ("too premature"). Its words are the fetha unit's three-syllable words;
`UNSUITABLE_WORDS` drops ones a child should not chant (لَعَنَ, كَفَرَ, ...), and
`fit_items` trims the list to stay under 5 minutes. Thumbnails draw no cypresses:
their letters sit low, in the tree line, where a trunk reads as an alif.

Playlist "Elif-Ba": `PLdYHA_TLuNaM`. Uploads use `upload_with_explicit_metadata`
(category 27, chapters, Diyanet credited) plus `set_thumbnail`.

**The format the owner settled on** (after seeing richer versions): each item
shown and said, with pauses to say it back; **5 minutes max** (`MAX_SECONDS`,
enforced by render.py and a test). The one exception is ders 2, which the owner
wanted in one 11-minute piece rather than three parts (`LESSON_MAX_SECONDS`).
**Ders 1b and 3b are the quiz-like lessons** (owner, 2026-11-21 and 2026-11-29):
letters (1b) or letters with a hareke (3b) out of order, a silence to name each
before Diyanet does. Still no on-screen prompt and no comparison between letters.
A letter card with its hareke shrinks and hangs lower so the mark stays clear of
the bunting (a flag beside a mark reads as part of the letter).

**No prompts** ("Dinle" / "Sen söyle" were removed), **no quiz** ("no comparison
tests between letters"), no narrator. Don't add them back without asking. Every
render goes to the owner for an OK before anything is uploaded.

**YouTube's daily upload limit** surfaces as `400 ... exceeded the number of
videos they may upload`. It is per channel and not a quota-units problem. It can lift
within hours (2026-12-25: refused at 11:47, accepted at 14:01), so retry every two hours.

**The only voice is Diyanet's human recordings** (kuran.diyanet.gov.tr/elifba,
plus Osman Şahin's besmele). Arabic TTS was tested and rejected (Whisper heard
بَ بِ بُ as unrelated words); Turkish TTS prompts were removed at the owner's
request. The owner chose Diyanet's audio knowing the rights question; credit
Diyanet in the description. Exceptions (owner, 2026-12-19): the paper ders 1-3
(letter names, short words; `tts_arabic.py`; lone syllables cut from long ones, `tts_syllables.py`)
and the numbers (`tts_eleven.py`) are ElevenLabs text-to-speech in voice B; the besmele stays human.
Paper ders 4 and 5 went back to Diyanet's recordings on 2026-12-26: the TTS gets short vowels wrong. Check Arabic sound
with `python -m elifba.word_onsets --hear`, never with Whisper alone (lessons, 2026-12-26).

**The look (since 2026-11-15, after the owner found the card style "too dull"):**
a soft 3D clay diorama at golden hour — an Ottoman tulip garden in layered
parallax, domes and minarets on the horizon. The camera glides right to left
from tulip to tulip; each tulip blooms, its letter rises in clay, squash-bounces
on every hearing, then flies into a bunting that fills across the top. The
ending is night: crescent, rising lanterns, "Aferin!". No characters or
creatures, no faces (the earlier mascot was removed on Islamic grounds).

**Keep the sky behind the letters empty.** Thin minarets or a cypress behind a
letter read as an extra stroke (an alif): the skyline and trees are kept low,
clouds stay in a high band and along the horizon, the sun sits in the top-right
corner. No sparkles or particles near letters — emphasis is a halo and a bounce.

**Ders 2 lights each letter as it is spelled.** Diyanet reads every word letter
by letter; without the letter being read lit up, a child cannot follow. The
timings come from aligning Diyanet's own letter-name recordings (as templates,
by DTW on MFCCs) to each spelled word, then settling each cut on the nearest
quiet moment — loudness gaps alone fail where names run together ("mim" into
"ra"). The lit letter changes colour and glows only: no underline (a kasra), no
scaling (it would break the joining across spans).

**Nothing may sit on or near a letter that a child could read as part of it.**
Three toddler-perspective reviews found: a bar beside alif read as a second alif;
number badges beside dots read as extra dots; a pen lying under a letter read as
a kasra; a ring above a letter read as a cezm; a dark nib beside a dot read as a
dot. Check stills of anything new near a card.

**U+06EA renders as a hollow dot under the letter in Scheherazade.** In the
besmele it made الرَّح۪يمِ read as الرَّجيم ("the accursed"). Displayed Arabic
uses a plain kasra; the curriculum keeps Diyanet's U+06EA as data, so anything
that later *displays* long-kesra words must check its rendered frames first.

**Network:** Diyanet refuses the sandboxed shell (403). Run `fetch_audio` from
PowerShell.

**Coloured harakat are painted with a second font.** A clay sprite draws the
whole text in the mark colour, then the same text in `MarklessArabic-Bold.ttf`
(Scheherazade with blank mark outlines, built by `python -m elifba.markless_font`)
in ink. Do not strip the marks from the string instead: Scheherazade spaces
letters apart so marks don't collide, so the stripped word is narrower and the
ink lands beside its marks (the owner caught سَاَلَ in ders 4).
A word with mixed harakat (ders 5) passes `mark` as `{fetha, kesra, damme}`; each
is then drawn from `Marks<Hareke>-Bold.ttf`, a copy that draws only that mark.
Kept glyphs are decomposed to plain outlines: the shadda-kesra glyph is built
from the fetha glyph, and a font that kept parts drew fethas in kesra blue.
Diyanet has only six words of short harakat with a kesra or damme, so ders 5
opens with syllable rows; فَفَزِعَ ("was terrified") is left out.

**The paper style** (`render.py --style paper --voice b`; owner, 2026-12-24: every ders gets it): a
watercolour sheet on an artist's desk, each letter painted by a 3D brush
(`engine/brush3d.js` over the 2D paint; three.js r159 vendored), then said, a 3 s
pause, said again. Only letters are painted on screen, never in fast-forward; the
besmele, title and "Aferin!" sheets arrive painted. `--range A,B` renders a preview
slice. Rerun `python -m elifba.paint_times karisik_hareke` after changing the brush.
**The brush writes in the order real hands do** (`STROKES` in engine.js, from
`elifba/data/stroke_order.md`): stems top-down, ج's head from its left hook, ص's loop
from the joint, body, then dots, then harakat. A new letter or word needs its own
entry there, a letter inside a word one in `FORMS`, a numeral one in `DIGITS`; then look at
`window.__forms()` / `__plans()` drawn out, and run the coverage test (no part left unpainted). See `docs/lessons-learned.md` Part II.

**Sound numbering is positional** (`btn_1..N` by tile order, with quirks such as
the fetha lesson's thick rows skipping a number). `curriculum.py` ports the
site's helpers one for one; `tests/test_elifba.py` pins them.

**YouTube chapters** need the first at 0:00 and each at least 10 s; the
storyboard marks one per row of seven letters, and a test holds it to that.

## Counting films (`counting/`)

**Withdrawn by the owner on 2026-12-25; its successor is the number train:** `python -m counting.train
nl [--count 5]` -> `output/numbers/train_nl*.mp4`. One wagon per number, every number said once in the
whole film, a count never restarts, plain ElevenLabs voice. What follows describes the withdrawn films.
The trains are online since 2026-12-29: nl `aDuwU8-erw8`, en `gtKs3cLHW60`, tr `LGJG-b0qJBg` (`scripts/upload_dec29.py`).
ar `8VSWtS88cqw` since 2026-12-31, in a free voice the owner approved (`python -m counting.voice_ar --plain`).

1 to 20 in Dutch, English, Turkish and Arabic, "from scratch, brush based, premium" (owner, 2026-12-25).
**One big watercolour that grows:** a sheet with a pencil sketch of twenty places (sky, orchard,
garden, water); the camera goes from place to place, the brush paints the numeral, then that many
things, each counted as it gets its colour; from 11 on ten are painted already ("tien ... elf,
twaalf"). Nothing disappears: at the end the camera draws back over the finished painting and all
twenty are counted once more. Under five minutes, no besmele, no music, no sound effects, no creatures.
**Every number is said once in a place** (owner: the number, a pause and the number again is
annoying here): the numeral is written in silence and lights up when the count reaches it.
**Arabic (`ar`) is laid out from right to left** with Arabic digits in their taught stroke order; its
voice is a free stand-in (`counting/voice_ar.py`) until voice B has credits (2027-01-12).

```bash
python -m counting.render nl --timeline      # length, and when the camera is where
python -m counting.render nl --stills 8,60   # PNG frames
python -m counting.render nl --range 0,28    # a preview slice (same frames, same voice)
python -m counting.render nl                 # -> output/numbers/numbers_nl.mp4
```

| File | Role |
|---|---|
| `counting/engine/paint.js` | watercolour as data: absorbance, pooled rims, *when* the paint arrives at every pixel |
| `counting/engine/art.js` | the numerals' strokes in taught order, the twenty things, where they stand |
| `counting/engine/brush.js` | the 3D brush, derived from Elif-Ba's |
| `counting/engine/film.js` | timeline (from the lengths of the spoken words), camera, brush motion, shaders |
| `counting/render.py` | Playwright + Edge into NVENC; mixes the voice (voice B, `elifba/audio/dub_b/audio/numbers_tts`) |

**Never name a folder here after a standard module:** this one was `numbers/` for an hour and
broke numpy for everything run from the repo root.

## Picture book (`picturebook/`)

First words for toddlers in Dutch, English, Turkish and Arabic (owner's brief of 2026-12-25, in
`docs/lessons-learned.md` Part II, "Picture book"): a picture book on a table, one film per language.
On one page the brush paints the thing, the word is said once, on the other page the brush writes
it, the page turns. It opens on a title spread and ends by leafing back, each word once more. Online since 2026-12-31 in the free voice, with the owner's OK (`scripts/upload_words.py`): ar `dko2vWqe7eI`, nl `xH29M7UgSOo`, en `-MMcZJRU16s`, tr `ooe-c0OsQYs`. Twenty words, up to six minutes, animals without faces, no people, no music.

```bash
python -m picturebook.render nl --timeline | --stills 5,12 | --range 0,30 | --only house,cat
python -m picturebook.arabic --check     # stroke order of the Arabic words -> data/arabic.json
python -m picturebook.voice              # the free stand-in voice, unfiltered (ElevenLabs after 2027-01-12)
```

| File | Role |
|---|---|
| `picturebook/engine/pictures.js` | the drawings: parts in painting order, the brush's way, the pencil line |
| `picturebook/engine/letters.js` | school print as strokes in taught order (a-z, ç ğ ı ö ş ü) |
| `picturebook/engine/book.js` | timeline, camera, the turning leaf, the page and table shaders |
| `picturebook/arabic.py` | waypoints per Arabic word, run through the Elif-Ba engine (`window.__write`) |

It shares `paint.js`, `brush.js` and `hand.js` (the brush's movement) with `counting/engine/`: after a
change there, compare a still of the counting film before and after.

**Book 2** (`--book 2` on `picturebook.render`): twenty new words (sun to turtle), previews made 2027-01-02, full films wait for the owner's OK.

## The little dinosaurs (`dino/`)

A 37 s clay preview made for the wrong story (2027-01-02); the owner meant upload `Uff0jT2zrUw`, which
`scripts/render_dino_rescue.py` continues from its real source film. Not going further unless asked. Distance-field shader, computed sound, no faces, no music, no speech.

```bash
python -m dino.render --stills 4,24      # PNG frames -> output/dino/stills
python -m dino.render                    # -> output/dino/dino_preview.mp4 (37 s)
```

`engine/world.js` is the world and the clay, `dinos.js` how an animal stands and walks, `film.js` the story.

### Legacy Streamlit UI (superseded)

`src/yt_audio_filter/streamlit_app.py` still runs
(`streamlit run src/yt_audio_filter/streamlit_app.py`) but is no longer the
intended entry point. It is single-session, localhost-only, and unauthenticated.
The sections below document it; they describe the same three modes the Studio
now exposes.

### Audio source caveat — Salim Bahanan

Salim Bahanan is NOT on quranicaudio.com. The Streamlit picker only
offers reciters that ARE there; the reciters JSON notes this and
substitutes Abdullah Awad al-Juhani in the Bahanan slot. For Salim
Bahanan specifically, stay on the CLI and use surah-name mode with
direct `--surah https://...` URL overrides (see the
`yt-quran-overlay` section above).

