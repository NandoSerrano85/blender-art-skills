# A character made from drawings: measure, render, lay over, change one number

`scripts/drawing.py`. The loop is anime-pilot's (Andrew DiZenzo, MIT); the code is this repository's own.

```python
import drawing, hero
t = drawing.trace('turnaround.png', 1.70, box=(0, 0, 600, 1500))         # metres from crown to soles; one trace for each drawn view
shot = drawing.studio(parts, t, 'out/studio', views=['front'])           # orthographic, the drawing's scale and grey, one sun
r = drawing.overlay(t, shot['front'], 'out/front.png', view='front')     # red: too much, cyan: missing; "at 1.09 m: 155 mm too wide"
hero.check(parts, drawn=('front',), overlays=[r])                        # must fix while a drawn view has no score
drawing.sweep((eye, 'scale_x'), [.8, .9, 1, 1.1, 1.2], 'out/eyes.png')   # matters of taste: five values of one number side by side
```

From a terminal, front view only: `blender -b model.blend --python-exit-code 2 -P drawing.py -- front.png 1.70 out` (exit code 1 while a must fix stands).

## The order of work

Outline first, then jaw, waist and hem, then features, then colour. One change a round, a round under a minute. A character is not reported as done without an overlay of every drawn view and its score.

## What the drawing has to be told

| In the drawing | Say |
|---|---|
| Several figures on a sheet | `box=(x0, y0, x1, y1)` round one, in pixels from the top left |
| A sword, cape, banner, effect or stand that is not the body; a floor or shadow under the feet | `leave_out=[(x0, y0, x1, y1), ...]` |
| A bust, a hat or hair spikes that are not the height | `marks=(crown row, chin row)` and the metres between them |
| White clothes or a gap closed in by the figure | `holes='fill'` or `holes='gap'` (unsaid, a small area counts for neither; an outline drawing is filled) |

A pencil sketch with an open outline, a pale figure on pale paper with no outline, and a three-quarter or perspective view are not read well. The tool cannot tell a sword joined to the hand from the hand.

## Reading the numbers

- `rows` holds the width at 40 heights, outermost point to outermost point, and each side from the middle line, which is read at the head. Arms, cape and hair count: look at the red and cyan before changing a trunk.
- Must fix: a width wrong by over 10 % of the drawn one and over 1 % of the height. Should fix: silhouettes agreeing under 90 %, and smaller differences over 0.5 % of the height. These lines are this repository's choice.
- `studio` sets shape keys named blink, wind or gust aside and holds the seed. Views: `front`, `side`, `back`, the sets `full`, `bust`, `face`, `turn`, `close` (by height on a standing adult), or a dict with `name`, `turn`, `low`, `high`, `frame` (a pose is a frame of your animation).
- A render not made by `studio` is scaled so that crown and soles, or your two marks (`render_marks=`), match: its height is then not judged.
