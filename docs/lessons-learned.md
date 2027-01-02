# Lessons learned

The one place for what this repo's work has taught: how to make videos of
premium quality (Elif-Ba, the Surah Nuh leaf film, every new one), and the
incidents that cost real time. Part I and II are the craft; Part III is the
incident log.

**How to use it.**

- **Before** starting or changing a video, read Part I and the series notes in
  Part II. `/premium-video` is the workflow that applies them.
- **Before** debugging a failure that looks familiar, read the matching entry in
  Part III.
- **Keep it current yourself, without being asked.** At the end of every task
  that taught something (a fix that took more than one wrong guess, an owner's
  correction, a new rule, a technique that worked), update this file in the
  same commit. A new rule goes in Part I or the series' notes; a costly
  incident goes in Part III as symptom → what we tried → root cause → fix →
  rule → guards in code. Say in the reply what was added. Do not wait for the
  owner to ask: they should never have to.

---

# Part I — Making videos of premium quality

These hold for every video: the Elif-Ba lessons (an HTML/JS engine), the Nuh
leaf film (a computed, ray-traced scene), and whatever comes next.

## 1. The owner

- **The owner's eye beats any reviewer.** After 22 rounds of critics circling a
  "ghost shell" at the Nuh drip tip, the owner looked once and named it: water
  standing out beyond the leaf's edge. In Elif-Ba it was the owner who found the
  card style "too dull" and the ink of سَاَلَ beside its marks. Show stills
  early and often; what the owner points at is the top fix.
- **The owner's standing rules are hard constraints, above any score.** A change
  that breaks one is reverted whatever it scores; a change the owner asked for
  is kept even if a score dips. Write each rule into the workflow and the
  review material the moment it is given, so it is never rediscovered. Check
  them on every round's full frames, not only where you changed something:
  a change elsewhere (a noise seed) broke one silently once.
- **Every render goes to the owner for an OK before anything is uploaded**, and
  no full-length render happens before they approve a short preview or stills.
- **Declared design choices** that bend physics or the source on purpose (an
  oversized moon; Diyanet's dotted ya) are written down where reviewers see them.
- **Answer what was asked, in the form asked.** "A couple of shots" means stills;
  "the command only" means the command only. Ask only what is the owner's to decide.
- **Films never go into git.** A committed mp4 stays in history after deletion
  (purging needs a force-push, which was refused). Send renders as files.

## 2. Content and audience (Islamic, and for children)

- **No faces, figures or creatures** unless asked. The Elif-Ba mascot was removed
  on Islamic grounds; the world is flowers, sky, buildings, leaves, rain.
- **Only human recitation and recordings.** Arabic TTS was tested and rejected
  (Whisper heard بَ بِ بُ as unrelated words); Turkish TTS prompts were removed at
  the owner's request. No music, no sound effects. Credit the source (Diyanet).
  The owner's exceptions, 2026-12-19: the numbers and the paper ders 1-3 (letter
  names and short words) are text-to-speech. Quran and the besmele stay human.
- **Nothing a viewer could misread as part of a letter.** Toddler-perspective
  reviews found: a bar beside alif read as a second alif; badges beside dots
  read as extra dots; a pen under a letter read as a kasra; a ring above a
  letter read as a cezm; a dark nib beside a dot read as a dot; a minaret or
  cypress behind a letter read as an alif. Keep the sky behind letters empty.
  Check stills of anything new near a letter.
- **Check every glyph as rendered, not as encoded.** U+06EA draws as a hollow dot
  in Scheherazade and turned الرَّحِيم into الرَّجيم ("the accursed").
- **Simple for the audience it is for.** For three-year-olds: no prompts, no
  quiz, no comparison tests, five minutes at most (one owner-approved
  exception). For a recitation: calm above all; nothing that tires the eye over
  five minutes.
- **Pareidolia check on a 240 px thumbnail:** no face, heart, animal or letter
  where none is meant (the Nuh moon's seas read as a face with one seed and a
  heart with another).

## 3. The feedback loop decides the quality

- **Iteration speed first.** Blender Cycles took hours a pass and stalled the Nuh
  film; a code renderer (numpy/cv2, implicit-surface ray tracing, linear EXR,
  photocraft develop) does a full-resolution still in 3–7 s and a review pack
  in minutes. Elif-Ba's `seek(t)` draws any frame as a pure function of time,
  so `--stills` checks a look in seconds. Choose tools by rounds per day.
- **Stills first, at the frames that matter.** Check every fix on
  full-resolution crops of the named frames at 3–4x, before and after side by
  side, before spending a review or a render on it. A fix that does not show in
  the crop is not done.
- **Probe, don't guess.** Render a layer alone, the background alone and the
  composite side by side; colour each ray by what it ended on; put a striped
  test texture under a lens; print the physics around an event; project a
  reference point and compare it with the render. These found in minutes what
  guessing missed for rounds.
- **Content-keyed caches** (a hash of the functions and constants behind a plate)
  make expensive plates safe to reuse across edits.
- **Preview before the full render:** a short half-resolution preview with the
  real audio is what the owner approves.

## 4. Independent review

- **Fresh reviewers, unanchored.** A new critic agent per review, given only the
  material, never told what changed or earlier scores; never write a score
  yourself. For children's content, a toddler-perspective review (what could a
  three-year-old misread?) found more than any adult review.
- **Reviewers are noisy: ±0.5–0.7 on the same material.** Use the mean of two
  reviews per round; a difference under 0.25 is a tie and keeps the newer
  version; a real drop is reverted and the next round tries a different fix.
- **A finding two reviews repeat is a bug until a 4x still proves otherwise.**
  Never explain an artefact away as "physically a thin film".
- **Verify a reviewer's physics with the numbers before acting**, then print
  those numbers where the next reviewer will see them. Critics claimed a torque
  ignored the leaf's tilt, that strikes gave no kick, and that the leaf's area
  was half its value; all three were wrong.
- **Reviewers penalise declared owner choices anyway** unless their brief exempts
  them; exempt them.
- **Give reviewers what they judge:** frames around every event (before, +1, +2,
  +3, +5), the loop seam, a time sheet, and a numbers file whose labels say what
  is drawn ("slides along the margin", not "breaks away"), with the light and
  exposure stated honestly.

## 5. Physics: compute it, don't key it

- **Budgets close.** Water in equals water out; the rain shown matches the rain
  that feeds the drip (the owner noticed when it did not).
- **Use the real laws and print their numbers:** Young–Laplace pendant shape and
  critical volume; Harkins–Brown fraction; Day–Hinch–Lister neck thinning;
  Clanet spreading from the *normal* Weber number, Mundo's K for splash or
  deposit; downslope ejecta from an oblique hit (Bird et al. 2009); a damped
  torsion spring with r × mg torques for a leaf.
- **Events grow, they don't switch on.** A neck must form over its 28 ms, not
  appear in one frame; a merge rings; a remnant recoils.
- **Frame rate decides what can be seen.** At 96 fps real (4x slow motion), a
  splash (1–8 ms) fits inside one frame and capillary modes above 48 Hz alias.
  Plan a speed ramp or a higher capture rate for events that must be read, at
  design time; keep oscillations to modes the rate resolves and steps under
  ~10 % a frame.
- **Scale and squash about the right point.** About the centre, a hanging drop
  slid off its tip; about the tip, a squash pushed it behind the blade.

## 6. Optics, light and rendering

- **Silhouettes against the surface they sit on are where artefacts live.** Check
  every water body's alpha against the leaf's alpha at 4x. Clip what lies on a
  surface to that surface's outline.
- **Never point-sample a source smaller than a sample.** Glints blinked, specks
  glittered and rims became necklaces of dots until highlights were found
  analytically (the point whose normal bisects camera and light, intensity
  F·E·R1R2/4) and thin water was drawn as continuous strips.
- **Everything a refraction or reflection sees must match the frame.** Drops
  that refracted a moonless sky read darker than the moon behind them.
- **Light the subject the way a real crew would.** Water on a backlit leaf's face
  is nearly invisible (a lens over a diffuse backlight shows that same
  radiance); a dim key (softbox) is what real night macro uses, and 1/3840 s at
  f/22 needs it anyway. Plan the key at the start.
- **Paint harakat with a second font, not by stripping marks.** Scheherazade
  spaces letters for their marks, so a stripped word is narrower and the ink
  lands beside its marks (سَاَلَ). Draw the text in the mark colour, then in a
  markless font in ink; a per-hareke font for mixed marks.
- **Composite in the right order.** Water over an already-premultiplied leaf
  counted its edge twice and drew a hairline across the drop.
