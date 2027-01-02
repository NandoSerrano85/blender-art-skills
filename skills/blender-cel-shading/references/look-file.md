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

Export first, then write the look file: the entries are those of the file's materials. Write it again after any change to a material, a light, an outline or the camera. A look file at that path is written over; any other file there is left alone and the writer stops. `a.glb` and `a.gltf` in one folder would share `a.look.json`. When `export_gltf` cannot write the file it says so, and says that an older one beside the `.glb` now describes another look.

## The file

It is UTF-8 JSON. The writer reads every value from the material nodes, modifiers and meshes, not from the arguments of `toon.toon`.

**Version.** `"format": "blender-art-skills/look"`, `"version": "1.0"`, or `"1.1"` when a material uses a normal map or an aimed rim. A reader refuses another first number. Within 1.x, fields are only added, and so are words of `not_carried` and values of `kind`: a reader skips what it does not know. The validator reports an unknown word as a note in a file of a later 1.x, and as a must fix in a 1.0 file.

## Units, axes, colour

- Lengths are metres. Directions and heights use glTF axes (+Y up). Blender (x, y, z) is written (x, z, -y).
- Colours are `#rrggbb`, sRGB, rounded to the nearest of 256 steps. A colour outside 0 to 1 (a linear tuple, a hand edit) is not clipped: the entry is `unread` and `why` gives the value. **Turn colours into linear light before any mixing.** The picture is written back as sRGB with no tone mapping.
- Node colours are in Blender's working space. The writer accepts `Linear Rec.709` (the default on 5.0.1 and 5.3.1) and refuses another.
- The writer records the view transform, look, exposure, gamma, working space, display, and whether curves or white balance are on. Colours are true under `Standard`, `None`, 0, 1, `sRGB`, both off. The validator reports anything else.
- Values are those of the current frame. Animation of a value is not carried: `animation` is listed when an action, an NLA strip or a driver moves a material, a light, its cast sun or an outline's thickness. A light that turns with its parent or bone is carried by `follows`, and the lights are read at the scene's first frame, the one the exported clips start at.

## How the values are read

The writer follows the wiring from the active output, as `leaving.py` does. Node names are not used, so a material from an older `.blend` reads the same when its wiring is the kit's.

**A material made with `normal_map=` or `rim_from=` is `toon` with its known fields, and names what is left out** in its `not_carried`: `normal_map` (with `normal_map`: `{"picture", "mask"}`, the names of the pictures) and `aimed_rim` (with `aimed_rim`: `{"colour", "towards"}`, the direction in glTF axes, or `null` when an empty gives it). An engine that draws only the fields shows it without the folds and without that rim.

**A material of `face_map.toon`** is `toon` with its known fields and `face_map`: `{"picture", "texcoord", "size", "noon", "node", "left", "forward"}`, and `bone` and `skeleton` when `node` is a bone. The picture is a PNG written beside the look file, each 16-bit value split into red and green; `left` and `forward` are the head's axes in the coordinates of `node` (world axes when `node` is null). A reader that does not draw it shades the face by its normals. The shader is in `face-map.md`.

**Every constant that reaches the output is either a field or must equal the kit's fixed value. Otherwise the entry is `unread`, and `why` names the node and the value.** The same goes for wiring the kit does not make: a muted node or link, a wired volume or displacement, a Material Output for Eevee that is not the active one, a picture read through another socket than its colour; a tiled (UDIM) picture or a film; `Clip` with UVs outside the square; and a picture that is less than opaque where a face uses it (Blender darkens the colour there, unless its alpha is `Channel Packed` or `None`).

## What the writer does not understand

The writer reads the settings listed on this page. Every other setting of the view, the view layer, the renderer, the toon materials, their pictures and the cast sun is held against its default. One that differs, and that was not measured to leave the picture unchanged, is written into `findings` in plain words, and the validator reports it. The same goes for a modifier that changes what Blender draws (form or normals) and that the `.glb` is not seen to hold, and for an outlined object of the `.glb` that was not among the objects given. **So an unknown case is a warning, not a value that is wrong without a word.** A warning can be false: check the picture. How the list of harmless settings was measured is in the research note.

