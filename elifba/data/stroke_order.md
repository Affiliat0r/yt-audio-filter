# Arabic (Naskh, school hand) stroke order, read off real handwriting videos

Method: each video downloaded at 480p or lower, frames pulled at 4-30 fps over each
letter, contact sheets read frame by frame (not kept in the repo). Times are
video timestamps, m:ss.ss. "Screen" directions are as seen on the page:
**cw** means clockwise and **ccw** counter-clockwise, as on a clock face.

Confidence: **H** = seen in at least two independent hands. **M** = seen clearly
in one real hand, or one hand plus a teaching animation. **L** = partly seen or
unclear. **UNVERIFIED** = not seen; do not treat it as ground truth.

## Videos used

| id | what it is | good for |
|---|---|---|
| `JUfCNS9KtH0` | "How to write the Arabic alphabet with a pencil, isolated letters" (275 s). Close-up of a pencil on ruled paper, one letter at a time, static camera. | **Primary source**: every isolated letter, and the dot order |
| `nVgbIx5baCU` | "Watch Me Write Every Arabic Letter!" (320 s). Close-up of a fine pen, slow. | Cross-check of ا, ت and ث (dot order) |
| `__As3yZwrzU` | "Arabic Alphabet writing: Write all Arabic Letters in 15 Minutes" (Arabic 4 NonArabs; Arabic-speaking teacher, chisel marker, large letters; adds harakat in blue) | Cross-check of the ح/ج head, the ص loop, the ط stem, ن, و, ي; harakat |
| `5SA0-7wtdD0` | "Arabic: How Do Native Speakers Write It?" Words written in a "Standard" and a "Native" box, close-up, static camera | **Joined words**: محطة, اليوم, تسوق, فلسطين, بطريق, صباح |
| `jV5Y7Sh_5qg` | "How to write Arabic (Naskh) Alphabets with qalam" (filmed sideways; frames rotated with `transpose=1`) | لا (lam-alif) |
| `vCzxF0A5LDs` | "Quick Review: How to Write ... Laam + Alif". **Animation**, not a hand | لا cross-check only |
| `i19JsQ0J534` | "Learn with Zakaria", letter jim with harakat. **Animation** made for children, not a hand | ج cross-check; the order letter, then dot, then haraka; fatha/damma/kasra direction (weak) |
| `H0TzKugGP04` | "How to Write Aerab (Harakat) in Arabic Calligraphy" (qalam, real hand) | fatha, damma, shadda, sukun (as the calligraphic jazma) |
| `VEXdIlSb1sU` | hamza/shadda/madda explained with a qalam (hard to read) | Only: diamond-shaped calligraphic dots placed one by one |
| `PyXAW_6oXhM`, `PytIrq4Q9zs`, `8_4l6iIw7QM`, `ld8nFJeSqSw`, `ErxW6y3Ih6M` | jump cuts, hand in the way, or static slides | Not used |

## General rules

1. **Every vertical stroke is written top to bottom. No exceptions were seen.** This
   holds for ا, the stem of ل, the stem of ك, the stem of ط/ظ, the alif of لا, the
   final ـا in a word, and the lam in ال. The pen lifts at the baseline, goes up,
   and comes down. **H**: J 0:02.0-2.5, N 0:12.25-0:15.0, 5SA0 0:22.8, 1:21.3-1:21.4,
   1:24.6-1:24.9, 2:23.93, A 8:47.7-8:48.7, jV5Y 3:50.
2. **The main body runs from right to left and from top to bottom**: start at the
   top-right tip, go down, run left along the baseline, finish with the left
   upturn or tail. **H** for ب ت ث د ذ ر ز س ش ن ل ي.