- **A 3D object over a 2D scene: hand the 2D frame to WebGL as a texture** on the
  ground plane, under a perspective camera whose z = 0 plane maps pixel for pixel
  (fov = 2·atan(H/2 / height)), unlit and untonemapped. Then glass refracts it,
  shadows fall on it (a ShadowMaterial plane), and the object's contact point lands
  exactly on the 2D paint. Headless Edge runs WebGL on the real GPU.
- **Metal and glass need a dark room around one bright light** in the environment
  map; a bright, even environment made the ferrule white plastic and the inks pastel.

## 6b. Motion that reads as a hand

- **Nothing moves faster than a hand could.** A performance squeezed into a short
  scene (the Elif-Ba title ran at 10x) is the first thing that reads as fake. Cut
  the performance or show its result, never fast-forward it.
- Human movement has laws: reaches follow a minimum-jerk profile and take
  log-distance time (Fitts); a pen slows in curves (speed ∝ curvature^-1/3);
  contact is staged (touch, spread, close, lift), not switched.
- **Scan the pose, not just the pictures.** Sample the pose every frame for the
  whole film and flag any frame whose change is 2.5x both neighbours; then check
  directions separately (the hair's trailing direction flipped 125° in one frame
  at a cusp while the position scan was clean). Every flag so far was a real bug:
  a phase ending where the next did not begin, a lean switched on at once.
- Where a direction is undefined (a stroke turning back), make the thing that shows
  it vanish there (the hair stops trailing), rather than choosing a side.

## 7. Rain, motion and the loop

- Render rain sharp and blur it in the develop (depth-of-field sampling made
  speckle that read as electric sparks); count its light by disc area; give its
  column the whole loop as its period (a 24-frame repeat showed).
- Frozen rain at 96 fps moves 1–3 disc widths a frame and reads as boiling
  bokeh. Pushing it farther back made it invisible. What reads: fewer, brighter,
  depth-varied discs, edge-lit against the light, or a longer shutter for streaks.
- **The seam:** the last frames and the first must continue in position and
  velocity; check both in every review.

## 8. Composition and ambience

- One subject, against one background (not on the edge between two), large
  enough in frame (48 px across 1920 is small for a hero).
- No dead thirds; the brightest thing serves the subject.
- For Elif-Ba: right-to-left camera travel, as Arabic is read; the sky behind
  letters empty; light rather than decoration for emphasis (a halo, a bounce).
- **Text over a film must leave the subject's action clear.** Find where the
  events happen (a contact sheet over one cycle) before placing text, and keep
  the block out of that region on every frame, the longest line included.
  Centred and low is what the owner wants: one line of Arabic per ayah (a long
  one set smaller, never wrapped), the translation under it. Moving the text
  into a side column was rejected; a divider line between Arabic and
  translation was rejected as clutter.
- **Premium text is timing, not decoration:** words that light up as they are
  recited (dimmed until then) and a soft rise-in carry it; one gold accent
  (the ayah-number ornament) is enough.

## 9. Publishing

- `upload_with_explicit_metadata` (category, chapters, credits) then
  `set_thumbnail`; YouTube chapters need the first at 0:00 and each ≥ 10 s.
