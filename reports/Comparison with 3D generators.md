# Better organised files, the best kettle, an accepted chest and now an accepted penguin

*31 December 2026, penguin rebuilt 1 January 2027, Blender 5.3.1. Three things were built with these skills from the same input pictures the generators got, then measured with `tools/compare.py`. In the picture each subject has one camera, one light and one size for all five, turned the way its input picture is; the penguin by 12 degrees, though its picture is straight from the front.*

![Teapot, chest and penguin: the input picture, ours, Meshy 7, Hunyuan3D 2.1 and TRELLIS.2](Comparison%20with%203D%20generators.jpg)

**The short answer.** In the first round the owner of this repository compared ours with the input pictures and found our teapot the best, and Meshy 7 the best on the chest and the penguin. Both were built again ([issue 100](https://github.com/NandoSerrano85/blender-art-skills/issues/100)). The owner then accepted the new chest as good enough, and not the penguin. The teapot is the one that was judged, but for a rounder knob. The penguin was built a third time, the picture above shows it, **and the owner accepted it on 1 January 2027** ("The penguin is perfect now"). Meshy still has finer and softer surfaces, and it does a new subject from a photo by itself. Ours is a script that somebody (or an agent) writes and corrects by eye. As files to work with ours are better organised than all three: separate named parts with their own materials, a face count that a game can use without a remesh, and five pictures instead of one or three. TRELLIS.2 failed on the penguin and Hunyuan3D 2.1 put a floor under the teapot.

**What this does not show.** It holds no output of Tripo's picture-to-3D model. No free file of it on the same subjects was found, and nothing was bought. It is three subjects, chosen by us, judged by the owner of this repository, who knew which entry was whose. No person, no furniture with cloth folds, no knight in armour was built by us; the generators did those, and there they are clearly ahead of what this kit can make today.

![The penguin: the input picture, ours as the owner judged it, ours now and Meshy 7](Comparison%20with%203D%20generators%2C%20penguin.jpg)

*The penguin only. "As judged" is the one the owner turned down, built again from its scripts (commit 0fbcddd); `trial/sheet.py judged` makes the picture. "Ours now" is the accepted penguin.*

![The penguin from three quarters, the side, the back and in clay: ours as judged, the accepted one and Meshy 7](Comparison%20with%203D%20generators%2C%20penguin%20views.jpg)

*Ours as judged (top), the accepted penguin (middle) and Meshy 7 (bottom), with one camera and light; `trial/sheet.py views` makes the picture.*

**The accepted file.** Built at commit 20a6f0c by `go.py penguin … 24800`: 49,090 triangles, 74 percent of them pairing up to quads, 23 objects, 14 materials, 283 loose pieces, 2.1 percent open edges, no face through its own skin, five pictures of 2048, 29 percent of the picture used, 667 pixels per size, 33.6 MB (sha256 3c346ca6…). Trouser points still show at the hem in the exported file (15 to 17 of them, by a ray from outside through the middle), as in the accepted one. `penguin.py` keeps its own copy of how `build.tufts` and `build.pompom` cut and moved strands then, because the kit's have been fixed since. The meshes built now have the same points as the accepted ones (two beak parts lost a `.001` from their names). With one camera and light fewer than 0.001 percent of the pixels differ by more than 20 of 255 between the accepted file and the one built now, at any of six angles.

![The accepted penguin above the one the scripts build now, from six angles](Comparison%20with%203D%20generators%2C%20penguin%20same%20look.jpg)

*`trial/sheet.py same accepted.glb` makes the picture and prints the shares. Accepted (top) and built now (bottom), at (turn, height) of (12, 8), (0, 5), (50, 8), (90, 5), (180, 5) and (135, 5) degrees: three quarters as in the picture above, front, three quarters further round, side, back, and from behind at an angle.*

![Chest and penguin: the input picture, ours before, ours now](Comparison%20with%203D%20generators%2C%20before%20and%20after.jpg)

*Before and after, with one camera and one light. "Before" is the first round, built again from its own scripts (commit 885c23c); `trial/sheet.py before` makes the pictures.*

## What was measured

| Teapot | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 25,402 | 1,880,478 | 40,000 | 291,883 |
| triangles that pair up to quads | 96% | 43% | 54% | 31% |
| separate objects, materials | 9, 2 | 1, 1 | 1, 1 | 1, 1 |
| pictures | colour, normal, roughness, metallic, occlusion | colour | colour, roughness, metallic | colour, roughness, metallic |
| picture used; pixels per size | 58%; 795 | 73%; 741 | 86%; 653 | 63%; 577 |
| light in the colour | 1.00 | no use on black and white | 1.19 | 1.48 |

| Chest | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 44,040 | 1,922,672 | 40,000 | 289,182 |
| triangles that pair up to quads | 82% | 39% | 30% | 28% |
| separate objects, materials | 29, 8 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 47%; 432 | 72%; 455 | 68%; 430 | 62%; 421 |
| light in the colour | 1.36 | 1.19 | 1.29 | 1.14 |

| Penguin | Ours | Meshy 7 | Hunyuan3D 2.1 | TRELLIS.2 |
|---|---|---|---|---|
| triangles | 49,090 | 1,944,830 | 40,000 | 297,397 |
| triangles that pair up to quads | 74% | 41% | 48% | 53% |
| separate objects, materials | 23, 14 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 29%; 667 | 66%; 664 | 59%; 700 | 91%; 1,375 |
| light in the colour | 1.07 | 1.07 | 1.60 | 1.01 |

Light is how much brighter the colour picture is on the side of the model where it is brightest, over the whole model. Paint does this too: ours have no light in them, because they are baked without any, and the chest still reads 1.36 and the penguin 1.07, from what is painted pale or dark on which side. So differences of this size say nothing about any of the four, and the direction explains at most 9 percent of the brightness in all of them but Meshy's teapot. An earlier version of this page took the worst single part and claimed that the generators paint light in; measured this way, it cannot be told. By eye, Hunyuan's penguin has darker folds painted into its trousers.

A .glb file holds triangles only, so quads are counted by pairing triangles back up. In Blender, `hero.check` passes all three of ours with nothing listed: more than 99 percent of the chest's faces are quads there. None of the twelve files has bones. Every row that was measured is in `research_notes/Comparison with 3D generators/trial/tables.md`.

## Where each is ahead

| Question | Verdict |
|---|---|
| Can the lid be opened, the hat taken off, one material repainted? | Ours. In the chest's file the lid's 13 parts hang on one empty called `lid` that stands on the hinge line: turn it and the lid opens. The hat lifts off the same way. (Until this version they were loose parts with no hinge, and this row claimed more than the file could do.) Every generator file here is one object with one material |
| Does it fit a game or a web page? | By triangles, ours (25,000 to 49,000) and Hunyuan (40,000); Meshy as downloaded has 1.9 million and needs a remesh first. By download size the penguin is heavy for a web page: its .glb is 33 MB, most of it the normal picture |
| Does it react to light as its materials should? | Ours, by its files: Meshy's have a colour picture and nothing else, so gloss and metal are missing; the others have no normal picture. These are the files of the public set; an export from Meshy itself may hold more |
| Is it like the photo? | Ours on the teapot, Meshy on the chest and the penguin, as the owner judged the first round. The owner accepted the new chest and the newest penguin. Where they still fall short is listed below the table. On the teapot ours still differs in a flared foot and a thicker spout |
| Fine surface: grain, tufts of fur | Meshy, by less than before. Its grain and fur are finer. Ours has real strands on the bobble, the flipper edges and the trousers' hems, with short fur drawn into the colour and normal maps, and a varnish that shines, which Meshy's file cannot |
| Use of the picture | The generators: 59 to 91 percent against our 29 to 58. The penguin is the lowest, down from 51 percent in the first round: its strands come apart into many small pieces. Pixels per size stay close to the others' all the same, but for TRELLIS.2's penguin |
| Does it always work? | None. TRELLIS.2 turned the penguin into a flat panel, Hunyuan set the teapot on a floor. Our checks refused three penguin bakes in a row for a bad brim and pompom before one passed, and then passed a bobble full of pale specks, which was only seen by looking. They also passed a pair of trousers with 12 faces that cross in the exported file: a bent quad is cut in two along one diagonal by the check and along the other by the export. The comparison tool saw it, twice: the second time it was three faces of bare skin at the tip of a flipper. Tufts, and the skin they grow on, are now tested along both |
| Time | The generators, by far, counting the writing. A build with its bake takes three to twelve minutes for each, with other work running on four processor cores |

**Where the chest and the penguin still lose to Meshy 7, by our own eyes and a reviewer's.** Chest: Meshy's grain is finer and follows the picture board by board, where ours is one pattern of streaks. The weave of our front panel is flatter. Its lid sweeps out over the rim in one curve; ours still shows a step. Penguin, most from the side, behind and in clay: Meshy's trousers read as one soft fur with a pointed arch between the legs, ours are smooth on top with separate spikes at the hems; its flippers are broad and feathered, ours narrow, with feathers at the edge only; its head and scarf sit more naturally; our shirt has no grain; an eye has about 25 pixels across, so it blurs close up. **Where ours is nearer to the picture:** the knot of the scarf, the diamond of the beak, the bobble of cut yarn, the finely ribbed hat, the eyes with iris and catchlight, the toes, and the gloss of the shirt and boots. On the chest: the warm colour of the wood.

The trousers' fur is both shape and picture: long thin strands on the light mesh round the outline and the hems, and short fur in the colour and normal maps elsewhere. Fine strands as shape under the maps were tried and baked as dark spots. The strands at the hems are open where they stand in the trousers, which is why the file counts 283 loose pieces and 2.1 percent open edges.

## What the comparison changed in the skills

Each of these was a fault that only showed when our model stood beside another.

| Seen | Cause | Now |
|---|---|---|
| Irons and nails came out as lumps | One quad grid over all loose pieces of a part | `quads.remesh` takes loose pieces one at a time |
| The bake of a knitted hat never ended | Every rib and strand counted as a hard edge to keep | Detail finer than the quads is smoothed away first and goes into the normal map |
| Wood looked bought yesterday | Clean gaps, full colour on every edge | `procedural.age(mat, .5)` |
| Smears on thin bars | The unwrap squashed bevel strips four to one | Such parts are cut again nearer to their corners |
| Clothes looked painted on | Garments followed the skin | `figure.drape` lets them fall |
| Our many-part models got a third of the pixels the others did | The space between the pieces of the unwrap was a share of each piece, and grew with their number | Packing leaves a fixed margin: 20% of the picture used became 52% on the chest, 18% became 51% on the first penguin |
| Pale specks on the bobble | The sides of tufts, laid on a smooth ball, are lit as nothing in the wool is | Normals of smoothed tufts lean 45 degrees at most |
| Wood looked like painted board, one grain through a whole frame | The old wood had growth rings and one shine | `procedural.varnished_wood`: streaks, burl, a clear coat, and every loose board its own piece |
| The bobble was a smooth ball | A normal map cannot change an outline | `build.pompom` and `build.tufts`: five or nine quads for each tuft, one closed skin, none passing through another with `clear=True`, and `build.round_tufts` for the round strands it is baked from |
| A white veil over fur and wool in the exported file, though Blender showed none | The glTF export writes a sheen's tint and forgets its strength | `procedural.portable_sheen(objs)` puts the strength into the tint; `hero.build` and `motion.export_gltf` do it by themselves |
| Holes torn in the scalloped base, and no check said so | One quad grid laid over a thin board with a cut edge | The part hands over its own grid as the light mesh (`low=`). The check is still blind to it ([issue 108](https://github.com/NandoSerrano85/blender-art-skills/issues/108)) |
| Fur came out as rubber pegs, then as leaves, in rows | Thick tufts of one length, on a mesh made of rings | Thin pointed tufts in two lengths, on a skin that is remeshed and its points shuffled first |
| Tufts passed through each other in the exported file only | A bent quad is cut in two along one diagonal by the check and along the other by the export | `tufts(clear=True)` tests both and leaves one of such a pair out. The general check is still to follow ([issue 110](https://github.com/NandoSerrano85/blender-art-skills/issues/110)) |
| A bobble like a brush on a stick, fur in rows | Long thin tufts standing out of a ball; roots on the skin's own rows | `build.pompom` cuts every strand on one round outline, `build.tufts(stray=1)` breaks up the rows and `trim=` cuts strands to a shape |
| Mittens, a wrung wrist, one fixed face | The kit had no more | `retopo(fingers=True)`, `motion.twist`, `figure.expressions` |

## How far from Tripo

People's blind votes are the best public yardstick. In Rapidata's set of 522,918 votes on single-object picture-to-3D, the set's own page gave these Elo scores when it was read on 31 December 2026 (higher is better): Hi3D 1347, Meshy 7.1 1325, Meshy 7 1280, **Tripo H3.1 1237**, Hunyuan3D 3.1 Pro 1127, TRELLIS.2 992 and Hunyuan3D 2.1 762. So the Meshy version beside ours is one that voters put a little above that Tripo version, and the Hunyuan version is an old, weak one. Voters put Meshy 7 only a little above it, and in the first round Meshy 7 beat ours on two subjects of three, so expect Tripo to be ahead on such subjects too. That is an inference, not a measurement against Tripo 3.0.

Tripo's owner also publishes free models under the name Tripo-Simready-Assets. Two were opened: a microscope of 56 parts and a fridge of 162. Their own label reads "ArtiKit procedural generator": they are built by code, as ours are, and say nothing about the picture-to-3D model.

**To settle it** somebody with a Tripo account would run these three pictures and drop the files in a folder; `python tools/compare.py out/ ours/ tripo/` does the rest.

## Next, by what it would gain

1. A `weight` for each part when the texture is packed, so that eyes and faces get more of it.
2. A check that sees a hole that a light mesh has and its detailed model has not.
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
python3 go.py teapot ours/teapot.glb 13500
python3 go.py chest ours/chest.glb 22000
python3 go.py penguin ours/penguin.glb 24800
compare() { python3 ../../../tools/compare.py out/$1 ours/$1.glb arena/$2/Meshy-7.glb arena/$2/Hunyuan3D-2.1.glb arena/$2/TRELLIS.2-4B.glb; }
compare teapot an_illustration_of_a_teapot
compare chest an_antique_chest
compare penguin a_baby_penguin_wearing_a_blue_hat
for s in teapot chest penguin; do python3 sheet.py $s; done; python3 sheet.py all sheet.jpg      # the picture at the top
# the before pictures: run go.py for chest and penguin in a checkout of 885c23c into before/, then `sheet.py before chest`,
# `sheet.py before penguin` and `sheet.py both`. The penguin pictures need before/penguin_judged.glb from 0fbcddd;
# `sheet.py judged` and `sheet.py views` make them.
```
