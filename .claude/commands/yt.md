---
description: Produce and publish a request end to end (search or paste links, render, upload, playlist)
argument-hint: "niloya, Quran (An-Nas, Ghamdi), riko x2, <youtube-url>"
---

Run the `yt-studio` pipeline for this request: `$ARGUMENTS`

## How to run it

Always set the encoding — Turkish titles crash a cp1252 console *after* the
render but *before* the upload, which wastes the whole GPU run:

```bash
PYTHONIOENCODING=utf-8 python -m yt_audio_filter.workflow_cli "<request>"
```

There is no terminal attached, so it resolves the picks, saves a plan to
`state/last_plan.json`, prints the URLs and exits **10** — "awaiting approval".
That is success, not failure.

## The approval gate is not optional

The user asked for this explicitly. Never pass `--yes`, and never run
`--approve` in the same turn you resolved the plan.

Present each pick as a clickable YouTube URL with its title, duration, target
playlist, and whether that playlist already exists. Then stop and wait. Only
after the user says yes:

```bash
PYTHONIOENCODING=utf-8 python -m yt_audio_filter.workflow_cli --approve "<the same request>"
```

A 1080p source skips Real-ESRGAN and renders in minutes. A 360p source is
sharpened, which takes roughly 45 minutes per episode. Either way, run the
approve step in the background and report the result when it lands.

## Things that go wrong

**Content ID.** Peppa Pig, Gumball, Clarence, TAYO, Bumba and Leo are blocked
worldwide on this channel — 19 of 83 uploads are. Music removal does not
prevent it, because Content ID fingerprints the picture. If the request names
one of these, say so *before* spending the GPU hours. Niloya, Riko, Hop Hop
Baykuş, Sevimli Dostlar, ABC songs and the Quran renders all pass.

**Paw Patrol** is a studio property too: three of four uploads are blocked (the Turkish official
channel's `GFSZvAfFPjY` within the hour, 2026-12-29: Canada only). Of the first three,
one from Nick Jr. and one from the official "PAW Patrol Nederlands" channel, which plays
only in Canada. Say before rendering that it will probably be blocked, and check
`regionRestriction` the day after.

**Gecko TR is used up** (checked 2026-12-24): only episodes released since then can be
new. Test every pick with `scripts/gecko_overlap.py`.

**A pasted link has no playlist name.** The runner names it after the source's
channel, which is usually wrong. Label it: `Sevimli Dostlar: <url>`. Kurabiye
adam belongs under Sevimli Dostlar.

**A count goes at the end, as `xN`.** "pow patrol 2x nederlands" was searched
verbatim (count 1) and picked a toy-blender video. Rewrite it before resolving:
fix the typo, move the count to the end (`paw patrol nederlands x2`), and say so.

**A vague item is a search string.** "sevimli dostlar with a story like the
kurabiye adam one" gets searched verbatim and finds nothing useful. Translate
it to what the channel actually titles things (here: `sevimli dostlar masal`),
say which translation you chose, and let the approval gate catch a bad guess.

**Most sources arrive at 1080p since 2026-11-21**, and are published at 1080p.
Some still come down at 360p; those become sharpened 720p. Check the file
before saying which.

**Downloads failing or dropping to 360p?** Don't wait it out and don't reach for
cookies. Update yt-dlp first (`pip install -U yt-dlp yt-dlp-ejs`); a stale one
fails silently and looks like a bot block. A `yt-dlp is N days old` warning in
the log means exactly this. Full story: `docs/lessons-learned.md`.

## Reporting

Report what was published with its URL and playlist. Verify rather than trust
the log: check the output file's resolution and that video and audio durations
agree. If sharpening was skipped, an `upscale-skipped` event says so — pass
that on rather than implying the render was sharpened.