3. **There are exceptions that run left to right. These are the strokes a
   "rightmost endpoint first" tracer gets wrong:**
   - **The head of ج ح خ starts at its LEFT end** with a tiny hook. It runs
     rightwards along the top, then turns sharply back down-left into the bowl,
     which goes ccw. **H**: J 0:35.4-0:37.7, A 3:20.5-3:22.0 and 3:35.0-3:35.5,
     Zakaria animation 0:51.0-0:53.5.
   - **The loop of ص ض ط ظ starts at its LEFT end** (the joint), runs rightwards
     over the top, comes down the right end, and returns leftwards along the
     baseline to close (cw). **H**: J 1:56.0-1:58.0 and 2:18.0-2:19.5,
     A 7:23.5-7:25.3.
   - **Closed heads of ف ق و م, and the damma, go ccw.** They start at the
     right/bottom-right of the loop, go up over the top to the left, down, and
     back to the right. The neck or tail then leaves from the bottom-right.
     **M/H**: J ف 2:49.2-2:50.3, ق 2:57.6-2:58.9, و 3:50.6-3:51.9, م 3:29.3-3:30.3;
     A و 16:07-16:09; damma in H 4:50-5:10.
   - **ه (isolated, round) goes cw**: it starts at the top, down the right side,
     round the bottom and up the left. **M** (J 3:43.4-3:44.3 only).
4. **Order: body, then dots, then harakat.**
   - In an isolated letter, the dots come right after the body. **H**.
   - In a word, the whole connected skeleton comes first and all the dots after
     it (rule 7).
   - The haraka comes after the dot. **M**: Zakaria animation 1:31.0-1:32.25; in
     A and jV5Y the harakat are added after the letters, in a second pass.
5. **Dots** are a single dab: with a pencil or ballpoint, a tap or a tiny tick. With
   a qalam they are a pressed diamond, placed one at a time (V 2:12.75-2:14.0).
6. **The order of dots inside a letter** (two hands agree):
   - **Two dots (ت, ق, ي, ة): the LEFT dot first, then the right.** **H**:
     J 0:21.0-0:21.9, N 0:45.0-0:46.25. Note that this is *not* right-to-left.
   - **Three dots (ث, ش): the TOP dot first, then lower-left, then lower-right.**
     **H**: N 0:59.5-1:01.5 shows top, then left, then right. J ث 0:28.6-0:30.0
     and J ش 1:48.8-1:49.3 both put the top dot first.
   - For a renderer, both orders are minor, but the observed order is
     "top first, then left to right".
7. **Joined words** (5SA0, all six words):
   - Each connected piece is one right-to-left skeleton. Ascenders interrupt it
     (rule 1).
   - The dots of **all** pieces come after the last letter, added on the way back
     **from left to right**: in بطريق the dots of ي and ق first and the dot of ب
     last (1:51.2-1:52.6); in فلسطين the dots of ي and ن first and the dot of ف
     last (1:28.2-1:29.2). The dots of ة come last (محطة 0:09.6-0:10.2).
   - Exception seen: the hamza under the alif of إليوم was added right after that
     alif, before the next piece (0:23.2).

## Per letter (isolated)

Primary source: J. Cross-checked sources are named in each row; "J only" means
one hand.

