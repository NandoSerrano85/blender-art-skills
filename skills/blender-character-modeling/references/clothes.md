# Clothes that move with the figure

For a figure that moves, use `garment.py`: cloth grown from the rigged skin (through `figure.garment`), cut along clean edges, hemmed, weighted like the skin beneath, and tried in poses.

```python
import garment as g                                                  # body: figure.retopo(b), bound with motion.bind_auto
shirt = g.tshirt(body);  legs = g.trousers(body, length=1)           # sized from the joints; collar, cuffs and waist have hems
band = g.from_body(body, where, offset, hem='hard', thickness=.006)  # your own place: where(p, skin) metres inside it; skin.share(p, g.ARM)
g.let_out(body, [legs, shirt])                                       # test in poses, fix at rest; list garments innermost first
g.clip_test(body, [legs, shirt])                                     # arms up, deep sit, stride, twist, or a clip's frame numbers
g.pin(buckle, legs)                                                  # rigid parts on one bone
g.hide_under(body, [legs, shirt])                                    # last: skin that no pose shows is deleted, so the .glb and .fbx agree
```

A Mask modifier is not written to a `.glb` (it is to an `.fbx`), so `hide_under` deletes faces, or pushes them 3 mm in with `how='push'`. Proved so far: a T-shirt and trousers on an adult, a child and a chibi. Not here yet: skirt, jacket, socks, shoes, cape, loose cloth.

`let_out` changes the garment's rest shape, so run it before `pin` and `hide_under`. `hide_under` changes the body: it is the last step.

## A place of your own

`where(p, skin)` is given a point in the rig's space and answers how many metres inside the wanted place it lies, under 0 outside it. `min` of the limits cuts them all out cleanly. A tank top:

```python
J = body.joints; H = J['neck'].z / .85; S = J['shoulder.L']             # H: about the figure's height
def tank(p, skin):
    p = skin.at(p)                                                      # measure on the skin under the cloth
    neck = math.hypot(p.x, p.y - J['neck'].y) - .035 * H                # the round opening at the neck
    armhole = Vector((abs(p.x) - S.x, p.z - S.z + .01 * H)).length - .07 * H
    side = max(.85 * S.x - abs(p.x), p.z - (S.z - .07 * H))             # the sides close below the armhole
    return min(p.z - J['hips'].z + .03 * H, neck, armhole, side, S.x - abs(p.x))   # nothing past the shoulder joint
top = g.from_body(body, tank, .012 * H, hem=None, name='tank')
```

`tshirt` and `trousers` refuse a shirt or trousers that come out with more or fewer openings than 4 and 3. A place of your own is not refused: count its openings yourself. Sharp corners in `where` can leave pinholes, more so with a hem: this tank top is cut without one.

With two garments or more `clip_test` also holds them against each other (`mesh_check.layers`, hems left out) and names where one stands through another.

## What clip_test counts

Skin that was under cloth at rest, has none over it in the pose and has cloth just beneath it. Not counted: skin past a collar or a cuff, within 1 cm of a garment's edge (at 1.7 m), or inside or pressed against other skin. A belt counts as covering while its outer side is out; give it more offset than what it is worn over, and look at the fold under the buttock in a deep sit.

- The result's `judged` is the share of the skin under each garment that was looked at; under 90 % is never `clean`. Each pose also gives `edge` and `pressed`, the area let off.
- The skin is sampled every 25 mm (at 1.7 m): a poke of a few mm² between samples is missed. Look at the renders too.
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