## Fields

Top level. All are required unless marked "if".

| Field | Meaning | Range |
|---|---|---|
| `format`, `version` | see above | |
| `for` | file name of the `.glb` the file was written for, or `null` if none was read. A file of another name is reported | text or `null` |
| `view` | `transform`, `look`, `display`, `working_space` (strings), `exposure`, `gamma` (numbers), `curves`, `white_balance` (true or false) | as read from the scene |
| `picture` | `width`, `height`: pixels of the rendered picture, the resolution percentage included | whole, over 0 |
| `lights.<name>` | the key is the light's name; two lights of one name (one linked from another file) get keys of their own | |
| `lights.<name>.towards` | unit vector from the surface to the light | length 1 ± 0.001 |
| `lights.<name>.follows` | `null`: `towards` is in world axes. Else the path of the node the light turns with: `towards` is in that node's axes, and L = node world rotation × `towards`. Only written when a `.glb` was read | path or `null` |
| `materials` | list, below | |
| `outlines` | list, below | |
| `not_carried` | what **this scene** has that the file leaves out, from the closed list below | list |
| `findings` | what the writer did not understand, above; one sentence each | list of text, mostly empty |

A **node path** is a list of node names from a root, such as `["rig", "Fish"]`. A node name alone is not unique in a `.glb`.

Every material entry has `name`, `kind` and `parts`.

