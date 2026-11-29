# Review log: the Surah Nuh leaf-in-the-rain loop

Each round: `python -m nuh.review_pack --iter N --no-clip`, then a fresh `nuh-critic`
agent scores the pack (rubric in `.claude/agents/nuh-critic.md`). Scores are the
critic's, copied as given. Target: 8.0.

Weights: drop formation 15, rivulets 15, impact 15, leaf mechanics 10, optics 10,
ambience 15, background rain 10, temporal 10.

| Round | Date | Overall | Drop | Rivulets | Impact | Leaf | Optics | Ambience | Rain | Temporal |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-11-29 | **3.5** | 3 | 3 | 3 | 5 | 3 | 4 | 3 | 5 |

### Round 1 — top fixes (critic)
1. Pendant drop: sphere pasted over the tip with a flat pale triangle; neck goes ball → fat column (f139→f142); residual a static crescent, no recoil; falling drop a perfect sphere. Should be prolate, sheathing the tip, neck thinning to <0.2 mm thread by the last frame, residual jumping and ringing, falling drop ringing ±20 %.
2. Water on the leaf: beads read as black holes or flat discs, no visible rivulet (glitter dots), no wet tracks, ghost half-disc at f22; 1.4 mm3 edge drops cannot detach (Bo 0.07) — they should slide; show merge wobble.
3. Impacts: lamella a wireframe arc; ejecta all one speed, self-luminous white; inputs wrong — 1.7 and 2.0 mm drops both at 6.8 m/s (Gunn-Kinzer: 5.8, 6.5), canopy drips 4–5 mm3 though the tip itself sheds 14.
4. Moon/optics: moon far larger than 100 mm gives, maria readable, not clipped; "+" single-pixel glints impossible at f/22; scale inconsistent with "33 cm, 100 mm" (drops 1.5x small). *(Moon size and seas kept by the owner's standing instruction.)*
5. Background rain: repeats every 24 frames (bug); does not read as rain.
Bugs: 24-frame background repeat; tip triangle; ghost half-disc; physics.txt event frame for "critical" off by one; per-strike swing windows overlap; pack missing edge_drop_5, seam frames, merge frames.
| 2 | 2026-11-29 | **3.6** | 4 | 3 | 3 | 6 | 3 | 4 | 3 | 3 |

### Round 2 — top fixes (critic)
1. All water as refracting lenses: drops are dark navy "black pearls" (inside 22–30 grey vs sky ~120 behind), blocky inner reflection, glints off the silhouette; beads pale flat discs.
2. Temporal coherence: background bokeh "boils" (redrawn every frame), glints not attached to beads.
3. Impacts: show the sheet, retraction and the bead left; canopy drip (K≈53 normal) should deposit, not spray; ejecta must lean downslope.
4. Hanging drop: still a ball (needs aspect ≥1.25), pale wedge on the tip, neck in one frame only, remnant static, falling drop 1.7:1 oblate.
5. Rivulet/transport legibility: constant-width stroke, beads invisible en route, no merge wobble.
Bugs: timeline "critical" frame vs volumes; edge-drop grow time in screen s; budget sources unexplained; raindrop swing 7–8x too small vs momentum; pack lacks clip.mp4 (by design, --no-clip).
| 3 | 2026-11-29 | **4.2** | 5 | 3 | 4 | 6 | 4 | 4 | 3 | 5 |

### Round 3 — top fixes (critic)
1. Make transport visible: beads as 24–36 px domes with dark rim and highlight, seen travelling at their speeds; fading wet trails; a continuous margin rivulet with a running specular line ending in the tip sheath; merges step the drop up.
2. Make it night: right half is a near-white wash (luma 212), reads as overcast day; sky should be low-key. (Moon size kept by the owner's instruction.)
3. Impacts: sheet stretched downslope, darker and glossy; a visible ~24 px bead at the site after; show raindrop 2's impact (missing from the pack).
4. Hanging drop: still a ball with a pale opaque patch on the tip; thread a uniform cylinder (should be a cone thinnest at the drop end); remnant recoil not visible; dark marble interior; "bone" highlight.
5. Rain: boils instead of falling (should persist 5–10 frames); none over the sky.
Bugs: tip patch; glints pop (20–35 % persist); pack lacks impact_2 and frames f104–f122; leaf state not quite periodic (0.031 deg).
| 4 | 2026-11-29 | **5.2** | 6 | 4 | 4 | 6 | 5 | 6 | 5 | 6 |

### Round 4 — top fixes (critic)
1. Water on the leaf as water: beads at true size (24–36 px) with dark rim, inverted-sky crescent, steady specular; margin rivulet a continuous 5–9 px band with meniscus and wet track; beads seen travelling to each merge.
2. Impacts: continuous lamella with bright rim breaking into 4–10 fingers, asymmetric downslope (not stamped discs); ejecta airborne, downslope; retained bead visible next frame; arriving drop when in frame.
3. Pinch-off: smooth neck (no flat collar at f133); residual must recoil and ring (identical f135–f140); merges set off oscillation.
4. Night: sky below ~140/255, leaf rim-lit; drop speculars placed by the moon's position (now dead centre). (Moon size kept by the owner's instruction.)
5. Rain coherent: discs must advect downward 70–200 px/frame, not boil; faint discs over the sky; steady glints.
Bugs: stamped-disc sheets; bokeh regenerated per frame; defocused wet-spot discs on the in-focus leaf; centred clipped specular in every drop; impact crop labels off by one; larger bead slides slower than small ones.
| 5 | 2026-11-29 | **4.4** ↓ | 5 | 4 | 3 | 6 | 5 | 5 | 3 | 5 |

### Round 5 — score dropped: reverted to round 4's renderer and physics
Critic's top fixes: (1) impact sheet ran off the leaf and was ~19 mm long (Clanet with normal We gives ~5–7 mm), moiré, rim of dots, no retraction or kept bead; (2) beads still faint outlines, glints turn over ~40 % a frame; (3) drop a ball at 20 mm3, pops from cap to ball at f72→f74, remnant drawn far smaller than 8.86 mm3, no ringing; (4) moon too large, drop highlight centred, drop interiors ~50 % of background; (5) rain invisible (1–2.5 grey levels).
What hurt: the sheet sized by total We; rain dimmed away from the moon; size-scaled pinning put two merges four frames apart. Round 6 starts again from round 4.
| 6 | 2026-11-29 | **4.6** ↓ | 4 | 4 | 3 | 6 | 5 | 6 | 4 | 6 |

### Round 6 — below round 4: reverted to round 4 again
Critic's top fixes: (1) impacts: no lamella seen, no kept bead at the site, ejecta flying upslope in f113→f114; (2) drop a sphere under the tip, neck built of primitives (flat seam f136, collar f137, straight cones f138), satellite a white square, the tip triangle; (3) beads ghost discs, rivulet a dotted line of specks, edge drop fed by nothing visible, glints twinkle (25–35 % turnover); (4) rain missing over the trunk and the leaf, no near layer, no sharp dashes; (5) sky too bright, moon too large (owner keeps it).
Round 7 starts from round 4 with only targeted artefact fixes.
| 7 | 2026-11-29 | **5.1** ↓ | 5 | 4 | 4 | 6 | 5 | 6 | 5 | 7 |

### Round 7 — just below round 4 (5.2): reverted to round 4 again
Critic's top fixes: (1) beads flat discs, wet track pale painted strips, no visible rivulet; (2) impact 1 nearly invisible, impact 0 sheet a circle (should skid 2:1 downslope), no kept bead at the site; (3) drop circle shows through the blade as a ghost (a layering bug) — the tip never seen refracted inside it; falling drop a still sphere; remnant no recoil; (4) moon too large (owner keeps it), sky too bright; (5) treeline bokeh boils.
Round 8 from round 4: fix the drop/leaf occlusion (depth test), drop the pale wet strips, soften highlights, falling drop keeps ringing, neck collar fix.
| 8 | 2026-11-29 | **4.8** | 5 | 3 | 4 | 6 | 5 | 6 | 4 | 6 |

### Round 8 — scoring noise
Rounds 5–8 scored 4.4–5.1 against round 4's single 5.2, including round 8, which fixed a visible depth bug. Independent critics vary by about ±0.5 on similar packs, so from here each comparison uses the mean of two independent reviews. Round 4's pack and round 8's pack each get a second fresh critic (same prompt: only the pack's path).
Round 8 critic's top fixes: (1) beads ghost discs, glints churn (33–60 % survive), slivers on the margin; (2) impacts leave nothing at the site, lamella not oblique; (3) "snowman" necking, short thick thread, no recoil, the pale shape right of the tip, the drop's overlap styled differently at different volumes; (4) no legible moon (owner keeps its size), clouds too bright; (5) rain boils, none over the sky.
| 8 (2nd review) | 2026-11-29 | 4.8 | 6 | 3 | 4 | 6 | 5 | 5 | 4 | 6 |
| 4 (2nd review) | 2026-11-29 | 4.5 | 4.5 | 3.5 | 3.5 | 6 | 5 | 5.5 | 4 | 5 |

