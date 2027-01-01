# The look file

A toon material, a light direction and an outline's width are not in a `.glb`: a cel material arrives there as a white glow. `fish.look.json` lies beside `fish.glb` and says how to draw it flat, so that an engine can rebuild the look.

```python
m.export_gltf('fish.glb', rig)              # writes fish.look.json too, when the meshes have toon materials or outlines
t.look(meshes, 'fish.look.json')            # the same by hand; reads fish.glb beside it when it is there
```

```python
import look                                  # plain Python, no Blender: for a build step or an engine's importer
look.report('fish.look.json', 'fish.glb')['notes']
```

Export first, then write the look file: the entries are those of the file's materials. Write it again after any change to a material, a light, an outline or the camera.

## The file

It is UTF-8 JSON. The writer reads every value from the material nodes, modifiers and meshes, not from the arguments of `toon.toon`.

**Version.** `"format": "blender-art-skills/look"`, `"version": "1.0"`. A reader refuses another first number. Within 1.x, fields are only added, and a reader skips fields it does not know.

## Units, axes, colour

- Lengths are metres. Directions and heights use glTF axes (+Y up). Blender (x, y, z) is written (x, z, -y).
- Colours are `#rrggbb`, sRGB, rounded to the nearest of 256 steps. A colour outside 0 to 1 (a linear tuple, a hand edit) is not clipped: the entry is `unread` and `why` gives the value. **Turn colours into linear light before any mixing.** The picture is written back as sRGB with no tone mapping.
- Node colours are in Blender's working space. The writer accepts `Linear Rec.709` (the default on 5.0.1 and 5.3.1) and refuses another.
- The writer records the view transform, look, exposure, gamma, working space and display. Colours are true under `Standard`, `None`, 0, 1, `sRGB`. The validator reports anything else.
- Values are those of the current frame. Animation of a value is not carried.

## How the values are read

The writer follows the wiring from the active output, as `leaving.py` does. Node names are not used, so a material from an older `.blend` reads the same when its wiring is the kit's.

**Every constant that reaches the output is either a field or must equal the kit's fixed value. Otherwise the entry is `unread`, and `why` names the node and the value.** The same goes for wiring the kit does not make.

## Fields

Top level. All are required unless marked "if".

| Field | Meaning | Range |
|---|---|---|
| `format`, `version` | see above | |
| `for` | file name of the `.glb`, or `null` if none was read | |
| `view` | `transform`, `look`, `display`, `working_space` (strings), `exposure`, `gamma` (numbers) | as read from the scene |
| `picture` | `width`, `height`: pixels of the rendered picture, the resolution percentage included | whole, over 0 |
| `lights.<name>.towards` | unit vector from the surface to the light | length 1 ± 0.001 |
| `lights.<name>.follows` | `null`: `towards` is in world axes. Else the path of the node the light turns with: `towards` is in that node's axes, and L = node world rotation × `towards`. Only written when a `.glb` was read | path or `null` |
| `materials` | list, below | |
| `outlines` | list, below | |
| `not_carried` | what **this scene** has that the file leaves out, from the closed list below | list |

A **node path** is a list of node names from a root, such as `["rig", "Fish"]`. A node name alone is not unique in a `.glb`.

Every material entry has `name`, `kind` and `parts`.

| Field | Meaning | Range |
|---|---|---|
| `name` | the material's name in the `.glb`. With no `.glb`, its name in Blender | not empty |
| `kind` | `toon`, `ink`, `file` (the `.glb` already holds its look) or `unread` | |
| `parts` | `[{"node": path, "primitive": 0}]`: where the `.glb` uses it. Empty when no `.glb` was read | |
| `why` | `unread` only: why the writer cannot describe it | text, not empty |
| `strength` | `file`, if not 1: strength of a flat colour, which no `.glb` holds | 0 or more |

Fields of a `toon` material. `at`, `soft` and `edge` are plain numbers.

