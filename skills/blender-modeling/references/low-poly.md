# Low poly: characters, animals and props to a triangle budget

Box modelling, as data. `scripts/lowpoly.py` builds it; `mesh_check.check(objs, budget=1500)` holds it. Faces -Y, floor Z = 0, metres.

## Order of work
1. **Budget first.** A small animal 500 to 1,500 triangles, a mobile prop 100 to 600. Give each builder its share; they never exceed it.
2. **Reference up**, if there is a drawing or photograph: `lp.reference('side.png', 'side', height=.55)`. Faded, locked, never rendered. A side picture
   has the nose to the left. Measuring the drawing and laying renders over it is `drawing.py` of blender-art-director.
3. **Trunk, neck and head as one strip** from the side outline: one loop where the outline bends, no others. Then widths, widest at the ribs.
4. **Legs** out of the belly faces, placed with their joints. Elbows and hocks before anything else.
5. **Ears, tail, horns, eyes** last, as separate pieces. **Wings, mane, hood, saddle** grown from the body's own faces.
6. **Colour** by faces, then `lp.compare(body)`, `mesh_check.check(objs, closed=True, budget=...)` and a look from three sides.

```python
import lowpoly as lp, mesh_check
body = lp.from_side_outline('fox',                      # (y, z_low, z_high), tail to nose; leaning loops: ((y, z) back, (y, z) belly)
    [(.25, .27, .34), (.18, .235, .40), (.04, .245, .385), (-.09, .19, .395), (-.17, .185, .42),
     ((-.215, .465), (-.265, .285)), ((-.27, .535), (-.295, .355)), ((-.355, .51), (-.36, .355)), (-.40, .372, .452), (-.49, .385, .418)],
    [.08, .17, .135, .185, .18, .125, .195, .17, .075, .032],                      # widths
    legs=[lp.leg(-.135, .085, x=.07), lp.leg(.155, .11, end='hind', x=.08)], budget=1000)
tail = lp.limb('tail', [(0, .22, .33, .03), (0, .40, .255, .082), (0, .585, .20, .008)], sides=8, budget=120)
ears = lp.limb('ears', [(.052, -.285, .49, .044, .024), (.083, -.268, .64, .003)], sides=4, mirror=True, budget=60)
lp.colour(body, '#d4651f')
lp.colour(body, '#f3ecdc', where=lambda c, n, part: part == 'body' and n.z < -.25 and c.y < -.08)
lp.colour(body, '#3a2418', where=lambda c, n, part: part.endswith('leg') and c.z < .125)
mesh_check.check([body, tail, ears], closed=True, budget=1500)
```

| Builder | For |
|---|---|
| `from_side_outline(name, points, widths, legs=, budget=, sides=, round=)` | Animals and one-mesh mascots: trunk, neck and head in one skin, legs welded in |
| `ring_body(name, profile_side, profile_top, rings=)` | The same from two profiles that need not share points; `upright=True` for an egg, a sack, a standing mascot |
| `leg(y, width, end=, stance=, x=, joints=)` | `'paw'`, `'hoof'`, `'flat'`, `'bird'`; front elbows sit at the chest's underside, hind knees forward, hocks back; `mass=1.1` swells a shoulder or haunch |
| `limb(name, points, sides=, mirror=)` | Tails, ears, horns, arms, toes, eyes: `(x, y, z, radius)` or `(x, y, z, wide, deep)` |
| `shell(name, obj, where, thickness, lift=, move=)` | Wings, hoods, manes, collars: they follow the surface exactly |
| `colour(obj, '#rrggbb', where=)` | One material a colour, no textures |
| `palette(objs, 'colours.png')` | One picture of swatches and one material instead, for one draw call |

`where(centre, normal, part)`: parts are `body`, `front leg`, `hind leg`, `first end`, `last end` (the end caps: a tail tip, a nose), and for limbs
and shells their own name. The faces round a leg root belong to the leg, not to `body`.

## One number at a time
An animal takes 40 to 55 numbers: a dozen loops, their widths, the legs. Take them; a crooked animal from 20 saves nothing. What matters is that
a change stays one change, so write the animal as a function: `fox(leg=.0, muzzle=1.0, fat=1.0)` adds `leg` to every height of the trunk, scales
the nose loops about the face and multiplies the widths; tail, ears and eyes follow from the same numbers. Then turn one and check again: closed, in
budget, soles on the floor. A leaning loop that twists far from its neighbours makes bent faces; `mesh_check` says where.

## What makes it read
- **Look at 64 pixels** from the side. If the species is not plain, change the outline, not the detail: longer ears, a deeper chest, a tail that leaves the body.
- **No tube legs.** The stances step the widths down and put the joints off the straight line. Your own `joints=` should too.
- **A face** needs three things: eyes that catch the light (a dark gem with a white glint), a nose or beak in another colour, and one patch of
  colour that frames them (muzzle, mask, hood).
- **Colour in big areas** that end on a loop: belly, socks, tail tip. A border across the middle of a face is not possible; add a loop there.
- **Scale**: put things side by side on one floor before calling any of them done.

## Budget
Every builder prints what it spent and where, and takes fewer sides when the budget asks (the trunk from 16 round down to 8). When even the coarsest
is over, the error says the smallest budget that works. `mesh_check.check(objs, budget=n)` counts as an engine will, modifiers and instances in, and
names the parts that cost most. A Subdivision modifier multiplies by four a level: leave it off.

## For a rig
`body['joints']` holds the leg joints in metres (`front.L`: elbow, wrist, ...; `hind.L`: knee, hock, ...). There is a loop at each, so the leg can bend
there. Skeletons for four-legged animals are not built yet.
