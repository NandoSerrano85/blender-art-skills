# Clothes that move with the figure

For a figure that moves, use `garment.py`: cloth grown from the rigged skin (through `figure.garment`), cut along clean edges, hemmed, weighted like the skin beneath, and tried in poses.

```python
import garment as g                                                  # body: figure.retopo(b), bound with motion.bind_auto
shirt = g.tshirt(body);  legs = g.trousers(body, length=1)           # sized from the joints; collar, cuffs and waist have hems
g.let_out(body, [legs, shirt])                                       # test in poses, fix at rest; list garments innermost first
g.clip_test(body, [legs, shirt])                                     # arms up, deep sit, stride, twist, or a clip's frame numbers
```

A rigid part (a buckle, a button) goes on one bone with `g.pin(buckle, legs)`. The last step of all is `hide_under`, below.

A Mask modifier is not written to a `.glb` (it is to an `.fbx`), so `hide_under` deletes faces, or pushes them 3 mm in with `how='push'`. Proved so far: a T-shirt and trousers on an adult, a child and a chibi. Skirts, coats, capes and straps are below (`loose.py`). Not here yet: socks, shoes.

`let_out` changes the garment's rest shape, so run it before `pin` and `hide_under`. `hide_under` changes the body: it is the last step.

## A place of your own

`g.from_body(body, where, offset, hem='hard', thickness=.006)`: `where(p, skin)` is given a point in the rig's space and answers how many metres inside the wanted place it lies, under 0 outside it. `min` of the limits cuts them all out cleanly. Ask whose skin it is (`skin.share(p, g.ARM)`), not how far out it is: a cut by the width of the shoulders opens the sides of a child. A tank top:

```python
import math
from mathutils import Vector
J = body.joints; H = J['neck'].z / .85; S = J['shoulder.L']             # H: about the figure's height
def tank(p, skin):
    p = skin.at(p)                                                      # measure on the skin under the cloth
    mid, radius, foot = g.neck_opening(skin, J, H)                      # the neck, as the T-shirt reads it off the skin
    neck = max(math.hypot(p.x - mid.x, p.y - mid.y) - radius, foot - .02 * H - p.z)
    armhole = Vector((abs(p.x) - S.x, p.z - S.z)).length - .04 * H
    trunk = (.5 - skin.share(p, g.ARM)) * .1 * H                        # the arm stays bare
    return min(p.z - J['hips'].z + .03 * H, neck, armhole, trunk)
top = g.from_body(body, tank, .014 * H, hem=None, name='tank')
```

It comes out with four openings from 6 heads to the toddler. On a chibi it does not work: arm and trunk are one mass there, and the skin shows in a deep sit.

`tshirt` and `trousers` refuse a shirt or trousers that come out with more or fewer openings than 4 and 3. A place of your own is not refused: count its openings yourself. Sharp corners in `where` can leave pinholes, more so with a hem: this tank top is cut without one. Garments have no UVs yet: unwrap before a picture texture. Apply the body's shape keys before dressing it: clothes are grown from the base shape and do not follow a key.

With two garments or more `clip_test` also holds them against each other (`mesh_check.layers`, hems left out) and names where one stands through another.

## Cloth that hangs free: skirt, coat tails, cape, straps

Grown cloth is as smooth as the skin. A skirt, a cape or a coat's tails are built instead by `loose.py`, as sheets through level cuts round the body: open panels with an inner side of its own paint, a few placed folds, a closed rim 3 mm thick. The figure stands 1.6 m here, facing -Y; every size is a share of its height or is read off its joints. The two examples below are each **a file of its own** (each empties the scene first: do not paste them after the clothes above). They run as printed, with the scripts folders of this skill, blender-character-animation and blender-cel-shading on `sys.path`.