| Letter | Stroke 1 | Then | Dots, marks | Conf. |
|---|---|---|---|---|
| ا | Starts at the top of the stem and runs straight down. | One stroke. | – | **H** (J, N, 5SA0) |
| ب | Starts at the right tip (a small hook at the top-right), goes down to the baseline, runs left along it, and turns up at the left end. | One stroke. | 1 dot below, after the body. | **H** (J, N) |
| ت | Same as ب. | | 2 dots above: left first, then right. | **H** |
| ث | Same as ب. | | 3 dots: top, then lower-left, then lower-right. | **H** |
| ج | Head: starts at the LEFT end with a tiny hook and runs rightwards along the top. | No lift: turns sharply back down-left, round the large bowl ccw (down the left side, along the bottom), and ends at the bottom-right. | 1 dot inside, after the body. | **H** (J, A, animation) |
| ح | Same as ج. | | – | **H** |
| خ | Same as ج. | | 1 dot above, after the body. | **H** (J) |
| د | Starts at the top and runs down (slightly rightwards) to the baseline. | No lift: the base runs left along the baseline. | – | **M** (J 1:06.25-1:07) |
| ذ | Same as د. | | 1 dot above, after the body. | **M** |
| ر | Starts at the top and curves down and left below the baseline. | One stroke. | – | **M** (J 1:19) |
| ز | Same as ر. | | 1 dot above, after the body. | **M** |
| س | Starts at the top of the right tooth. Goes down, up into tooth 2, down, up into tooth 3, all leftwards. | No lift: the big bowl down-left, round, and up at the left. | – | **M** (J 1:35.5-1:39; the same three-tooth zigzag is written right-to-left in 5SA0 تسوق 1:00.25-1:02) |
| ش | Same as س. | | 3 dots: top first, then the two lower. | **M/H** |
| ص | Loop: starts at its LEFT end (the joint), goes up and right over the top, down the right end, and back left along the baseline to the start (cw). | Small tooth up and down at the joint, then the bowl down-left, round, and up at the left. | – | **H** (J, A) |
| ض | Same as ص. | | 1 dot above the loop, after the body. | **H** |
| ط | Loop as in ص, cw from the left end. | **Pen lift**, then the stem from the top straight down to the left end of the loop. | – | **H** (J 2:18-2:20.5, A 8:47.7-8:48.7) |
| ظ | Same as ط: loop, then stem top-down. | | 1 dot to the right of the stem, after the stem. | **M/H** (J 2:25-2:29) |
| ع | Head: starts at the top-right and draws a small "c" ccw (up-left, down, back right to the middle). | No lift: the tail goes down-left into the big bowl and ends at the bottom-right. | – | **M** (J 2:34.3-2:36.0) |
| غ | Same as ع. | | 1 dot above, after the body. | **M** |
| ف | Head loop: starts at its right side, goes up, over to the left, down, and back right (ccw). | No lift: the neck goes down from the loop's right side to the baseline, the base runs left, and it turns up at the left end. | 1 dot above, after the body. | **M** (J 2:49.2-2:52.2; 5SA0 فلسطين 1:20.4-1:21.0) |
| ق | Head loop ccw, as in ف. | No lift: the tail goes down from the loop's bottom-right, round the deep bowl leftwards, and up. | 2 dots above: left first, then right. | **M** (J 2:57.6-2:59.9) |
| ك | Stem at the RIGHT, from the top straight down to the baseline. | No lift: the base runs right-to-left along the baseline, with a small upturn at the left end. **Lift**, then the small hamza-like mark inside, drawn top to bottom. | – | **M** (J 3:09.2-3:11.2). Not cross-checked: the marker teacher's kaf was unclear. |
| ل | Stem from the top down to the baseline. | No lift: the bowl goes down-left below the baseline and comes up at the left. | – | **H** (J 3:19.5; 5SA0 اليوم and فلسطين) |
| م | Small head loop at the baseline, ccw from its right side. | No lift: the tail goes down from the bottom of the loop, below the baseline. | – | **M/H** (J 3:29.3-3:30.3; 5SA0 محطة 0:01.2-0:02.4) |
| ن | Starts at the top-right, goes down, round the bowl to the left, and up. | One stroke. | 1 dot above, after the body. | **H** (J 3:36.75-3:39, A 15:10-15:13) |
| ه | Starts at the apex (top), goes down the right side, round the bottom to the left, and back up (cw, teardrop). | One stroke. | – | **M** (J only) |
| و | Head loop: a small tick at its right, then up, over to the left, down, and back right (ccw). | No lift: the tail goes down from the bottom-right and curves left below the baseline. | – | **H** (J, A) |
| ي | Starts at the top-right with a small hook and makes a reversed-S down to the baseline at the right. | No lift: a long sweep down-left, then the bowl curls back to the right underneath. | 2 dots below: left first, then right (the order inside ي was not seen separately). | **M** (J 4:00-4:03.5; A shows the same S-start at 16:00.3-16:01) |
| لا | Lam: the stem at the right, top-down; at the foot it curves left and up a little (one stroke). | **Pen lift.** Alif: starts at the TOP-LEFT and runs diagonally down-right to meet the lam's foot. | – | **M/H** (jV5Y 3:50-3:57.6, a real hand; CLS animation 0:04-0:22 agrees) |

