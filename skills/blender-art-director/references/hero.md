# The main asset: order of work and limits

For the one thing a game, a shop page or a picture is about. Props round it do not need this.

## Order of work

1. **Name the parts first**, before modelling: what is separate in life is separate here (eyes, brows, locks of hair, each layer of cloth, straps, trims, screws). One material for each kind of stuff.
2. **Model each part in detail**: subdivide, roughen, sculpt or displace. This version is never delivered.
3. **Check them**: `mesh_check.check`, `mesh_check.self_hits`. For a character `figure_check.check(body, clothes, parts, hero=True)`, which also measures the pose.
4. **`hero.build`** (a character: with `target='game'`, or `'drawn'` or `'film'`, `targets.md`): light quads for each part, one unwrap, five pictures, and the look. For a body that bends make the light skin with `figure.retopo` and pass it in `low=`: quads laid by a machine know nothing of elbows. `weight={'eye': 8}` gives a small thing that matters more of the pictures; `'pixels'` in the result says what each part got.
5. **`hero.check`** (a head that is not the kit's needs `face=[...]` or `target=`, or it is not looked at), then the review sheet, then a turntable. Read the pictures too: open the colour picture and look for light, open the normal picture and look for smears.
6. **Rig**: `motion.bind_auto` on the detailed body, `carry_weights` to the light one, then `rig_check.poses`.

## What the limits rest on

| Limit | Value | Rests on |
|---|---|---|
| Faces, all parts | 5,000 to 25,000 quads | what quad generators sell as their range; set `faces=` for your engine |
| Quads | 95 % or more of the faces, or 85 % when nearly all of the surface is quads | one published pipeline asks 97 %; a few triangles where nothing bends do no harm |
| Overlap of UVs | under 1 % of the used picture | anything baked there is written twice |
| Pictures | 2048 pixels | common for a main character; 4096 for close-ups |
| Light in the colour | a should fix when the way the surface faces explains over 35 % of the differences in brightness and the bright side is over 1.25 times the dark one | the share alone cries wolf: on nearly even paint a few percent of light explain most of very little. It is no must fix because a pale belly under a dark back measures the same as light from below; only you can tell. No published limit exists. It is measured over the whole asset, and for a single part only when it holds a fifth of the surface: smaller parts read as lit by the chance of their stains |
| Missed rays | a should fix over 0.5 % of a part, a must fix over 10 % | of the 58 sound parts of a teapot, a chest and a dressed penguin the worst misses 0.18 % |
| Arms | level (T), or 20 to 60 degrees under it (A) | VRM asks for a T pose; Unreal and Mixamo take an A pose, and no maker publishes an exact angle |
| Stretch, volume, girth in a pose | 3.5 times, 85 %, 75 % | our own starting values: they part the kit's sound bindings from broken ones |

## What this does not do

- It does not make a likeness. Scripts give clean parts, clean quads and honest pictures; the shape is as good as the detailed model.
- Muscles and faces with character come from hand sculpting or from a scan. Displacement gives a surface, not a design. Folds of cloth can be had from `figure.drape`.
- Two heroes in one file are two assets: `hero.mark(parts, 'pbr_ultra', asset='fox')` names them, and each has its own budget. `hero.build` names its asset after the file.
- A stone or a coin is one piece in life: `hero.check(least=1)`. Another budget: `faces=(500, 3000)`. A face the names do not give away: `face=[object]`. Hair called something else: `kinds={'hair': [object]}`.
- A bake carries no shape keys: a face that moves (`figure.expressions`) stays out of it.
- Fingers need `figure.retopo(b, fingers=True)` for both the detailed and the light body; the plain body has mittens.