- **YouTube's daily upload limit** (`400 … exceeded the number of videos they may
  upload`) is per channel. It can lift the same day: on 2026-12-25 four uploads went
  through, the fifth was refused at 11:47, and at 14:01 all five remaining ones were
  accepted. So retry every two hours in the background with a script that is safe to
  rerun; don't hammer it, and don't wait a whole day.
- **A studio property is only clear after days, and never for good.** Read
  `contentDetails.regionRestriction` back the day after an upload (`blocked` lists
  countries; `allowed: ['CA']` means blocked everywhere but Canada) and tell the owner.
- Thumbnails are rate-limited per channel (~10 back to back earns a 429); pace them.
- **`set_thumbnail` straight after the upload can fail while YouTube is still
  processing the file** (it returns False, non-strict). Retry once processing is
  done, then read it back; don't report a thumbnail that didn't take.
- **The thumbnail must look like the video.** `render.py --thumbnail` draws the
  garden style whatever `--style` says; for the paper style, use a frame of the
  title sheet (ffmpeg `-ss` on the master, scaled to 1280×720).
- **`videos().update(part="status")` replaces the whole status.** Leave out
  `embeddable`, `publicStatsViewable` or `license` and they reset to false (it
  happened to `N7cRWyYhb6w`). Copy them from a sibling video. An update that
  also carries `containsSyntheticMedia` was silently not applied (2026-12-13),
  so the "altered or synthetic content" label is set in Studio, not by the API.
  Always read the status back after an update.
- **Voice B is AI-converted:** say so in the description ("yapay zekâ ile çocuk
  sesine dönüştürülmüştür") next to the Diyanet credit.
- **Uploads run on the owner's PC.** The YouTube credentials live only there
  (`~/.yt-audio-filter/`); a cloud session has none, and can reach the PC only
  if the owner shares a folder through Remote Control. From the cloud, prepare
  everything instead (a metadata JSON in `examples/`, the thumbnail, the
  video sent to the owner) and give the exact command to run there.
  `scripts/upload_from_metadata.py <metadata.json> --video <file>` uploads and
  sets the thumbnail in one command; keep the thumbnail in the repo (small) so
  the PC has it. When work moves from the cloud to the PC, leave a `HANDOVER.md`
  on the branch: state, files and where they are, the exact steps, the owner's
  rules, what to record afterwards.
  Say in it **how the video reaches the PC**: it is not in git (GitHub refuses
  files over 100 MB), so the owner downloads it from the chat. The first
  handover only said "the downloaded file", and the PC went looking on the branch.
  When the uploading PC is not the one the owner chats on, carry the video on a
  separate transport branch (`nuh-film-upload`), split under GitHub's 100 MB
  limit (`split -b 90M`), with the join command and its SHA-256; the work branch
  stays free of video, and the transport branch is deleted after the upload.
  Ask the owner first: pushing to a new branch needs their OK.
- **Sending a video to the owner** in chat is capped at 500 MiB. A 1080p master at
  crf 16 for 5 minutes is ~820 MiB; send a crf 21 1080p copy (~150 MiB) and the
  720p, and keep the master on disk for upload.
- **On the PC, `SendUserFile` is capped at 30 MiB**, and the owner did not always
  see what it sent ("where can I see it?"). Send a 45 s 720p crf 23 preview
  (~6 MiB), *and* open the full render in their player (`Start-Process <mp4>`)
  with its path in the reply.

## 10. Checklist before the owner sees anything

1. The owner's standing rules hold, on full frames.
2. Every silhouette checked against what it sits on, at 4x, on the event frames.
3. Nothing could be misread (letters, thumbnails, pareidolia).
4. No highlight pops, blinks, or steps by more than ~10 % a frame.
5. The seam, if it loops.
6. Budgets and numbers true; the numbers file says what is drawn.
7. Before/after crops for each fix.

---

# Part II — Series notes

## Elif-Ba (`elifba/`)

Project facts and the lesson table are in CLAUDE.md ("Elif-Ba videos") and
`elifba/README.md`. The format the owner settled on: each item shown and said,
with pauses to say it back; five minutes at most (ders 2 the exception); only
Diyanet's recordings; a soft clay diorama at golden hour (since 2026-11-15, after
"too dull"); no characters; reading words before cezm (owner, 2026-11-16); ders
1b and 3b the quiz-like lessons (owner, 2026-11-21, 2026-11-29: "letters with
harakat, randomised"). A single letter with its hareke is far taller than the
letter alone: at 470 px its damme touched the bunting, so marked letter cards
are fitted to 360 px of ink and hung lower (`letterStation`). Check stills of
the tallest marks (damme over هـ) whenever a card size changes.

**In trial (2026-12-12), not published:** a *paper* style (`render.py --style paper`)
and *voice B* (`--voice b`, `elifba/dub.py`), at the owner's request.
- Paper: an artist's desk from above; a brush paints each letter in watercolour
  in writing order (glyph thinned to a centre line, traced from its top-right
  end; body, then dots, then the hareke after a dip in its colour). The owner
  rejected the first two tries as too literal ("a canvas board in the garden",
  "plain paper"): asked for "creative", go to a whole scene, not a texture.
- Voice B: Diyanet's own recordings re-voiced (ElevenLabs Voice Changer, then
  WORLD: F0 ~290 Hz, formants +12%), so pronunciation and timing stay human.
  Text-to-speech was tried first and sounded fake (owner) and misread (Whisper
  2/6 for edge-tts, 5/6 for ElevenLabs). The besmele is in voice B too (owner). The free
  ElevenLabs plan allows no library, designed or cloned voices via the API.
- Not done, on purpose: a voice cloned or derived from Niloya's (a real voice
  actress); no Niloya audio is used.
- Owner's notes since (2026-12-12): the brush dips into **inkwells** (not palette
  pans), is **1.7x** bigger, and **writes slowly and measured** (260 px/s, a dot
  0.45 s) so the letter's formation is visible. Each letter gets its own measured
  paint time (`python -m elifba.paint_times`, rerun when the brush or letters
  change); to stay under five minutes ders 3b shows 17 of 28 letters, harakat
  balanced (owner chose this over two parts or a longer video).
- One critic round (two reviews, mean 4.35) found real bugs (no answer silence,
  vector-looking paint, brush jumps, voice B misheard); the owner then stopped the
  loop: "no more critic review rounds, you're wasting time". Act on the owner's notes.
- **Owner, 2026-12-13: "the brush and everything it does, ten times more realistic",
  and "ta ... pause ... ta, then the next letter".** The brush is now a 3D object
  (`engine/brush3d.js`, three.js r159 vendored in `engine/vendor/`, WebGL on the
  GPU): lacquered handle, crimped nickel ferrule, a tuft of hair that bends, presses
  flat to exactly the stroke's width and trails behind, single hairs that fan out
  when pressed; perspective from a camera 2600 px above the desk; a window key light
  with contact-hardening shadows (PCSS); glass inkwells with ink in them; a water
  glass that clouds with each rinse and ripples when stirred; motion blur over a
  1/60 s shutter. Every action is staged: reach (minimum-jerk, Fitts timing), dip and
  wipe on the lip, touch down / spread / close / lift (0.18 s each), strokes at
  speed ~ curvature^-1/3, two presses for a touching pair of dots, rinse and tap.
  - Each paper letter is now said, paused 3 s, said again (`SANDWICH_PAUSE`); the
    first hearing starts when the last stroke ends (the brush goes home during it).
  - **No fast-forward, ever.** The besmele, title and "Aferin!" were painted in
    their short scenes at 2.4x, 10x and 2.9x speed; they now arrive already painted
    (`PREPAINTED`) and only letters are painted on screen, at real speed.
  - The brush is a large round (belly radius 26 px): a smaller one had to spread
    2.5x to fill ت's bowl and read as a rubber paddle.
  - Realism costs time: ders 3b holds 16 letters in 4:58 (was 17), harakat as even
    as the shuffle allows. Rerun `python -m elifba.paint_times` after any change to
    the brush; it records the time to the last stroke too.
  - Owner, same day: **"the brush must also trail along, flexibly".** The hair tip
    is a damped spring on the ferrule (`FLEX` in engine.js, 4.2 Hz, ζ 0.3),
    simulated once per scene at 240 Hz so frames stay pure functions of time: in the
    air it lags when the hand accelerates and swings through when it stops (20-40
    px); on the paper friction pulls it behind the motion (lag 0.17 s, ~35 px at
    stroke speed) and it comes round a bend late. A geometric trail (pointing
    straight back from the velocity) read as stiff. Some single hairs are lighter
    so the trailing fibres show against paint of their own colour.
  - **No hand** holds the brush (owner, 2026-12-13, asked and answered): the brush
    moves on its own. Don't add a hand, arm or any figure to this style.
- **The paper series (owner, 2026-12-19):** ders 1 (elif–ya) and ders 2 (shuffled)
  in **two parts each** (14 letters, ~3:35), ders 3 **writes short words** ("gewoon de
  schrijfvolgorde, simpele woorden, niet te diep": body right to left, dots, harakat),
  and **numbers 1-20 in nl/tr/en**. **Voice B for all of it, never ask** ("natuurlijk
  stem B ... ben je gek?"). Every letter and word keeps the sandwich, also in the
  shuffled lesson.
- **Numbers:** numeral painted, then one dab per unit in a pencilled ten-frame (2x5);
  from 11 the first ten-frame arrives full. To fit 5:00 the dots go at 2.5 a second
  and the wait after the second hearing is 0.5 s (4:57). Recordings: Wikimedia
  Commons, CC BY / BY-SA (`fetch_numbers.py`, credits in `data/numbers_sources.json`);
  Lingua Libre had all 20 for tr (ToprakM) and en ("Back ache") but only 11 for nl,
  so nl uses the `Nl-<word>.ogg` files. Voice B makes mixed speakers one voice.
  Commons rate-limits hard (429 on upload.wikimedia.org): fetch slowly, resume.
- **The numbers are ElevenLabs text-to-speech in voice B's voice (owner, 2026-12-19):**
  the Commons recordings re-voiced by speech-to-speech sounded "truly abysmal". Amateur
  recordings by several speakers, then speech-to-speech, then the WORLD child shift: each
  step added its own artefacts. The owner first asked for Google Cloud TTS
  (`tts_google.py`, kept, needs an API key), then: "just try harder with eleven labs".
  Now `tts_eleven.py` makes the words from text with Jessica (voice B's base), and
  `dub.py` gives them only the child shift. `render.py --voice b` on a numbers lesson
  uses them. The override is for the numbers only: the letters stay Diyanet / voice B.
- **A lone word drifts to the voice's own accent; a whole sentence does not.** Jessica
  is an American voice: "Tien." on its own came out as "team" (Whisper language-ID:
  English). Said as one count ("Eén. Twee. ... Twintig.") the take is Dutch (ID 0.92)
  and every number is heard right; it is then cut per word at the gaps, using the
  character timestamps of `/with-timestamps` (every cut 57+ dB below peak, so pure
  silence). Turkish: turbo v2.5 with `language_code: tr` (ID 0.98). `previous_text` is
  not billed; turbo costs about half a credit a character, eleven_v3 several.
- **Judge accent with Whisper's language-ID over a whole utterance**, not on one word:
  on a lone word it is noise (the native Commons "één" scored English too). And a
  Whisper score is not a listening test: "17/20 match" went out as a sound the owner
  could not stand.
- **Whisper is a weak judge of a lone Turkish word**, even in the original: it heard
  ToprakM's "dört" as "Tövbe" and "beş" as "Teşekkürler". So a low score on a tr
  number (1, 4, 7, 8, 12, 15 in voice B) means "listen to it", not "it is wrong".
  English scored 20/20, Dutch 17/20. Turkish and English together cost ~1,600
  credits (9,198 of the month's 10,000 used on 2026-12-19; resets 2027-01-12).
- **A subtitle "1" at 84 px read as a J** once painted (its flag melts): the numbers'
  title is 124 px, weight 900. Check every small numeral as rendered.
- **Voice B is checked per clip by Whisper, and the check must fit the clip:** a
  syllable must match exactly; a word or number scores by similarity, all versions
  tried, the best kept; a number also against its known word (Whisper writes "13",
  hears "twee" as "TV" in the original). Words voice B still garbles are left out of
  the lesson (`UNCLEAR_IN_VOICE_B`). The batch conversion is tried first: a single
  conversion costs credits again (free plan: 10,000 a month).
- **Paper ders 1-3 are Arabic text-to-speech (owner, 2026-12-19: "dont want the diyanet
  s2s anymore. just do (arabic) text to speech").** `tts_arabic.py`: ElevenLabs turbo
  v2.5 with `language_code: ar`, the letter *names* (ألف, باء ...) and the words of
  ders 3, each set said as one take and cut at the quietest 10 ms of every gap (every
  cut 70+ dB below peak; the gap midpoints were only 30-41 dB down). Whisper: the names
  take ID ar 0.98, all 15 words exact. The 2026-09 rejection still holds for what it
  was about: a lone haraka syllable (بَ بِ بُ), which TTS cannot say, so ders 3b stays
  voice B. The besmele stays Osman Şahin's human recording (`quran_human`).
- **Ders 3's words at half speed (owner, 2026-12-19: "slowed down by 50%, compensate
  for the voice frequency").** Played slower, a voice drops in pitch (half speed is an
  octave); resampled back up, its formants shift instead. `tts_arabic.slowed` stretches
  in the WORLD vocoder, which keeps both: the median F0 stays put (170 -> 170 Hz for
  اَمَرَ, within 7% for every word checked). A slow speaker lengthens vowels, not
  consonants, so voiced frames take the stretch (x2.3) and the rest little (بَعَثَ's
  unvoiced 0.18 s -> 0.19 s): ت stays a stop and ث does not drag. The slow file is made
  *before* the storyboard measures it, so the second hearing, the 3 s pause and the
  five-minute budget follow on their own (11 words still fit, 4:58), and the child
  shift after it lands where it always did. Whisper still hears all 15 words.
- **Then syllable by syllable, and the brush points (owner, same day):** slowed down, "the
  letters do not come out clearly; say them separately, me, ra, with a very small pause
  so it seems one whole", and "it is not clear to the child where to look: point with
  the brush where you are". `tts_arabic.syllables`: each word is cut out of the take at
  its consonant onsets (اَ | مَ | رَ), each syllable's *vowel* is drawn out and its
  consonant kept as recorded, every syllable ~0.41 s and equally loud, 0.09 s between.
  The onsets go to the scene (`said`), and `pointAlong` in engine.js moves the brush
  under each letter as its syllable starts (from below: the harakat are above; handle
  turned down and away), waits under the first letter in the pause, goes home after
  the second hearing. `POINTS` holds each word's letter positions on the STROKES grid.
  What each fix took (Whisper on the words in a row as the judge):
  - stretching by voicing stretched ر, ل, م like vowels: a ر tap 2.3x long was heard د;
  - the vocoder softens a stop's burst: the consonant is now the recording itself;
  - the speech engine's timestamp for a vowel can fall inside the burst before it
    (ختم's ت): the vowel starts no earlier than 30 ms after the consonant sounds;
  - cut out of a word, the last syllable was 5-13 dB under the first (the voice falls at
    a word's end) and the middle one 0.2 s against 0.7 s: levelled and evened out.
  Whisper cannot judge a lone CV syllable: it heard Diyanet's own human رَ as "إلى اللقاء".
  Judge the words in a row, and not first in the row (the first word is misheard more).
  Left as is: in voice B, Whisper hears ختم as خدم; it does so for the unshifted adult
  voice in a short context too (the take's ت is weak), and a +5 dB consonant boost did
  not change it, so the boost was not kept.
  - Then "too broken, not a smooth transition" (owner, same day): 90 ms of silence was
    too much, and worse, each syllable was cut where its vowel still sounded, so it
    stopped dead. Now every vowel dies away over 70 ms (a raised cosine, the way a voice
    lets go) and the next syllable follows 25 ms later: ~50 ms under -30 dB per joint,
    most of it a stop's own closure. **Rule: separate syllables with a fade, not a gap.**
    A pause a child should hear as one word is the vowel letting go, not silence.
- **Every ders gets the brush and voice B (owner, 2026-12-24: "alif ba derses need to be
  redubbed with the brush theme except the one already uploaded", and "I told you to make
  vids about numbers ... where are those?").** A preview that went unanswered for five days
  was not a no: the owner thought the videos were being made. Say in one line, every time,
  what is waiting for their word. Ders 4's brush version is `yazilis` (its words).
  - **Ders 3 (`harekeler_1/_2`):** painting 84 whole letters takes fifteen minutes, so the
    letters stand in ink (known from ders 1) and the brush adds only what is new, the
    hareke. Each is said as its stroke ends; rinsing and dipping for the next colour is
    the pause; then all three again, the brush under each.
  - **Ders 2 (`kelime`):** the same idea inside words: the word stands in ink but for the
    lesson's letter, which the brush paints in at its place. A canvas can split a word: the
    letter's joined form is the letter between zero-width joiners, its place the advance of
    what comes before it, held to the word's own ink. Paint it 6 px over the seam, or two
    ragged edges leave a white slit and the word falls apart.
  - Letters inside words need their own stroke order (`FORMS`, 69 letter-and-place entries): the geometric
    trace had ص, ط, ج, ك, ع wrong and put dots before teeth. Drawn out on check sheets
    (green start, red end) all 84 could be judged in three looks.
  - **The numerals had the same fault unseen since 2026-12-19:** 9 went from its tail up,
    3's lower half appeared without the brush. Now `DIGITS`. When a rule is fixed for one
    script, check every other thing the same code draws.
  - **ن's dot in نظر was never painted** (beside a small tooth a dot is as big as the
    letter's body, so it went as a one-point stroke): another letter, on a sheet that
    looked fine at thumbnail size. `window.__coverage()` now measures every connected part
    of every glyph, and a test holds it. Pairs of dots at small sizes are found by shape.
  - **Look at every sheet of a full render, not at a sample:** فَتَحَ's bowl hung over the paper's
    edge and only showed in the finished film, because the preview stopped before it (a
    30-minute render again). Words are now held to 700 px of height as well as to the width.
- **The numbers are not Elif-Ba (owner, 2026-12-24: "the numbers mp4 are not Elif-Ba
  related, they're just numbers lessons").** They share the engine, nothing else: files in
  `output/numbers/numbers_<nl|en|tr>.mp4`, no Elif-Ba in a name, title, thumbnail or
  playlist. Files named `elifba_getallen...` among nine lessons were why the owner had to
  ask twice where the numbers were. **Rule: name a file after what the owner calls it.**
  - **"Well done!" ran over both edges of the paper** (the size was set for "Aferin!") and
    I had passed that sheet as correct. A text that comes in several languages is measured,
    never set for one of them: `window.__lines()` and a test. Only the ending was rendered
    again and joined at a keyframe with `-c copy` (cut the head with `-frames:v N`; `-t`
    left three frames too many), so seven seconds of film instead of five minutes.
- **Publishing a batch (`scripts/upload_elifba_brush.py`):** it reads the titles on the
  channel before each upload, writes each id to `state/` at once and stops at the daily
  limit, so a rerun carries on without duplicates.
- **A word must be spoken as a word (owner, 2026-12-26: "absolutely wrong"; ders 5 taken
  offline).** The words of ders 4 and 5 were glued from separate syllables: Whisper heard
  اَمِنَ as "ami nani" and عَدَدَ as "ah dah dah". Whole-word takes are heard as the words
  (`tts_arabic.whole_word`). Whisper had judged the syllables, never the joined words: check the
  clip the film actually plays, and let the owner hear new audio before a render.
- **Lone short syllables from text-to-speech, after all (`tts_syllables.py`):** the engine
  cannot say بِ, but it says بي perfectly. All 28 kesras and dammes were said long, as pairs
  in two takes ("بي بو. تي تو.", 197 characters, about 80 credits), and cut to 0.46 s with the
  vowel dying away; the fethas are the starts of the letter names (باء) and of ders 3's
  words. Whisper heard 23 of the 28 pairs right in the takes (ث ح ذ ط ظ each slipped to a neighbour). Details that took a second try:
  cut 50-80 ms before the next consonant (شَ was "shaj", نَ was "nan"); غين's "a" glides into y
  at once, so غَ is غ's own consonant on خَ's vowel (Whisper hears it as قَ: the owner's ear
  decides); **inside a word a syllable must be 0.27 s**, at 0.46 سُبُلَ became "soobooola", and
  in Arabic a long vowel is another word. Whisper judges rows, never a lone syllable, so all
  of them get the same child shift instead of one chosen by it.
- **Render in a second worktree while others run:** a running lesson loads its code when it
  starts, so editing the engine in place would have changed the next lessons in the queue.
  (Remove the `elifba/audio` junction before removing the worktree, or the audio goes too.)
- **Writing order (owner, 2026-12-19: "the writing in arabic is from right to left.
  from top to bottom ... fetch real videos of arabic calligraphy and try to learn how
  it's done").** The order now comes from real hands: six handwriting videos read frame
  by frame (`elifba/data/stroke_order.md`, sources and confidence per letter), written
  into the engine as `STROKES`. Each letter and each ders-3 word is a list of strokes,
  each a few waypoints on a 0-10 grid over the body's box; the brush follows the
  glyph's own skeleton between them (breadth-first), and whatever they miss is traced
  after them (`missed` in `window.__plans()`, 0 for all 41). What the hands do that a
  "start at the top right" rule gets wrong:
  - every stem top-down; inside a word the pen lifts at the baseline, draws the
    ascender (ل, final ا, the tall د of عد/حذ/بد, ك's slant) from its top and carries on;
  - ج ح خ start the head at its left hook, run right, turn sharply down into the bowl;
  - the loop of ص ض ط ظ starts at the joint, clockwise; isolated ط ظ loop then stem;
  - ف ق و (and م's head) counter-clockwise from the right side, then the tail;
  - body first; in a word all dots after the skeleton, left to right (the pen's way
    back); in a letter the top dot first, then left to right (ت: left dot first);
    harakat last, each fatha one stroke upper-right to lower-left (`barPath`).
  To add a letter or word: `window.__skel()` dumps the skeleton, draw it on the grid,
  write the waypoints, check the plan sheet (numbered strokes, starts, arrows).
  The hand's order is slower (out and back over teeth and ج's head): ders 3 now holds
  11 words in five minutes (was 13); a re-render of ders 3b would hold 14 letters (16).
  Rerun `python -m elifba.paint_times <lesson>` for every lesson after a STROKES change.
- A render whose output file is open in a video player cannot be replaced on
  Windows (`PermissionError` on `partial.replace`): the finished render stays as
  `.partial.mp4`. Close the player first, or render to a new name. Diyanet refuses the sandboxed
shell (403): run `fetch_audio` from PowerShell.

## Surah Nuh, the leaf in the rain (`nuh/`)

A 308 s recitation (Ahmed Taleb) over an 8 s seamless loop of one leaf tip at
night in the rain. Owner's standing rules: rain calm; the moon's seas visible
and its clouds (its 7° size is the owner's choice); leaves dark; a dim softbox
key camera-left since round 21. 23 review rounds (`nuh/review_log.md`): best
two-review mean 5.25 (round 21), kept version 5.1 (round 23), approved by the
owner on its 16 s preview, full film rendered 2026-11-29.

Rendering the full film: `python -m nuh.shot --frames 0:192` (1920x1080, ~5–6 s a
frame, ~20 min), then `photocraft.develop(fi, force=True)` for every frame and
`photocraft.film()` (the loop over the 308 s recitation with fades; a 1080p
master and a 720p copy, ~15 min of encoding). The paths `output/nuh/raw`,
`frames` and the films are shared with the old Blender build: render over them
with `force=True`, and check `output/nuh/raw_rain/` is empty (an old rain layer
there would be mixed in).

The rendering bugs that cost most, with their fixes:

| Symptom | Root cause | Fix |
|---|---|---|
| Water standing out beyond the leaf at the tip | 3D solve wraps a straight-sided blade wider than the acuminate tip | above the tip's end, water only within the leaf's outline plus a 1.5 px meniscus, a fillet below |
| Drop see-through on some frames | the blade slab inside the drop only translated with the tip and reached past it: rays took the background | rays meet the blade only inside the rendered leaf |
| Hairline of the margin across the drop | water composited over a premultiplied leaf | leaf over water inside the drop renderer |
| Glitter along the leaf margin | GGX glint divided by the relief's near-zero cosines at grazing | the geometric normal where the leaf turns edge-on |
| Glints blink 30–60 % a frame | moon lobe as narrow as the moon, point-sampled | analytic glints |
| Rims and rivulets read as necklaces of dots | chains of ellipsoids, each glinting | one continuous strip, no point glints |
| Snowman and seams in the neck | SDF switched by height; smooth-min of balls | continuous capped fields; one surface of revolution; blend from the critical pear |
| Drops darker than the moon behind | refraction of a moonless sky | refract the frame's own plate |
| Canopy drip outspread a raindrop | sheet sized by the total Weber number | the normal one, stretched by the tangential speed |
| Moon reads as a heart or a face | noise seed for the seas; lit cloud over the limb | survey seeds on thumbnails; clear cloud off the disc |

**On-screen ayat (2026-11-29, `nuh/ayat.py`)**, the owner's request before the
upload: Arabic in Naskh (Amiri Quran), white, English (Sahih International)
beneath. Owner's rules, from three rounds of stills: centred; each ayah's Arabic
on **one line** at 44 px; translation 31 px; no divider; the block starts below
y≈860 so the drop at the tip (y≈700) is never covered. Words light up as
recited. The text layer is a page with `seek(t)` (like Elif-Ba's engine),
screenshotted only when its quantised state changes (~2,400 distinct frames for
308 s) and overlaid via an ffconcat list; a full re-render takes ~3 min.
Timings in `nuh/data/ayat_taleb.json`: faster-whisper medium word timestamps,
Needleman–Wunsch aligned to the normalised Uthmani text (224/226 words). Ahmed
Taleb recites no basmala, so none is shown. Published as "Surah Nuh | Ahmed
Taleb" in the "Quran" playlist: `azsdQZCM7rU` (public, thumbnail set).

Open for a future pass: beads on the leaf's face as lenses with wet tracks; the
impact as a downslope tongue with ejecta on arcs (needs a speed ramp); rain that
reads without boiling; the drop's interior image and recoil; the moon a stop
down; a tighter frame with the drop wholly against the moon or the trees.

## Recitation over a Toy Factory cartoon (`scripts/render_*.py`)

- **Never loop the visual (owner, 2026-12-19):** "telkens een unieke video achter
  elkaar ... geen herhalingen van dezelfde video's". The earlier police renders
  looped one 5-minute story; now distinct stories are joined end to end, each used
  once, and the visual must be at least as long as the recitation
  (`scripts/render_quran_unique.py` refuses to render otherwise and refuses
  overlapping segments). Cut at the source's own scene changes (ffmpeg
  `select='gt(scene,0.25)'`), and end the last story near its own ending.
- **Toy Factory re-uploads the same story under other titles** (89BoW-3W82k 0:00-3:10
  is Dx9Pb3kJ2CM 11:15), and a story sometimes opens with a preview of its own
  later shots (hRhWnCylr7s 0:00-0:14 = 1:20). Check every pick against every other
  with a per-second dHash, but tolerantly: at 1 fps two copies are sampled out of
  phase and fast motion puts consecutive matches 80+ bits apart. What found the
  known pair: within 30 of 256 bits on at least 5 of 10 seconds along a diagonal.
  A strict run of 6 straight matches found nothing at all.
- **Screen on contact sheets** (a frame every 5 s), whole video, before picking: in
  this channel's police videos the Joker turns up often, plus Thomas/Chuggington
  and Robocar Poli look-alikes, gun-like props and a net cannon. Leave those
  stretches out and write down why next to the segment list.
- **Look at one full-size frame per joined story before publishing.** Toy Factory's
  3D stories carry its logo top right, its flat "build a truck" ones top left, exactly
  under ours: two minutes of one logo half covering the other. Put ours in a corner
  that is free in *every* segment (`logo_position` in the metadata JSON).
- **Choose the thumbnail by opening that exact frame.** `thumb_at: 60` was a giraffe
  jeep under a title saying "Fire Truck". A contact sheet made with `fps=1/N` labels
  its tiles up to a sample off, so check the frame at the second itself.
- **Look at the characters' faces at full size, not only on the contact sheet** (2027-01-02): a "police
  train" that looked fine at 200 px had an angry face with fangs. A rude title card ("Stupid Gang") lasted
  four seconds and showed on a 5 s sheet only by luck. Juz Amma by Othman Al-Haddad is complete with
  An-Nazi'at -> An-Naba.

---

## The little dinosaurs (`dino/`, a story drawn in code)

The owner asked (2027-01-02) to "finish up the dinosaur story from the channel ... code only, no external
assets, give me a short vid before you do the whole thing". The story on Toy Factory (`p0FISHOs7Mk`) stops
at 4:55 as the mother walks off with her baby; ours goes on from there with **our own** dinosaurs.

- **It was the wrong story.** The owner meant their own upload `Uff0jT2zrUw` (Al-Fatiha x10): a Pixar-like
  film that stops mid-story because the recitation ended. Rule: "from the channel" is the owner's channel
  first; open uploads whose titles say nothing about the picture, and ask for the link before building.
- **"Finish the story" can mean the source goes on.** The film was found by searching for its plot
  (`hBe9-TOF3qI`, 15:25, frame for frame the same), so `scripts/render_dino_rescue.py` simply runs on.
  Starting 32 s early from the one source leaves no join. Match the channel's sharpness by measuring it
  (Lanczos + unsharp 0.25); Real-ESRGAN hardens faces. The clay film below is kept, not asked for.
- **One shader of distance fields is the whole world** (`engine/world.js`): an animal is some thirty points
  with radii, joined softly, so it bends without a rig and looks like clay. 1080p with six samples a frame
  takes 0.3 s on the RTX 3070: a 37 s preview in five minutes. No textures, no models, no downloads.
- **Feet follow from the distance walked**, not from time: plant, hold, swing. Nothing slides, also uphill,
  on a round rock and over a neck (`overCurve`: a way to walk is any line with a radius).
- **Radii along a curve must start flat.** A taper with `sqrt(t)` has an endless slope at t = 0 and drew a
  crease round the neck's root; `smoothstep` removed it. Measures for stripes must run on without a step
  where two parts join.
- **No faces** (standing rule): no eyes, no mouth. Posture tells it: heads up when they see her, a neck that
  turns to nuzzle. No music and no speech; river, steps and calls are computed (`sound.py`).

## Counting films (`counting/`, 1 to 20)

- **Owner, 2026-12-25: "make new videos from scratch. Should be brush based though. Should be
  premium."** The first set was an Elif-Ba lesson with numerals in it: the same desk, one dab per
  unit in a pencilled grid. A new series needs its own idea, not another subject in an old frame.
  The idea here: **one painting that grows**, so every number stays, and the end is a reward (the
  whole picture) as well as a repetition.
- **Pencil first, colour after.** Every thing is already sketched on the sheet, so the child sees
  what is coming, a shape reads at once, and the brush needs only one or two strokes for it.
  Small parts (stems, leaves, baskets) stand coloured already: one brush, one colour per number,
  so no dipping and no colour out of nowhere.
- **What made the paint look real** (`paint.js`, all of it data on the shape, drawn by one shader):
  absorbance instead of a colour blend (Beer-Lambert), two pigments running into each other, a dark
  line just inside the edge, a highlight left as bare paper, and an *arrival time per pixel*. Under
  the hair the paint comes with the stroke; beyond it the water carries it to the pencil line as a
  front (the eikonal equation, fast sweeping). Taking the nearest stroke's time instead left
  straight cuts through a wash. A bare stroke must not flow at all: the 8 filled ahead of the
  brush from its own crossing.
- **Grain has a scale.** Paper tooth of ~10 px read as felt and made the pigment look like
  camouflage; at 3-5 px with half the contrast it is paper.
- **Counting on from ten:** from 11 on ten things are painted before the camera arrives. Counting
  all of them every time would be 210 things; this is 110, and it teaches ten-and-some.
- **The handle is long, so its lean needs smoothing.** Leaning into the velocity turned it by 8
  degrees in one frame at a small stroke's bend; the mean over a third of a second cured it. The
  frame-by-frame scan found it, no still would have.
- **Owner, 2026-12-25, on the preview: every number is said once.** "First the number, a pause and
  then the number again is annoying; for Elif-Ba it is fine." Each place had the name, the count and
  the name again ("drie. Een, twee, drie. Drie."). Now the numeral is written in silence and the
  count ends on it; the numeral lights up as its word falls, so the sign and the word still meet.
  Say-pause-say belongs to Elif-Ba alone: don't carry it into another series.
- **Withdrawn, 2026-12-25.** The owner stopped the upload and had the Dutch film deleted: "it
  starts the counts from 1 or 10, which is immensely annoying and wasteful", and "don't like the
  robotic sound, use ElevenLabs". **Rules:** a number is said *once in the whole film*; a count
  never starts over, not at 1, not at 10, not as a last round. How many it is must be *seen*, not
  counted aloud again. The first complaint ("the number, a pause, the number again") was already
  about this; I took it as narrowly as I could, removed two of the three repeats and kept the
  recount. When an owner calls something irritating, remove its cause, not its smallest form.
- **The new idea, the number train (`counting/train.py`, `engine/train.js`):** each number paints
  one more wagon with that many things on it; the number is said once in the whole film and the
  quantity is seen. The full train drives past at the end, in silence. Shown as five wagons first.
- **The robotic sound was our own child shift** (the WORLD vocoder in ``dub.childify``) over clean
  ElevenLabs takes. New series use the ElevenLabs recording as it is.
- **The Arabic film is mirrored, not translated:** the number line starts top right, the numeral
  stands right of its things, the rows are counted from the right (two Arabic children's lessons
  do the same). Inside a number nothing is mirrored: ١٢ has its tens on the left and they are
  written first.
- **How the Arabic digits are written** (watched frame by frame in an Egyptian school lesson,
  youtube `crlP-0-7QBk`, 0:14-1:32; web searches gave nothing usable): ١ down; ٢ and ٣ from the
  right tip across the cups to the left tip, then down the stem; ٤ from the top right, winding to
  the bottom right; ٥ from the top, clockwise; ٦ from the left tip over the bar, then down; ٧ from
  the top right down and up to the left; ٨ from the left foot up and down to the right; ٩ from the
  loop's right side, under and round it, then down; ٠ one dab.
- **White slivers in the corners of numerals.** Each pixel took its edge from the nearest sample of
  the stroke; where the stroke narrows in a bend, the thin sample's edge ran through the thick
  one's paint. Take the sample that covers the pixel deepest (distance over radius). The first
  guess (paint that never arrives) was wrong: a crop before and after showed it at once. They were
  in the first preview too and I had not seen them: look at every numeral at full size.
- **Arabic voice:** ElevenLabs had 20 credits left, about 85 are needed, so voice B has to wait
  for 2027-01-12. A free Microsoft voice (`counting/voice_ar.py`, `ar-SA-ZariyahNeural`) with
  voice B's child shift stands in. Whisper gets every count right in the film's own sound, but
  not the words one by one: judge a count as a count.
- **A folder named like a standard module breaks the repo** (`numbers/`, 2026-12-25): numpy,
  fractions and statistics import `numbers`. It showed only when the renderer reached numpy.

## Picture book (`picturebook/`, first words; brief agreed 2026-12-25)

The owner asked for "an image based arabic/english/dutch/turkish learning video" and to be grilled
on it. Their answers, which are the standing rules of this series:

- **One film per language**, same pictures; Arabic, English, Dutch, Turkish. No languages mixed.
- **A picture book** holds it together (they chose it over "one day, morning to night" and over
  another growing painting): the brush paints a page, the page turns, at the end the book is
  leafed through once more. In Arabic it opens from the right.
- **Painted live by the brush**, and the brush also writes the word. The bare word, no article.
- **Each word is said once**, and all of them once more at the end; never back to back.
- **20 words, up to 6 minutes** (the owner's exception to the five-minute rule, this series only),
  from four groups: home and toys, food and drink, animals, mosque and moon.
- **Animals are allowed here, without faces** (no eyes, no mouth); still no people.
- **For toddlers of 2 to 4:** picture and voice first, the written word comes after.
- **Voice:** build with a free voice, voice B goes in after 2027-01-12, nothing online before that.
- **The twenty words (OK 2026-12-25):** house, door, chair, book, ball, car; apple, bread, milk,
  egg, date; cat, bird, fish, sheep, butterfly; mosque, lantern, palm tree, moon.

Learned while building the first four pages (house, apple, cat, mosque):

- **One page of each kind first**, not the first four in order: the animal without a face, the
  building with many parts, the round fruit and the joined Arabic writing each had their own way
  to fail, and all of it was settled before sixteen more pictures were drawn.
- **three.js draws everything opaque before anything transparent**, whatever ``renderOrder`` says:
  pages marked transparent (for their soft corners) covered the brush and left only its shadow.
  Custom blending on an opaque material keeps the corners soft and the order right.
- **A turning leaf is two pages back to back:** its other side runs the other way (the texture is
  mirrored) and faces away. Look at a still early *and* late in the turn, with writing on it: a
  picture alone does not show that front and back are swapped.
- **Clouds of pigment must grow with the picture.** Noise tuned for a 200 px berry made a 560 px
  apple look like camouflage (``grain`` in paint.js).
- **An animal without a face is seen from behind** (the cat: two ears, stripes, a collar that
  parts head from body, a tail). It reads at once and hides nothing on purpose.
- **Writing an Arabic word:** waypoints over the Scheherazade word itself (``picturebook/arabic.py``,
  checked on a numbered drawing), so the joined shapes are the font's and only the order is ours.
  The paint must not run ahead (``tight``), or the dots colour before the brush gets there.
- **Look at every title as rendered, in every language** (2026-12-29): the Arabic train's title had lost
  the hamza of الأرقام because its tile was too low, two vowelled Arabic lines ran into each other, and a
  font missing from the page's `@font-face` list falls back to Times without an error.
- **"Waiting for the voice" reads as "missing" to the owner** (2026-12-29: "Im missing thw word vids?").
  Finish the film with a stand-in voice and show it; only the sound is swapped later.
- **The free Arabic voice "corrects" the grammar:** it read عِشْرون as *ishrin*. A closing sukun
  (عِشْرُونْ) makes it say *ishrun*. Whisper writes a digit either way: only the phoneme check shows it.
- **A slow zoom needs a ceiling:** 0.35 % a second was invisible for a page and cut the book's edges off
  after fifty seconds of leafing back. Look at the last frame of every long hold.
- **Tests per word pay at once:** opening all four languages found the missing q of "mosque" and
  that the Arabic book would run past six minutes.
- **Book 2** (2027-01-02, `--book 2`, twenty new words in `WORDS2`, pictures in `pictures3.js`): most fills
  get their brush way from the shape itself (`over`), which made twenty pictures an hour's work instead of a
  day's. Shapes that are turned must be curves, not arcs: turning an arc's numbers also turned its flags, and
  the key lost its ring. An Arabic word with a letter outside the grid (ر, ة, a tall ا) is read off the grid
  as drawn and rescaled (`_in`).

---

# Part III — Incidents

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
  older than 60 days (`YTDLP_STALE_DAYS`; lowered to 21 on 2026-11-28, see below).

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

## 2026-11-28 — the same stale yt-dlp, one week later

**Symptom.** Screening twelve Gecko compilations, every caption fetch failed
with `This video is not available`, so every keyword scan reported 0 hits.
The video downloads themselves still worked, because they fell back to format 18.

**Root cause.** It was the 2026-11-21 failure again. YouTube shipped a new
player (`b485e332`), and yt-dlp 2026.10.26, only 26 days old, failed its
n challenge. yt-dlp 2026.11.23 already handled it.

**Fix.** `pip install -U yt-dlp yt-dlp-ejs`, then rerun. That took two minutes,
because the rule above was followed this time instead of rediscovered.

**Rules:**

- **"0 keyword hits" is only clean if captions were scanned.** The screen
  prints `captions: scanned N cues` when they were and `NO CAPTIONS` when they
  weren't. Read that line before reading the hit count. `screen_video.py` now
  adds an update-yt-dlp hint when the fetch fails this way.
- **yt-dlp goes stale in weeks, not months.** `YTDLP_STALE_DAYS` is now 21.
  Update before a screening batch, not after it fails.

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
- See Part I §1, §4, §6 and the Nuh table in Part II.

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

---

## 2026-12-12 — a Niloya upload went out titled "full_nSJck54it8w"

**Symptom.** The cut Niloya 40–52 render was published as `full_nSJck54it8w`,
description "From: Unknown". The render and the upload both "succeeded".

**What we tried.** Retrying `fetch_yt_metadata` six times, assuming the flaky
connection of that morning (downloads were dropping mid-stream). Every retry
failed the same way, which ruled the network out.

**Root cause.** Two things together. `fetch_yt_metadata` asked only the pinned
`tv_embedded/ios/web_embedded/android` clients, and Niloya blocks embedded
playback ("contains content from Niloya, who has blocked it from display on
this website"), so the lookup failed on every Niloya video. And
`download_video_with_metadata` treats a failed lookup as non-fatal: it returns
the cache file's name as the title, which `upload_to_youtube` published.

**Fix.** `METADATA_CLIENT_ATTEMPTS` tries yt-dlp's default clients first, the
pinned cascade behind (the same order downloads use since 2026-11-21).
`upload_to_youtube` refuses stub metadata (`is_stub_metadata`: channel
"Unknown" and a title that is the file's name). The live video was corrected
with `videos().update`. Send only `title/description/tags/categoryId`: sending
back the whole snippet left YouTube's `localized` title in place and the update
silently kept the old title.

**Rules:**

- A fallback that keeps a pipeline running must not reach a publish step. Make
  the publishing end refuse the stand-in.
- When a client list is pinned in one place (downloads), grep for the other
  copies (metadata, captions) when it changes.
- After any upload, read the title back before reporting it.

**Guards:** `tests/test_stub_metadata.py`.

---

## 2026-12-19 — the brush wrote Arabic in the wrong order

**Symptom.** The owner: "the writing in arabic is from right to left. from top to
bottom. cant believe i need to babysit you on this." Loops (ف ق و ه) were painted from
the tail into the loop, ascenders bottom-up, words in jumbled pieces.
**Tried.** Three geometric rules on the traced skeleton: a weighted "right and high"
start (put د's corner before its top); per-fragment orientation, vertical down and
horizontal left (fixed single letters); chaining fragments from a start "nothing flows
into" (broke every joined word: بعث and فتح started in the middle).
**Root cause.** Writing order is a convention, not geometry. ج's head starts at its
left end, ص's loop at the joint, ط in a word stem-first: no rule over a skeleton
derives that, and I had never looked at a hand writing.
**Fix.** Read real handwriting videos frame by frame (`elifba/data/stroke_order.md`)
and write the order per letter and per word as waypoints (`STROKES` in engine.js); the
skeleton only supplies the path between them.
**Rule.** For anything with a human convention (stroke order, a gesture, a ritual),
watch real people do it first and write down what they do, with sources, before any
code. A heuristic is the fallback, never the plan.
**Guards.** The plan sheets (numbered strokes, start dots, arrows) checked for all 41
texts; `missed=0` for each.

## 2026-12-19 — ث lost its top dot in a word, and voice B kept its first guess

**Symptom.** In ders 3's ثَمَرَ the top dot of ث was a thin crescent: two dots
instead of three. Single letters were fine.
**Tried.** Splitting the dot blob into three dabs (k-means): the top dot vanished
completely, and ت got three dabs on two dots.
**Root cause.** At word size the top dot is its own component but thins to nothing,
and `paintPlan` dropped strokes with an empty path; the crescent was the pair's dab
reaching into it. Then the replacement one-point path was in mask pixels, not sprite
pixels (`/ PLAN_SCALE` missing). The leftover dark seam: dabs added ("lighter") into
the neighbouring dot.
**Fix.** A component that thins to nothing gets one dab at its thickest point, in
sprite pixels; dabs composite with "lighten".
**Also.** Voice B took the first (most childlike) version of every clip longer than a
syllable, so 5 of 11 words drifted; and 3-letter words were judged as one syllable.
Now every version is scored and the best kept (see Part II).
**Rule.** Look at every dotted letter inside a word at full resolution, not only
alone; count the dots. A Whisper check is only as good as what it compares.

## 2026-12-26 — the Arabic TTS mispronounced ders 4 and 5, and Whisper passed it

**Symptom.** The owner, after two rounds of fixes: "both vids have many pronunciation errors".
**Tried.** Syllables glued into words (wrong), then whole-word takes, each time "verified" with Whisper.
**Root cause.** Two. ElevenLabs cannot be trusted with short Arabic vowels, and ders 5's lone syllables
were not spoken at all: they were cut from long ones, stretched and faded. And Whisper writes the
*nearest word*, so it hides exactly these mistakes. A phoneme recogniser next to Diyanet's recording
showed them at once: مَثَلَ "masala", جَعَلَ "jaal", حِ "ha", لُ "la", شُ "sha", ثَ "ta".
(The 2026-09-12 entry had already said Arabic TTS cannot say the letters.)
**Fix.** The paper ders 4 and 5 play Diyanet's human recordings, unfiltered:
`python -m elifba.render yazilis|harekeli --style paper` (no `--voice`). `elifba/word_onsets.py`
times the syllables so the brush still points along.
**Rule.** Never call Arabic sound right on Whisper's word: run `python -m elifba.word_onsets --hear`
and compare each sound with the human recording. The recogniser errs too (emphatics, ع), so read it as
a comparison, not a verdict. Letters with harakat come from a human voice.
**Also affected:** the paper ders 3 used the same made-up syllables; both parts were deleted on 2026-12-29
and made again in three parts with the human recordings (`harekeler_p1/_p2/_p3`).
**Guards.** `test_paper_ders_4_and_5_are_said_by_diyanet_and_the_brush_follows`.

## 2026-12-24 — "new" Gecko episodes that were already on the channel

**Symptom.** `scripts/gecko_overlap.py` called most of a compilation new, yet the
frames looked familiar. Side by side they were the same episodes. Earlier uploads
sold as non-duplicate therefore contain repeats: `HtJevJ6rlcU` (12 Dec) shares
episodes with `zRIIFLGREsM` (28 Nov), and that one with `2Lawj4KoLUc`.

**Tried.** Comparing episode lengths as well as frames: it missed repeats that had
been trimmed by a few seconds.

**Root cause.** The tool split *both* sides on black separators. Our own cuts
(`render_cut_cartoon.py`) join episodes with no black frame left, so a published
cut was read as one 20-minute episode, and nothing short could equal it.

**Fix.** Never split the published side. An episode is a repeat when published
keyframes match its frames at one constant time offset, wherever that is.

**Rule.** Test a duplicate finder on a pair you know is a duplicate, and on one you
know is not, before trusting "new". Guards: `tests/test_gecko_overlap.py`.

**What it showed.** Gecko TR is used up. Of 69 standalone episodes, 64 were
published; 21 more compilations spread over the whole catalogue held no unknown
episode. What is left is holiday material and a handful of clean ones. Next time,
look only at episodes released since this date.

**Also learned while picking:**
- YouTube's storyboards (one small frame per 5-10 s) are enough to compare a
  compilation with known episodes: no download, seconds per hour of video. The
  control was two other cartoons at 1-3 % known, against 90-98 % for Gecko.
- Captions do not mention costumes. A Paw Patrol episode with no keyword hits had
  Skye dressed as a witch with a wand: look at the frames too.
- Paw Patrol's "Schiet Te Hulp" videos recycle the same shorts; use full episodes.
- Check the audio language per video: `hLrl__9e1us` sits on the Turkish channel
  and speaks Dutch.
- Paw Patrol taken from Nick Jr. (`FmUsluvTyH4`) was blocked worldwide; one from
  the official "PAW Patrol Nederlands" channel (`PSc6YQ_Mf54`) still plays.
  **Corrected 2026-12-25:** the official channel is not a safe source either.
  `15vUVfQWoz8` came from it and a day later plays only in Canada: two of three blocked.

## 2026-12-29 — a title is no proof that an episode is new

The id check passed all of these; `scripts/gecko_overlap.py` (it works on any series that
separates episodes with black, Niloya and Toy Factory included) found them published already:
"2 yeni bölüm / 2026" (Niloya, both episodes), 7 of 12 episodes in a new English Gecko video, and
three Toy Factory police videos. **Rule:** run it against every render in `output/` before showing
a pick. A Niloya called "Eğlenceli videolar" also held a story that is all piano and song: read
the transcript, and look at the frames, of each new episode too.

## 2026-12-24 — the channel's duplicate check could not see 58 of 81 uploads

**Symptom.** None: it surfaced by reading the code while adding a joined upload.
`get_uploaded_source_ids` returned 23 sources; the channel has 80.

**Root cause.** It only looked at uploads with "[No Background Music]" in the title.
Uploads have carried the source's own title for a long time, so every newer one was
skipped, and `state/workflow_sources.json` on one PC was the only guard left.

**Fix.** Read the `Original:` lines of every upload, whatever its title, and all of
them: a video joined from several sources has one line per source.

**Rule.** When a naming convention changes, grep for the old name in every filter that
reads it back. Compare a check's count with the real total once in a while. Guards:
`tests/test_thumbnails.py`.

## 2026-12-24 — a morning of screening got the connection bot-blocked

**Symptom.** Right after the owner approved six videos, every download failed with
"Sign in to confirm you're not a bot".

**Ruled out first.** yt-dlp was 18 days old; updated to 2026.12.12, same error. The
verbose log showed no n-challenge failure this time: every client answered
`LOGIN_REQUIRED` (or `UNPLAYABLE`), where the same version had worked half an hour
before.

**Root cause.** Volume. The screening that morning made well over a hundred video
requests (69 standalone episodes, 24 storyboards, format checks), several at a time.

**Rules.**
- Download the approved-looking picks at full quality *while* screening, before any
  wide catalogue scan. Then a block costs a scan, not the publication.
- Space a scan out: one request at a time with a pause, not five in parallel.
- This block is time-based, so waiting is right here, with one quiet probe every 20
  minutes. More attempts and more clients only add requests. Cookies stay the owner's
  decision.

**How long it lasted.** Blocked at 11:38, still at 12:40, open at 13:00: about 80
minutes. After that 11 full 1080p downloads in a row came through, one at a time (the
seven scripted ones 45 s apart), with no cookies. So: wait an hour and a half before
offering the owner a route that costs them something.

**A failed `--approve` uses up the plan.** The plan file is deleted before the first
download, so a blocked run leaves nothing to approve. Resolve the same pasted links
again, compare ids, playlists and privacy with what the owner approved, then approve.

**Two publishers at once lose state.** `workflow_cli` keeps `state/workflow_sources.json`
in memory and writes it whole, so what another script saved meanwhile
(`render_joined_episodes.py --upload`) was gone. Save after the workflow has ended, or
check the file afterwards; the live check on the channel still knew all sources.

## 2026-12-13 — the 3D brush: hopping over spurs, white streaks, a paddle

**Symptom.** After the brush became 3D, it reached the end of ت's stroke at 42% of
the stroke's time and spent the rest hopping, unpressed, over finished paint;
later, the bristle streaks added to the paint showed as white lines.

**Tried.** For the streaks: weaker streaks (still white), then taking the wet
shine's slope from a wider blur (paler, still outlined).

**Root causes.** (1) A thinned glyph's skeleton is one run plus side branches; ت's
body had 13 one-point spurs, each timed as a lift. (2) Two effects amplified any
streak: the wet bead's shine (taken from the slope of the streaked density) and
the pigment rim (density minus its blur), which darkened both sides of every streak.
(3) A 44 px belly spreading to ~110 px read as a rubber paddle, not hair.

**Fix.** The brush follows the main run (`runOf`); a spur's paint appears when the
brush passes its nearest point. Streaks live in their own map and multiply the
final density, outside the rim and shine. A large round brush (radius 26).

**Rule.** Check a new effect at 3-4x crops in wet and dry state before stacking the
next; when a stroke is drawn from a skeleton, time only the main run.

**Guards.** `tests/test_elifba.py::test_paper_style_says_each_letter_pause_says_it_again_after_it_is_painted`;
the pose scan in Part I §6b.

---

## 2026-11-29 — timing ayat to a recitation: Whisper, not silence

**Symptom.** To switch ayat in the reciter's pauses, the plan was to refine
Whisper's ayah starts with the loudness envelope. No pause in Ahmed Taleb's
recitation fell below -38 dB; the quietest moments sat at -13 to -20 dB, and
"the quietest point near the boundary" sometimes landed after the next word began.

**Root cause.** The recording is reverberant and loudness-normalised: the
pauses are filled with the hall. Silence does not mark ayah boundaries in it.

**Fix.** Whisper's own word starts minus a fixed lead (0.55 s) to begin the
fade-in. Whisper's word starts stick to the previous word's end, so a lead
before the first word is what makes the text appear on time.

**Also:** faster-whisper on CUDA fails here (`cublas64_12.dll` missing); use
`device="cpu", compute_type="int8"` (medium, 308 s in a few minutes). The
large-v3 download failed mid-stream; medium was enough (224/226 words).

**Rules:**

- Don't infer recitation boundaries from silence (also in memory); align the
  transcript to the known text and use its word times.
- Check the alignment by the matched count *and* every ayah's first word.

---

## 2026-09-12 — Arabic text-to-speech cannot say the letters

**Symptom.** The first Elif-Ba drafts voiced letters and harakat with Arabic TTS.
Transcribed back with Whisper, بَ بِ بُ came out as unrelated words.

**What we tried.** Prompting the TTS with spelled-out names and diacritised
text; matching a narrator's voice.

**Root cause.** TTS models are trained on words, not on isolated letters and
harakat; there is no sound for them to reproduce.

**Fix.** Only human recordings: Diyanet's (kuran.diyanet.gov.tr/elifba) and Osman
Şahin's besmele. Turkish TTS prompts were removed too, at the owner's request.

**Rule:** for Quran and Arabic teaching, the voice is a human recording; credit the source.

---

## 2026-11-14 — what a three-year-old reads into a frame

**Symptom.** A toddler-perspective review of the first Elif-Ba episode found
things beside the letters that a child would read as part of them.

**Findings.** A bar beside alif read as a second alif; number badges beside dots
read as extra dots; a pen lying under a letter read as a kasra; a ring above a
letter read as a cezm; a dark nib beside a dot read as a dot; later, cypresses
and thin minarets behind letters read as an alif.

**Fix.** The narrator, the mascot (also on Islamic grounds), prompts and quizzes
were removed; the sky behind the letters is kept empty (skyline and trees low,
clouds high, the sun in a corner); emphasis is a halo and a bounce, never a mark
near a letter; thumbnails draw no cypresses.

**Rule:** before anything new goes near a letter, render stills and review them as
a child would. Guards: `tests/test_elifba.py` pins lesson lengths and contents.

---

## 2026-11-15 — U+06EA turned "the merciful" into "the accursed"

**Symptom.** In the besmele, الرَّح۪يمِ (Diyanet's long kasra, U+06EA) rendered in
Scheherazade with a hollow dot under the letter, so it read as الرَّجيم.

**Root cause.** Scheherazade draws U+06EA as a hollow dot below, not as a kasra.

**Fix.** Displayed Arabic uses a plain kasra; the curriculum keeps U+06EA as data.

**Rule:** check every glyph as rendered, not as encoded, in the font you ship.
Anything that later *displays* long-kesra words must check its frames first.

---

## 2026-11-16 — stripping the marks moved the ink (سَاَلَ)

**Symptom.** In Elif-Ba ders 4 the owner saw the ink of سَاَلَ standing beside its
coloured marks.

**What we tried.** Drawing the marks in colour, then the same string with the
marks stripped out in ink.

**Root cause.** Scheherazade spaces letters apart so their marks don't collide;
without the marks the word is narrower, so the ink no longer lies under them.

**Fix.** Draw the whole text in the mark colour, then the same text in
`MarklessArabic-Bold.ttf` (Scheherazade with blank mark outlines,
`python -m elifba.markless_font`) in ink. For mixed harakat, one
`Marks<Hareke>-Bold.ttf` per mark; kept glyphs decomposed to plain outlines
(the shadda-kesra glyph was built from the fetha glyph and drew fethas blue).

**Rule:** never change the string to change its look; change the font.