```python
import bpy
import figure as f, garment as g, loose as l, motion, gait, toon

bpy.ops.wm.read_factory_settings(use_empty=True)
toon.setup()
paint = lambda name, colour: toon.toon(name, colour, kind='cloth')
fine = f.body(height=1.6, heads=6.5, material=toon.toon('skin', '#f6d3bd', kind='skin'))
body = f.retopo(fine, material=fine.mesh.data.materials[0]); bpy.data.objects.remove(fine.mesh)
rig = motion.rig('rig', body.bones); motion.bind_auto(body.mesh, rig)
H = 1.6
shirt = g.tshirt(body, offset=.01 * H, material=paint('shirt', '#f3efe6'), name='shirt')     # outside the shorts, or they show above its hem
shorts = g.trousers(body, length=.4, material=paint('shorts', '#34374f'), name='shorts')

waist, knee = l.level(body, 'waist'), l.level(body, 'knee')             # heights as shares of the figure
FOLDS = [((30, 0), 24, .075, .012), ((55, .1), 66, .055, -.013), ((140, 0), 148, .09, .016),
         ((215, 0), 208, .07, .013), ((305, .1), 296, .065, -.015)]     # (held at (angle, how far down), ends at, wide, out)
skirt = l.sheet(body, top=waist + .012, hem=knee + .055, over=[shorts, shirt], panels=l.PANELS, swing=True,
                flare=[(0, .22), (90, .2), (180, .06), (270, .2)], gap=.021, gap_top=.0055, folds=FOLDS, name='skirt',
                material=paint('skirt', '#c2455c'), inside=paint('skirt inside', '#f2d9b8'))
tails = l.sheet(body, top=waist - .012, hem=[(100, knee + .025), (150, knee - .075), (180, knee - .025), (210, knee - .075), (260, knee + .025)],
                over=[shorts, shirt, skirt], panels=[(102, 180), (180, 258)], bones=['tail L', 'tail R'], flare=.03, gap=.02, gap_top=.007, swing=skirt,
                overlap=.035, part_from=.45, name='tails', material=paint('tails', '#2f6f73'), inside=paint('tails inside', '#e7b25c'))

leather = paint('leather', '#6a4630')
belt = l.strap([body.mesh, shorts, shirt, skirt], plane=((0, 0, waist - .006), (0, 0, 1)), material=leather, name='belt')
sash = l.strap([body.mesh, shirt], plane=l.sash(body, 'L', waist + .04), material=leather, name='sash')

l.clearance(body, [skirt, tails], over=[shorts, shirt])                 # sheets innermost first
for s, under in ((belt, [body.mesh, shorts, shirt, skirt]), (sash, [body.mesh, shirt])): l.strapped(s, under)
l.unequal(skirt)

folds = l.lines(skirt, toon.creases, .0025 * H)                         # the line in each fold
for o in (body.mesh, shirt, shorts, skirt, tails, belt, sash): toon.ink(o, .0022 * H)
walk = gait.walk(rig); l.bake_swing(rig, range(walk['start'], walk['end'] + 1))
```

- **`sheet(body, top, hem, ...)`**: `top` and `hem` are a share of the height, a function of the angle, or `[(angle, share)]`; 0° is the front and 90° the figure's left. `flare=` takes `[(angle, value)]` too: little behind (.03 to .06) lets the back fall straight past the seat, more gives a straight wedge. `over=` names all that the sheet hangs over. `panels=` are angle ranges; `((0, 360),)` is a closed ring, `l.PANELS` four that overlap above and part below. `cuts=[(height, [(x, y)])]` gives level cuts by hand, and `l.cut(body, height)` reads them off a figure. A small child folds at the belly when it squats: give that skirt `gap=.026, gap_top=.009`.
- **Folds**: two or three to a panel at most, no two alike. `out` over 0 stands off with a hollow beside it, under 0 is a hollow. A fold grows from nothing at its hold and shapes the hem.
- **Coat**: the body of it is grown (`g.from_body` with a `where` that leaves the front open), `l.narrow(coat, body)` draws its sleeves in toward the wrist, its tails are a sheet with `swing=skirt`. Lapels are left off: two plain stripes looked worse than none, and a folded lapel with a notch is not built.
- **Cloak**: `collar=(height, (from, to))` starts the sheet on a ring round the neck; it lies on the back and the tops of both shoulders down to `top` and falls free from there. It swings (`swing=True` is the default with a collar; without bones it folds between the legs): its bone takes over a little more on every row, all of it at the knee, so that it does not fold at the belt. Several `panels=` share that one ring, which gives strips hanging from one shoulder. Close it with a short cord, a `strap(path=)` across the collarbones:

```python
import bpy
import figure as f, garment as g, loose as l, motion, toon

bpy.ops.wm.read_factory_settings(use_empty=True)
toon.setup()
paint = lambda name, colour: toon.toon(name, colour, kind='cloth')
fine = f.body(height=1.6, heads=6.5, material=toon.toon('skin', '#f6d3bd', kind='skin'))
body = f.retopo(fine, material=fine.mesh.data.materials[0]); bpy.data.objects.remove(fine.mesh)
rig = motion.rig('rig', body.bones); motion.bind_auto(body.mesh, rig)
H = 1.6
shirt = g.tshirt(body, offset=.01 * H, material=paint('shirt', '#f3efe6'), name='shirt')
shorts = g.trousers(body, length=.5, material=paint('shorts', '#34374f'), name='shorts')

knee, sh, neck = l.level(body, 'knee'), l.level(body, 'shoulder'), l.level(body, 'neck')
cloak = l.sheet(body, top=sh - .035, collar=([(40, neck + .022), (180, neck + .05), (320, neck + .022)], (40, 320)),
                hem=knee - .05, over=[shirt, shorts], panels=[(112, 248)], flare=.035, gap=.028, gap_top=.026, name='cloak',
                material=paint('cloak', '#8d3b3b'), inside=paint('cloak inside', '#d7a552'))
cord = l.strap([body.mesh, shirt, cloak], path=[(a, neck + z) for a, z in ((42, .018), (18, .004), (0, -.002), (-18, .004), (-42, .018))],
               width=.008, material=paint('cord', '#3f2d22'), name='cord')
l.clearance(body, [cloak], over=[shirt, shorts])
l.strapped(cord, [body.mesh, shirt, cloak])
for o in (body.mesh, shirt, shorts, cloak, cord): toon.ink(o, .0022 * H)
```

- **`strap(layers, plane= or path=)`**: lies on the outermost of `layers`, skin first, as coarsely as `strapped` passes (about 1,500 triangles for a belt, more over deep folds; `step=` and `across=` set it by hand). `sash()` gives the plane over one shoulder and under the other arm. **`laid_on(part, layers, (angle, height))`** wraps a flat part (a badge) onto them.
- **Order**: grown clothes, `let_out`, then sheets from the inside out, then straps. Give `hide_under` and `clip_test` the grown garments and no sheet: legs show between panels, and a sheet is judged by `clearance`.

**What moves.** With `swing=True` each panel has a bone of its own from the hip, turned with its thigh (a panel that opens less turns further; a back panel that reaches the knee also goes back with the shin); `bake_swing` keys them after the clip is made, and **every clip has to be baked**, or a panel keeps the last pose of the one before (for a still, `rig` takes `l.swung(rig, pose)`). A sheet with `swing=skirt` moves as the skirt does, on bones of its own. The bones are named by their piece and marked `swings` on the rig (`bones=` and `swings=` change both), so that a spring (issue 65, not here yet) can take them over under the same names. A `.glb` or `.fbx` carries the names and not the mark, so until issue 191 an engine gets only the names:

| Piece | Bones | `swings` |
|---|---|---|
| Skirt in `l.PANELS` | `skirt front L`, `skirt front R`, `skirt back L`, `skirt back R` | yes |
| Long back panel (one panel) | its `name`, e.g. `back panel` | yes |
| Coat tails | `bones=['tail L', 'tail R']` | yes |
| Cape, or cape strips | `cape`, or `cape 1`, `cape 2`, ... | yes |
| Wide sleeve ends | none yet | a little |
| Tassels, a bell on a cord, strap ends | none yet | last |
| Collars, shoulder pieces, belts | none | no |

These are not springs: nothing trails, flaps or settles, and long sleeves, hanging ends and hair are left as they are.

**What the checks see.** `clearance` tries knee up, squat, arm raised and stride (`poses=` takes poses of your own, or frames of a baked clip) and reports what stands out through a sheet that lay under it at rest, and what has a sheet inside its own limb (a shin right through a long panel). What is seen through an opening between panels is not counted. A cloak crossed by an arm alone, under 15 cm², is a should fix. A sheet with 1 edge in 250 drawn out over 2.5 times is said: it has flipped. `strapped` is a measure at rest: 2 mm, in proportion above 1.7 m.

