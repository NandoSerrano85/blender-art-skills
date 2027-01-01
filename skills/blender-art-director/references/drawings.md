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

From a terminal, one view: `blender -b model.blend --python-exit-code 2 -P drawing.py -- front.png 1.70 out [--view left] [--box x0,y0,x1,y1] [--marks crown,soles] [--leave-out x0,y0,x1,y1] [--holes fill|gap] [--crown metres] [--json out.json]` (exit code 1 while a must fix stands).

## The order of work

Outline first, then jaw, waist and hem, then features, then colour. One change a round, a round under a minute. A character is not reported as done without an overlay of every drawn view and its score.

## What the drawing has to be told

| In the drawing | Say |
|---|---|
| Several figures on a sheet, or two that touch | `box=(x0, y0, x1, y1)` round one, in pixels from the top left |
| A sword, cape, banner, height line or stand that is not the body; a floor or shadow under the feet | `leave_out=[(x0, y0, x1, y1), ...]` |
| A bust, a hat, hair spikes or a raised arm | `marks=(crown row, chin or soles row)` and the metres between them |
| For a bust: how high the drawn crown is on the model | `crown=` metres above its soles, to `overlay` (or the model's highest point is laid there) |
| White clothes or a gap closed in by the figure | `holes='fill'`, `holes='gap'`, or the gaps: `holes=[(x, y), (x0, y0, x1, y1)]` |

What stands apart from the figure is left out and named with its box. The tool refuses (a must fix, no number) a figure cut off, several figures, a ground that is not plain, a glow, lines that close nothing in, and something narrower than a neck standing highest. It cannot tell a held thing from the hand: a sword is part of the width. A pale head or shoe without a line, a turned drawing, a floor or shadow are only said, as a should fix: read those before the numbers. A three-quarter or perspective view is not read.

## Reading the numbers

- `rows` holds 40 heights: `width` outermost to outermost, `left` and `right` from the middle line (read at the head), `trunk` (the stretch on the middle line, or both legs) and `apart` (arms, a tail). `None` where it is not known: beside a left-out box, or where arms are joined to the trunk.
- The overlay judges the height first. Where it is off, or the two cover each other much better elsewhere (hair to one side, missing feet), they are laid at the best fit and it says so.
- Must fix: a width wrong by over 10 % of the drawn one and over 1 % of the height. Should fix: silhouettes agreeing under 90 %, and smaller differences over 0.5 % of the height. These lines are this repository's choice.
- A model built as drawn agrees about 97 to 100 %, not always 100: the rim of a soft edge counts.
- Views: `front`, `back`, `left` (seen from the character's own left: it looks to the left of the picture), `right`, `side` (= `left`), the sets `full`, `bust`, `face`, `turn`, `close` (by height on a standing adult), or a dict with `name`, `turn`, `low`, `high`, `frame` (a pose is a frame of your animation). A side drawing that looks the other way is said.
- `studio` mutes shape keys named blink, wind, gust or eyes-closed and holds the seed. It refuses where a value was changed by hand and is also animated, and never replaces a file it did not write.
- A render not made by `studio` is scaled so that crown and soles, or your two marks (`render_marks=`), match: its height is then not judged, and `hero.check` says nothing ties it to the model.
- Very large pictures cost: a noisy line drawing 8,000 pixels high took 20 s and 3.3 GB at the peak (measured). Scale it down first.
