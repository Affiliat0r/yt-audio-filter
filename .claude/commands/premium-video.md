---
description: Plan and make a new premium-quality film (a recitation over a computed scene), applying the lessons of the Surah Nuh leaf film
argument-hint: "<what the film is: the recitation, the scene, the mood>"
---

Make a new premium film: `$ARGUMENTS`.

Read `docs/premium-video-playbook.md` in full before anything else, and the
2026-11-29 entries of `docs/lessons-learned.md`. The Surah Nuh leaf film
(`nuh/`) is the worked example: its renderer (`nuh/shot.py`), physics
(`nuh/scene.py`, `nuh/drops.py`, `nuh/tipdrop.py`), develop (`nuh/photocraft.py`),
review pack (`nuh/review_pack.py`), critic (`.claude/agents/nuh-critic.md`) and
improve loop (`.claude/commands/nuh-improve.md`) are the templates to copy.

## 1. Agree the brief with the owner (before any code)

Write down, and confirm with the owner in one message:

- the recitation (file, length) and how the picture follows it (loop, cuts, fades);
- the scene and the mood; what must be calm;
- their **standing rules** for this film: what must stay (as "the moon's seas
  visible", "leaves dark", "rain calm") and what must never appear (for
  Islamic content: no faces or figures unless asked, nothing a child could
  misread near Arabic letters, see the Elif-Ba section of CLAUDE.md);
- **declared design choices** that bend physics on purpose (an oversized moon),
  so they can be stated in the review pack;
- the delivery: resolution, a 16 s preview first, the full film only on approval.

## 2. Design for physics and for the camera

- Decide the lens, aperture, magnification, shutter and frame rate, and check
  what they make visible. At 96 fps real (4x slow motion) anything faster than
  ~10 ms happens inside one frame. If an event must be read, plan a speed ramp
  or a higher capture rate for it now, not after twenty reviews.
- Plan the light so the subject reads: a backlit scene hides water on the near
  face. A dim key (softbox) is what a real night macro uses; decide it up front.
- Write the physics first (budgets that close, forces, timings), then draw from
  it. Print every number a reviewer will check into the pack's `physics.txt`,
  honestly, including the light and what is graded rather than metered.
- Composition: one subject, against one background (not on an edge), large
  enough in frame; no dead thirds; the brightest thing serves the subject.

## 3. Build for iteration speed

- Render in code (numpy/cv2 ray tracing, linear EXR, photocraft develop): a
  full-resolution still in seconds, a review pack in minutes. No Blender.
- Content-keyed caches for expensive plates.
- `--still` renders of the frames that matter; probe scripts (layer alone vs
  composite, rays coloured by what they hit) for diagnosis.
- A review pack with frames around every event, the seam, a time sheet and
  `physics.txt`; a `--no-clip` mode for speed.
- Highlights from small sources found analytically, never point-sampled;
  continuous strips for thin water; every silhouette clipped to the surface it
  sits on.

## 4. First look by the owner

Send a few full-resolution stills (not a clip) of the key moments. Fix what
they point at before any review.

## 5. Review rounds

Copy `nuh-critic` into a critic for this film: the same calibration (8 = a
demanding documentary editor would use it without a note), a rubric weighted
for this film, the owner's declared choices exempt. Then loop as
`/nuh-improve` does: two fresh critics per round, the mean, a 0.25 tie band,
revert real drops, the owner's rules above the score, fixes checked on
before/after crops, commit and push each round, nothing sent to the owner
during an unattended loop.

## 6. Before the owner sees anything

Run the checklist in the playbook §8. Then the 16 s preview with the
recitation under it; the full film only after the owner approves it. Never
commit a film to git.

## 7. After

Add what this film taught to `docs/premium-video-playbook.md` (and an incident
entry in `docs/lessons-learned.md` for anything that took more than one wrong
guess), so the next film starts further on.
