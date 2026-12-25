---
description: The one workflow for making or changing any video of premium quality (Elif-Ba lessons, the Surah Nuh leaf film, any new series), applying everything in docs/lessons-learned.md
argument-hint: "<the video: new, or which one to change, and what>"
---

Make or change a video: `$ARGUMENTS`.

This is the one way videos are made in this repo, whatever the series. Read
`docs/lessons-learned.md` Part I in full, and the series' notes in Part II,
before anything else.

The two worked examples to copy from:
- **Elif-Ba** (`elifba/`): a lesson as an HTML/JS page drawn as a pure function
  of time (`engine/`, `seek(t)`), a storyboard of timed scenes and beats
  (`storyboard.py`), Playwright + NVENC rendering with the audio mixed in numpy
  (`render.py`), `--stills` and `--thumbnail`.
- **Surah Nuh** (`nuh/`): a computed scene: physics (`scene.py`, `drops.py`,
  `tipdrop.py`), a ray-traced renderer (`shot.py`), a photocraft develop
  (`photocraft.py`), a review pack (`review_pack.py`), a critic
  (`.claude/agents/nuh-critic.md`) and its review loop (`/nuh-improve`).

## 1. The brief, agreed with the owner before any code

Confirm in one message:
- the audio (recitation or recordings: human voices only), its length, and how
  the picture follows it (loop, scenes, chapters, fades);
- what the video is for and who watches it (three-year-olds; a recitation's
  listeners): what must be simple, what must be calm;
- the owner's **standing rules** for it (what must stay, what must never appear),
  written into this series' notes in `docs/lessons-learned.md` Part II at once;
- **declared choices** that bend physics or the source on purpose;
- delivery: resolution, length cap, thumbnail, where it is published.

## 2. Design for what must be seen

- Content first: nothing a viewer could misread (letters, thumbnails,
  pareidolia); no faces or figures; every glyph checked as rendered.
- Camera and time: lens, magnification, shutter and frame rate checked against
  the events that must read. Anything faster than a frame needs a speed ramp
  or a higher capture rate, decided now.
- Light so the subject reads (plan the key; a backlit scene hides detail).
- Composition: one subject, against one background, large enough; no dead
  thirds; the brightest thing serves the subject.
- Physics computed, not keyed, with budgets that close and numbers printed
  where a reviewer can check them.

## 3. Build for iteration speed

Code renderers only (no Blender): frames as a pure function of time, stills in
seconds, content-keyed caches, probe scripts for diagnosis, a review pack (or a
stills set) with frames around every event. Highlights of small sources found
analytically; everything that lies on a surface clipped to its outline.

## 4. The owner's first look

A few full-resolution stills of the key moments, not a clip. Fix what they
point at before any review.

## 5. Review

Fresh, unanchored reviewers: a critic with a weighted rubric and the
calibration "8 = a demanding editor would use it without a note" (copy
`nuh-critic`), and for children's content a toddler-perspective review of what
could be misread. Two reviews per round, their mean, a 0.25 tie band, revert
real drops and try a different fix, the owner's rules above the score, every
fix checked on before/after crops, commit and push each round, nothing sent to
the owner during an unattended loop. A finding repeated twice is a bug.

## 6. Before the owner sees anything

The checklist in Part I §10. Then a short preview with the real audio (or
stills); the full render only after the owner approves it; upload only after
the owner approves the render. Never commit a video file to git.

## 7. Publish (when the owner says so)

`upload_with_explicit_metadata` (category, chapters with the first at 0:00 and
each ≥ 10 s, credits such as Diyanet) and `set_thumbnail`; pace thumbnails;
the daily upload limit can lift within hours: retry every two hours.

## 8. Every time, unasked: keep the lessons current

Before the final reply of any session that made or changed a video, update
`docs/lessons-learned.md` yourself:
- an owner's correction or new standing rule → the series' notes (Part II), and
  into this series' workflow or critic if it changes how work is judged;
- anything worth reusing → Part I;
- anything that took more than one wrong guess → an incident in Part III
  (symptom → tried → root cause → fix → rule → guards).

Commit it with the work and say in the reply what was added. The owner should
never have to ask.