| Field | Meaning | Range |
|---|---|---|
| `base`, `shadow` | lit and shaded colour. Not with a picture | colour |
| `base_picture` | true: the lit colour is the picture the `.glb` holds as this material's `emissiveTexture` | true or false |
| `shade_multiply` | with `base_picture`, instead of `base` and `shadow`: shaded = picture × this, per channel, linear | three numbers, 0 to 1 |
| `at` | value of n·L where light turns to shadow | -1 to 1 |
| `soft` | width of that edge in n·L | over 0, to 2 |
| `light` | key in `lights` | must exist |
| `cast` (if used) | `at`, `soft` of a second edge that cast shadows add | -1 to 1; over 0, to 2 |
| `deep` (if used) | `colour`, `at`, `soft` of the third tone | colour; -1 to 1; over 0, to 2 |
| `fade` (if used) | `colour`, `from`, `to`: a wash by world height | colour; metres; `from` is not `to` |
| `highlight` (if used) | `colour`, `strength`, `edge` (value of n·h), `soft` | strength 0 to 1; edge -1 to 1; soft over 0, to 2 |
| `rim` (if used) | `colour`, `strength`, `edge` (value of 1 - n·v), `soft` | strength, edge 0 to 1; soft over 0, to 2 |

`cast` is worked out from the material's second step and the sun of that light: `at` = step centre × π / sun energy, `soft` = step width × π / sun energy. With the kit's sun (energy 100) that is 0.0628 and 0.0251, whatever `at` says. A ball alone with `cast=True` matched this within 0.01 % of its pixels. The writer needs exactly one sun, facing along the light. With none, Blender draws the surface all in shadow; with more, the edge is not one number. Both are `unread`.

**What each material becomes.** The first column is `leaving.drawn`.

| Blender material | `kind` |
|---|---|
| `toon` | `toon`, or `unread` |
| `ink` | `ink` |
| `unlit` (`toon.flat`) | `file`, with `strength` if not 1 |
| `glow` | `file` |
| `mixed` (lit surface plus a toon branch) | `unread` |
| none of these (PBR) | `file` |

An `ink` entry has `colour`. It exists only when the material is in the `.glb`. Widths belong to objects, so they are in `outlines`, one entry per outlined node. `outlines[].colour` is the one to draw.

| `outlines[]` field | Meaning | Range |
|---|---|---|
| `node` | node path in the `.glb` (object names when none was read) | not empty |
| `colour` | line colour | colour |
| `in_mesh` | true: the `.glb` holds the shell (`toon.ink_mesh`). Draw it flat, hide back faces. False: the outline was a modifier and is not in the file | true or false |
| `width_m` | width of the line in metres: how far the shell stands from the skin, or the modifier's thickness times the object's scale | over 0 |
| `width_blender_m` | only where Blender's render differs (modifiers that reshape the shell) | over 0 |
| `width_px` | the width in pixels of the rendered picture, measured at the object's origin; `null` without a camera or behind it | over 0, or `null` |
| `not_carried` | `tapered_lines`, `uneven_scale` (then `width_m` is the mean) | list |

For `in_mesh: false`, draw the line by pushing each point along its smooth vertex normal and showing back faces only.

## How a surface is shaded (the contract)

All in linear light. n is the interpolated normal from the `.glb`, normalised, and **negated on a back face of a double-sided material**. L is the light direction, v points to the eye, h = normalise(L + v). S(x; e, s) is smoothstep from e - s/2 to e + s/2.

1. lit = n·L
2. tone = S(lit; at, soft). With `cast`: tone = min(tone, S(lit; cast.at, cast.soft)). colour = mix(shadow, base, tone)
3. deep: colour = mix(deep.colour, colour, S(lit; deep.at, deep.soft))
4. fade: u = clamp((y - from) / (to - from), 0, 1), where y is world height; colour = mix(colour, fade.colour, u² (3 - 2u))
5. highlight: colour = mix(colour, highlight.colour, strength × S(n·h; edge, soft))
6. rim: colour = mix(colour, rim.colour, strength × S(1 - n·v; edge, soft) × S(lit; 0, 0.2))

With a picture: base is the picture, shadow is picture × `shade_multiply`.

`fade` is by world height. It moves over the figure if the engine moves or scales the character up or down.

## Finding the entry for a material

Names in a `.glb` can be changed or doubled by other tools. Order cannot be relied on: one scene gave the materials in a different order from Blender 5.0.1 than from 5.3.1. So the file never uses index numbers of materials.

1. Take the entry with the material's name, if exactly one material and one entry have that name. If that entry has `parts` and they are not where the material is used, warn: names may be swapped, or the look file is old.
2. Else take the entry whose `parts` holds the node path and primitive number that use the material.
3. Else the file does not match: the validator says so (must fix).

