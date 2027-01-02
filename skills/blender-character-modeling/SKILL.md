---
name: blender-character-modeling
description: Model people, anime characters, heads, faces, eyes, hair, bodies, hands, clothes and creatures in Blender, from the first proportions to a mesh that can be rigged. Includes a tested kit that builds an illustrated head, drawn anime eyes, brows and mouth, hair in designed locks, a base body from chibi to adult with its joints and bones, and clothes grown from the body, plus guides for sculpting order, face and joint topology, retopology and hair. Use whenever someone wants a character, figure, avatar, villager, mascot, portrait, head, hairstyle or outfit in Blender, or says a face looks uncanny, dead, blobby or off-model. Low-poly animals and one-mesh mascots: lowpoly of blender-modeling.
---

# Blender character modeling

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

## Design before modelling

Write down: height in heads, the largest shape in the outline (round, square, triangular), three main colours, and one odd detail that belongs only to this character. Draw or collect a front and a side view at the same height. Proportion tells age and mood before any detail does:

| Heads tall | Reads as | Notes |
|---|---|---|
| 2.5 to 3 | chibi, mascot | hands and feet simple, thick limbs, eyes low on the face |
| 4 to 5 | child, stylised | large head, short legs |
| 6 to 6.5 | anime teenager or adult | legs half the height, small hands |
| 7 to 7.5 | real adult | eyes at half the height of the head |
| 8 and more | heroic, fashion | small head, long legs |

## People of every age

```python
b = f.body(age='toddler')             # 'infant', 'toddler', 'young child', 'child', 'preteen', 'teenager', 'adult', 'middle age', 'elder', or years
h = f.Head(size=b.head_size, at=b.head_at, age='toddler')      # the face of that age; without age= the plain young-drawn head
fc.check(b, age='toddler')            # say the age again: it is never guessed
```

An age sets the head count, the crotch height, the height against the grown person and the back from a table of sources (`research_notes/People of every age` in the repository). The hips from 8 years come from seated measurements. The rest is drawn by eye, not measured: hips under 8, shoulders, waist, belly, neck and limb thickness, and the waist and limbs of the old. Without `height=` the ages stand in true proportion to a 1.6 m adult. `heads=`, `height=`, `hips=`, `shoulders=`, `limbs=` beside it win. `stoop=` 35 to 45 bends an old back by that many degrees, measured on the outline of the elder's skin (the elder preset has 35). Above 35 it is for stills with the dense skin: the light skin of `retopo` cuts through the bend, and from 40 the chest folds on a rig. Keep 35 for a figure that moves. A source calls more than 40 degrees abnormal, with means of 43 and 52 in women; 45 is the most the kit builds, and on a chibi the degrees do not hold. `age='adult'` is the table's 8 heads; a real adult is 7 to 7.5 (the table above), so pass `heads=7.5` for an ordinary one. **Do not make a child by scaling an adult down.**

Teenager, adult and middle age look much alike in the body; the face tells them apart. `Head(age=...)` sets head width and eye line from sources where there are any; **nose, mouth, cheeks, jaw, chin, lids, ears and all of old age are drawn by eye**. No wrinkles yet, and hair stays yours to choose. `face={...}` changes a named control (`f.CONTROLS`: 34, each with its range; for instance `width`, `eye_z`, `lid`, `fold`, `jowl`, `mouth_curve`) and wins over the age; `jaw=`, `cheeks=`, `cranium=`, `nose=` too, so leave them out of a head with an age, and do not pass `open=1` to `eyes()` on an elder: both undo what the age set. `f.save_face(h, path)` and `face=f.load_face(path)` reuse a face on any head (one saved from cuts only with `from_cuts`); settings given to `eyes()` or `mouth()` are not saved, so put them in `face=`. Give an elder grey hair (the kit takes the material you pass): the same brown works against the age. Eyes, mouth, nose, ears, hair and `expressions()` follow the head; `parts` is the objects that `eyes()`, `mouth()`, `nose()` and `ears()` returned. `brow_tilt=` of `eyes()` turns the brows in degrees. An old man's short hair is `f.hair(h, grey, length=...)` with a small length. `fc.face(h, parts, age=...)` finds torn skin and drawn things that sit wrong (it judges only what `figure` made, and lists the rest as left out), and only three things about age, each against a measured mean that single people pass: a grown head too wide, grown eyes too low, a child of 7 to 9 with eyes too high.

What `fc.check(b, age=...)` does under 18: it compares legs, arms, shoulders, hips and thighs with the kit's own child of that age, and names what is far off. A head count more than 0.4 from the age's is a style of its own and gets one note. The floors of grown people are lowered where the kit's child does not reach them. Nothing here was measured on children. Two limits come from measured ones: at exactly 2 years the crotch at most 0.475 of the height, at 1 to 2 years at most 6.5 heads (pass `head=` if the body has no `head_size`). Silence is not proof that the figure reads as that age: look at it.