| Field | Meaning | Range |
|---|---|---|
| `name` | the material's name in the `.glb`. With no `.glb`, its name in Blender | not empty |
| `kind` | `toon`, `ink`, `file` (not drawn by the look file: use the `.glb`'s own material, and see `why`) or `unread` | |
| `parts` | `[{"node": path, "primitive": 0}]`: where the `.glb` uses it. Empty when no `.glb` was read | |
| `why` | `unread` only: why the writer cannot describe it | text, not empty |
| `strength` | `file`, if not 1: strength of a flat colour, which no `.glb` holds | 0 or more |
| `why` | `file`, if the `.glb` does not hold the look: procedural nodes, a wired strength, a flat colour over 1, or nodes that arrive plain white | text, not empty |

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
| `lift` (if used) | `colour`, `edge` (value of n·v), `soft`: lighter shade where it faces the viewer (`toon(lift=)`, only when asked). Added after 1.1; a reader that skips it draws that shade one tone flat | colour; -1 to 1; over 0, to 2 |
| `deep` (if used) | `colour`, `at`, `soft` of the third tone | colour; -1 to 1; over 0, to 2 |
| `fade` (if used) | `colour`, `from`, `to`: a wash by world height | colour; metres; `from` is not `to` |
| `highlight` (if used) | `colour`, `strength`, `edge` (value of n·h), `soft` | strength 0 to 1; edge -1 to 1; soft over 0, to 2 |
| `rim` (if used) | `colour`, `strength`, `edge` (value of 1 - n·v), `soft` | strength, edge 0 to 1; soft over 0, to 2 |

`cast` is worked out from the material's second step and the sun of that light: `at` = step centre × π / sun energy, `soft` = step width × π / sun energy. With the kit's sun (energy 100) that is 0.0628 and 0.0251, whatever `at` says. A ball alone with `cast=True` matched this within 0.01 % of its pixels. The sun's energy is taken with its colour, exposure and Diffuse factor. The writer needs exactly one sun that lights surfaces (rendered, Diffuse ray visibility on; one in an instanced collection counts), facing along the light, with angle 0, no light linking and no clamp on direct light. Eevee's direct light intensity is counted. With none, Blender draws the surface all in shadow; otherwise the edge is not one number. All are `unread`.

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

An outline that is there and cannot be described (an ink material that is not the kit's, a shell that cannot be measured) is listed as `{"node": …, "why": …}` with no other field. All other entries carry every field below except `width_blender_m`.

| `outlines[]` field | Meaning | Range |
|---|---|---|
| `node` | node path in the `.glb` (object names when none was read) | not empty |
| `colour` | line colour | colour |
| `in_mesh` | true: the `.glb` holds the shell (`toon.ink_mesh`, or an export with Apply Modifiers). Draw it flat, hide back faces. False: the outline was a modifier and is not in the file | true or false |
| `width_m` | width of the line in metres, in the world: how far the shell stands from the skin, or the part of the modifier's thickness that grows outward, times the scale of the object or of the node that draws it. With two outline modifiers, the wider. Where a later modifier or a setting of the Solidify (even offset, another mode, a clamp) reshapes the line, it is measured on what Blender draws. This is the width that counts | over 0 |
| `width_blender_m` | only with `in_mesh: true`, where Blender's render differs from the shell in the file | over 0 |
| `width_px` | the same width in pixels of the rendered picture, at the object's origin: a hint for that one picture. `null` without a camera or behind it | over 0, or `null` |
| `not_carried` | `tapered_lines`, `uneven_scale` (then `width_m` is the mean) | list |
| `by_material` | only for an `in_mesh: false` line whose colour differs between the node's materials (`ink(tint=True)`): material name to line colour. `colour` is then the first of them | colours |

For `in_mesh: false`, draw the line by pushing each point along a smooth normal and showing back faces only. A `.glb` has one point for each side of a hard edge, so join the normals of the points at one place first, or the line tears on a cube. `width_m` is in the world as the scene stood: an engine that scales the character scales the line with it.

## How a surface is shaded (the contract)

All in linear light. n is the interpolated normal from the `.glb`, normalised, and **negated on a back face of a double-sided material**. L is the light direction, v points to the eye, h = normalise(L + v). S(x; e, s) is smoothstep from e - s/2 to e + s/2.

1. lit = n·L
2. tone = S(lit; at, soft). With `cast`: tone = min(tone, S(lit; cast.at, cast.soft)). colour = mix(shadow, base, tone)
3. lift: colour = mix(colour, lift.colour, S(n·v; lift.edge, lift.soft) × (1 - tone)), n being the normal the tones read
4. deep: colour = mix(deep.colour, colour, S(lit; deep.at, deep.soft))
5. fade: u = clamp((y - from) / (to - from), 0, 1), where y is world height; colour = mix(colour, fade.colour, u² (3 - 2u))
6. highlight: colour = mix(colour, highlight.colour, strength × S(n·h; edge, soft))
7. rim: colour = mix(colour, rim.colour, strength × S(1 - n·v; edge, soft) × S(lit; 0, 0.2))

With a picture: base is the picture, shadow is picture × `shade_multiply`. Read it with the UV set and wrap mode that the `.glb` gives its `emissiveTexture` (`texCoord`, sampler). With an orthographic camera, v is the view direction, the same everywhere.

The file describes colour, not shape. A modifier other than Armature (Subdivision, Bevel) is not in the exported mesh unless the export applies it, and such a form looks unlike the render whatever the look file says. The same holds for a modifier that only turns normals (Normal Edit, smoothing by angle): every shadow edge moves. Both are named in `findings`.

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
| must | not this format or another first version number; a required field missing or of the wrong type; a number not finite or out of range; a colour that is not `#rrggbb`; `light` that is not in `lights`; `towards` not of length 1; two entries of one name; two outlines for one node |
| must | with the `.glb`: a used material without exactly one entry; `in_mesh: true` with no ink primitive on that node; `base_picture` with no `emissiveTexture`; an outline or `follows` node that is not there or is there twice |
| should | an `unread` entry, or a `why` on a file entry or an outline; a view other than the one above; a part list that disagrees with the name; a mesh primitive with no material (the engine's default is used); an outline colour that differs from its ink entry; a `.glb` of another name than `for`; an ink shell with no outline, or with `in_mesh: false`; an entry for a material the `.glb` does not use |
| note | each `not_carried` item |

## Not carried

A closed list. The file names only what the scene has: `band`, `paint`, `brush`, `hatch`, `dots`, `tapered_lines` (the line's width varies over the object), `uneven_scale`, `creases` (only when the lines are not in the `.glb`: a whole-scene export writes them as meshes with `file` materials), `cast_by_others`, `world_light`, `other_lamps` (both move a `cast` edge), `sky`, `light_follows` (a light that turns with something the file cannot name: a parent without a `.glb`, a parent of another kind or with an uneven scale, or a constraint), `strength`, `animation`. Anti-aliasing and the finish pass (`finish.apply`) are never carried. Materials and outlines list their own items too.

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
| `soft` | `shadingToonyFactor` = 1 - `soft`/2. A straight ramp, not smoothstep | a ramp of 256 texels or more in `gradientMap` (nearest filter); grey only | not known |
| `deep` | none | custom, or a third grey step | `steps` adds bands; no colour for one is documented |
| `rim` | `parametricRimColorFactor`, `parametricRimLiftFactor` = 1 - `edge`, a high `parametricRimFresnelPowerFactor`. It adds light, also on the shadow side: not the same blend | custom | `rim` (units not known) |
| `highlight` | no control that follows the light | custom | `highlight` (units not known) |
| `base_picture`, `shade_multiply` | the picture as `baseColorTexture` and as `shadeMultiplyTexture`, `shadeColorFactor` = `shade_multiply` | custom | not known |
| `fade`, `cast` | none | custom | not known |
| light | one directional light | one directional light; intensity π returns the flat colour | not known |
| outline colour | `outlineColorFactor`, with `outlineLightingMixFactor` = 0 | `userData.outlineParameters.color`, linear | not known |
| `width_m` | `outlineWidthMode` `worldCoordinates`, factor = `width_m` | nothing to do with `in_mesh: true` (the shell is in the file); else custom | not known |
| `width_px` | `screenCoordinates`, factor = 2 × px / H | `OutlineEffect` thickness = 2 × px / H | `outline={{ width: px }}` |
| view transform | renderer without tone mapping | `NoToneMapping`, sRGB output (both defaults) | tone mapping shifts saturated colours |

Where each entry comes from, and what was not run, is in the research note. **The MToon specification text was not read**: the unit of `screenCoordinates` is given as three-vrm 3.7.0 draws it, and other implementations may draw twice as wide for the same number, so compare one picture.

## How close a rebuild comes

**In Blender.** A throwaway script (not in the repository) that shares no code with the writer rebuilt one scene of seven objects from the `.glb` and the look file alone: 0.23 % of the figure's pixels differed by more than 8 of 255 (Blender 5.0.1 and 5.3.1), on outlines rebuilt from `width_m`. The suite keeps smaller cases (`tests/look_rebuild.py`), which rebuild the materials inside the scene and read no `.glb`. Neither measures how an engine's own shader will look.

**In three.js.** A `ShaderMaterial` written from the formula (`tests/look_three.js`, three 0.188.0, headless Chromium with SwiftShader, no GPU) drew a scene from the `.glb`, the look file and the camera. These figures are from a throwaway scene of seven objects and cannot be repeated from the repository. Against its Blender 5.3.1 render, the share of the figure's pixels that differ by more than 8 of 255:

| | All pixels of the figures | Away from edges |
|---|---|---|
| each renderer with its own anti-aliasing | 6.9 % | 0.029 % |
| both sampled once at the pixel centre | 0.15 % | 0.000 % |

So the difference with anti-aliasing on lies at edges. `tests/test_viewers.py` keeps a scene of five objects, sampled once at each pixel centre in both: it limits the pixels away from edges, the pixels of the whole figure, and the number of pixels of each line, and checks that leaving out any one part breaks a limit.
