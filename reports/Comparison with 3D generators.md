# Level on props, close on a mascot, not yet on people

*31 December 2026, Blender 5.3.1. Three things were built with these skills from the same input pictures the generators got, then measured and pictured with `tools/compare.py`: one camera, one light, one size for all.*

![Teapot, chest and penguin: the input picture, ours, Meshy 7, Hunyuan3D 2.1 and TRELLIS.2](Comparison%20with%203D%20generators.jpg)

**The short answer.** On a teapot, an old chest and a dressed penguin, our models stand beside Meshy 7 without looking like the poor relation, and look better than Hunyuan3D 2.1 or TRELLIS.2 on at least one subject each. As files to work with they are ahead of all three: separate named parts, a face count a game can use, five pictures instead of one or three, and no light painted into the colour. Meshy is still nearer to the picture, and it does a new subject from a photo by itself. Ours is a script that somebody (or an agent) writes and corrects by eye.

**What this does not show.** It holds no output of Tripo's picture-to-3D model. No free file of it on the same subjects was found, and nothing was bought. It is three subjects, chosen by us, judged by the maker of one of the entries. No person, no furniture with cloth folds, no knight in armour was built by us; the generators did those, and there they are clearly ahead of what this kit can make today.

## What was measured

| Teapot | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 21,880 | 1,880,478 | 40,000 | 291,883 |
| triangles that pair up to quads | 96% | 43% | 54% | 31% |
| separate objects, materials | 9, 2 | 1, 1 | 1, 1 | 1, 1 |
| pictures | colour, normal, roughness, metallic, occlusion | colour | colour, roughness, metallic | colour, roughness, metallic |
| light left in the colour | 1.00 | not usable on black and white | 1.55 | 1.17 |

| Chest | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 38,484 | 1,922,672 | 40,000 | 289,182 |
| triangles that pair up to quads | 83% | 39% | 30% | 28% |
| separate objects, materials | 24, 5 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 20%; 255 | 72%; 455 | 68%; 430 | 62%; 421 |
| light left in the colour | 1.06 | 1.21 | 1.21 | 1.09 |

| Penguin | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 44,894 | 1,944,830 | 40,000 | 297,397 |
| triangles that pair up to quads | 82% | 41% | 48% | 53% |
| separate objects, materials | 25, 14 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 18%; 589 | 66%; 664 | 59%; 700 | 91%; 1,375 |
| light left in the colour | 1.00 | 1.08 | 1.64 | 1.01 |

Light is the bright side of the colour picture against its dark side: 1.00 is clean paint. A .glb file holds triangles only, so quads are counted by pairing triangles back up; in Blender the chest is 95% quads and the hero check passes all three. None of the twelve files has bones.

## Where each is ahead

| Question | Verdict |
|---|---|
| Can the lid be opened, the hat taken off, one material repainted? | Ours. Every generator file here is one object with one material |
| Does it fit a game or a web page? | Ours and Hunyuan (about 40,000 triangles). Meshy as downloaded has 1.9 million and needs a remesh first |
| Does it relight without surprises? | Ours. Meshy's file has a colour picture and nothing else, Hunyuan paints its light in |
| Is it like the photo? | Meshy, on all three. Our chest has a plainer foot and scallop, our penguin's flippers are thinner and its cheeks less full |
| Fine surface: old varnish, tufts of fur | Meshy. Its fur is real shape; ours is a normal map on a smooth outline |
| Use of the picture | The generators: 60 to 90 percent against our 18 to 38. Many small parts pack badly, so our chest gets about half the pixels they do |
| Does it always work? | None. TRELLIS.2 turned the penguin into a flat panel, Hunyuan set the teapot on a floor. Our checks refused three penguin bakes in a row for a bad brim and pompom before one passed |
| Time | The generators, by far, counting the writing. The bake alone took two to six minutes on four processor cores |

## What the comparison changed in the skills

Each of these was a fault that only showed when our model stood beside another.

| Seen | Cause | Now |
|---|---|---|
| Irons and nails came out as lumps | One quad grid over all loose pieces of a part | `quads.remesh` takes loose pieces one at a time |
| The bake of a knitted hat never ended | Every rib and strand counted as a hard edge to keep | Detail finer than the quads is smoothed away first and goes into the normal map |
| Wood looked bought yesterday | Clean gaps, full colour on every edge | `procedural.age(mat, .5)` |
| Smears on thin bars | The unwrap squashed bevel strips four to one | Such parts are cut again nearer to their corners |
| Clothes looked painted on | Garments followed the skin | `figure.drape` lets them fall |
| Mittens, a wrung wrist, one fixed face | The kit had no more | `retopo(fingers=True)`, `motion.twist`, `figure.expressions` |

## How far from Tripo

People's blind votes are the best public yardstick. In Rapidata's set of 522,918 votes on single-object picture-to-3D, computed here as Elo scores, Meshy 7.1 has 1325, Meshy 7 1280, **Tripo H3.1 1237**, Hunyuan3D 3.1 Pro 1127, TRELLIS.2 992 and Hunyuan3D 2.1 762. So the Meshy version beside ours is one that voters put a little above that Tripo version, and the Hunyuan version is an old, weak one. Standing near Meshy 7 on three subjects is a fair sign for props. It is not a measurement against Tripo 3.0.

Tripo's owner also publishes free models under the name Tripo-Simready-Assets. Two were opened: a microscope of 56 parts and a fridge of 162. Their own label reads "ArtiKit procedural generator": they are built by code, as ours are, and say nothing about the picture-to-3D model.

**To settle it** somebody with a Tripo account would run these three pictures and drop the files in a folder; `python tools/compare.py out/ ours/ tripo/` does the rest.

## Next, by what it would gain

1. Better packing for models of many parts: twice the pixels at the same size.
2. Real tufts for fur, or cards, so that the outline is not smooth.
3. A person beside a generator's person. The kit has the parts now; nobody has put them to this test.

## Sources

- Input pictures and generated models: [3d-arena/3d-arena](https://huggingface.co/datasets/3d-arena/3d-arena), MIT licence. Not stored here; `research_notes/Comparison with 3D generators/trial/get_arena.py` shows how they were fetched.
- Votes: [Rapidata image-to-3D benchmark](https://huggingface.co/datasets/Rapidata/image-to-3d-single-object-human-feedback-benchmark), CC BY 4.0. The Elo scores were computed for this report.
- [VAST-AI/Tripo-Simready-Assets](https://huggingface.co/datasets/VAST-AI/Tripo-Simready-Assets), CC BY 4.0.
- Our three models: `research_notes/Comparison with 3D generators/trial/` (`python3 go.py penguin out.glb 24000`).
