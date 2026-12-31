# Better organised files; best kettle, but Meshy's chest and penguin look better

*31 December 2026, Blender 5.3.1. Three things were built with these skills from the same input pictures the generators got, then measured and pictured with `tools/compare.py`: one camera, one light, one size for all.*

![Teapot, chest and penguin: the input picture, ours, Meshy 7, Hunyuan3D 2.1 and TRELLIS.2](Comparison%20with%203D%20generators.jpg)

**The short answer.** On par for one subject of three. The owner of this repository compared the four with the input pictures and found our teapot the best, and Meshy 7 the best on the chest and the penguin. Meshy also has finer surfaces, and it does a new subject from a photo by itself. Ours is a script that somebody (or an agent) writes and corrects by eye. As files to work with ours are better organised than all three: separate named parts with their own materials, a face count that a game can use without a remesh, and five pictures instead of one or three. TRELLIS.2 failed on the penguin and Hunyuan3D 2.1 put a floor under the teapot; on the chest, which both got right, they too have richer wood than ours.

**What this does not show.** It holds no output of Tripo's picture-to-3D model. No free file of it on the same subjects was found, and nothing was bought. It is three subjects, chosen by us, judged by the owner of this repository, who knew which entry was whose. No person, no furniture with cloth folds, no knight in armour was built by us; the generators did those, and there they are clearly ahead of what this kit can make today.

## What was measured

| Teapot | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 21,878 | 1,880,478 | 40,000 | 291,883 |
| triangles that pair up to quads | 96% | 43% | 54% | 31% |
| separate objects, materials | 9, 2 | 1, 1 | 1, 1 | 1, 1 |
| pictures | colour, normal, roughness, metallic, occlusion | colour | colour, roughness, metallic | colour, roughness, metallic |
| picture used; pixels per size | 57%; 790 | 73%; 741 | 86%; 653 | 63%; 577 |
| light in the colour | 1.00 | no use on black and white | 1.19 | 1.48 |

| Chest | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 37,656 | 1,922,672 | 40,000 | 289,182 |
| triangles that pair up to quads | 84% | 39% | 30% | 28% |
| separate objects, materials | 24, 5 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 52%; 406 | 72%; 455 | 68%; 430 | 62%; 421 |
| light in the colour | 1.22 | 1.19 | 1.29 | 1.14 |

| Penguin | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 44,438 | 1,944,830 | 40,000 | 297,397 |
| triangles that pair up to quads | 92% | 41% | 48% | 53% |
| separate objects, materials | 25, 14 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 51%; 1,001 | 66%; 664 | 59%; 700 | 91%; 1,375 |
| light in the colour | 1.46 | 1.07 | 1.60 | 1.01 |

Light is how much brighter the colour picture is on the side of the model where it is brightest, over the whole model. Paint does this too: ours have no light in them, because they are baked without any, and still read 1.22 and 1.46, from stains on the panels and a pale front under a dark crown. So differences of this size say nothing about any of the four, and the direction explains at most 7 percent of the brightness in all of them but Meshy's teapot. An earlier version of this page took the worst single part and claimed that the generators paint light in; measured this way, it cannot be told. The chest's figure moves between 1.15 and 1.22 from build to build, because Blender's QuadriFlow does not lay its base moulding out the same way twice. By eye, Hunyuan's penguin has darker folds painted into its trousers.

A .glb file holds triangles only, so quads are counted by pairing triangles back up. In Blender, `hero.check` has no must fix for our teapot and our penguin, but it still lists things to improve: razor-sharp edges on the teapot's knob and the hat's crown, and small parts whose origin is far away. It refuses the chest by a hair: 94.8 percent of its faces are quads against the 95 asked for, the rest being caps of nails and corners of irons. Seven or eight of the chest's 19,000 faces pass through their own skin. None of the twelve files has bones. Every row that was measured is in `research_notes/Comparison with 3D generators/trial/tables.md`.

## Where each is ahead

| Question | Verdict |
|---|---|
| Can the lid be opened, the hat taken off, one material repainted? | Ours. Every generator file here is one object with one material |
| Does it fit a game or a web page? | Ours and Hunyuan (about 40,000 triangles). Meshy as downloaded has 1.9 million and needs a remesh first |
| Does it react to light as its materials should? | Ours, by its files: Meshy's have a colour picture and nothing else, so gloss and metal are missing; the others have no normal picture. These are the files of the public set; an export from Meshy itself may hold more |
| Is it like the photo? | Ours on the teapot, Meshy on the chest and the penguin, as the owner judged them. Our chest has plainer wood, foot and scallop; our penguin's flippers are thinner, its cheeks less full and its bobble a ball. On the teapot ours still differs in a flared foot and a thicker spout |
| Fine surface: old varnish, tufts of fur | Meshy. Its fur is real shape; ours is a normal map on a smooth outline, worst on the bobble |
| Use of the picture | The generators, by less than before: 59 to 91 percent against our 51 to 57. Pixels per size are level on the teapot and the chest |
| Does it always work? | None. TRELLIS.2 turned the penguin into a flat panel, Hunyuan set the teapot on a floor. Our checks refused three penguin bakes in a row for a bad brim and pompom before one passed, and then passed a bobble full of pale specks, which was only seen by looking |
| Time | The generators, by far, counting the writing. The bake alone took three to seven minutes, with all three at once on four processor cores |

