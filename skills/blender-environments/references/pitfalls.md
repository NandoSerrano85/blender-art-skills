# Pitfalls: environments

What goes wrong, why, and how to put it right. "Caught by" names the check in this skill's scripts that reports it; "eye" means only looking at a render will.

## Ground

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A line where the land stops, with sky under eye level | A ground of hundreds of metres ends far short of the horizon | `backdrop_rise=`, a larger ground, or trees before the edge | `environment_check.horizon` |
| Flat facets and no relief at the foot of the picture | One grid for near and far | `scene.foreground_patch(camera)`, `ground(near=)` at the camera | `environment_check.foreground` |
| The camera looks from inside the earth | The ground rolls; z = 1.7 is not 1.7 m above it | `scene.height_at(x, y) + 1.7` | `environment_check.sizes` |
| Nothing says whether it is a garden or a valley | No thing of known size | `scene.scale_figure`, or a bench, a door, a gate | `environment_check.sizes` |
| Pebbles as large as cars, or a smooth paint | `grain=` is in metres and was taken for a scale factor | .05 to 1 for soil, turf and gravel | `environment_check.sizes` |
| Grass running up a cliff | Layers placed by noise alone | `masks={'grass': dict(slope=(0, 30))}` | eye |
| Rock stripes that follow the bumps | Slope read from a displaced or bumped normal | Use `layered_ground`: it reads the ground's own shape | eye |
| Two scatters share their bare spots | One `seed=` gives one pattern of patches | Another `seed=` for the second | eye |
| The patch shows as a plate with an edge | Its material differs, or its relief is large | `layered_ground([ground, patch], ...)`, `relief=` a few centimetres | eye |
| Near and far look equally sharp and dark | No air between them | `air.fog(visibility=)` of blender-lighting-render, thousands of metres for haze | eye |
| A blue haze over a garden | Tens of metres of air have no colour to see | Grey or no air there; `visibility=900` to 4000 for a landscape | eye |

## Backdrop

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A second call, in one scene of a file, takes the hills out of another | Looking through `bpy.data.objects`, not the scene | Look in `bpy.context.scene.objects` | `environment_check.backdrop` of that scene |
| Woods stay in the air or sunk after the ridges are made again | Copies keep their places; the land under them moved | Scatter them again: the call says which | eye |
| No far hills, though they were made | The camera's clip end is nearer than they stand | `ridges` and `picture` raise it; after a new camera set `clip_end` | `environment_check.backdrop` |
| A range that never shows | Nearer land or trees stand higher | `above=` higher, or a lower `backdrop_rise` | `environment_check.backdrop` |
| The far hills are gone in white | Haze meant for a garden or a valley | `visibility=` 5000 and more | `environment_check.backdrop` |
| A photograph with shadows that go the other way | Its sun stood elsewhere | Turn your sun to it, or take another picture | `environment_check.backdrop` |
| A soft, blocky horizon | One pixel of the picture covers several of the render | A larger picture | `environment_check.backdrop` |
| A blue sky gone flat grey once ridges stand behind | Haze that starts at their hidden feet | `air.fog` of this set leaves backdrops out; another fog: give it the near objects only | eye |
| The picture slices through the hill | The ground was changed or scaled afterwards | Make it again, farther off | `environment_check.backdrop` |
| The far woods are one cone stamped in a row | One or two sources, even spacing | Three kinds and heights, `patches=` | `environment_check.repeats` |
| Ridges as smooth lumps in bright air | No haze, one colour | `air.fog`, or a paler, bluer colour each | eye |
| Black, or a wrong colour, where the picture should be sky | An image with alpha, or a file that moved | `picture` lets the world's sky through alpha; keep the file, or pack it (`image.pack()`) | `environment_check.backdrop` |
| A flat, empty sky | The sky model has no clouds | A picture backdrop with sky; drawn, `toon.cloud` | eye |

## Things on the ground

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| Rocks and trees hover, most on slopes | The ground changed after the scatter, or they were placed by hand at z = 0 | Scatter again; `scatter` presses each in until no rim hangs. Pass what you placed by hand: `footing([rock])` | `environment_check.footing` |
| Copies in the viewport, none in the render | Their source has `hide_render` or `hide_viewport` | Hide with the eye, or keep the collection out of the scene | `environment_check.drawn` |
| Small stones vanish near the camera | They stand on the ground, and the patch lies over it | `scatter(..., on=[ground, patch])` | eye |
| A layer named and nowhere to be seen | No part of the ground fits its mask | Widen `slope=`, `height=` or `noise=` | `environment_check.sizes` |
| Boulders balance on a point | The default presses in 1 % of the height | `bury=.25` | eye |
| Bare rings round the trees | Keeping clear of all of each crown | Leave `crowns=False` | eye |
| Bare trunks, or another part missing from every copy | A part of the source is hidden from the render | Clear its `hide_render` | `environment_check.drawn` |
| Only the tops show | Placed at the height of another ground | `height_at`, or scatter again | `environment_check.footing` |
| The same rock twice side by side | One or two sources, one turn, one size | Three or more sources, `size=(.7, 1.3)` | `environment_check.repeats` |
| Millions of faces, most behind the camera | Scattered over the whole ground | `seen_by=camera`; `detail=` smaller for far trees | `environment_check.unseen` |
| The render runs out of memory or takes an hour | Too many copies or too fine sources | `budget(faces=)` early, and coarser sources far off | `environment_check.budget` |
| A tree stands beside its place, or its crown without its trunk | Its origin is not over its foot, or its parts are separate pieces | Move the geometry over the origin; one child collection a tree | eye |
| A second tree stands in the picture that nobody placed | The source collection is linked to the scene | Do not link it, or hide the sources with the eye | eye |
| A drawn outline many times too wide on a thing just placed | `toon.px` measures where the object stood before the view layer was updated | `bpy.context.view_layer.update()` first | eye |
| Trees stand like a fence | An even scatter | `patches=`, and `keep_clear_of` a lane for the eye | eye |

`environment_check.check` runs all of these that need no more to be said.

## Export

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| No trees in the engine | Copies are geometry nodes instances | glTF: `export_gn_mesh=True`; FBX does not carry them | eye |
| The ground arrives white | The layers are procedural nodes | Bake them first (blender-textures) | eye |
| A mannequin stands in the level | `hide_render` alone does not keep it out | Delete it, or `use_renderable=True` | eye |

## Version traps

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A.N.T. Landscape is not there | Blender 4.2 moved add-ons out of the program | `scene.ground`: noise on a graded grid, no add-on | eye |
| `ShaderNodeTexMusgrave` is unknown | Merged into the Noise Texture | Noise Texture types | eye |
| The copies of a collection lose their own turn and scale | Collection Info with Reset Children drops them | `scene.scatter` wraps each piece in a collection of its own | eye |
