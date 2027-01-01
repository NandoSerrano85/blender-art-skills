# The look file: what was decided

Gate note for issue 39. The fields, the formula, the engine table and what is not carried are in [look-file.md](../../skills/blender-cel-shading/references/look-file.md), which is the text to go by. This note keeps the decisions behind it. The full first note is in this file's history.

## Settled after the review

1. Every material gets an entry, also PBR and flat ones, so that "nothing is missing" can be checked.
2. Names plus parts, no tag inside the `.glb`. A tool that renames both the material and its node breaks the link, and the validator says so.
3. `deep` and `fade` are carried, although the issue does not list them. Leaving them out would change the look.
4. The shading formula is part of the file's meaning.
5. The writer and the reader go in `look.py` (source in blender-cel-shading, a copy in blender-character-animation, as `leaving.py` is). The reader is plain Python. `toon.toon` does not need to change.

## Which settings are harmless (round 2 of the code review)

A script changed every number, switch and choice of the things in `FINE` (`look.py`), one at a time, on a scene with a full toon ball, a cast edge, a picture and a modifier's line, and rendered each change at 80 × 60 with one sample (Blender 5.0.1 and 5.3.1). A setting whose changes moved no pixel by more than 8 of 255 is in `FINE`, with those the writer reads itself. Switches that only open other settings (motion blur, Freestyle, simplify, stamp) are left out of it. The limit of the method: one scene, and one setting at a time. A setting that only matters together with another is caught if the other one is reported.

## What stands behind the engine table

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

**A first drawing outside Blender** is in look-file.md, "How close a rebuild comes". It is a shader written from the formula, not one of the engine controls in the table: MToon, `MeshToonMaterial` and raea were not run against a Blender render.
