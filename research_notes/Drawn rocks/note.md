# Drawn rocks: pictures for the owner (issue 142)

All rendered with Eevee in software (no graphics card) on Blender 5.3.1, under the meadow's sun (`land.sun((-.6, -.4, .7))`).

| Picture | What it shows |
|---|---|
| `meadow_before.jpg`, `meadow_after.jpg` | the meadow with two boulders and three stones, before and after |
| `seeds_before.jpg`, `seeds_after.jpg` | eight seeds, a boulder and a stone side by side, before and after |
| `field_before.jpg`, `field_after.jpg` | six boulders and ten stones on a hilly ground, before and after |
| `closeup.jpg` | stones close up, at the defaults |
| `sizes.jpg` | one boulder of 0.3, 2.6, 8 and 20 m, each filling its cell |
| `sheet_line_break.jpg`, `sheet_patches.jpg`, `sheet_lichen.jpg` | one boulder at none, the default and strong of a value of `land.WEATHER` |
| `sheet_flakes.jpg`, `sheet_lean.jpg` | the same for `boulder(flakes=, lean=)` |

Defaults: line_vary .7, line_break .45, line_shade .15, patches .3, tear .25, blots 0, lichen .3, flakes .5, lean 2, tilt 1.

Measured, the left boulder of the meadow (darkest tenth, its red minus blue, lightest tenth): before 104 / -30 / 170, after 106 / -24 / 167.
Over eight seeds on average: before 107 / -27 / 169, after 104 / -27 / 168. With the sun from the other side: before 134 / -0 / 174, after 137 / 4 / 172 (no dark tone faces the camera in either).
On a 25 degree slope 11 to 25 % of a stone's or boulder's points are below the ground with `tilt=1`, 48 to 83 % upright (12 seeds each).
Of 1,085 boulder builds (31 seeds, 7 sizes, 5 values of `soft`) none is torn on 5.3.1 or on 5.0.1. The two versions differ in the number
of points in 74 of them, 4 at the default `soft`; the docstring says that they can.
