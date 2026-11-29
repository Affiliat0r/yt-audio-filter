# Premium video playbook

What making the Surah Nuh leaf-in-the-rain film (`nuh/`, November 2026) taught,
written so the next film starts where this one ended. Read it before planning a
new film; `/premium-video` is the workflow that applies it. Project-specific
incidents in the incident format are in [lessons-learned.md](lessons-learned.md);
the round-by-round scores are in `nuh/review_log.md`.

The film: a 308 s recitation (Ahmed Taleb, Surah Nuh) over an 8 s seamless loop
(192 frames at 24 fps, 4x slow motion of 96 fps real) of one leaf tip at night
in the rain, the moon behind. Rendered in code (numpy/cv2, no Blender),
developed with photocraft, physics computed, not keyed.

---

## 1. The owner and how to work with them

- **The owner's eye beats any reviewer.** After 22 rounds of critics naming a
  "ghost shell / ear / horn / thumb" at the drip tip, the owner looked once and
  said "the droplet has a weird edge that goes beyond the boundary of the leaf".
  It was a real bug the whole time. Show the owner stills early and often, and
  treat what they point at as the top fix.
- **Standing rules are hard constraints, above the score.** For this film: rain
  calm (it was called tiring and "electric shocks" once), the moon's seas
  visible and its clouds, leaves dark, no full film without approval, no clips
  during an unattended loop. A change that breaks one is reverted even if it
  scores higher; a fix the owner asked for is kept even if the score dips.
  Write them into the improve command and the review pack so they are never
  rediscovered.
- **Declared design choices are stated in the pack** (the moon drawn larger than
  a 100 mm lens would; the key light), so a reviewer knows they are deliberate.
- **Ask only what is the owner's to decide.** When they say "just give me a
  couple of shots", that is stills, not a clip and not a question back. When
  they ask for a command, give the command only.
- **Films never go into git.** An mp4 committed to the repo stays in its
  history after deletion (force-push to purge was refused). Send renders as
  files; keep `output/` out of commits.
- **Preview before the full film.** A 16 s half-resolution preview with the
  recitation under it (`photocraft.preview`) is what the owner approves; only
  then render the full film.

## 2. The feedback loop decides the quality

- **Iteration speed first.** Blender Cycles took hours per pass and killed the
  loop. A code-only renderer (numpy/cv2, ray-traced water as implicit surfaces,
  linear EXR, photocraft develop) does a full-resolution still in 3–7 s and a
  48-still review pack in 4–6 minutes. Choose tools by how many rounds a day
  they allow.
- **Stills first, at the frames that matter.** Every fix is checked on
  full-resolution crops of the named frames at 3–4x, *before and after side by
  side*, before a review is spent on it. A fix that does not show in the crop
  is not done.
- **Probe, don't guess.** The fastest diagnoses came from small probe scripts:
  - render the water canvas alone, the leaf alone and the composite side by
    side (alpha maps show silhouette and seam bugs at once);
  - colour each ray by what it ended on (out to the world / total internal
    reflection / the leaf) to see why a region looks wrong;
  - put a striped test texture under a bead to prove refraction works;
  - print the physics around an event (angular velocity at a strike, volume per
    frame, where a reference point projects) before believing a critic's claim.
- **Content-keyed caches** (a hash of the functions and constants that produce
  a plate) let expensive plates be reused safely across edits.

## 3. Independent review: how to run it and what it gets wrong

- A fresh critic agent per review, given only the pack path, never told what
  changed or earlier scores; never write a score yourself.
- **Reviewers are noisy: ±0.5–0.7 on the same pack.** Use the mean of two
  independent reviews per round. A difference under 0.25 between two-review
  means is a tie, and a tie keeps the newer version (it carries real fixes).
- **Revert on a real drop, then try a different fix.** Rounds 10, 11, 12 and 17
  dropped and were reverted. Re-apply a reverted change only when the drop is
  clearly explained by something else in that round, as with the waist and the
  ejecta fan from round 17, whose drop came from its rain change.
