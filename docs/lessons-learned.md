# Lessons learned

Incidents that cost real time, what fixed them, and the rule each one leaves
behind. Read the matching entry **before** debugging a familiar-looking failure;
add an entry **after** fixing anything that took more than one wrong guess.

Format: symptom → what we tried → root cause → fix → rule → guards in code.

---

## 2026-11-21 — "YouTube is blocking us" was a stale yt-dlp

**Symptom.** Every download failed with `Sign in to confirm you're not a bot`,
on every pinned client (`tv_embedded/ios/web_embedded/android`). A batch of five
approved renders sat in a wait loop for hours, polling for the block to lift.

**What we tried, in order — and why most of it was wasted:**

1. *Waiting it out.* `batch_nov21.sh` started with a loop that retried a download
   every few minutes. Nothing changed, because nothing about the cause was
   time-based.
2. *Browser cookies* (`--cookies-from-browser firefox`). They passed the bot
   check, but yt-dlp then offered only HLS formats, which downloaded empty. That
   result was the clue: authenticated and still no adaptive formats means
   yt-dlp itself cannot see them.
3. *Checking yt-dlp's own warnings.* The verbose log said `found 0 n function
   possibilities`: the player's n challenge was failing. That failure is silent
   at normal log level; YouTube's adaptive formats simply disappear.

**Root cause.** The venv had yt-dlp **2025.12.08**, eleven months old. YouTube
had changed its player since, the challenge solver could not keep up, and the
fallback clients it was left with were the ones YouTube had bot-flagged for this
connection after a morning of downloads.

**Fix.** `pip install -U yt-dlp yt-dlp-ejs` (to 2026.10.26 and 0.8.0). With
yt-dlp's *default* clients the block was gone, without cookies. As a bonus, the
SABR wall that had held every source at 360p since April was gone too: full
1080p downloads came down complete (MhouG7GgFYE 7:28; XgdI4wbLcOw 46:05,
766 MB), verified with full downloads and ffprobe, not `--test`.

Code changes (commit 51a0425 and the follow-up):

- `youtube.YTDLP_CLIENT_ATTEMPTS` tries yt-dlp's defaults first; the pinned
  cascade is the fallback.
- `pyproject.toml` floors: `yt-dlp>=2026.10.26`, `yt-dlp-ejs>=0.8.0`.
- `upscale._already_hd`: an HD source skips Real-ESRGAN (2x on 1080p would build
  4K for hours). Music removal copies a 1080p stream untouched.
- `ffmpeg_overlay.resolution_for_source`: an overlay render is raised to the
  visual's own height (capped at 1080p). The 720p default was chosen for 360p
  sources, so it would now have *shrunk* every 1080p visual.
- `youtube.warn_if_ytdlp_stale`: warns once a download starts if yt-dlp is
  older than 60 days (`YTDLP_STALE_DAYS`).

**Rules:**

- **Dependency before environment.** When a download path that used to work
  breaks, check the tool's version and verbose log before blaming the network,
  the account or YouTube's bot detection. A scraper against a moving target rots
  in weeks, not years.
- **Don't wait out an error you haven't explained.** A retry/wait loop is only
  right for a cause you have *confirmed* is time-based (a 429, a daily upload
  limit). Otherwise it hides the problem and burns the day.
- **Reaching for credentials is the last step, not the second.** Cookies tie
  downloads to the owner's Google account. They are an escalation to ask about,
  and here they weren't needed at all.
- **"Fixed" means a full download, verified.** `yt-dlp --test` stops after
  10 KB and once made a broken format look fine (2026-08-30).
- **When a premise changes, grep for it.** "Sources are 360p" was written into
  the `/yt` command, three code comments, two defaults and CLAUDE.md. Fixing the
  downloader without updating them would have left the overlay render
  downscaling 1080p to 720p, and the docs promising 45-minute sharpening runs
  that no longer happen.

**Guards:** `tests/test_download_quality.py`, `tests/test_hd_sources.py`,
`tests/test_source_resolution.py`.

---

## 2026-11-22 — a stopped batch kept running and held the GPU for 22 hours

**Symptom.** After the fix above, a 7.5-minute music removal took from 12:33 to
08:56 the next day. The next item crawled too. The PC had also slept overnight,
which looked like the whole explanation. It wasn't.

**Root cause.** The first batch, started before the fix, was stopped by
killing its `bash` script. On Windows that does **not** kill the grandchildren:
the venv's `python.exe` is a launcher that starts the real interpreter as a
child, and that interpreter plus its `ffmpeg` pipes kept running. It was
sharpening the 46-minute Gecko source to 3840×2160 with Real-ESRGAN (the
pre-fix code) and kept the GPU at 100% for 22 hours. Every later render shared
the GPU with it.

**Fix.** `taskkill /PID <launcher> /T /F` on the orphaned tree, then delete its
partial `cache/sharp_<id>_silent.mp4` so nothing can reuse it.

**Rules:**

- **After stopping a batch, check that its processes are actually gone.** List
  `python.exe`/`ffmpeg.exe` with their command lines
  (`Get-CimInstance Win32_Process`) and kill leftover trees with `taskkill /T`.
- **When something runs slower than it should, look at what else holds the GPU**
  before settling on an explanation such as sleep or throttling. `nvidia-smi` at
  100% with nothing of yours running is the tell.
- **A long batch on this PC needs it kept awake.** It sleeps overnight and
  pauses the run. Use `SetThreadExecutionState(ES_CONTINUOUS |
  ES_SYSTEM_REQUIRED)` for the batch's lifetime. Leave the display alone.

---

## 2026-11-22 — Niloya's short pieces belong to the *next* episode

**Symptom.** The Niloya 27–39 cut was meant to remove episode 33 "Tiyatro" (a
kemençe school play). After the cut, the join showed the title card "Tiyatro,
33. Bölüm" and then played episode 34 under it.

**Root cause.** Niloya compilations split at black into a ~5-minute episode and a
~7-second piece. The 7-second piece was taken to be the end card *after* an
episode, so the cut was `--cut 14 --cut 15`. It is the opposite: the piece is the
cyan "üye ol" intro and then the title card of the episode that *follows*. The
right cut was `--cut 13 --cut 14`. Nobody had sampled inside a 7-second piece.

**Fix.** Re-cut from the finished render (no re-render needed), then check the
join frame by frame before uploading. Caught before upload.

**Rules:**

- **Before choosing cut numbers, look at frames inside the short pieces** as
  well as the long ones. Know whether a short piece opens the next episode or
  closes the previous one.
- **Always check frames at every join before uploading**, a second or two on
  each side. That is what caught this.
- Gecko compilations have only one short piece (the 6.5 s opener), so earlier
  Gecko cuts were unaffected.

---

## 2026-11-29 — the "ghost shell" at the drip tip was a bug for 22 rounds

**Symptom.** In the Surah Nuh leaf film (`nuh/`), every review from round 8 on
named something odd beside the hanging drop: a "pale ghost shell", "bubble",
"dark flap", "ear", "horn", "thumb". The owner, looking at the round-21 stills
once: "the droplet still has this weird edge that goes beyond the boundary of
the leaf".

**What we tried.** It was explained as physics ("a thin sheath of water around
the blade, seen beyond its silhouette, refracts little"). Several rounds
patched how it was *shaded* without questioning *that it was there*. First the
blade slab was translated with the tip, then filled with leaf colour (a
"thumb"), then limited to the leaf's alpha (an "ear").

**Root cause.** Two bugs. (1) The 3D drop solve (`nuh/tipdrop.py`) wraps a
straight-sided blade wider than this acuminate tip, so its sheath stood out past
the rendered leaf. (2) Rays meeting that slab inside the drop sampled the
background where the slab reached past the real tip, which made the drop
see-through on some frames.

**Fix.** Rays meet the blade only inside the rendered leaf's alpha. Above the
tip's end, water shows only within the leaf's outline plus a 1.5 px meniscus,
the allowance widening below it as a fillet (`trim` in `Water.draw`, `nuh/shot.py`).

**Rules:**

- **A finding named by two reviews in a row is a bug until a zoomed still says
  otherwise.** Check alpha against the leaf's alpha at 4x before calling it physics.
- **Show the owner stills early.** One look found what 40 reviews circled.
- See [premium-video-playbook.md](premium-video-playbook.md) §1, §3, §5.

---

## 2026-11-29 — sampling a source smaller than a sample: blinking glints, specks, necklaces

**Symptom.** In the Nuh film, 30–60 % of leaf glints appeared or vanished every
frame; the leaf margin glittered; each impact's rim and the rivulet read as a
"necklace of dots"; a new edge drop's highlight popped in as a hard 3×3 block.

**What we tried.** Widening the moon's glint lobe (more specks, and a white ring
on strips), jittered supersampling (helped small beads only).

**Root cause.** The moon's reflection was point-sampled from a lobe about as
narrow as the moon, on surfaces whose normals sweep degrees per pixel; chains of
small ellipsoids each found their own glint; and the leaf's GGX glint was
divided by its relief's cosines, near zero where the margin turns edge-on.

**Fix.** Analytic glints at the point whose normal bisects camera and moon,
intensity F·E·R1R2/4, spread by the lens (`moon_glint`); continuous strips with
no point glints for rims and rivulets (`film_strip`); the leaf's glint and grazing
sheen from its geometric normal. Glint persistence went from 0.62–0.68 to 0.88–1.00.

**Rule:** never point-sample a light smaller than a sample. Find highlights
analytically or integrate them. Measure persistence (match bright components
frame to frame, ≥ 90 % in quiet frames) before showing the owner.

---

## 2026-11-29 — reviewer noise, reverts, and the owner's rules

**Symptom.** Rounds 5–8 of the Nuh film scored 4.4–5.1 against round 4's single
5.2, including a round that fixed a visible bug. A second review of the same
round-4 pack gave 4.5.

**Root cause.** Independent critics differ by ±0.5–0.7 on the same pack, as much
as most rounds change it.

**Fix.** Two fresh reviews per round, compared by their mean; a difference under
0.25 is a tie, and ties keep the newer version. A round that broke an owner's
rule was not kept even at a higher score. Round 9's new moon-seas seed made the
highlands a heart and lost the seas; nobody noticed for three rounds. A round
whose only change the owner asked for (the tip-lobe fix) was kept at a 0.25 dip.

**Rules:**

- **Two reviews per round, a tie band, and the owner's standing rules above the score.**
- **Check the owner's rules on every round's full frame, not just the fixes**:
  a change elsewhere (here, a noise seed) can break one silently.
- **Critics penalise declared owner choices anyway** (the moon's size). State
  them in the pack, and keep the rubric's exemption.
