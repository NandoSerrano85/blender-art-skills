# A character made from drawings: measure, render, lay over, change one number

`scripts/drawing.py`. The loop is anime-pilot's (Andrew DiZenzo, MIT); the code is this repository's own.

```python
import drawing, hero
t = drawing.trace('turnaround.png', 1.70, box=(0, 0, 600, 1500))         # metres from crown to soles; one trace for each drawn view
shot = drawing.studio(parts, t, 'out/studio', views=['front'])           # orthographic, the drawing's scale and grey, one sun
r = drawing.overlay(t, shot['front'], 'out/front.png', view='front')     # red: too much, cyan: missing; "at 1.09 m: 155 mm too wide"
hero.check(parts, drawn=('front',), overlays=[r])                        # must fix while a drawn view has no score
drawing.sweep((eye.scale, 'x'), [.8, .9, 1, 1.1, 1.2], 'out/eyes.png')   # matters of taste: five values of one number side by side
```

From a terminal, one view: `blender -b model.blend --python-exit-code 2 -P drawing.py -- front.png 1.70 out [--view left] [--box x0,y0,x1,y1] [--marks crown,soles] [--leave-out x0,y0,x1,y1] [--belongs x,y] [--holes fill|gap] [--crown metres] [--json out.json]` (exit code 1 while a must fix stands).

## The order of work

Outline first, then jaw, waist and hem, then features, then colour. One change a round, a round under a minute. A character is not reported as done without an overlay of every drawn view and its score.

## Which drawings are read

Coloured art, and line art of closed outlines 2 px or wider (wobbling and hatched inside too), on a light plain ground or cut out. Measured on drawn figures of 2 to 8 heads, 1.70 m at 2 mm a pixel, each against its true mask:

| Drawing | Read | Silhouettes agree | Worst judged width | Scale |
|---|---|---|---|---|
| 3 px line, coloured; line art 1 and 3 px (ruled lines); grey pencil 1 and 2 px; gradient ground | 7 of 7 | 100 % | 0 mm | 0.1 % |
| no outline; noise and JPEG 40; drawn at 2 px and halved | 7 of 7 | 99.6 to 100 % | 4 mm | 0.1 % |
| nearly black ground | refused | | | |

Refused, with a must fix and no number: a wobbling line 1 px wide with breaks in it, outlines with gaps, several searching lines that close nothing in. Tried by the maintainer on 21 coloured figures drawn with curves: scale within .1 %, silhouettes 98.6 to 100 %, one painted figure with a pale arm on a pale ground lost the arm (said). Not tried: real scans and art by a real hand.

## What the drawing has to be told

| In the drawing | Say |
|---|---|
| Several figures on a sheet, or two that touch | `box=(x0, y0, x1, y1)` round one, in pixels from the top left |
| A sword, cape, banner, height line or stand that is not the body; a floor or shadow under the feet | `leave_out=[(x0, y0, x1, y1), ...]` |
| A bust, a hat, hair spikes or a raised arm | `marks=(crown row, chin or soles row)` and the metres between them |
| For a bust: how high the drawn crown is on the model | `crown=` metres above its soles, to `overlay` (or the model's highest point is laid there) |
| A part lost to a ground of its own tone, "left out" beside the figure (its heights are not judged until said) | `belongs=[(x, y)]` on it, or `leave_out=` if it is not the figure, or a cut-out picture |
| A shade or pale part in the ground's tone against the figure (said; those heights are not judged) | a cut-out picture |
| White clothes or a gap closed in by the figure | `holes='fill'`, `holes='gap'`, or the gaps: `holes=[(x, y), (x0, y0, x1, y1)]` |

What stands apart from the figure is left out and named with its box. The tool refuses (a must fix, no number) a figure cut off, several figures, a ground that is not plain, a glow, lines that close nothing in, and something narrower than a neck standing highest. It cannot tell a held thing from the hand: a sword is part of the width. A pale head or shoe without a line, a turned drawing, a floor or shadow are only said, as a should fix: read those before the numbers. A three-quarter or perspective view is not read.

## Reading the numbers

- A width is judged only where drawing and model have the same parts side by side (trunk, arms, legs that pair one to one). The other heights are named with the reason (an arm or hand at another height, a gap), and the score says which share of the heights was judged. "Agrees 100 %" is never said while rows are unjudged.
- A model that leans by over 2 % of the height is told so, and no side is named: stand it as drawn first.
- `rows` holds 40 heights: `width` outermost to outermost, `left` and `right` from the middle line (read at the head), `trunk` (the stretch on the middle line, or both legs) and `apart` (arms, a tail). `None` where it is not known: beside a left-out box, or where arms are joined to the trunk.
- The overlay judges the height first. Where it is off, or the two cover each other much better elsewhere (hair to one side, missing feet), they are laid at the best fit and it says so.
- Must fix: a width wrong by over 10 % of the drawn one and over 1 % of the height. Should fix: silhouettes agreeing under 90 %, and smaller differences over 0.5 % of the height. These lines are this repository's choice.
- A model built as drawn agrees about 97 to 100 %, not always 100: the rim of a soft edge counts.
- Views: `front`, `back`, `left` (seen from the character's own left: it looks to the left of the picture), `right`, `side` (= `left`), the sets `full`, `bust`, `face`, `turn`, `close` (by height on a standing adult), or a dict with `name`, `turn`, `low`, `high`, `frame` (a pose is a frame of your animation). A side drawing that looks the other way is said.
- `studio` mutes shape keys named blink, wind, gust or eyes-closed and holds the seed. It refuses where a value was changed by hand and is also animated, and never replaces a file it did not write.
- A render not made by `studio` is scaled so that crown and soles, or your two marks (`render_marks=`), match: its height is then not judged, and `hero.check` says nothing ties it to the model.
- Large pictures cost: 3,720 pixels high took 4 s to trace and 26 s to lay over (a busy machine), over the round of a minute with a render; a noisy line drawing 8,000 pixels high took 20 s and 3.3 GB. Scale to about 1,500 pixels high first.
