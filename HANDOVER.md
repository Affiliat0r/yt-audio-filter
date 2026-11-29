# Handover — Surah Nuh leaf film, ready to upload (2026-11-29)

From a cloud session to a session on the owner's PC. Branch
`ccr-26c56152-rf96px` (not merged, no PR). Read this, then `CLAUDE.md` and
`docs/lessons-learned.md` (Part I, and the Surah Nuh notes in Part II), which
every video session reads first.

## Where things stand

- **The film is finished and approved by the owner**: "Surah Nuh — a leaf in the
  rain", 308 s, Ahmed Taleb's recitation over an 8 s seamless loop of a leaf tip
  at night in the rain (`nuh/`). The owner approved the 16 s preview and then
  asked for the full film, which was rendered in the cloud and sent to them.
- **The only thing left is the YouTube upload**, which needs this PC: the
  YouTube credentials live in `~/.yt-audio-filter/` here; the cloud has none.
  The owner has said to upload it, public.
- **Video files are not in git** (never commit them). The owner received two
  copies in the chat:
  - `surah_nuh_leaf_1080p_small.mp4`: 1920x1080, 308 s, H.264 crf 21, 151 MB.
    **Upload this one.** It is visually indistinguishable from the master for
    this dark, soft image, and YouTube re-encodes everything anyway.
  - `surah_nuh_leaf_720p.mp4`: 1280x720, 49 MB, for viewing.
  - The 1080p master (crf 16, 823 MB) existed only in the cloud container and
    is gone with it. To remake it here, see "Re-rendering" below. It is not
    needed for the upload.
- **Metadata is ready** in `examples/metadata-surah-nuh-leaf-taleb.json`: the
  title, description, tags and category 27, public. The thumbnail is
  `nuh/thumb/surah_nuh_leaf_thumb.jpg` (committed).
  - Title: `Surah Nuh — Ahmed Taleb | A Leaf in the Rain | Muziksiz Cizgi Filimler`.
  - The description credits the recitation (youtube.com/watch?v=eyVqGHfA5do)
    and says the film is computed from physics, with no music.
  - The owner saw this title and text in the chat and answered with this
    handover request, not with changes. Show them the title once more before
    uploading if anything is unclear.

## Do this on the PC

1. `git fetch origin ccr-26c56152-rf96px && git checkout ccr-26c56152-rf96px`
2. **Get the video onto the PC: it is not in git and never will be** (GitHub
   refuses files over 100 MB, and a film in git stays in the history forever).
   The owner downloads `surah_nuh_leaf_1080p_small.mp4` (151 MB) from the chat
   (the cloud session sent it there twice) and saves it as
   `output\nuh\surah_nuh_leaf_1080p_small.mp4` in the repo. If it is not
   there, ask the owner for it; don't look for it on the branch.
3. Make sure the upload extra is installed: `pip install -e ".[upload]"`.
4. Upload and set the thumbnail in one command:
   ```bash
   python scripts/upload_from_metadata.py examples/metadata-surah-nuh-leaf-taleb.json --video output\nuh\surah_nuh_leaf_1080p_small.mp4
   ```
   It prints the video id and URL. If the thumbnail fails (YouTube rate-limits
   them per channel), set it in YouTube Studio or retry later with
   `set_thumbnail`.
5. **Check it on YouTube**: it plays to the end (308 s), there is sound, the
   title and description read right, and the thumbnail is set. If YouTube
   answers `exceeded the number of videos they may upload`, that is the daily
   per-channel limit: retry tomorrow, not sooner.
6. **Ask the owner** whether it goes into a playlist. None was named; don't
   invent one.
7. **Record it, unasked**, as `CLAUDE.md` rule 3 requires: put the video id in
   `docs/lessons-learned.md` (Part II, Surah Nuh) and `nuh/README.md`, and add
   anything the upload taught. Commit and push.

## Re-rendering (only if the master is wanted again)

```bash
python -m nuh.shot --frames 0:192          # 1920x1080 linear EXR, ~5–6 s a frame
python -c "from nuh import photocraft as P; [P.develop(f, force=True) for f in range(P.LOOP_FRAMES)]; P.film()"
```

- **Needs `photocraft-cli`**: set `PHOTOCRAFT_CLI`, or build it in a sibling
  `storytold/photocraft` or `photocraft` checkout with
  `cargo build --release -p photocraft-cli`. Also needs Python with numpy,
  opencv, scipy and OpenEXR, and FFmpeg.
- **Old files on the same paths**: `output/nuh/raw`, `frames` and the films are
  shared with the old Blender build. Render over them with `force=True`, and
  make sure `output/nuh/raw_rain/` is empty, or an old rain layer is mixed in.
- **What it writes**: `output/nuh/surah_nuh_leaf.mp4` (master) and `_720p.mp4`.
- **Must match what the owner approved**: rendering from this branch's code
  gives the approved film. Don't change the code before uploading.

## The owner's standing rules for this film

Rain calm; the moon's seas visible and its clouds (its large size is the
owner's choice); leaves dark; a dim softbox key camera-left. No full render and
no upload without the owner's OK (both given for this film). Never commit
video files.

## How the film got here, and what is open

23 review rounds with two independent critics each (`nuh/review_log.md`): best
two-review mean 5.25 (round 21), kept version 5.1 (round 23). The owner stopped
the loop there and approved the preview. What reviewers still ask for, should
the film get another pass, is at the end of the Surah Nuh notes in
`docs/lessons-learned.md`. To improve it, use `/nuh-improve`; for a new film,
use `/premium-video`.