## Harakat

| Mark | Observed stroke | Conf. |
|---|---|---|
| fatha | One short slanted stroke from the **upper-right down to the lower-left**. | **M** (qalam, H 0:56-0:59; Zakaria animation 1:31.6-1:32.25) |
| kasra | The same slant and direction as the fatha, placed under the letter. The marker teacher writes it nearly flat, also right-to-left (A 9:03.75-9:04.0). | **L/M** |
| damma | A small head loop first (ccw from its right side, like و), then the tail sweeps down-left. | **M/H** (qalam, H 4:50-5:10; animation 1:41.7-1:42.2) |
| shadda | A tiny three-tooth "w", written right-to-left like a small س: right tooth top-down, then up, down, up. | **M** (qalam, H 8:20-8:43) |
| sukun | Only the calligraphic jazma was seen, shaped like the head of ح: a top bar left-to-right, a diagonal back down-left, and a base bar left-to-right (H 9:42-10:08). **The small circle used in school books and in Diyanet's Elif-Ba: UNVERIFIED.** | M for the jazma / UNVERIFIED for the circle |
| tanwin, madda, hamza | Not examined. | UNVERIFIED |

Order: letter body, then its dots, then the haraka (rule 4).

## Connected words: what was seen (5SA0, "Standard" box)

- **محطة**: the م loop (ccw); the connector left into the ح head; the joint. **Pen
  lift, the ط stem top-down (0:06.0)**, then from the stem's foot the loop goes up
  to the right, round cw, and back. The baseline carries on into ة. The ة dots
  come last (0:09.6-0:10.2).
- **اليوم**: ا top-down (0:22.8); its hamza (0:23.2); the ل stem top-down
  (0:24.0-24.4), which carries on from its foot along the baseline into the
  ي tooth, then و (loop, then tail), then م (loop, then tail). The ي dots come last
  (0:29.2-0:29.6).
- **فلسطين**: the ف head loop; **lift**; the ل stem top-down; at its foot the stroke
  hooks back **right** to join the ف (1:21.4-1:21.7); then the س teeth leftwards;
  **lift**; **the ط stem top-down (1:24.6-1:24.9)**; the loop from the stem foot cw
  (1:25.0-1:25.4); the ي tooth; the ن bowl. Then the dots, left to right: ي/ن first,
  ف last.
- **بطريق**: the initial ب; **lift**; **the ط stem top-down (1:46.2)**, then the loop
  from its foot; ر (the piece ends); the initial ي and ق. Then the dots, left to
  right: ي, ق, and ب last (1:51.2-1:52.6).
- **صباح**: the ص loop, then the tooth, then ب; **the final ـا appears with the pen
  at its bottom (2:23.93-2:24.0), so it is written top-down, ending at the joint**
  (M, one occluded frame). Then ح as a new piece.

Rules drawn from these:

- **An ascender inside a word (ل, final ـا, the stem of ط/ظ, the lam of ال) is never
  drawn upward out of the baseline.** The pen lifts at the baseline, the ascender
  is drawn top-down, and the baseline continues from its foot.
- **Medial and final ط/ظ in a word: the stem comes first, then the loop.** The loop
  starts at the stem's foot and goes up, right, round cw, back to the foot, and the
  stroke continues left. In the *isolated* ط/ظ the loop came first and the stem
  after (J, A). Either is acceptable. The stem's *direction* (down) is the fixed
  part.
- **The whole word skeleton comes first, then the dots.** The dots go on from left
  to right, on the pen's way back. Harakat come after the dots.
- **Medial م/ف/و**: the loop comes first (ccw), then the connector or tail. Same as
  isolated.

## Gaps

- **Not seen in a second hand**: ه, ك, ع/غ, ي, ف/ق (each seen in one hand only).
- **Not seen at all**: tanwin, madda, the circular sukun; the dot order inside ي by
  itself.
- **Kasra direction**: weak.
- **ة on its own**: not seen as an isolated letter. In محطة, its ه-shaped body was
  written as part of the skeleton and its dots came last.