## What the comparison changed in the skills

Each of these was a fault that only showed when our model stood beside another.

| Seen | Cause | Now |
|---|---|---|
| Irons and nails came out as lumps | One quad grid over all loose pieces of a part | `quads.remesh` takes loose pieces one at a time |
| The bake of a knitted hat never ended | Every rib and strand counted as a hard edge to keep | Detail finer than the quads is smoothed away first and goes into the normal map |
| Wood looked bought yesterday | Clean gaps, full colour on every edge | `procedural.age(mat, .5)` |
| Smears on thin bars | The unwrap squashed bevel strips four to one | Such parts are cut again nearer to their corners |
| Clothes looked painted on | Garments followed the skin | `figure.drape` lets them fall |
| Our many-part models got a third of the pixels the others did | The space between the pieces of the unwrap was a share of each piece, and grew with their number | Packing leaves a fixed margin: 20% of the picture used became 52% on the chest, 18% became 51% on the penguin |
| Pale specks on the bobble | The sides of tufts, laid on a smooth ball, are lit as nothing in the wool is | Normals of smoothed tufts lean 45 degrees at most |
| Mittens, a wrung wrist, one fixed face | The kit had no more | `retopo(fingers=True)`, `motion.twist`, `figure.expressions` |

## How far from Tripo

People's blind votes are the best public yardstick. In Rapidata's set of 522,918 votes on single-object picture-to-3D, the set's own page gives these Elo scores (higher is better): Hi3D 1347, Meshy 7.1 1325, Meshy 7 1280, **Tripo H3.1 1237**, Hunyuan3D 3.1 Pro 1127, TRELLIS.2 992 and Hunyuan3D 2.1 762. So the Meshy version beside ours is one that voters put a little above that Tripo version, and the Hunyuan version is an old, weak one. Voters put Meshy 7 only a little above it, and Meshy 7 beat ours on two subjects of three, so expect Tripo to be ahead on such subjects too. That is an inference, not a measurement against Tripo 3.0.

Tripo's owner also publishes free models under the name Tripo-Simready-Assets. Two were opened: a microscope of 56 parts and a fridge of 162. Their own label reads "ArtiKit procedural generator": they are built by code, as ours are, and say nothing about the picture-to-3D model.

**To settle it** somebody with a Tripo account would run these three pictures and drop the files in a folder; `python tools/compare.py out/ ours/ tripo/` does the rest.

## Next, by what it would gain

1. The chest: richer wood grain and varnish, and a better foot and scalloped base.
2. The penguin: real tufts on the bobble, so that its outline is not smooth, fuller cheeks and thicker flippers.
3. A person beside a generator's person. The kit has the parts now; nobody has put them to this test.

## Sources

- Input pictures and generated models: [3d-arena/3d-arena](https://huggingface.co/datasets/3d-arena/3d-arena), MIT licence. Not stored here; `research_notes/Comparison with 3D generators/trial/get_arena.py` shows how they were fetched.
- Votes: [Rapidata image-to-3D benchmark](https://huggingface.co/datasets/Rapidata/image-to-3d-single-object-human-feedback-benchmark), CC BY 4.0. The Elo scores are the ones on that page.
- [VAST-AI/Tripo-Simready-Assets](https://huggingface.co/datasets/VAST-AI/Tripo-Simready-Assets), CC BY 4.0.
- Our three models: `research_notes/Comparison with 3D generators/trial/` , built and measured with:

```bash
cd "research_notes/Comparison with 3D generators/trial"
python3 get_arena.py
mkdir -p ours
python3 go.py teapot ours/teapot.glb 12000
python3 go.py chest ours/chest.glb 20000
python3 go.py penguin ours/penguin.glb 24000
compare() { python3 ../../../tools/compare.py out/$1 ours/$1.glb arena/$2/Meshy-7.glb arena/$2/Hunyuan3D-2.1.glb arena/$2/TRELLIS.2-4B.glb; }
compare teapot an_illustration_of_a_teapot
compare chest an_antique_chest
compare penguin a_baby_penguin_wearing_a_blue_hat
```