Two materials with equal settings have two names and two entries. One material on two objects, or on linked copies, has one entry with several parts.

## The validator

Plain Python, no Blender. It reads the look file and, if given, the `.glb`.

| Severity | Finding |
|---|---|
| must | not this format or another first version number; a required field missing or of the wrong type; a number not finite or out of range; a colour that is not `#rrggbb`; `light` that is not in `lights`; `towards` not of length 1 |
| must | with the `.glb`: a used material without exactly one entry; `in_mesh: true` with no ink primitive on that node; `base_picture` with no `emissiveTexture`; an outline or `follows` node that is not there or is there twice |
| should | an `unread` entry; a view other than the one above; a part list that disagrees with the name; a mesh primitive with no material (the engine's default is used); an outline colour that differs from its ink entry |
| note | each `not_carried` item |

## Not carried

A closed list. The file names only what the scene has: `band`, `paint`, `brush`, `hatch`, `dots`, `tapered_lines`, `uneven_scale`, `creases` (only when the lines are not in the `.glb`: a whole-scene export writes them as meshes with `file` materials), `cast_by_others`, `world_light`, `other_lamps` (both move a `cast` edge), `sky`, `light_follows` (a parented light and no `.glb`), `strength`, `animation`. Anti-aliasing and the finish pass (`finish.apply`) are never carried. Materials and outlines list their own items too.

## Filled example

Values are made up to show the shape.

```json
{
  "format": "blender-art-skills/look",
  "version": "1.0",
  "for": "fish.glb",
  "view": {"transform": "Standard", "look": "None", "display": "sRGB", "working_space": "Linear Rec.709", "exposure": 0, "gamma": 1},
  "picture": {"width": 1200, "height": 1500},
  "lights": {"toon light": {"towards": [-0.5774, 0.5774, 0.5774], "follows": null}},
  "materials": [
    {"name": "skin", "kind": "toon", "parts": [{"node": ["rig", "Fish"], "primitive": 0}],
     "base": "#ffe0cc", "shadow": "#f0a9a3", "base_picture": false, "at": 0.02, "soft": 0.012, "light": "toon light",
     "rim": {"colour": "#fff4dc", "strength": 0.5, "edge": 0.7, "soft": 0.03}, "not_carried": []},
    {"name": "ink #3a2a35", "kind": "ink", "colour": "#3a2a35", "parts": [{"node": ["rig", "Fish"], "primitive": 1}]}
  ],
  "outlines": [{"node": ["rig", "Fish"], "colour": "#3a2a35", "in_mesh": true, "width_m": 0.012, "width_px": 6.25, "not_carried": []}],
  "not_carried": []
}
```

## The same fields in three engines

"Custom" means the engine has no such control and needs its own shader. H and W are the height and width of the picture in pixels.

| Look file | MToon (three-vrm 3.7.0) | three.js r188 | raea, from its documents |
|---|---|---|---|
| `base` | glTF `baseColorFactor`, linear | `MeshToonMaterial.color` | `base_color` |
| `shadow` | `shadeColorFactor`, linear | custom: `gradientMap` gives a grey multiple only | `shadow_color` |
| `at` | `shadingShiftFactor` = -`at` | step in `gradientMap` at u = (`at` + 1) / 2 | not known. `steps` is the number of bands |
| `soft` | `shadingToonyFactor` = 1 - `soft`/2. A straight ramp, not smoothstep | hard step only (`NearestFilter`) | not known |
| `deep` | none | custom, or a third grey step | `steps` adds bands; no colour for one is documented |
| `rim` | `parametricRimColorFactor`, `parametricRimLiftFactor` = 1 - `edge`, a high `parametricRimFresnelPowerFactor`. It adds light, also on the shadow side: not the same blend | custom | `rim` (units not known) |
| `highlight` | no control that follows the light | custom | `highlight` (units not known) |
| `base_picture`, `shade_multiply` | the picture as `baseColorTexture` and as `shadeMultiplyTexture`, `shadeColorFactor` = `shade_multiply` | custom | not known |
| `fade`, `cast` | none | custom | not known |
| light | one directional light | one directional light; intensity π returns the flat colour | not known |
| outline colour | `outlineColorFactor`, with `outlineLightingMixFactor` = 0 | `userData.outlineParameters.color`, linear | not known |
| `width_m` | `outlineWidthMode` `worldCoordinates`, factor = `width_m` | custom (inflated shell) | not known |
| `width_px` | `screenCoordinates`, factor = 2 × px / H | `OutlineEffect` thickness = 2 × px / H | `outline={{ width: px }}` |
| view transform | renderer without tone mapping | `NoToneMapping`, sRGB output (both defaults) | tone mapping shifts saturated colours |

### What stands behind the table

**MToon.** From the npm packages `@pixiv/three-vrm-materials-mtoon` 3.7.0 (reference implementation) and `@pixiv/types-vrmc-materials-mtoon-1.0` 3.7.0.

- Shading: `shading = linearstep(-1 + toony, 1 - toony, dotNL + shift)`, then `mix(shade, base, shading)`.
- Rim: `color * pow(saturate(1 - dot(view, normal) + lift), power)`, added to the colour.
- The loader takes the colour factors as they are (linear).
- The shade colour is `shadeColorFactor` × `shadeMultiplyTexture`.
- Outline widths, measured in headless Chromium on a sphere: `screenCoordinates` 0.02 drew 10 px at H = 1000 and 16 px at H = 1600. `worldCoordinates` 0.02 drew 10 px on a 1 m ball that was 470 px wide.

**The MToon specification text was not read.** vrm.dev is blocked in this session, and the text lives in a repository outside this task. The types carry the field names but no ranges or meanings. Where the specification and three-vrm differ, this table gives three-vrm. The unit of `screenCoordinates` in particular could not be confirmed in the specification's text: other implementations may draw twice as wide for the same number, so compare one picture.

**three.js.** From the npm package `three` 0.188.0.

- `src/materials/MeshToonMaterial.js`: `color`, `gradientMap` ("represents non-color data", nearest filter).
- `src/renderers/shaders/ShaderChunk/gradientmap_pars_fragment.glsl.js`: the step is read at `dotNL * 0.5 + 0.5`, red channel only.
- `src/nodes/functions/BSDF/BRDF_Lambert.js`: colour × 1/π.
- `examples/jsm/effects/OutlineEffect.js`: per material `thickness`, `color`; WebGL only. Measured: 0.02 drew 10 px at the top of the ball at H = 1000 and 16 px at H = 1600. The sides follow the width W instead, so a picture that is not square gets two widths.
- `src/nodes/display/ToonOutlinePassNode.js` (WebGPU): same formula in the code, not measured. It outlines toon materials only.

**raea.** Only from the repository's research note on raea: `<ToonMaterial base_color steps shadow_color rim highlight outline>`, outline width in pixels, an outline along creases as well as the silhouette (so it draws lines that Blender's shell does not), and the tone mapping caveat. raea was not run.