Two-review means: round 4 = 4.85, round 8 = 4.8. A difference under 0.25 between two-review means is counted as a tie (single reviews of the same pack differ by up to 0.7); on a tie the newer version is kept, as it carries real fixes. Round 9 builds on round 8.
Shared asks across the four latest reviews: beads as lenses (rim, steady glint), glints that persist; impacts skewed downslope, no floating blobs past the edge, a kept bead at the site; necking narrower above than the bulb (no snowman), the tip patch; a moon that can't read as a face; the dead-black left third; rain in depth.
| 9 (A) | 2026-11-29 | 4.7 | 6 | 4 | 3 | 6 | 5 | 5 | 4 | 5 |
| 9 (B) | 2026-11-29 | 5.1 | 6 | 4 | 4 | 7 | 6 | 5 | 4 | 6 |

Round 9 two-review mean **4.9** (round 8: 4.8): kept.
Shared asks: impacts readable (a refracting sheet with a bright rim skidding downslope; a bead after; the canopy drip a visible spread and recoil); beads with real optics (inverted sky, dark TIR rim, a glint that slides, not pops) and wet tracks; a moonlit night (sky median well below 220, a compact bright core) — and the bright cloud's outline reads as a heart, which must go; rain that doesn't boil; the "bubble shell" beside the tip; coalescence wobble and recoil; a wettable leaf (drip tips are on wettable leaves); leaf stiffness may be low.
| 10 (B) | 2026-11-29 | 4.3 | 6 | 3 | 3 | 6 | 4 | 5 | 3 | 5 |
| 10 (A) | 2026-11-29 | 4.6 | 5 | 3 | 4 | 6 | 4 | 6 | 4 | 5 |

