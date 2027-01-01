# Export and hand-over: what each target reads and what Blender's exporters drop

Research note for issue 48 (the gate). The levels-of-detail line of that issue belongs to issue 57 now and is not covered here.

**How to read it.** **T50 / T53**: tested here with the `bpy` module 5.0.1 / 5.3.1, by writing a file and reading it back. **P**: read in a published package of the program (its source or its own table), not run. **R**: recorded by others, not tested here; the source is linked. **H**: a house choice, not a fact. The probes that produced the T rows are beside this note (`probe_*.py`). Godot's and Epic's own documents and downloads are refused by this session's network, so the rows about Unity and Unreal are R and thin, and nothing was run in Unreal, Unity, Maya or Bevy. Godot 4.6 runs in CI only.

## 1. Axes and units

| File | What Blender writes | How known |
|---|---|---|
| glTF | Y up, metres. A point at Blender (x, y, z) is written (x, z, -y). | T50 T53 |
| glTF | The scene's *Unit Scale* is ignored: at 0.01 the file is byte for byte the same in nodes and bounds. A scene modelled "in centimetres" with that setting arrives 100 times too big. | T50 T53 |
| glTF | Object scale is not applied: it is written on the node (`scale [1, 3, 2]`) and the vertices keep their own size. A negative scale is written as `[-1,-1,-1]` plus a turn. | T50 T53 |
| FBX, default | Y up; the file counts in centimetres and every mesh, light, camera and empty carries scale 100 and a -90 degree turn about X. | T50 T53 |
| FBX, "FBX Units Scale" | Counts in metres (`UnitScaleFactor` 100), no scale on any node; the -90 turn stays. | T50 T53 |
| FBX, plus "Apply Transform" (`bake_space_transform`) | No turn on meshes and empties either; cameras keep theirs. Blender's manual calls the option experimental (R); it was not opened in Unity. | T50 T53 |
| USD, default | **Z up**, `metersPerUnit` 1. | T50 T53 |
| USD, `convert_orientation` and centimetres | Y up, `metersPerUnit` 0.01. | T50 T53 |
| Unity | 1 unit is 1 m; "Convert Units" takes the file's scale, "Bake Axis Conversion" bakes the turn into the data instead of the root's transform. | R ([Unity manual 6000.4](https://docs.unity3d.com/6000.4/Documentation/Manual/FBXImporter-Model.html)) |
| Unreal | Counts in centimetres, Z up. Collision meshes are told by name (`UCX_`, `UBX_`, `USP_`). | R ([FBX static mesh pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine); seen through a search, the page itself was not opened) |

## 2. What survives, and what is dropped without an error

All glTF rows are T50 and T53 unless marked.

| In Blender | In the file |
|---|---|
| Principled with plain values | Kept: base colour, metallic, roughness, emission (with `KHR_materials_emissive_strength`), alpha (`BLEND`), coat, transmission, sheen, anisotropy, IOR. Subsurface is gone. |
| Procedural nodes on base colour or roughness | **The value is gone**: the material has no `baseColorFactor` (so it is white) or no `roughnessFactor` (so it is 1). No error. |
| A picture through Hue/Saturation | The picture arrives, the change does not. |
| Modifiers | Not applied unless `export_apply`. |
| `export_apply` | Applies the **viewport** subdivision level (view 1, render 2 gave 48 triangles, not 192), and **drops every shape key**. |
| Objects hidden with the eye, from the viewport or from the render | **All exported** by default. `use_visible` still exports the render-hidden one; `use_renderable` still exports the eye-hidden ones. Neither alone is "what you see". |
| Collection instances (empties) | Kept as nodes that share one mesh. |
| Geometry-nodes instances (a scatter) | **Lost** by default. `export_gn_mesh` writes them as nodes; with `export_gpu_instances` as well, as `EXT_mesh_gpu_instancing`. |
| Linked duplicates | One mesh, shared. With `export_apply` and a modifier each gets a mesh of its own. |
| Sun 1 W/m2 | 683 lux (`SPEC`, the default), 1 (`COMPAT`, `RAW`). |
| Point or spot 100 W | 5,435 candela (`SPEC`: W x 683 / 4 pi), 7.96 (`COMPAT`), 100 (`RAW`). |
| Light exposure and colour temperature | Both are honoured. A temperature colour goes above 1 (2000 K: red 2.52), which glTF does not allow for a light colour. |
| Area light, world lighting | **Dropped.** The area light only logs a warning. |
| Lights and cameras at all | Only with `export_lights` / `export_cameras`. With lights the file **requires** `KHR_lights_punctual` in 5.0 and 5.3 as tested. |
| Object animation | Kept. Material and light animation: 5.0 drops both; 5.3 writes them with `export_pointer_animation` as `KHR_animation_pointer`. |
| A constraint that copies another object's motion | The follower gets no clip. |
| Curves with a bevel, text | Become meshes. Metaballs: no mesh. |
| Custom properties | Only with `export_extras` (as node `extras`). |
| Draco | 5.0 writes it, and the file **requires** the extension. In the 5.3.1 `bpy` package the library bridge is missing: the exporter logs an error and writes an **uncompressed** file, and reports success. The same for meshopt and KTX2 there. A full Blender was not tried. |
| WebP pictures | `EXT_texture_webp`, required. |

FBX (T50 T53 unless marked):

| In Blender | In the file |
|---|---|
| Principled plain values | Colour and roughness (as an old "shininess"). No metallic, coat, transmission in any way another program is sure to read. |
| Procedural nodes | The socket's unused value (0.8 grey). |
| Pictures | A file path, or the bytes with `path_mode='COPY', embed_textures=True`. A generated picture that was never saved is not embedded (0 bytes). |
| Lights | Written, area lights too. Intensity is the Blender energy times 100. |
| Modifiers | Applied, at the viewport level. |
| Geometry hidden in viewport or render | Exported. |
| Reading the file back in Blender | **5.0.1 cannot import an FBX that holds a light** (`'CyclesLightSettings' object has no attribute 'cast_shadow'`). 5.3.1 can, and an area light comes back as a point light. |

USD (T50 T53):

| In Blender | In the file |
|---|---|
| Principled | `UsdPreviewSurface`. Procedural nodes are not carried. |
| Lights | All four, area as `RectLight`, spot as `SphereLight` with shaping. Intensities differ from Blender's numbers: point 100 W is 31.8, sun 2 is 0.5, normalised. The world is a `DomeLight` with a picture beside the file. |
| Modifiers | Applied, except Subdivision, which is written as the cage with `catmullClark`. |
| Hidden | Hidden from render: left out (evaluation mode *Render*). Hidden with the eye: kept. |

## 3. What the engines read

| Reader | Reads | Does not | How known |
|---|---|---|---|
| three.js 0.188 `GLTFLoader` | Draco, meshopt and KTX2 **when the application hands it the decoder**; GPU instancing, WebP, punctual lights, animation pointer, unlit, most material extensions. | Without the decoder a compressed file fails to load. | P (`GLTFLoader.js` of the npm package) |
| Bevy (`bevy_gltf` 0.20.1) | Punctual lights, unlit, emissive strength, clearcoat, transmission, volume, IOR, specular, anisotropy, texture transform on the base colour only. | **Draco, meshopt, WebP, KTX2 syntax, GPU instancing, mesh quantization**, sheen, iridescence, animation pointer. | P (the support table in the crate's own documentation; not run) |
| Godot 4 | Units in candela and lux, converted to its own (R, [GLTFLight](https://docs.godotengine.org/en/stable/classes/class_gltflight.html)). Draco is refused without an add-on (R, [forum](https://forum.godotengine.org/t/compression-version-of-glb-gltf-is-not-working/94486)). Skins, clips, shape keys, unlit: measured in CI (`tests/test_viewers.py`). | Meshopt: not settled. | R and CI |
| Unity (built-in FBX), Unreal | FBX. glTF needs Unity's glTFast package or Unreal's importer. | Not checked. | R |

So **compression is off in every preset**. It is asked for by name, the file is read back to see that it really is compressed, and every required extension is named against what the target reads.

## 4. What must be baked

- Every material built from procedural nodes, for every format (section 2). `uv_bake.bake_set` does it; `material_check.material_notes(mat, export=True)` finds them before the export.
- A picture that is box-projected or placed by object coordinates.
- A change between a picture and the shader (hue, ramp, mix): it is silently left out.
- Not cel materials: a bake would paint one moment of the light into them (`leaving.note`). They go to `blender-cel-shading`.

## 5. Budgets

No number below is a rule of any program. They are defaults a check warns at, and each can be changed.

| Target | Triangles | Picture size | File | Where from |
|---|---|---|---|---|
| web, a single prop | 100,000 | 2048 | 10 MB | Apple's old advice for AR Quick Look, 100,000 triangles and 2048 pictures (R, [forum](https://developer.apple.com/forums/thread/751764)); 10 MB is the weakest kind here: a 3D generator's marketing blog (R, [guide](https://www.tripo3d.ai/blog/explore/usdz-requirements-for-ios-quick-look-previews)) |
| a scene, web | 300,000 | 2048 | 30 MB | H, from unchecked third-party advice for headset browsers of 200,000 to 300,000 visible (R, the weakest kind here) |
| engine, a single prop | 100,000 | 4096 | 50 MB | H |
| engine, a scene | 1,500,000 | 4096 | 200 MB | Meta: about 1 to 2 million triangles and 500 to 1,000 draw calls a frame on a headset, "starting points" (R, [WebXR workflow](https://developers.meta.com/horizon/documentation/web/webxr-perf-workflow/), seen through a search) |

The Khronos 3D Commerce guidelines publish per-target budgets; their table could not be read from here and no number is taken from them.

## 6. What this means for the skill

1. **Export what the render shows**: work on stand-ins made from the evaluated scene, so that modifiers use their render level, instances and scatters are real nodes that share meshes, hidden things stay out, and the file is the same for all three formats. Nothing of the person's scene is changed, also when the export fails.
2. **Apply scale** into the mesh; keep a uniform scale on the node only where many instances share one mesh.
3. **Bake or say so.** Never write a white material without naming it.
4. **Lights**: keep what the format can hold, convert an area light to a wide spot and say it, name what is dropped (world, what cannot be converted), scale a light colour back under 1.
5. **Read the written file** and report from it, not from the scene: size in metres, materials white or without pictures, missing clips, required extensions against the target, lights, scale on nodes, compression asked for and not written, budgets.
6. Characters stay with `motion.export_gltf` and `motion.export_fbx`.