**Limits.** No springs: nothing trails, flaps or settles, and cloth does not collide.
- Panels turn forward and back only: a leg lifted far to the side goes through.
- A sprint and a leg thrown far back come through a long panel behind.
- A skirt to the ankle shows the shin in the knee up and the stride (up to 75 cm²), and in a walk on a figure of 3 or 4 heads (150 to 300 cm²).
- On a figure of 3 heads a skirt can report up to 60 cm² at the side of the hips in a walk; look at those frames.
- One swinging panel that reaches round the side is torn by the leg: split it at 90 and 270, or leave a ring without `swing`.
- `l.trials(body, rig)` gives a fall, a landing crouch and a full spin with the panel bones turned by hand: the landing is clear, the fall and the spin are the work of springs and colliders (issue 65).

### Loose cloth: what goes wrong

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| A skirt panel like cut card | It starts as wide as it ends and falls straight from the belt | Start narrow at the waist, let `flare` open it below the hip, and place folds that reach the hem | eye |
| A slit of skin or shorts at the waist | The panels only meet edge to edge | `sheet(panels=l.PANELS)`: neighbours overlap at the top and part lower (`overlap`, `part_from`) | eye |
| A thigh through the skirt when the knee comes up, or a panel turned inside out | The sheet has only the weights of the skin, which cannot swing it | `swing=True`, and `swung()` or `bake_swing()` to turn the panels | `loose.clearance` |
| The skirt through the coat tails in a stride, though each alone is clear | The two hang on different bones | Give the outer one `swing=` the inner sheet, and check both in one call, innermost first | `loose.clearance` |
| The skirt reads as a pleated school pattern | Folds of one width and depth, evenly spaced | One broad and deep, others narrow and shallow | `loose.unequal` |
| A strap sinks into the shirt, or floats | `layers` misses something it crosses, or the clothes were changed after it was made | Name every layer, skin first; make straps last | `loose.strapped` |
| A strap that ends in the air on the chest | A path that stops short of a shoulder or a belt | `strap(plane=l.sash(body, 'L'))` is one closed loop | eye |

## Last, hide what no pose shows

```python
g.hide_under(body, [legs, shirt])                                    # the covered skin is deleted, so the .glb and .fbx agree
```

Skin up a sleeve that an eye level with it could see is taken too (50 cm² on an adult): give a larger `margin` if a picture looks up a cuff.

## What clip_test counts

Skin that was under cloth at rest, has none over it in the pose and has cloth just beneath it. Not counted: skin past a collar or a cuff, within 1 cm of a garment's edge (at 1.7 m), or inside or pressed against other skin, or less than 0.4 mm out of the cloth (on slightly tight clothes that is much of what an eye sees). A belt counts as covering while its outer side is out; give it more offset than what it is worn over, and look at the fold under the buttock in a deep sit.

- The result's `judged` is the share of the skin under each garment that was looked at; under 90 % is never `clean`. Each pose also gives `edge` and `pressed`, the area let off.
- The skin is sampled every 25 mm (at 1.7 m): a poke of a few mm² between samples is missed. Look at the renders too.
- `let_out` moves nothing on clothes with nothing to mend, and gives them back as they were, with a must fix, when it cannot mend them without drawing an edge out, crossing faces or pushing one garment through another: grow those with more offset.
- `let_out` and `hide_under` take the same `poses`. Give `hide_under` the clip's own (`poses=range(1, 25)`) if the figure squats or bends further than the built-in five.
- The edge mark `garment_edge` is not written to `.glb` or `.fbx`: test in the `.blend`.

## Numbers measured (bodies of the kit, light skin)

| Figure | Needs |
|---|---|
| Adult 7.5 heads, `age=` bodies from toddler to elder | the defaults: shirt 0.016 of the height off the skin, trousers 0.007 |
| Chibi 2.5 heads | shirt 1.6 and trousers 3 times that room, sleeves to 0.8 of the upper arm that go with the arm as one ring (both the default), and `let_out` |
| Chibi in a deep sit | 62° at the hip (`g.poses_of(body)`), not 95°: deeper, the shirt is folded between belly and thighs |
| A hem under subdivision | creased it keeps 95 % of its thickness; uncreased 63 % (hard) to 83 % (soft) |
| `hide_under` on a fit that shows 429 cm² | `delete` leaves 115, `push` 154; about 36 % of the body's faces go |
