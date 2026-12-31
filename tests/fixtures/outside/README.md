# Model files that Blender did not write

`tests/test_intake.py` loads every file here. They are the answer to "all the fixtures were written by Blender's own exporters":
what another program writes differs in ways a Blender export never shows (a unit in the header, a scale on the object, text where
binary is expected, a path with a backslash, walls drawn twice back to back).

## From the Open Asset Import Library (assimp)

Copied unchanged, except for the three renamed FBX files, from `test/models` of assimp 5.4.3
(<https://github.com/assimp/assimp/tree/v5.4.3/test/models>). That folder is under assimp's 3-clause BSD licence, reproduced in
`LICENSE.assimp.txt` as the licence asks. The licence's exception for `test/models-nonbsd` does not apply: nothing here is from it.
"Written by" is what each file says about itself in its header.

| File here | In assimp | Written by | What it brings |
|---|---|---|---|
| `maya_phong_cube.fbx` | `FBX/phong_cube.fbx` | Maya 2017, FBX SDK 2017.0.1, binary 7.4 | Centimetres: a scale of 0.01 and a quarter turn on the object |
| `fbxsdk_box.fbx` | `FBX/box.fbx` | FBX SDK 2017.1, binary 7.4 | Every side cut off from the others |
| `max_pbr_text.fbx` | `FBX/maxPbrMaterial_metalRough.fbx` | 3ds Max, FBX SDK 2020.0.1, text 7.7 | A text FBX; six pictures named and never sent along |
| `spider.obj`, `spider.mtl`, four `.jpg` | `OBJ/` | MilkShape 3D | Centimetres, faces turned, slivers, pictures named `.\name.jpg`. `drkwood2.jpg` (204 KB) was left out on purpose: it is the missing picture |
| `regr01.obj`, `regr01.mtl` | `OBJ/` | Max2Obj 4.0 (3ds Max) | A house of parts that touch, walls drawn twice back to back, twelve materials with copies among them, centimetres |
| `concave_polygon.obj`, `.mtl` | `OBJ/` | LightWave 3D, OBJ Export 2.3 | Two concave polygons of 33 and 35 corners |
| `box_UTF16BE.obj` | `OBJ/` | not stated | Text saved two bytes a letter, which Blender reads as six faces without area |
| `points.ply` | `PLY/` | not stated | A point cloud: four points with colours and normals, no faces |
| `float-color.ply` | `PLY/` | VCGLIB (the library of MeshLab) | One triangle with colours as decimals |
| `3DSMaxExport.STL` | `STL/` | 3ds Max | A binary STL with edges that three faces share |

## Written for this repository, by libraries that are not Blender

`python tests/make_intake_outside.py` writes them (it needs `pip install usd-core trimesh`; CI does not, the files are kept).

| File | Written by | Faults put in on purpose |
|---|---|---|
| `pixar_shed.usda` | Pixar's USD library (`usd-core` 26.11) | Centimetres and y up, every face cut off, one wall wound the other way, a copied material, a picture that is not there, and a roof of one layer that is right as it is |
| `trimesh_bracket.ply` | trimesh 5.2.6 | Millimetres, every triangle cut off, one side wound the other way |

## What is still not here

No file from Houdini, SketchUp, ZBrush, Cinema 4D, a scanner's own software or an AI model generator; no binary USD and no `.usdz`
package; no Alembic from anything but Blender (`../intake_tank.abc`); no FBX with a rig or animation from Maya or 3ds Max; no name
in a broken encoding. Each of those can carry something no rule in `intake.py` looks for.