**Blender.** Measured with the `bpy` module on 5.0.1 and 5.3.1. A kit toon material arrives as a white glow. With `picture=` the picture arrives as `emissiveTexture`. An `ink_mesh` shell is a second primitive with the ink material. An `ink()` modifier is not in the file.

**A first drawing outside Blender** is below, in "How close a rebuild comes". It is a shader written from the formula, not one of the engine controls in the table: MToon, `MeshToonMaterial` and raea were not run against a Blender render.

## How close a rebuild comes

A reader that shares no code with the writer (`tests/look_rebuild.py`) rebuilt the materials from the `.glb` and the look file alone, in Blender. One scene with a full toon ball, a ball with `cast=True`, a picture material, an open bowl, an uneven torus, a soft ball and a flat ball: 0.23 % of the figure's pixels differed by more than 8 of 255 (Blender 5.0.1 and 5.3.1), all on outlines that had been rebuilt from `width_m`. This measures that the file is complete for those parts. It does not measure how an engine's own shader will look.

**In three.js.** A `ShaderMaterial` written from the formula (`tests/look_three.js`, three 0.188.0, headless Chromium with SwiftShader, no GPU) drew a scene from the `.glb`, the look file and the camera. Against the Blender 5.3.1 render of the same seven objects, the share of the figure's pixels that differ by more than 8 of 255:

| | All pixels of the figures | Away from edges |
|---|---|---|
| each renderer with its own anti-aliasing | 6.9 % | 0.029 % |
| both sampled once at the pixel centre | 0.15 % | 0.000 % |

So the difference with anti-aliasing on lies at edges. `tests/test_viewers.py` keeps a smaller scene of this kind and limits the pixels away from edges.