- **A finding repeated by two or more reviews in a row is a bug until a zoomed
  still proves otherwise.** Do not explain it away as "physically a thin film".
  The tip lobe was rationalised for ~14 rounds.
- **Critics' physics is sometimes wrong.** They claimed the leaf's weight torque
  ignored the tilt (it was r × mg), that strikes gave no kick (each reversed
  the spin in one frame), and that the leaf area was half what it is (they
  mixed up projections). Check with the numbers; then print those numbers in
  `physics.txt` so the next critic sees them.
- **Critics penalise owner choices regardless** (the moon's size cost ~1 point
  in optics and ambience every round). State them in the pack; the critic's
  rubric now says declared owner choices are not penalised.
- **The pack must hold what is judged:** frames around every event (the frame
  before, +1, +2, +3, +5 for impacts; the elongation frames before a pinch-off;
  five frames after each merge), the seam, a time sheet, `physics.txt` with
  every number a reviewer will check (volumes to two decimals, the leaf's
  frequency and damping, the light, honest exposure notes), and labels that
  say what is drawn ("slides along the margin", not "breaks away").

## 4. Physics: compute it, don't key it

- **Close the water budget.** What arrives (raindrops by the leaf's catchment
  and the rain rate, canopy drips, runoff) equals what leaves (drops shed,
  splash). The rain rate shown in the background follows from the same number.
  The owner noticed when the rain looked heavier than the tiny drip implied.
- **Pendant drop:** a relaxed 3D mesh under surface tension, gravity and fixed
  volume on the real tip; release at the critical volume; Harkins–Brown
  fraction falls; neck thinning by Day–Hinch–Lister, r ≈ 0.7(γτ²/ρ)^⅓; the
  satellite sized from the thread. The neck must *grow* over the neck time
  (pear → lengthening → waist → thread), never switch on in one frame.
- **Splash by the normal Weber number** (Clanet, β ≈ 0.9 We_n^¼; Mundo K for
  splash or deposit). The sheet is stretched downslope by the tangential speed
  over the spreading time; ejecta fan forward from an oblique hit (Bird et al.
  2009); a gentle drip deposits without fingers. Using the total speed made the
  gentle canopy drip outspread a raindrop.
- **Leaf:** a damped torsion spring with torques r × mg about the stalk and
  impulse kicks; state frequency and damping.
- **Frame rate vs physics.** At 96 fps real, a splash (1–8 ms) fits inside one
  frame and capillary modes above 48 Hz alias. Decide the capture rate per event
  at design time (a speed ramp around impacts if they must be read). Otherwise
  draw that single frame well, and pick oscillation modes that the frame rate
  resolves, at amplitudes that don't step more than ~10 % a frame.
- **Kinematic oscillations about the right point.** Merge wobble and recoil
  scaled about the drop's centre slid it off the tip; scaled about the tip, a
  squash pushed it behind the blade, where it vanished. Scale about where it
  hangs, and let a pinned drop stretch rather than squat.

## 5. Optics and rendering: the bugs that cost the most

