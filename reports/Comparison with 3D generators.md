# Better organised files and the best kettle; chest and penguin rebuilt, their verdict still open

*31 December 2026, Blender 5.3.1. Three things were built with these skills from the same input pictures the generators got, then measured with `tools/compare.py`. In the picture each subject has one camera, one light and one size for all five, turned the way its input picture is.*

![Teapot, chest and penguin: the input picture, ours, Meshy 7, Hunyuan3D 2.1 and TRELLIS.2](Comparison%20with%203D%20generators.jpg)

**The short answer.** Ours won one subject of three in the only judgement there is so far. The owner of this repository compared the first round with the input pictures and found our teapot the best, and Meshy 7 the best on the chest and the penguin. Those two have been built again since ([issue 100](https://github.com/NandoSerrano85/blender-art-skills/issues/100)); the picture above shows the new ones, **and the owner has not judged them yet**. The teapot is the one that was judged, but for a rounder knob. Meshy still has finer surfaces, and it does a new subject from a photo by itself. Ours is a script that somebody (or an agent) writes and corrects by eye. As files to work with ours are better organised than all three: separate named parts with their own materials, a face count that a game can use without a remesh, and five pictures instead of one or three. TRELLIS.2 failed on the penguin and Hunyuan3D 2.1 put a floor under the teapot.

**What this does not show.** It holds no output of Tripo's picture-to-3D model. No free file of it on the same subjects was found, and nothing was bought. It is three subjects, chosen by us, judged by the owner of this repository, who knew which entry was whose. No person, no furniture with cloth folds, no knight in armour was built by us; the generators did those, and there they are clearly ahead of what this kit can make today.

![Chest and penguin: the input picture, ours before, ours now](Comparison%20with%203D%20generators%2C%20before%20and%20after.jpg)

*Before and after, with one camera and one light. "Before" is the round the owner judged, built again from its own scripts (commit 885c23c); `trial/sheet.py before` makes the pictures.*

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
| triangles | 48,992 | 1,944,830 | 40,000 | 297,397 |
| triangles that pair up to quads | 63% | 41% | 48% | 53% |
| separate objects, materials | 29, 15 | 1, 1 | 1, 1 | 1, 1 |
| picture used; pixels per size | 26%; 630 | 66%; 664 | 59%; 700 | 91%; 1,375 |
| light in the colour | 1.28 | 1.07 | 1.60 | 1.01 |

Light is how much brighter the colour picture is on the side of the model where it is brightest, over the whole model. Paint does this too: ours have no light in them, because they are baked without any, and the chest still reads 1.36 and the penguin 1.28, from what is painted pale or dark on which side. So differences of this size say nothing about any of the four, and the direction explains at most 9 percent of the brightness in all of them but Meshy's teapot. An earlier version of this page took the worst single part and claimed that the generators paint light in; measured this way, it cannot be told. By eye, Hunyuan's penguin has darker folds painted into its trousers.

A .glb file holds triangles only, so quads are counted by pairing triangles back up. In Blender, `hero.check` passes all three of ours with nothing listed: more than 99 percent of the chest's faces are quads there. None of the twelve files has bones. Every row that was measured is in `research_notes/Comparison with 3D generators/trial/tables.md`.

## Where each is ahead

| Question | Verdict |
|---|---|
| Can the lid be opened, the hat taken off, one material repainted? | Ours. In the chest's file the lid's 13 parts hang on one empty called `lid` that stands on the hinge line: turn it and the lid opens. The hat lifts off the same way. (Until this version they were loose parts with no hinge, and this row claimed more than the file could do.) Every generator file here is one object with one material |
| Does it fit a game or a web page? | Ours (25,000 to 49,000 triangles) and Hunyuan (40,000). Meshy as downloaded has 1.9 million and needs a remesh first |
| Does it react to light as its materials should? | Ours, by its files: Meshy's have a colour picture and nothing else, so gloss and metal are missing; the others have no normal picture. These are the files of the public set; an export from Meshy itself may hold more |
| Is it like the photo? | Ours on the teapot, Meshy on the chest and the penguin, as the owner judged the first round. The new chest and penguin wait for their judgement. Where they still fall short is listed below the table. On the teapot ours still differs in a flared foot and a thicker spout |
| Fine surface: grain, tufts of fur | Meshy, by less than before. Its grain and fur are finer. Ours now has real tufts on the bobble, the flippers and all over the trousers, and a varnish that shines, which Meshy's file cannot |
| Use of the picture | The generators, by less than before: 59 to 91 percent against our 26 to 58. The penguin got worse, from 51 to 26: its tufts come apart into many small pieces. Pixels per size stay close to the others' all the same, but for TRELLIS.2's penguin |
| Does it always work? | None. TRELLIS.2 turned the penguin into a flat panel, Hunyuan set the teapot on a floor. Our checks refused three penguin bakes in a row for a bad brim and pompom before one passed, and then passed a bobble full of pale specks, which was only seen by looking. They also passed a pair of trousers with 12 faces that cross in the exported file: a bent quad is cut in two along one diagonal by the check and along the other by the export. The comparison tool saw it, twice: the second time it was three faces of bare skin at the tip of a flipper. Tufts, and the skin they grow on, are now tested along both |
| Time | The generators, by far, counting the writing. The bake alone took three to twelve minutes for each, with other work running on four processor cores |

**Where the rebuilt two still lose to Meshy 7, by our own eyes.** Chest: Meshy's grain is finer and follows the picture board by board, where ours is one pattern of streaks. The weave of our front panel is flatter. Its lid sweeps out over the rim in one curve; ours still shows a step. Penguin: Meshy's head is nearer to the picture in its proportions, with a slimmer hat and a lower scarf. Its fur is finer and softer all over, where the tufts on our trousers and flippers can be counted one by one. Its eyes sit in the face; ours have lids now, but look like discs laid on it, and from the side a little white fur shows between the two halves of our beak at the corner of the mouth. **Where ours is nearer to the picture:** the gloss of the varnish, the shirt and the boots, the warm colour of the wood, and the strands of the bobble, though they stand out like a brush where the picture has soft wool.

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
| Mittens, a wrung wrist, one fixed face | The kit had no more | `retopo(fingers=True)`, `motion.twist`, `figure.expressions` |

## How far from Tripo

People's blind votes are the best public yardstick. In Rapidata's set of 522,918 votes on single-object picture-to-3D, the set's own page gives these Elo scores (higher is better): Hi3D 1347, Meshy 7.1 1325, Meshy 7 1280, **Tripo H3.1 1237**, Hunyuan3D 3.1 Pro 1127, TRELLIS.2 992 and Hunyuan3D 2.1 762. So the Meshy version beside ours is one that voters put a little above that Tripo version, and the Hunyuan version is an old, weak one. Voters put Meshy 7 only a little above it, and Meshy 7 beat ours on two subjects of three, so expect Tripo to be ahead on such subjects too. That is an inference, not a measurement against Tripo 3.0.

Tripo's owner also publishes free models under the name Tripo-Simready-Assets. Two were opened: a microscope of 56 parts and a fridge of 162. Their own label reads "ArtiKit procedural generator": they are built by code, as ours are, and say nothing about the picture-to-3D model.

**To settle it** somebody with a Tripo account would run these three pictures and drop the files in a folder; `python tools/compare.py out/ ours/ tripo/` does the rest.

## Next, by what it would gain

1. The owner's judgement of the new chest and penguin.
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
```
