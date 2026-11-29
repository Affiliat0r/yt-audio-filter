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

2. **Get two independent reviews.** Spawn two fresh agents each round,
   `subagent_type: "nuh-critic"` (if that type isn't loaded in this session, a
   general-purpose agent told to read `.claude/agents/nuh-critic.md` and follow
   it). Give each only the pack's path. Do not tell them what you changed, what
   you think is good, or earlier scores: an anchored reviewer is worthless. Never
   write or edit a score yourself. Single reviews of one pack differ by up to
   0.7, so the round's score is the mean of the two.

3. **Log it.** Append to `nuh/review_log.md`: round, date, both overall scores,
   the category scores, the mean, and the fixes both name, as given.

4. **Keep or revert.** Compare the mean with the kept version's. A difference
   under 0.25 is a tie and keeps the newer version. A real drop reverts the
   round's changes (`git checkout <kept> -- nuh/...`) and the next round tries a
   *different* fix. Two exceptions: a change the owner asked for, or one that
   restores an owner's standing rule, is kept at any score; a change that breaks
   a standing rule is reverted at any score.

5. **Show the user** only if they asked for it this session (an unattended loop
   sends nothing): the score, one line on what's next, and stills or the clip.

6. **Stop** if the mean is at or above the target. Report, and do not render
   the full film: the user approves that separately, after a 16 s preview
   (`photocraft.preview`). Also stop and ask the user if the score has not risen
   for three rounds in a row, or the max rounds are reached, saying what
   blocks progress.

7. **Otherwise, fix.** Work the critics' lists by weight x gap, starting with
   what *both* name and anything named in two rounds in a row: that is a bug
   until a 4x still proves otherwise. For each fix:
   - Physics first: change the model in `nuh/scene.py` / `nuh/drops.py` so the
     motion follows from the numbers, not from hand-placed keys. Keep the loop
     seamless and the water budget closed (`python -c "from nuh import scene;
     scene.mechanics(verbose=True)"` must run without assertion errors).
   - Then the drawing in `nuh/shot.py`.
   - Check each fix on full-resolution stills of the frames the critic named
     (`python -m nuh.shot --still 11,12,137`), cropped at 3–4x *before and after
     side by side*, before the next round. A fix that doesn't show in the
     frames is not done. Probe instead of guessing: water alone vs leaf alone vs
     composite, rays coloured by what they hit, the physics printed around the
     event.
   - Verify a critic's physics claim with the numbers before acting on it, and
     put the numbers in `physics.txt` so the next critic sees them.
   - Every round, check the standing rules below on a full frame, and every
     water silhouette against the leaf's outline at 4x.
   - Don't trade one category away to raise another (e.g. louder rain for
     "visibility" when the ambience score counts calm).
   Commit with a message naming the round and the fixes, push, and start the
   next round.

This is the review-loop stage of `/premium-video` for the leaf film. The costly
mistakes of the first 23 rounds, and what fixed them, are in
`docs/lessons-learned.md` (Part I, the Nuh notes in Part II, the 2026-11-29
incidents).

## At the end of every session

Update `docs/lessons-learned.md` yourself, unasked: any owner correction or new
standing rule (also into the rules below), any fix that took more than one
guess (Part III), any technique worth reusing (Part I). Commit it with the work
and say in the reply what was added.

## Standing rules from the user

- Don't render the full film until the user approves the clip.
- The rain must stay calm: it has been called tiring and "electric" before.
- The moon keeps its structure (seas visible, blurred) and its clouds; not a blob.
  Its size is the owner's (larger than a 100 mm lens would draw); keep it. Check
  the seas still read and nothing in them reads as a face or a heart.
- Leaves stay dark, as at night. A dim softbox key camera-left is part of the
  look since round 21 (the water catches it, the leaf barely does).
- No clips or files during an unattended loop; no full film without approval.
- Never commit a rendered film to git.
- Physics is the point: drop formation, rivulets, impacts and the leaf's motion
  are judged hardest.
