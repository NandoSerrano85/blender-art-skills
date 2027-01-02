# A face with form (issue 130, second answer to the gate)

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

## A variant: younger (`variant.jpg`)

Made beside the new head, which is not changed. Same camera and light. Judge the two tones at 0 and 30 degrees.

![the new head and the younger variant at 0, 30, 60 and 90 degrees: grey, with eyes, two tones](variant.jpg)

- **Eyes** 42 mm high, 17.5 % of head height, as today's head (11 % before), the width kept. The table then says so: an eye 95 % as high as wide, against 55 % to 68 %. The table is for one style; pass your own numbers.
- **Lower face** from nose tip to chin about 9 % shorter, the chin rounder and wider.
- **Dip beside the mouth** filled (`form={'fill': 1}`, new and off by default), the muzzle at 0.7.
- **Nose tip** sharper from the side; **forehead** leans back.
- **Shade**: `round_normals(smooth=14)` averages the normals where the egg applies. The lit island under the lower lip is gone.

| Head | far eye at 20, 30, 40 degrees | form between brows and mouth |
|---|---|---|
| new | 0.71, 0.53, 0.36 | 1.3 % |
| variant | 0.69, 0.51, 0.35 | 0.8 % |

Still weak in the variant: the edge of the shade is uneven at the top and side of the head, where the egg's mask has ended (hair covers it there); the nose looks thin and a little crooked in grey under the side light; the chin ends flat from the side. The variant's rows and side line are in this note's scratch script only, not in the kit.

## Drawn eyes lie closer to the skin (`lashes.jpg`)

Each layer of `eyes()` stood .004 to .014 head heights in front of the skin, which from the side is a shell standing off the face. On heads from cuts the lifts of the eyes and brows are now 0.35 of that, and of the drawn nose 0.12 (at 0.35 it still stood off a pointed tip); the sheets above were rendered with the old lifts. The kit's own heads keep theirs.

![the eyes at 60, 75 and 90 degrees, before and after](lashes.jpg)

## B: variant outline, forms of A (`combined.jpg`)

Rows A (first new head), the variant, and B. Every row is drawn with today's code, so the eyes of A lie closer to the skin than in the first sheet.

![A, the variant and B at 0, 30, 60 and 90 degrees: grey, with eyes, two tones](combined.jpg)

B has the variant's rows (eye height, chin, filled cheek, forehead) and the forms of A at 1, with `hollow` 1.3, `cheek` 1.45, `fill` 1. Its side line gives the nose a point, the lips two small curves and the chin its own. `round_normals(smooth=40)`.

| Head | relief | far eye at 30 | mirrored | faces through the skin |
|---|---|---|---|---|
| A | 1.2 % | 0.53 | exactly | 0 |
| variant | 0.8 % | 0.51 | exactly | 0 |
| B | 1.1 % | 0.51 | exactly | 0 |

The sharpest fold at the nose is under 60 degrees in A and B (52 in B before the change to the brow).

The crooked look of the variant's nose was not the mesh: both sides were the same to 2e-17, now to 0. It was the narrow points of its side line and the side light.

Eyes: 95 % as high as wide, against the table's 55 % to 68 %. That table is for grown characters. There is no source here for a young row, so this height is chosen by eye and the table is not changed; `table={'eye_shape': (.55, 1.0)}` holds your own.

A and B are in the kit as `figure.CUTS['grown']` and `['young']`, set by eye, neither a default. The brow now passes into the hollow over a wider band, softest over the nose. `smooth=` runs over the whole head, which cleans the shade's edge at the crown and sides; the jag under the lower lip is gone.

Still weak in B: the eye hollows are soft under the brow line; the edge at the side of the head is not perfectly even.

## B with the light from the side (`side_light.jpg`)

![B with a low sun from the side, front, 3/4 and profile: the mesh's own normals above, egg normals below](side_light.jpg)

Above, the skin's own normals: islands of light and shade round nose, mouth and jaw. Below, egg normals: one edge. The nose and lips then show by their outline and the drawn lines only.

Nothing is a settled default before the owner has looked.
