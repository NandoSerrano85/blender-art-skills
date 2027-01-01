# Drawn rocks: pictures for the owner (issue 142)

All rendered with Eevee in software (no graphics card) on Blender 5.3.1, under the meadow's sun (`land.sun((-.6, -.4, .7))`).

| Picture | What it shows |
|---|---|
| `meadow_before.jpg`, `meadow_after.jpg` | the meadow with two boulders and three stones, before and after |
| `seeds_before.jpg`, `seeds_after.jpg` | eight seeds, a boulder and a stone side by side, before and after |
| `sheet_line_vary.jpg`, `sheet_line_break.jpg`, `sheet_line_shade.jpg` | the worn line; the shade sheet is seen from the shaded side |
| `sheet_patches.jpg`, `sheet_tear.jpg`, `sheet_blots.jpg`, `sheet_lichen.jpg` | the weather (`land.WEATHER`); the tear sheet is seen from the shaded side |
| `sheet_flakes.jpg`, `sheet_lean.jpg`, `sheet_tilt.jpg` | `boulder(flakes=, lean=)` and `tilt=` on a 25 degree slope |

Defaults: line_vary .7, line_break .45, line_shade .15, patches .3, tear .25, blots .15, lichen .3, flakes .5, lean 6, tilt 1.
`sheet_line_vary`, `_break`, `_shade`, `sheet_patches`, `_tear`, `_blots` and `_lichen` change one value and leave the rest at these.

Measured: on a 25 degree slope 15 to 19 % of a stone's points are below the ground with `tilt=1`, about 60 % upright (12 seeds each).
Of 1,085 boulder builds (31 seeds, 7 sizes, 5 values of `soft`) none was torn on 5.3.1 or on 5.0.1. Between the two versions 50 of
those builds differ in their number of points (34 of the 50 at `soft=0`, 3 at the default); before this work 24 of 420 did. The
docstring says so and it was left.