Dress children plainly, and do not cut clothes by widths that suit an adult: `references/dressing-children.md` has the lines that cut a shirt and shorts.

## The kit

**Anime faces seen close have their eyes set into the head:** `h = f.Head.from_cuts(material=skin)`, then `import eye_set; parts = eye_set.expressions(h, m)` (openings with lids, white, iris, lashes, lid shadow, brows, mouth, keys; `eye_set.eye_set(h, m)` for a still; `eye={'cut': 'soft'|'almond'|'narrow'}`, soft is the standard; the eye's height comes from the cut, not from `eye_height`). In `m`, `white`, `iris`, `pupil`, `lash`, `glint`, `brow`, `fold`, `line`, `inside`, `tongue`; `iris_ring`, `iris_low`, `iris_glow`, `shade_iris` and `shade_white` follow from `iris` and `white` unless given. Cut the eyes before the head is moved, edited or given weights or UVs. The standard head already has its nose, lips, chin and jaw in clay (`plain=True` for the bare cuts; `eye_set.jaw_line(h)` before the eyes for another head from cuts); after the eyes `t.round_normals`, `nose`, `ears`, `hair`. `f.express(parts, {'blink.L': 1})` (`blink` with `happy` on one eye is refused; `angry` and `surprise` give way as an eye shuts). `eye={'light': 'right'}` puts both eyes' lights on the light's side (the viewer's left unless said). On a rig, parent the head and its parts to the head bone as objects. `f.eyes` below is the cheap way for a small figure. Why and how: `references/heads.md`.
```python
import figure as f
h = f.Head(size=.24, at=(0, 0, 1.36), jaw=.35, cheeks=.5, material=skin)          # the older, rounder head; the drawn standard is from_cuts, below
f.eyes(h, m, look=(.1, 0), open=1);  f.nose(h, dark);  f.mouth(h, m, open=.6);  f.ears(h, skin)      # m: white, iris, iris_low, pupil, glint, lash, brow, line, inside, tongue, fold
f.hair(h, hair_mat, fringe=9, part=-.25, length=.1)
b = f.body(height=1.6, heads=6, material=skin)                                      # b.mesh, b.joints, b.bones (with collarbones and toes)
# for a rig seen close, or a game: light = f.retopo(b) lays quads with rings at every joint over it; run fc.check(light), then use light.mesh from here on and hide b.mesh
# hands with five fingers, three bones each: retopo(b, fingers=True), in the cage and in the light one
# to bind it: cage = f.retopo(b, subdivide=0); m.bind_auto(cage.mesh, rig); m.carry_weights(cage.mesh, light.mesh, rig); then remove cage.mesh
shirt = f.garment(b.mesh, lambda p: .74 < p.z < 1.33 and abs(p.x) < .36, .012, name='shirt', material=cloth)
f.drape(f.garment(b.mesh, where, .03, name='coat'), b)     # wide clothes: let them fall on the body, and keep the folds as shape
# a hero with fingers: the detailed body is retopo(b, subdivide=2, fingers=True), the light one retopo(b, fingers=True); b itself has mittens and its bake would miss the fingers
parts = f.expressions(h, mats);  f.express(parts, {'smile': 1, 'blink.L': 1})       # instead of eyes() and mouth(): a face that moves, by shape keys
# say what it is built for, before the face and the light: hero.mark(parts, 'stylized_toon', target='game'), or 'drawn' or 'film' (blender-art-director)
```

The body is laid out on measured adults, not on tubes: from six and a half heads up its joint heights, limb lengths, shoulder and hip spacing and foot length lie in ranges taken from a survey of 6,068 people, on a slim build, and it has what round tubes lack (ribs wider than deep, a seat behind the small of the back, a calf thicker than the ankle, a heel behind the ankle). `fc.anatomy(b)` measures those few things, not the whole outline. Fewer heads draw the same body towards a chibi. `shoulders=`, `hips=` and `limbs=` take it off the measured build on purpose; `fc.anatomy(b)` then says by how much, and `fc.check(b, adult=False)` accepts it as a style. Move a body together with its joints and bones: `fc.anatomy` and `f.retopo` refuse a skin whose joints were left behind. It is still a base: no muscles and no face, and mittens until `retopo(fingers=True)`. The numbers and where they come from: `reports/Anatomy for modelling and rigging.md` in the repository.

Face drawings use head units: x from the middle, z from the chin (0) to the crown (1). Add your own with `h.decal(name, outline, material, lift)` and `h.stroke(name, line, widths, material, lift)`: scars, blush, glasses, freckles. For a face that moves use `expressions()`: ten keys (blinks, brows, smile, open mouth ...) that glTF and FBX carry as morph targets. They live on the drawn parts, and a hero bake does not carry them over: bake the body, keep the face parts as they are.

