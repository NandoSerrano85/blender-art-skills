# Every row that was measured

Written by `tools/compare.py` on 1 January 2027, Blender 5.3.1. "-" is a picture the file does not have, or a check left out on a mesh of over a million faces.

The teapot and the chest were built with the code of this commit; the penguin's column is the accepted file, built at commit 20a6f0c. All three were built twice and the files are the same byte for byte. (The first chest was not: the walls of its base moulding crossed, and QuadriFlow gave it a few faces more or less each time. The base now brings its own grid.)

## Teapot

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 25,402 | 1,880,478 | 40,000 | 291,883 |
| quads (in the file, or that its triangles pair up to) | 96% | 43% | 54% | 31% |
| separate objects | 9 | 1 | 1 | 1 |
| loose pieces | 9 | 1 | 1 | 45 |
| materials | 2 | 1 | 1 | 1 |
| open edges | 0.5% | 0.0% | 0.0% | 1.2% |
| faces that pass through their own skin | 0 | - | 0 | 247 |
| points without four edges | 3% | 63% | 49% | 71% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 58% | 73% | 86% | 63% |
| pixels of colour per size | 795 | 741 | 653 | 577 |
| spread of roughness | 0.04 | - | 0.44 | 0.02 |
| light in the colour, whole model: bright side to dark side | 1.00 | 20.08 | 1.19 | 1.48 |
| how much of the brightness that light explains | 0% | 16% | 5% | 1% |
| bones | 0 | 0 | 0 | 0 |

## Chest

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 44,040 | 1,922,672 | 40,000 | 289,182 |
| quads (in the file, or that its triangles pair up to) | 82% | 39% | 30% | 28% |
| separate objects | 29 | 1 | 1 | 1 |
| loose pieces | 161 | 1 | 1 | 197 |
| materials | 8 | 1 | 1 | 1 |
| open edges | 1.4% | 0.0% | 0.0% | 0.4% |
| faces that pass through their own skin | 0 | - | 0 | 123 |
| points without four edges | 18% | 65% | 72% | 72% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 47% | 72% | 68% | 62% |
| pixels of colour per size | 432 | 455 | 430 | 421 |
| spread of roughness | 0.47 | - | 0.35 | 0.02 |
| light in the colour, whole model: bright side to dark side | 1.36 | 1.19 | 1.29 | 1.14 |
| how much of the brightness that light explains | 9% | 2% | 2% | 2% |
| bones | 0 | 0 | 0 | 0 |

## Penguin

| | Ours | Meshy-7 | Hunyuan3D-2.1 | TRELLIS.2-4B |
|---|---|---|---|---|
| triangles | 49,090 | 1,944,830 | 40,000 | 297,397 |
| quads (in the file, or that its triangles pair up to) | 74% | 41% | 48% | 53% |
| separate objects | 23 | 1 | 1 | 1 |
| loose pieces | 283 | 1 | 1 | 1 |
| materials | 14 | 1 | 1 | 1 |
| open edges | 2.1% | 0.0% | 0.0% | 0.0% |
| faces that pass through their own skin | 0 | - | 0 | 0 |
| points without four edges | 28% | 63% | 59% | 55% |
| pictures | color, normal, roughness, metallic, ao | color | color, roughness, metallic | color, roughness, metallic |
| colour picture | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 | 2048 x 2048 |
| UVs claimed twice | 0.0% | 0.0% | 0.0% | 0.0% |
| picture used | 29% | 66% | 59% | 91% |
| pixels of colour per size | 667 | 664 | 700 | 1,375 |
| spread of roughness | 0.16 | - | 0.02 | 0.17 |
| light in the colour, whole model: bright side to dark side | 1.07 | 1.07 | 1.60 | 1.01 |
| how much of the brightness that light explains | 1% | 0% | 3% | 0% |
| bones | 0 | 0 | 0 | 0 |
