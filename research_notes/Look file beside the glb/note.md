# The look file: fields, reader rule, example, engine table

Gate note for issue 39. Nothing here is built yet.

## What the file is

`fish.look.json` lies beside `fish.glb`. The `.glb` keeps geometry, skin, shape keys and clips. The look file says how to draw them flat. It is UTF-8 JSON. The writer reads every value from the material nodes, modifiers and meshes, not from the arguments of `toon.toon`.

**Version.** `"format": "blender-art-skills/look"`, `"version": "1.0"`. A reader refuses another first number. Within 1.x, fields are only added, and a reader skips fields it does not know.

## Units, axes, colour

- Lengths are metres. Directions and heights use glTF axes (+Y up). Blender (x, y, z) is written (x, z, -y).
- Colours are `#rrggbb`, sRGB, as chosen on the palette. **Turn them into linear light before any mixing.** The picture is written back as sRGB with no tone mapping.
- The writer records the view transform, look, exposure and gamma. Colours are true under `Standard`, `None`, 0, 1. The validator reports anything else.
- Values are those of the current frame. Animation of the look is not carried.

## Fields

| Field | Meaning | Range |
|---|---|---|
| `view` | `transform`, `look`, `exposure`, `gamma` | as read from the scene |
| `picture` | `width`, `height` in pixels: the picture the pixel widths are for | whole, over 0 |
| `lights.<name>.towards` | unit vector from the surface to the light | length 1 ± 0.001 |
| `materials[].name` | the material's name in the `.glb` | not empty, no two alike |
| `materials[].kind` | `toon`, `ink`, `file` (the `.glb` already holds its look: PBR, flat, glow) or `unread` (a toon material the writer cannot read; `why` says why) | |
| `materials[].parts` | `[{"node": "Fish", "primitive": 0}]`: where the `.glb` uses it. Only when a `.glb` was there to read | |

Fields of a `toon` material. `at`, `soft` and `edge` are plain numbers.

| Field | Meaning | Range |
|---|---|---|
| `base`, `shadow` | lit and shaded colour | colour |
| `at` | value of n·L where light turns to shadow | -1 to 1 |
| `soft` | width of that edge | 0 to 2 |
| `light` | key in `lights` | must exist |
| `deep` (if used) | `colour`, `at` of the third tone | colour; -1 to 1 |
| `fade` (if used) | `colour`, `from`, `to`: a wash by world height | colour; metres, `from` may exceed `to` |
| `highlight` (if used) | `colour`, `strength`, `edge` (value of n·h), `soft` | strength 0 to 1 |
| `rim` (if used) | `colour`, `strength`, `edge` (value of 1 - n·v), `soft` | strength, edge 0 to 1 |
| `base_picture` | true: the lit colour is the picture the `.glb` holds as this material's `emissiveTexture` | true or false |
| `cast_shadows` | true: other objects shade it in Blender | true or false |
| `not_carried` | what this material has that the file leaves out: `band`, `paint`, `brush`, `hatch`, `dots` | list |

An `ink` material has `colour` only. Widths belong to objects, so they are in `outlines`, one entry per outlined node. One ink material is shared by objects with different widths.

| `outlines[]` field | Meaning | Range |
|---|---|---|
| `node` | node name in the `.glb` | not empty |
| `colour` | line colour | colour |
| `width_m` | width in the world, as Blender renders it | over 0 |
| `width_px` | that width in `picture`, from the scene camera, at the object's origin; `null` without a camera | over 0 |
| `in_mesh` | true: the `.glb` holds the shell (`toon.ink_mesh`). Draw it flat, hide back faces. False: the outline was a modifier and is not in the file. The engine draws it | true or false |

## How a surface is shaded (the contract)

All in linear light. n is the normal from the `.glb`, L is `towards`, v points to the eye, h = normalise(L + v). S(x; e, s) is smoothstep from e - s/2 to e + s/2.

1. lit = n·L
2. colour = mix(shadow, base, S(lit; at, soft))
3. deep: colour = mix(deep.colour, colour, S(lit; deep.at, soft))
4. fade: colour = mix(colour, fade.colour, smoothstep of world height from `from` to `to`)
5. highlight: colour = mix(colour, highlight.colour, strength × S(n·h; edge, soft))
6. rim: colour = mix(colour, rim.colour, strength × S(1 - n·v; edge, soft) × S(lit; 0, 0.2))

With `base_picture`: the lit colour is the picture. The shaded colour is picture × k, with k = min(1, shadow / base) per channel, in linear light.

## Finding the entry for a material

Names in a `.glb` can be changed or doubled by other tools. Order cannot be relied on: one scene gave the materials in a different order from Blender 5.0.1 than from 5.3.1. So the file never uses index numbers of materials.

1. Take the entry with the material's name, if exactly one material in the `.glb` has that name.
2. Else take the entry whose `parts` holds the node name and primitive number that use the material.
3. Else the file does not match: the validator says so (must fix).

