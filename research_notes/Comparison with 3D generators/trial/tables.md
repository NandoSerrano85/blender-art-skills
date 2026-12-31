# Every row that was measured

Written by `tools/compare.py` on 31 December 2026, Blender 5.3.1. "-" is a picture the file does not have, or a check left out on a mesh of over a million faces.

Ours were built with the code of this commit. The teapot and the penguin come out the same every time. The chest does not: the walls of its base moulding cross, and Blender's voxel remesh and QuadriFlow give that part a few faces more or less, which moves the whole unwrap. In four builds it had 37,656 to 37,660 triangles, 7 or 8 faces through their own skin, light between 1.15 and 1.22, and 2 to 7% explained by it.

## Teapot

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 21,878 | 1,880,478 | 40,000 | 291,883 |
| quads (in the file, or that its triangles pair up to) | 96% | 43% | 54% | 31% |
| separate objects | 9 | 1 | 1 | 1 |
| loose pieces | 9 | 1 | 1 | 45 |
| materials | 2 | 1 | 1 | 1 |
| open edges | 0.6% | 0.0% | 0.0% | 1.2% |
| faces that pass through their own skin | 0 | - | 0 | 254 |
| points without four edges | 3% | 63% | 49% | 71% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 57% | 73% | 86% | 63% |
| pixels of colour per size | 790 | 741 | 653 | 577 |
| spread of roughness | 0.04 | - | 0.44 | 0.02 |
| light in the colour, whole model: bright side to dark side | 1.00 | 20.08 | 1.19 | 1.48 |
| how much of the brightness that light explains | 0% | 16% | 5% | 1% |
| bones | 0 | 0 | 0 | 0 |

## Chest

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 37,656 | 1,922,672 | 40,000 | 289,182 |
| quads (in the file, or that its triangles pair up to) | 84% | 39% | 30% | 28% |
| separate objects | 24 | 1 | 1 | 1 |
| loose pieces | 131 | 1 | 1 | 197 |
| materials | 5 | 1 | 1 | 1 |
| open edges | 1.3% | 0.0% | 0.0% | 0.4% |
| faces that pass through their own skin | 7 | - | 0 | 146 |
| points without four edges | 12% | 65% | 72% | 72% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 52% | 72% | 68% | 62% |
| pixels of colour per size | 406 | 455 | 430 | 421 |
| spread of roughness | 0.58 | - | 0.35 | 0.02 |
| light in the colour, whole model: bright side to dark side | 1.22 | 1.19 | 1.29 | 1.14 |
| how much of the brightness that light explains | 7% | 2% | 2% | 2% |
| bones | 0 | 0 | 0 | 0 |

## Penguin

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 44,438 | 1,944,830 | 40,000 | 297,397 |
| quads (in the file, or that its triangles pair up to) | 92% | 41% | 48% | 53% |
| separate objects | 25 | 1 | 1 | 1 |
| loose pieces | 25 | 1 | 1 | 1 |
| materials | 14 | 1 | 1 | 1 |
| open edges | 1.1% | 0.0% | 0.0% | 0.0% |
| faces that pass through their own skin | 0 | - | 0 | 0 |
| points without four edges | 4% | 63% | 59% | 55% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 51% | 66% | 59% | 91% |
| pixels of colour per size | 1,001 | 664 | 700 | 1,375 |
| spread of roughness | 0.19 | - | 0.02 | 0.17 |
| light in the colour, whole model: bright side to dark side | 1.46 | 1.07 | 1.60 | 1.01 |
| how much of the brightness that light explains | 4% | 0% | 3% | 0% |
| bones | 0 | 0 | 0 | 0 |