Round 10 two-review mean **4.45** (round 9: 4.9): dropped, reverted to round 9. The new 15 Hz merge wobble stretched the drop off the tip at f94 (a capsule with a dark sickle over the leaf).
Shared top fixes: (1) beads visible as water: 25–37 px lenses with dark rim, steady glint on the moon side, caustic, sliding at their speeds with fading wet tracks; a margin line feeding the edge drop; (2) impacts by Weber number: a lamella 60–90 px with bright rim, ejecta as streaks downslope, a kept bead at f+1; the canopy drip spreads and recoils; (3) tip artefacts: dark flap at f138, ghost shell outside the leaf at f132/f172, horizontal seams and blocky refraction inside the drop; (4) moon size (owner keeps it), the centred frontal dot in drops, the leaf lit evenly from the front instead of rim-lit; (5) 40–60 % of leaf specks blink per frame; rain contrast ~2 %, invisible against the moon.
| 11 (A) | 2026-11-29 | 4.5 | 5 | 4 | 3 | 6 | 5 | 5 | 3 | 6 |
| 11 (B) | 2026-11-29 | 4.4 | 5 | 4 | 3 | 6 | 5 | 4 | 3 | 6 |

Round 11 two-review mean **4.45** (round 9: 4.9): dropped, reverted to round 9 (analytic glints, film-strip rivulet, merge stretch all out).
Both noted the moon is gone: round 9's cloud and seed changes left a bright structureless glow and no disc, against the owner's standing rule (moon's seas visible). That is fixed first in round 12.
Shared top fixes: (1) impacts: a continuous lamella with one bright rim line (not a necklace of dots), fingers downslope only for drops 0 and 2, none for the canopy drip; a retracting puddle at f+1–f+2 that becomes the kept bead, a wet patch; (2) beads as lenses like the edge drop, wet trails, the bead seen bridging into the drop; (3) night: a moon disc as the brightest thing, cloud well below 220, no heart-shaped glow; (4) neck seam at f132/f133, no recoil or merge ringing visible, ghost sheath right of the tip; (5) rain unreadable; bokeh blinks.
| 12 (A) | 2026-11-29 | 4.5 | 5 | 3 | 4 | 6 | 5 | 5 | 3 | 6 |
| 12 (B) | 2026-11-29 | 4.6 | 5 | 3.5 | 3.5 | 6 | 4.5 | 5 | 5 | 5 |

Round 12 two-review mean **4.55** (round 9: 4.9): dropped. Its impact rim strip, recession and leaf-glint change are reverted. The moon fix stays whatever the score: round 9's seas pattern broke the owner's standing rule (seas visible), so round 9 as it was cannot be the kept version. Round 13 = round 9 + the moon fix + different fixes.
Shared top fixes: (1) beads and wet tracks readable (beads refract correctly, checked on a striped test leaf at 3x magnification, but the dark, low-contrast leaf hides it); (2) impact sheet skewed downslope with a thick front rim and fingers there, a kept bead at f+2; (3) pendant: seams and stepped edge at f132/f133, the ghost lobe past the tip, flat-topped falling drop at f135, no merge wobble, no recoil; (4) night: cloud glow at ~220 reads as dusk, no legible moon disc; (5) the centred white highlight in every drop; leaf glints churn 30–50 % a frame.
| 13 (A) | 2026-11-29 | 4.9 | 6 | 3 | 4 | 7 | 4 | 5 | 4 | 6 |
| 13 (B) | 2026-11-29 | 4.6 | 5 | 3 | 4 | 6 | 5 | 5 | 5 | 5 |

Round 13 two-review mean **4.75** (round 9: 4.9): a tie under the 0.25 rule, kept (it carries the owner's moon rule and the pear-to-neck blend).
Shared top fixes: (1) beads and runoff visible, wet tracks, bead 1 seen arriving before the f94 volume step; (2) impacts: a rimmed sheet at f+0, no specks for the canopy drip, a bead at f+1; (3) no identifiable moon: the disc is wider than the frame is tall, its limb lost in cloud, the sky reads overcast; the dead black left slab; (4) drop interior: blocky rectangular refraction, a hairline of the leaf margin drawn across the drop (f95, f126), a seam band and doubled highlight at f132, the remnant barely moves, the glass dome right of the tip; (5) glints blink 17–61 % a frame; rain contrast 3–4 levels.
| 14 (A) | 2026-11-29 | 4.3 | 5 | 3 | 3 | 5 | 4 | 5 | 4 | 6 |
| 14 (B) | 2026-11-29 | 5.1 | 6 | 4 | 4 | 6 | 5 | 6 | 4 | 6 |

Round 14 two-review mean **4.7** (round 13: 4.75): a tie, kept. The moon now reads as a disc (both measured it, ~750–800 px); its size is the owner's.
Shared top fixes: (1) beads as lenses with a rim and a steady glint fixed to each bead; a continuous margin rivulet; bead 1 trackable f62–f94; (2) oblique impact: one connected rimmed sheet stretched downslope, ejecta in a downslope fan, the kept bead at f16–f20; (3) f132 seam and stepped silhouette (two stacked shapes), f133 square shoulders, merge wobble and recoil too small to see (≥10 % aspect asked); (4) rain: none in front of the trunk, uniform disc sizes, boils; (5) the trunk blurred 230–315 px, beyond f/22's ~73 px limit; ~50 % of leaf glints blink a frame; a centred catchlight in every drop.
| 15 (A) | 2026-11-29 | 4.8 | 5 | 3.5 | 4 | 6 | 4 | 6 | 4 | 6 |
| 15 (B) | 2026-11-29 | 4.6 | 5 | 4 | 3 | 6 | 4 | 5 | 5 | 6 |

Round 15 two-review mean **4.7** (round 14: 4.7): a tie, kept.
Shared top fixes: (1) beads as lenses ≥35 px with rims, wet trails, a glossy rivulet into the sheath; (2) impacts: the rim is a necklace of ~40 dots (each rim cap now carries its own glint), present one frame, nothing left after; a sheet that retracts into a visible bead over several frames, no ejecta for the canopy drip; (3) f132–f133 a straight-walled cylinder (the new revolved neck has no waist); no merge wobble or stub recoil visible; banding in the drop's refraction; (4) moon size and no sharp inverted moon in the drop; (5) rain absent over the dark left quarter. Also: specular dots floating beside the drop (the rivulet's caps glinting past the leaf's edge); the impact sheets stop at +3.2 frames.
| 16 (A) | 2026-11-29 | 5.0 | 6 | 4 | 4 | 5 | 5 | 6 | 4 | 6 |
| 16 (B) | 2026-11-29 | 5.2 | 6.5 | 3.5 | 4 | 6 | 5 | 5.5 | 4.5 | 7 |

Round 16 two-review mean **5.1**: the best so far (round 9: 4.9), kept.
Shared top fixes: (1) moving beads read as ghost rings without the glint and rim the resting beads and the edge drop have; wet trails; (2) the impact sheet a hairline outline centred on the impact point: a filled lamella with a thick rim, the impact at its upslope end, the bead carried downslope by the tangential momentum; ejecta downslope; resting beads inside the footprint swallowed; (3) moon size, a mostly clear moon in 20 mm/h rain; the dead left third; (4) rain discs jump more than a diameter a frame (weight the population to far distances), none over the moon or the trunk; (5) the neck appears deep in the frame bead 2 joins (elongation first, neck below the sheath). Also: the snap's lever arm may ignore the leaf's inclination (12.16 mm vs ~5–6 expected); the pack lacks f127–f131 and the frames after merges.
| 17 (A) | 2026-11-29 | 4.5 | 6 | 4 | 3 | 6 | 4 | 6 | 2 | 5 |
| 17 (B) | 2026-11-29 | 5.0 | 6 | 4 | 4 | 6 | 5 | 6 | 3 | 6 |

Round 17 two-review mean **4.75** (round 16: 5.1): dropped, reverted to round 16 (code; the pack's extra frames stay). Moving the rain 4–20 m back made it a faint texture both read as boiling, not rain (rain 2 and 3).
Shared top fixes: (1) the impact sheet's outline runs off the leaf into the air (f61, f113); a thick refracting rim, fingering downslope, ejecta from the rim; (2) running beads lose their glint near the tip (f126–f130), no trails, no visible feed for the edge drop; (3) rain that reads as rain, without boil; (4) the snowman still at f132 (two balls: the top is the 5 mm³ solved shape), the residual drop pops to a ghost at f137, merge wobble too slow; (5) moon size, flat cloud cut-outs. Also: the printed leaf frequency leaves out gravity stiffness.
| 18 (A) | 2026-11-29 | 5.1 | 6 | 4 | 4 | 6 | 4 | 6 | 4 | 7 |
| 18 (B) | 2026-11-29 | 5.0 | 6 | 3.5 | 4 | 6.5 | 4.5 | 5 | 4 | 7 |

Round 18 two-review mean **5.05** (round 16: 5.1): a tie, kept.
Shared top fixes: (1) beads as lenses, wet trails, a moving rivulet (the margin glint is a fixed line); bead 2 drawn past the leaf's outline (f126–f130); small beads sliding 10–17 mm contradicts their pinning; (2) impact: filled lamella with a thick rim, one-sided downslope; the canopy drip's sheet is larger than raindrop 0's although its normal Weber number is a third (the reach used the total speed); more droplets from raindrop 0; the kept beads at f16–f17; (3) moon size and a night exposure; (4) the tip shows as an upturned knob or thumb beside the drop (the blade slab reaches past the acuminate tip), a fat upper bulb at f132, no remnant wobble; (5) rain contrast ~2.6 levels, none over the dark left half.
| 19 (A) | 2026-11-29 | 4.95 | 6 | 4 | 4 | 6 | 5 | 5 | 4 | 6 |
| 19 (B) | 2026-11-29 | 5.0 | 6 | 4 | 4 | 6 | 4 | 6 | 3 | 7 |

Round 19 two-review mean **4.975** (round 18: 5.05): a tie, kept.
Shared top fixes: (1) beads legible as lenses, wet tracks, a continuous rivulet; (2) impacts: a filled lamella with a thick rim, ejecta fanned downslope (raindrop 0 still throws upslope), the along-leaf momentum carried by the deposited water; (3) rain that reads as rain over the bright sky, near-field and in-focus drops; (4) moon size, a stated light; (5) necking as two spheres at f132–f133, the merge and the neck in the same frame; a dark lobe over the tip; a ghost second rim outside the drop's lower edge (f0, f114, f133, f134). Also: strikes 0 and 1 show no kick on the measured edge.
| 20 (A) | 2026-11-29 | 4.85 | 6 | 4 | 4 | 6 | 4 | 5 | 4 | 6 |
| 20 (B) | 2026-11-29 | 5.2 | 6 | 4 | 5 | 6 | 5 | 5 | 4 | 7 |

Round 20 two-review mean **5.025** (round 19: 4.975): kept.
Shared top fixes: (1) beads as lenses (bead 2 a ghost disc f126–f130), wet tracks, a rivulet feeding the edge drop; (2) impact: a filled tongue thrown downslope with a thick rim, the kept bead from f17; (3) the moon's size (both: ~800 px vs ~120 px for 100 mm) and a scene lit only from behind: point highlights on every bead need a light the scene does not have; 1/3840 s at f/22 cannot be exposed by moonlight; (4) merge wobble gone in ~5 frames (a 20 mm³ pendant rings for 20–40 screen frames); the snowman highlights at f132; (5) rain that boils instead of reading as rain.
| 21 (A) | 2026-11-29 | 5.7 | 6 | 4.5 | 5 | 7 | 6 | 6 | 5 | 7 |
| 21 (B) | 2026-11-29 | 4.8 | 5 | 4 | 4.5 | 6 | 5 | 5 | 3 | 6 |

Round 21 two-review mean **5.25**: the best so far (round 20: 5.03), kept.
Shared top fixes: (1) beads with rims and a soft glint, wet trails, a continuous rivulet joining the drop (its highlight aliases into a zigzag at f115–f117); (2) impact sheets as filled refracting films with a thick rim, more droplets, the kept bead from f17; (3) the dark "ear" on the far side of the tip in every frame (the owner pointed it out too); the f132 stacked highlights; recoil and merge wobble; (4) moon and leaf: translucency over the moon, the cloud's bitten outline; (5) rain over the moon.
The owner, reviewing the stills: the drop has a weird edge that goes beyond the leaf's boundary. That is the ear: the 3D solve wraps a straight-sided blade wider than this acuminate tip, so its sheath stood out past the leaf. Fixed in round 22 (the water above the tip's end shows only within the leaf's outline and a 1.5 px meniscus, widening as a fillet below it).
| 22 (A) | 2026-11-29 | 4.8 | 5 | 4 | 4 | 6 | 5 | 5 | 4 | 6 |
| 22 (B) | 2026-11-29 | 5.2 | 5 | 4 | 4 | 6.5 | 5 | 6 | 5 | 7 |

Round 22 two-review mean **5.0** (round 21: 5.25): a drop of 0.25, but round 22's only change is the owner's fix (the lobe past the leaf's edge), so it is kept, as the moon fix was.
Shared top fixes: (1) the sheet as liquid with a thick rim, folding at the midrib; filled ejecta of varied size; the kept bead with a body; (2) water transport and wet tracks; the margin glint aliases into a staircase at f115/f117; (3) recoil, coalescence without a second highlight (f132), a smooth neck; (4) drops darker than the bright moon behind them (f114: 40–70 inside vs 100–120 behind) — they refract a moonless sky; (5) the moon competing with the drop. Also: the edge drop's glint pops in as a hard 3x3 block at f177; the merge wobble stepped ~20 % between frames; the light line in physics.txt contradicted itself; "breaks away" mislabelled.
| 23 (A) | 2026-11-29 | 5.1 | 6 | 4 | 4 | 6 | 5 | 6 | 4 | 6 |
| 23 (B) | 2026-11-29 | 5.1 | 6 | 4 | 4 | 6 | 6 | 6 | 4 | 6 |

Round 23 two-review mean **5.1** (round 22: 5.0): kept.
Shared top fixes still open: (1) beads on the face as lenses (rim, caustic, inverted moon) with wet tracks, and the margin film running into the drop; (2) the oblique impact as a downslope tongue with a thick rim, ejecta that persist on arcs, the kept bead moving off downslope; (3) rain that reads as rain without boiling (sparser, brighter, polygonal at f/22, also over the dark left third); (4) the drop's interior image (a flat band), the remnant's recoil, floating highlights at the neck (f132–f133); (5) the moon a stop down with its seas and silvered cloud edges. Also: the margin glint twinkles (f172→f173); the in-plane swing looks faster and smaller than physics.txt states.

## Close (2026-11-29)

Stopped after round 23 at the owner's request, below the 8 target. Two-review means by round: 1: 3.5, 2: 3.6, 3: 4.2, 4: 4.85, 5: 4.4, 6: 4.6, 7: 5.1, 8: 4.8, 9: 4.9, 10: 4.45, 11: 4.45, 12: 4.55, 13: 4.75, 14: 4.7, 15: 4.7, 16: 5.1, 17: 4.75, 18: 5.05, 19: 4.975, 20: 5.025, 21: 5.25, 22: 5.0, 23: 5.1 (rounds 1–7 single reviews except round 4). The kept version is round 23. A 16 s half-resolution preview was rendered for the owner (output/nuh/preview/nuh_preview_rain2.mp4); the full film is not rendered.
