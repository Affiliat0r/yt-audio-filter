---
description: Improve the Surah Nuh leaf-in-the-rain clip in review rounds until an independent critic scores it 8/10
argument-hint: "[target score, default 8] [max rounds, default 10]"
---

Improve the 16-second Surah Nuh clip (the 8 s leaf-in-the-rain loop, played
twice) round by round until a critical reviewer scores it at least the target.
Arguments: `$ARGUMENTS` (target score, then max rounds; defaults 8 and 10).

Background: `nuh/README.md`. The physics is `nuh/scene.py` (and `nuh/drops.py`),
the renderer `nuh/shot.py`, the develop `nuh/photocraft.py`, the review pack
`nuh/review_pack.py`, the reviewer `.claude/agents/nuh-critic.md`. No Blender.

## Each round

1. **Build the review pack.** Next round number N = one more than the highest
   `output/nuh/review/iterNN`:

   ```bash
   python -m nuh.review_pack --iter N
   ```

   About ten minutes: the half-resolution clip plus full-resolution stills of
   every key moment.

2. **Get an independent review.** Spawn a fresh agent each round,
   `subagent_type: "nuh-critic"` (if that type isn't loaded in this session, a
   general-purpose agent told to read `.claude/agents/nuh-critic.md` and follow
   it). Give it only the pack's path. Do not tell it what you changed, what you
   think is good, or earlier scores: an anchored reviewer is worthless. Never
   write or edit a score yourself.

3. **Log it.** Append to `nuh/review_log.md`: round, date, overall score, the
   category scores, and the five fixes, as the critic gave them.

4. **Show the user.** Send `output/nuh/review/iterNN/clip.mp4` with the score
   and one line on what the next round will address.

5. **Stop** if the overall score is at or above the target. Report, and do not
   render the full film: the user approves that separately.
   Also stop and ask the user if the score has not risen for three rounds in a
   row, or the max rounds are reached, saying what blocks progress.

6. **Otherwise, fix.** Work the critic's list by weight x gap. For each fix:
   - Physics first: change the model in `nuh/scene.py` / `nuh/drops.py` so the
     motion follows from the numbers, not from hand-placed keys. Keep the loop
     seamless and the water budget closed (`python -c "from nuh import scene;
     scene.mechanics(verbose=True)"` must run without assertion errors).
   - Then the drawing in `nuh/shot.py`.
   - Check each fix on full-resolution stills of the frames the critic named
     (`python -m nuh.shot --still 11,12,137`) before the next round. A fix that
     doesn't show in the frames is not done.
   - Don't trade one category away to raise another (e.g. louder rain for
     "visibility" when the ambience score counts calm).
   Commit with a message naming the round and the fixes, push, and start the
   next round.

## Standing rules from the user

- Don't render the full film until the user approves the clip.
- The rain must stay calm: it has been called tiring and "electric" before.
- The moon keeps its structure (seas visible, blurred) and its clouds; not a blob.
- Leaves stay dark, as at night.
- Physics is the point: drop formation, rivulets, impacts and the leaf's motion
  are judged hardest.
