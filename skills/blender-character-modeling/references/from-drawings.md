# Matching a character to drawings

For a character who already exists on paper: client art, a turnaround sheet, a face that has to be *that* face. The drawing is then the measure, not your taste and not the kit's defaults.

**Source.** The approach and the numbers marked (P) come from Andrew DiZenzo's anime-pilot, https://github.com/andrewtdiz/anime-pilot (MIT), read at commit `acd77b1`; the licence is in `references/anime-pilot-licence.txt`. The author computes a whole character from tables of measurements. The wording here is ours, and so is everything about Blender and this kit.

## What the kit gives today, and what it does not

There is **no tool yet** that reads a drawing, renders at its scale or scores the match; issue 129 of this repository is for that (`review.trace`, `review.overlay`). Until it exists:

- `review.views` of blender-art-director uses a perspective lens and frames by the subject. For a comparison set up your own orthographic camera.
- `tools/compare.py` compares finished models with each other, not a render with a drawing.
- `figure.Head` is shaped by fixed curves and its few settings. It does not take a traced profile.
- Do the overlay by hand: put the drawing and the render as two layers in any image program, or tint one and blend them with a short script.

## Face targets (P)

Two characters traced from two artists give these numbers, so they are a start and a check, not a law. Use them to check a drawing you were given, and to fill in what it does not show. "Up" is measured from the chin, as a share of the distance from chin to crown without hair.

| Height on the head | |
|---|---|
| Mouth | 13.5 % up |
| Tip of the nose | 26 % up |
| Centres of the eyes | 37 to 39 % up |
| Brows | 50 % up |
| Ears | from the brows to the tip of the nose |

| Widths and sizes | |
|---|---|
| Face across the eyes | 60 % of head height |
| Face across the mouth | 70 % of the width at the eyes, ending in a small pointed chin |
| Width of an eye | 27 % of face width |
| Height of an eye | 58 % of its width reads cool, 65 % reads gentle |
| Gap between the eyes | 1.1 to 1.3 eyes |
| Depth of the nose | 7 % of head height; from the front it nearly vanishes |
| Figure | six and a half heads |

`figure.eyes` is rounder than this by default (`height` is 1.06 times `width`), so pass `height=` at 0.58 to 0.65 of `width`. When a face is wrong, look first at small or high-set eyes, a gap between them outside 1.1 to 1.3 eyes, a broad jaw and a blunt chin.

## Getting from drawing to model

**Ask for the right drawings.** Flat views with no perspective: the body from front, side and back, drawn to one scale and standing on one line, the arms clear of the trunk; and the head on its own from front, three quarters, side and back, since a full figure leaves the face only a handful of pixels. A single posed illustration cannot be measured. Draw them on an even ground whose colour appears nowhere on the character; it saves work.

**Write the measurements down.** Each one gets a name and the view it was taken from, and the model is built from these values, so that a correction means editing a number. Six to twelve points describe a curve, placed closer where it turns. Artists' views disagree with each other: let the front view decide widths and heights, and use the side view for depth alone. Measure to the outside of an outline.

**Render to match.** Orthographic, or a very long lens; the same number of millimetres in a pixel as the drawing, or a whole multiple; a plain background like the drawing's; a single light. Switch off whatever changes between two renders (blink, wind, random seeds).

**Compare by laying one over the other**, not side by side. The author's experience, which ours bears out (a hero built by eye here came out with shoulders 46 % too wide), is that the eye misses what an overlay shows at once. Turn each difference into a distance: six pixels at 0.8 mm each is 5 mm.

**Correct one thing per round**, and keep a round short. Settle the silhouette before jaw, waist and hem, those before the features, and colour last. Where the drawing cannot decide (how dark a shade, how large an eye), put five variants on one sheet and pick.

**Block in the whole figure early.** Missing hands or hair draw every glance and hide real faults.

## Build order

1. Drawings and the comparison setup.
2. Skeleton and bare body.
3. Materials, already now: a shape cannot be judged under a look it will not have.
4. Head and face. Have the face approved before any clothes.
5. Hair, then clothes, then small rigid items.
6. Painted shadows and seam lines.
7. Idle and walk, then secondary motion of hair and cloth, then the final scene.

## Notes by part

**Head.** Keep the face almost flat from eye to eye and let it turn sharply at the temples, or the far eye becomes a thin slit in a turned view. Light it as an egg (`round_normals` of blender-cel-shading) so that no hollow breaks the shadow, and paint the shadows under chin and fringe with a hard border.

**Front against side.** A drawn character's profile is not a rotation of its front. Between the two, move the near cheek in to the side drawing's line, narrow the iris to about 60 % (P), and bring in the lines of nose, lips and chin only near profile. A shape key driven by the angle to the camera does this; let it act gradually across the 90 degrees and inspect a picture every 5 (P).

**Eyes.** `figure.eyes` already draws white, iris with a lighter lower part and a darker top, pupil, two glints, lashes, lid fold and brow. A close-up asks for more: a faintly blue white, a dark rim on the iris, and the shadow the upper lid throws over white and iris, which is what seats the eye in the head. Glints that slide against the turn of the view make it look wet. `figure.expressions` has blink keys but no timing: close in 0.075 s, stay shut 0.10 s, open more slowly in 0.18 s (at 24 a second about 2 frames down, 2 to 3 shut and 4 to 5 up, 8 to 9 in all; quicker, and nobody sees it), every 2 to 4 seconds unevenly, now and then twice (P).

**Body and clothes.** Make one continuous body and derive tight clothes from it (`figure.garment`, about 2 mm out (P)), then hide the skin they cover. Wide garments want a sheet of their own with a handful of deep folds that widen downward; tie their lengths to one value. In this style draw creases, seams and knees, and save geometry for the outline, where a corner is seen at once.

**Arms at rest.** Avoid a T pose, which crushes the shoulders. The author models with the arms near 60 degrees below level (P). Ours rest at `body(arms=38)`; do not assume that angle carries over, because with the arms held close `figure.retopo` can fold its rings into each other (without fingers it crossed itself from 50 degrees on a build of 2.5 heads, from 65 on 3 and 4 heads, and at 80 on 6 and 7.5; 38 was clean on all).

**Hair.** Trace the outer shell from the views, keep it 6 mm or more clear of the scalp (P), and lay locks over it that swell in the middle, end sharp and differ in size. In front, leave 5 to 15 mm between hair and chest (P), also while moving.

## Before you call it done

- Overlay every drawn view once more.
- Turn the head a few degrees at a time: look for a crushed eye and a nose that disappears in profile.
- Walk it and watch side and back for cloth going through and hair floating.
- Go close to hands, eyes and hems.
- Show it to someone who has not been building it. Your own eye has stopped seeing it.