| Symptom | Root cause | Fix |
|---|---|---|
| Lobe of water beyond the leaf's edge at the tip | 3D solve wraps a straight-sided blade wider than the acuminate tip | above the tip's end, keep water only inside the leaf's outline plus a 1.5 px meniscus, widening below as a fillet |
| Drop see-through on some frames ("ghost") | blade slab inside the drop only translated with the tip, wider than the real tip: rays took the background | rays meet the blade only where the rendered leaf is |
| Hairline of the leaf margin across the drop | leaf composited under water with premultiplied alpha counted twice | composite leaf over water inside the drop renderer |
| Glitter along the leaf margin | GGX moon glint divided by the relief's cosines, near zero at grazing; sky sheen sampled with relief normals | use the geometric normal where the leaf turns edge-on |
| Glints blink 30–60 % a frame | a moon lobe as narrow as the moon, point-sampled | analytic glints at the bisector point, intensity F·E·R1R2/4, spread by the lens |
| Rims and rivulets read as necklaces of dots | chains of small ellipsoids, each with its own glint | one continuous strip renderer, no point glints on strips |
| Snowman / seams in the necking drop | SDF switched by height; smooth-min of balls | continuous capped fields; one surface of revolution; blend from the critical pear |
| Drops darker than the moon behind them | refraction sampled a moonless sky | refract the frame's own plate, moon included |
| Hard 3×3 white block on a new small drop | sampled moon lobe on a tiny body | no sampled point lobe on small drops; analytic or key highlights |
| Impact sheet over the sky | ellipsoid cut by the leaf's plane, not its outline | clip sheets and beads to the leaf's alpha |
| Moon reads as a heart, or as a face | noise seed for the seas; lit cloud covering the limb | survey seeds on thumbnails for pareidolia; clear cloud off the disc so the limb reads |

General rules from these:
- **Silhouettes against the leaf outline are where artefacts live.** Check every
  water body's alpha against the leaf's alpha at 4x.
- **Never point-sample a source smaller than a sample.** Find highlights
  analytically or integrate them.
- **Everything a refraction sees must match what the frame shows.**
- **A backlit leaf makes water on its face nearly invisible** (étendue: a lens
  over a diffuse backlight shows that same radiance). That is physics, not a
  bug, so it is solved with light. A real night macro needs a key anyway: 1/3840 s at f/22
  is ~20 stops short of moonlight. A dim softbox (here a quarter of the moon's
  light on the leaf, cool) gives every bead a soft highlight on one side while
  the dark leaf takes little of it. Plan the key at the start.

## 6. Rain

- Render rain sharp and blur it in the develop (DoF sampling made speckle that
  read as electric sparks); count its light by disc area, not streak length;
  give the column a period of the whole loop (24 frames repeated visibly).
- At 96 fps real every disc moves 1–3 diameters a frame, so frozen rain reads as
  boiling bokeh. Pushing it farther back (4–20 m) made it invisible and scored
  worse. What reads: fewer, brighter, depth-varied discs; edge-lit against the
  moon; a few near-focus frozen drops; a longer shutter if streaks are wanted.
- Keep it calm: the owner rejected rain that "catches too much attention".

## 7. Composition and ambience

- Pareidolia check on a 240 px thumbnail: faces, hearts, animals, letters.
- No dead thirds: a black trunk slab took a quarter of the frame all film.
- Put the subject against one background: the drop on the moon's grey edge had
  the least contrast in the frame. Size it for the frame (48 px across at
  1920 px wide is small for a hero).
- The brightest thing should be the subject's light, not a backdrop.

## 8. Checklist before showing the owner anything

1. Owner's standing rules hold (list them).
2. Every water body's silhouette checked against the leaf at 4x on the event frames.
3. No highlight pops on, blinks, or steps by more than ~10 % a frame (glint
   persistence ≥ 90 % between quiet frames).
4. The seam: last two frames and first two, positions and velocities continuous.
5. `scene.mechanics(verbose=True)` clean; the water budget closes.
6. `physics.txt` true and complete (light, exposure, design choices, labels).
7. Thumbnail test: one subject, nothing to misread.
8. Before/after crops for each fix in this round.

## 9. Where this film stands (open for a future pass)

Kept version: round 23, two-review mean 5.1 (best 5.25, round 21); target 8 not
reached. What reviewers still ask for:
- beads on the face as lenses (rim, caustic, inverted moon) with wet tracks;
- impacts as a downslope tongue with a thick rim and ejecta on arcs, which
  needs a speed ramp;
- rain that reads without boiling;
- the drop's interior image and the remnant's recoil;
- the moon a stop down with silvered cloud edges, and a tighter frame with the
  drop wholly against the moon or wholly against the trees.
