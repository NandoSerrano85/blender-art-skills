# An anime character from drawings

A second way to the kit's: start from drawings of one character and match them, instead of starting from proportions and designing as you go. Use it when someone hands over character art, or when a face keeps looking "close, but off".

It is the method of Andrew DiZenzo's anime-pilot, https://github.com/andrewtdiz/anime-pilot (MIT), a character of 253,000 triangles computed from tables of numbers, with a skill that describes how. The numbers below are his. What is added here is where each step lands in Blender and in this kit.

## The loop

**Measure a drawing, write the measurements as tables of numbers, build every part from them, render, lay the render over the drawing, change the number that is wrong.** His finding, after many rounds: judging by eye failed again and again, and laying one picture over the other did not.

1. **Drawings you can measure.** Front, side and back of the whole body, without perspective, at one scale, feet on one line, arms a little away from the body. A turnaround of the head (front, three quarter, side, back), because a full figure gives the face too few pixels. Plain background in a colour the character does not wear. One pretty picture in perspective is not enough: ask for these.
2. **Numbers with a name and a source.** For each curve take 6 to 12 points, more only where it bends: "half width of the waist, front drawing". Take widths and heights from the front and only depth from the side, since drawn views never agree fully. Measure to the outer edge of a drawn outline.
3. **A render that can be compared:** a script of your own that renders with an orthographic camera or a very long lens, the drawing's grey as background, one light, the same millimetres to a pixel as the drawing, twice the size you will look at. Blinking, wind and random seeds off, so that any difference is your change.
4. **Overlay.** Lines only the drawing has in one colour, lines only the render has in another. anime-pilot's own `compare.py` does this for pictures from any program (this repository's `tools/compare.py` is something else: it compares finished models). Read it as an instruction: "the jaw is 6 pixels outside on both sides, at 0.8 mm a pixel" means widen two rows by 5 mm.
5. **One change a round, a round under a minute.** Go from large to small: outline, then jaw, waist and hem, then features, then colour. For a matter of taste (eye size, shade colour), render five values side by side and choose.

Keep a whole figure on screen from the first hour, rough parts and all. A bald head or missing hands is all anyone sees.

## The order

Drawings, the render loop, skeleton, bare body, material (early: shapes can only be judged in the final look), head and face, hair, clothes, small hard things, painted shade and seams, walk and idle, swinging hair and cloth, the real scene. Get the face accepted before the clothes: it decides whether people like the character.

## Face: numbers to start from and to check against

Heights are from the chin, as a share of chin to crown without hair. Two characters traced from two artists came out nearly equal.

| | |
|---|---|
| Middle of the eyes | 37 to 39 % up |
| Brows, tip of the nose, mouth | 50 %, 26 %, 13.5 % up |
| Face width at the eyes | 60 % of the head's height |
| Width at the mouth | 70 % of that, then a small pointed chin |
| One eye | 27 % of the face's width; 0.58 as high as wide for a cool look, 0.65 for a gentle one. `figure.eyes` draws 1.06 unless told: give `height=` 0.58 to 0.65 of `width` |
| Between the eyes | 1.1 to 1.3 eye widths |
| Nose | stands out 7 % of the head's height, and shows only from the side |
| Whole figure | 6.5 heads |

The usual faults: eyes too small, too high or too close together, a jaw too wide, a chin too round.

- **Nearly flat across the eyes, turning away sharply at the temples.** On a round face the far eye shrinks to a sliver as soon as the head turns.
- **Shade the face as a smooth egg,** whatever its real hollows: `round_normals` of blender-cel-shading. Keep it lit, and paint the shade under the jaw and the fringe with a clean edge.
- **The face must change between front and side.** Artists draw two different faces. Across the quarter turn, press the near cheek back to where the side drawing has it, narrow the iris to about 60 %, and outline nose, lips and chin only then. In Blender: a shape key driven by the angle between the head and the camera. Spread it over the whole quarter turn and check a sheet with a picture every 5 degrees.

## Eyes

The kit draws eyes as flat shapes; these are the layers a close-up needs, from the back: a white that is slightly blue; an iris in flat bands, dark under the lid and pale at the bottom, with a dark rim; **the lid's shadow across white and iris**, which sets the eye into the head; one large light and two or three small ones; the upper lashes as one bold shape, thick in the middle; a fine lower line. Eyes glisten because the layers move differently as the view turns: the iris drifts toward the viewer and the lights run the other way.

A blink takes 3 to 5 frames at 24 a second (blender-character-animation), every 2 to 4 seconds at uneven times: close faster than you open.

## Body, hair and clothes

- **One solid body first,** and cloth made from it: tight cloth is the body grown by 2 mm and cut at its hems, which is what `garment` does. Sink or remove the skin under it.
- **Loose cloth** is a sheet through cross-sections, with a few broad folds that grow toward the hem. Make lengths depend on one number, so that a shorter coat is one edit.
- **Hair:** a shell traced from the three views, at least 6 mm off the skull, then locks on it that are widest in the middle and end in a point, unequal in width and length. Front locks must lie 5 to 15 mm off the chest, in motion too.
- **Draw seams, wrinkles and kneecaps; do not model them.** Spend the triangles on round outlines, since a corner in the silhouette shows at once in this style.
- **Do not build from a T-pose:** the shoulders fold badly. anime-pilot builds with the arms about 60 degrees down; this kit's `body(arms=38)` is its tested default, and at 60 and more the rings of `figure.retopo` cross.

## Before calling it done

Turn the head in steps of 5 to 15 degrees and look for squashed features and a missing nose in profile. Look at the sides and back in a walk for cloth cutting through and hair that hovers. Look closely at hands, eyes and hems. Then ask someone who did not build it: after an hour your own eye accepts anything.
