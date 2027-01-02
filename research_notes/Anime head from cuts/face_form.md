# A face with form (issue 130, second answer to the gate)

The choice is made: see "The choice" below.

The first sheet (`far_eye.jpg`) was judged flat: from brows to mouth the face was one slab, and at 90 degrees the front was a straight wall. This is the answer. Measured on 2 January 2027 with Blender 5.3.1.

## What changed

- The flat part is a **band at the eyes only**: the exponent is 2.8 at the middle of the eyes and back to 2.35 at the brows and at the middle of the cheeks. At 4 the band showed as a crease across brow and cheek.
- **Soft forms** stand on the rows, each one factor in `from_cuts(form=)`: brow, a hollow behind each eye (deeper at the outer corner), the bridge of the nose, cheeks, muzzle, lips, chin, temples and jaw turning away. All sizes are by eye.
- **Egg normals at 0.6**, not 1: at 1 the shade lost cheek and nose.

![today's head, the head of the first sheet and the new one at 0, 30, 60 and 90 degrees: grey without eyes, with eyes, two tones](face_form.jpg)

One key light from the viewer's left and above (45 degrees), a weak fill from the other side, nothing from the camera; the camera and the lights are the same for all.

## Numbers

| Head | form between brows and mouth | far eye at 20, 30, 40 degrees |
|---|---|---|
| today | 0.66 % of head height | 0.81, 0.67, 0.52 |
| first sheet (exponent 4, no form) | 0.28 % | 0.90, 0.81, 0.70 |
| new | 1.23 % | 0.71, 0.53, 0.36 |
| the new head's rows without the forms | 0.35 % | 0.76, 0.61, 0.45 |

**Form** is what `figure_check` calls `relief`: on up and down lines beside the nose, from the mouth to a little over the eyes, how far the front leaves the best parabola through it (root mean square). Under 0.5 % is reported as a flat slab. The nose and the side line are left out, so a profile alone does not pass.

## What it costs: the far eye

The far eye keeps **0.53** at 30 degrees. That is less than today's head (0.67), and the 0.70 that was hoped for is not reached. Form won, as asked. On an earlier state of this head, 4 in the band gave 0.68 (with the crease), and the forms took about 0.08; eyes placed as a drawing places them (a narrow face, eyes far out) are turned further back than the kit's. The check's limit is therefore 0.50 for now: it still names a round face (0.40).

## The far eye and the side view are one trade

For a drawn eye on a plane turned back by an angle a, the far eye at 30 degrees keeps 0.866 - 0.5 tan a, and the near eye seen from the side keeps tan a. So **far eye = 0.866 - 0.5 x side eye**, whatever the outline is. Only a face that changes with the view (issue 132) gets both. Measured on the three heads of the sheet:

| Head | near eye from the side (90) | far eye at 30, measured | 0.866 - 0.5 x side |
|---|---|---|---|
| today | 0.42 | 0.67 | 0.66 |
| first sheet | 0.14 | 0.81 | 0.80 |
| new | 0.71 | 0.53 | 0.51 |

So the new head's lower far eye is not lost to its nose or hollows: its eyes are turned further back, and it shows more of them from the side than today's head does.

## What is still weak

- The eyes are the drawn table's: low and wide. The face reads cool and grown, not young. Taller eyes are one number.
- The lower face is long with a pointed chin.
- In two tones the edge of the shade is still uneven at the side of the head (hair covers it there), and there is a small break under the lower lip from the front.
- The far eye, above. Issue 132 (the face reshaped with the view) is the way to have both.
- The rings round eyes, nose and mouth are not in the mesh (issue 155).

## Drawn eyes lie closer to the skin (`lashes.jpg`)

Each layer of `eyes()` stood .004 to .014 head heights in front of the skin, which from the side is a shell standing off the face. On heads from cuts the lifts of the eyes and mouth are now 0.2 of that, and of the brows and the drawn nose 0.12; the sheets of this section's time were rendered with higher ones. The kit's own heads keep theirs.

![the eyes at 60, 75 and 90 degrees, before and after](lashes.jpg)

## The choice (`combined.jpg`): A is the standard

On 2 January 2027 the owner chose **A**. It is `figure.CUTS['grown']`, and `Head.from_cuts()` without rows builds it. **B** stays as `figure.CUTS['young']`, a named second choice. Both are set by eye: no number in them is measured from a drawing or a person.

![A, the standard, and B below it, at 0, 30, 60 and 90 degrees: grey, with eyes, two tones](combined.jpg)

A has long lines, low wide eyes and the forms at 1. B has taller eyes (42 mm, 17.5 % of head height), a shorter rounder chin, a fuller cheek (`fill` 1, `hollow` 1.3, `cheek` 1.45), a forehead that leans back and its own side line. A third head between them was tried and dropped: its nose looked crooked in grey, from narrow points in its side line, and its form between brows and mouth fell to 0.8 %.

| Head | relief | far eye at 30 | mirrored | faces through the skin |
|---|---|---|---|---|
| A (standard) | 1.2 % | 0.53 | exactly | 0 |
| B | 1.1 % | 0.51 | exactly | 0 |

B's eyes are 95 % as high as wide, against the table's 55 % to 68 %. That table is for grown characters and there is no source here for a young row; `table={'eye_shape': (.55, 1.0)}` holds your own.

The brow passes into the hollow over a wide band, softest over the nose. `round_normals(smooth=)` runs over the whole head, which cleans the shade's edge at the crown and sides.

Still weak: the eye hollows are soft under the brow line, and the shade's edge at the side of the head is not perfectly even.

![the standard head with hair and a body, as a user gets it: front, three-quarter, profile](standard.jpg)

## B with the light from the side (`side_light.jpg`, made before the choice)

![B with a low sun from the side, front, 3/4 and profile: the mesh's own normals above, egg normals below](side_light.jpg)

Above, the skin's own normals: islands of light and shade round nose, mouth and jaw. Below, egg normals: one edge. The nose and lips then show by their outline and the drawn lines only.

## The half blink

`half_blink.jpg`: `grown` above, `young` below, blink at 0, .3, .5 and 1. The shut layers lie .0002 head heights under the skin; at .004, as on `Head()`, the white and iris pass through it part way and only the glints stay.