Every material that a mesh in the `.glb` uses must resolve to one entry. Two materials with equal settings have two names and two entries. One material on two objects, or on linked copies, has one entry with several parts. In a probe the exporter merged neither case away, and kept the name `pic / ü 猫` unchanged.

## Not carried

The top of the file lists it in `not_carried`: the hair band, the painted shade layer (`toon.paint`), brush, hatching and halftone, tapered lines and vertex-group line widths, crease lines (`toon.creases`), shadows cast by other objects, sky and clouds as a background, the finish pass (`finish.apply`), anti-aliasing, and any animation of a value.

## Filled example

Values are made up to show the shape.

```json
{
  "format": "blender-art-skills/look",
  "version": "1.0",
  "for": "fish.glb",
  "view": {"transform": "Standard", "look": "None", "exposure": 0, "gamma": 1},
  "picture": {"width": 1200, "height": 1500},
  "lights": {"toon light": {"towards": [-0.5774, 0.5774, 0.5774]}},
  "materials": [
    {"name": "skin", "kind": "toon", "parts": [{"node": "Fish", "primitive": 0}],
     "base": "#ffe0cc", "shadow": "#f0a9a3", "at": 0.02, "soft": 0.012, "light": "toon light",
     "rim": {"colour": "#fff4dc", "strength": 0.5, "edge": 0.7, "soft": 0.03},
     "base_picture": false, "cast_shadows": false, "not_carried": []},
    {"name": "ink #3a2a35", "kind": "ink", "colour": "#3a2a35", "parts": [{"node": "Fish", "primitive": 1}]}
  ],
  "outlines": [{"node": "Fish", "colour": "#3a2a35", "width_m": 0.012, "width_px": 6.25, "in_mesh": true}],
  "not_carried": ["hair band", "painted shade", "brush, hatching, halftone", "tapered lines", "crease lines", "cast shadows", "sky", "finish", "animated values"]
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
| `fade`, `base_picture` k | none; `shadeMultiplyTexture` can hold the shaded picture | custom | not known |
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
- Outline widths, measured in headless Chromium on a sphere: `screenCoordinates` 0.02 drew 10 px at H = 1000 and 16 px at H = 1600. `worldCoordinates` 0.02 drew 10 px on a 1 m ball that was 470 px wide.

**The MToon specification text was not read.** vrm.dev is blocked in this session, and the text lives in a repository outside this task. The types carry the field names but no ranges or meanings. Where the specification and three-vrm differ, this table follows three-vrm.

**three.js.** From the npm package `three` 0.188.0.

- `src/materials/MeshToonMaterial.js`: `color`, `gradientMap` ("represents non-color data", nearest filter).
- `src/renderers/shaders/ShaderChunk/gradientmap_pars_fragment.glsl.js`: the step is read at `dotNL * 0.5 + 0.5`, red channel only.
- `src/nodes/functions/BSDF/BRDF_Lambert.js`: colour × 1/π.
- `examples/jsm/effects/OutlineEffect.js`: per material `thickness`, `color`; WebGL only. Measured: 0.02 drew 10 px at the top of the ball at H = 1000 and 16 px at H = 1600. The sides follow the width W instead, so a picture that is not square gets two widths.
- `src/nodes/display/ToonOutlinePassNode.js` (WebGPU): same formula in the code, not measured. It outlines toon materials only.

**raea.** Only from [raea_technical_capabilities.md](../Raea%20engine%20fit%20for%20Blender%20skills/raea_technical_capabilities.md): `<ToonMaterial base_color steps shadow_color rim highlight outline>`, outline width in pixels, and the tone mapping caveat. raea was not run.

**Blender.** Measured with the `bpy` module on 5.0.1 and 5.3.1. A kit toon material arrives as a white glow. With `picture=` the picture arrives as `emissiveTexture`. An `ink_mesh` shell is a second primitive with the ink material. An `ink()` modifier is not in the file.

No engine was run against a Blender render for this note. Step 4 of the build compares a rebuild from the file with the original render.

## Choices for the review

1. **`kind: file` and `kind: unread`.** Every material gets an entry, also PBR and flat ones, so that "nothing is missing" can be checked.
2. **Names plus parts, no tag inside the `.glb`.** The export stays as it is. A tool that renames both the material and its node breaks the link, and the validator says so.
3. **`deep` and `fade` are carried**, although the issue does not list them. Leaving them out would change the look.
4. **The shading formula is part of the file's meaning.** Without it `at` and `soft` are just numbers.
5. **How it is shared.** The writer and the reader go in `look.py` (source in blender-cel-shading, a copy in blender-character-animation, as `leaving.py` is). The reader is plain Python. `toon.toon` gets names on its nodes so that a value edited by hand is read and a rewired material is reported as `unread`.