Given drawings of one character to match, or a face that stays close but off, work from `references/from-drawings.md`: measure the drawings, lay each render over them, and check the face against its table of anime proportions. It takes its method and marked numbers from anime-pilot, under `references/anime-pilot-licence.txt`. **A drawn or anime head** with no drawing to match starts from `h = f.Head.from_cuts(material=skin)`, the standard head; take `**f.CUTS['young']` for a younger one. To match a drawing: `from_cuts(rows, profile=side_line, face=places, mm=height)`, drawn with `mm=True`, checked by `fc.face(h, parts, table='anime')` (`references/from-drawings.md`). For a cel look `t.round_normals(h.mesh, box=True, squash=(1, 1, 1.7), mask=h.face_mask, amount=.6, smooth=40)`. Look at it grey and without eyes first: it must read as a face.

The kit gives a sound stylised start, not a finished design. Change something in every part: the brow angle, the lock that falls across the eye, the collar. For cel shading use the materials from `blender-cel-shading`; for realism sculpt over it, as described in `references/heads.md`.

## What makes a face appealing

- **Eyes low, chin small, forehead large** reads young. Eyes at half height read adult.
- The upper lash is the darkest, thickest line on the face. The lower one is nearly nothing. The glint sits on the same side in both eyes.
- Irises touch the upper lid. White above the iris means shock.
- Leave the middle of the face empty. Nose and mouth are small and close together.
- **Asymmetry gives life:** tilt the head a few degrees, raise one brow, look slightly off camera. Then the shoulders turn the other way.
- Look from three quarters, not only from the front. That is where flat faces and empty cheeks show.

## Hair

Volume first: hair stands off the skull by a twentieth to a tenth of the head. Then its big shapes: fringe, sides, back, one main swoop. Then locks inside them, in three sizes, all flowing from the whorl at the crown. Last, a few thin strays. Each lock is widest in the middle and ends in a point, hugs the skull and then hangs. Place your own with `lock(name, on_head(h, angle0, angle1, z0, z1, lift, drop, flick), width)`.

## Clothes

For a figure that moves, use `garment.py` (cloth from the rigged skin, hems, a clip test in poses): read `references/clothes.md`. For stills:

- Close-fitting: `garment()` copies the skin, lifts and thickens it. Wide or hanging: `drape()` simulates the fall and keeps it as shape (`loose=` for deeper folds, `stiff=` 1 for denim, `hold=` for a belt; shape keys hang along). About a second a frame for 10,000 points.
- Cloth has thickness at every hem, cuff and collar. A shirt without it looks painted on.
- `mesh_check.layers([body, trousers, shirt])` says where an inner layer pokes through one over it, innermost first: how many points, how far, where. Faces must look outward, and a thickness is best left as a Solidify modifier.
- Folds start at points of tension (armpit, elbow, crotch, belt) and fade out. A few long ones are better than many small ones.
- Delete or mask the skin that is fully covered, so that it can never poke through.

## Topology and sculpting

A drawn face with switchable features needs no special mesh. A face that deforms does: rings of quads round the eyes and the mouth, loops along the jaw, three loops at each elbow, knee and finger joint. When to sculpt, at which resolution, and how to rebuild a clean mesh afterwards (`quads.skin` by script, `retopo.setup` and `retopo.finish` by hand): `references/topology.md`.

## Check

```python
import figure_check as fc
fc.check(body, clothes=[shirt], parts=[head.mesh])   # skeleton that will not rig, feet off the ground, a lopsided mesh, joints outside the skin, legs fused into one, clothes under it, odd proportions
fc.by_age(body, 2)                                   # is a figure that is meant to be a toddler built as a small adult?
fc.anatomy(body)                                     # a body you built or changed yourself against measured people: joint heights, limb lengths, breadths, side profile
fc.skeleton(bones)                                   # a bone list you wrote by hand, before a rig is built from it
fc.check(body, clothes=[shirt], parts=parts, hero=True)      # the main character: also built of parts (needs=('eyes', 'brows', 'hair', 'clothes'); names are read word by word, kinds={'hair': [quiff]} for the rest) and standing in an A or T pose
fc.pose(body.joints)                                 # that pose alone, in degrees
```

`mesh_check.check` is here too, the same as in `blender-modeling`. Then render the black shape, the clay and a full turn. Look for floating features from the side and hair through the forehead. Then hand `b.bones` to `blender-character-animation` and bend each joint to its limit before calling the model finished.

**A main character is made of parts.** Eyes, brows, locks of hair, each layer of clothing, straps and trims are separate objects with materials of their own, named for what they are: eyes must turn, hair must swing, a coat must come off. Never sculpt them into the skin. Stand it with the arms 30 to 50 degrees under level (`arms=38`, for Unreal, Mixamo) or level (`arms=0`, a T pose, for VRM and Unity). All parts together: 5,000 to 25,000 faces. For the light body take `figure.retopo`, whose rings bend, and give it to `uv_bake.bake_hero_asset(low={body.mesh: light.mesh})` of blender-textures.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
