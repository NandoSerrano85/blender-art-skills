# Four-legged animals

`scripts/fourlegs.py`: one skeleton, a walk, a trot and their checks. Canter, gallop, bound, birds and more than two pairs of legs are not built.

```python
import lowpoly as lp, motion as m, fourlegs as four, joints          # lowpoly is a script of blender-modeling
# the side view: loops from the rump to the nose, each (y, belly z, back z), or ((y, z) of the back, (y, z) of the belly) where the neck leans
body = lp.from_side_outline('dog', [((.36, .50), (.34, .40)), (.27, .30, .53), (.08, .31, .52), (-.08, .25, .53), (-.18, .24, .56),
    ((-.25, .62), (-.30, .38)), ((-.30, .70), (-.36, .50)), ((-.40, .69), (-.43, .52)), ((-.50, .62), (-.50, .54))],
    [.06, .17, .14, .20, .20, .13, .12, .12, .05],                                                             # how wide at each loop
    legs=[lp.leg(-.16, .10, x=.08), lp.leg(.22, .13, end='hind', x=.09)])                # stance='paw' (toes), 'hoof', 'flat' (bear), 'column' (elephant)
tail = lp.limb('tail', [(0, .34, .46, .035), (0, .45, .50, .03), (0, .54, .57, .022), (0, .60, .65, .008)], sides=6)       # (x, y, z, radius)
rig = four.fit(body, points={'tail': [(0, .34, .46), (0, .45, .50), (0, .54, .57), (0, .60, .65)]})
four.bind(body, rig)                                                                     # bind_auto, and each foot rigid on its last bone
m.bind_chain(tail, rig, ['tail.1', 'tail.2', 'tail.3'])
w = four.gait(rig, 'walk')                                                               # or 'trot'; travel=True walks off
found = four.notes(rig, mesh=body) + joints.check(rig, w['start'], w['start'] + w['frames'])
```

A mesh of your own (not from `from_side_outline`) is fitted by `points=`, in the mesh's own units, x = 0 the middle, left legs at +x:
`'front.L'` with `shoulder`, `elbow`, `wrist`, `paw`, `sole` (a hoof: `cannon`, `fetlock`, `coronet` for `paw`; a whole foot: `shoulder`, `knee`,
`ankle`, `sole`), `'hind.L'` with `hip`, `knee`, `hock`, `paw`, `sole` (a whole foot: `hip`, `knee`, `ankle`, `sole`), and the lists `spine`, `neck`
(up to the nose) and `tail`, either way round. A right leg left out is the left one mirrored.

## The skeleton

The animal faces -Y and its left is +X. The legs decide the foot: toes (`paw`), a hoof (`fetlock`, `coronet`) or a whole foot (`ankle`).

- `hips`, `spine`, `chest`, `neck`, `head`, `tail.1..3`, and a `root` that only travels.
- `shoulder.L` is the shoulder blade. It hangs from the chest, turns with its leg and slides a little down the ribs.
- The joint that looks like a backward knee is the hock, the ankle. The knee sits high, by the flank, and points forward.
- A leg drawn straight is bent a little, and says so. A joint folded the wrong way is refused.

## The gaits

| | Walk | Trot |
|---|---|---|
| Feet land | left hind, left front, right hind, right front, a quarter apart | diagonal pairs together |
| Each foot stands | 60 % of the cycle | 44 %, on whole frames rounded down |
| All feet in the air | never | at least a frame after each pair, the trunk highest |
| Speed, as v² / (g × hip height) | .15 (four hoofs .136) | .70 |
| Stride, hip heights | from the body, .9 to 1.7 (four hoofs: 1.11 where the body's own is near it) | 1.7 |
| Sway; hip drop; back bend | .018 hip heights; 3°; 2° | .006; 1°; 1° |

The trunk shifts toward the standing side, the hip of the free side hangs and the back bends a little (`gait(..., sway=0, drop=0, flex=0)` turns each off). The walk's stride is the one at which the hind foot lands on the print of the front foot; where the body is too long or too short for that, `gait` prints how far short or past it lands. A default stride is shortened until no legs of a side cross. A giraffe's build (shoulder to hip under .6 of the hip height) lands its front foot .15 of a cycle after the hind, not .25 (house; no source read).

An animal with hips under about .25 m would step in fewer than eight frames at 24 a second: its default goes slower, and says so.

A standing foot goes back at exactly `w['speed']` (also kept as `act['speed']` for an engine). Speed follows the height of the hips, so a small animal steps faster. The heel rolls up about the toe as a foot leaves.

## Measured and chosen

The sources are in `research_notes/Four legs/note.md` of the repository. Footfall order and the direction of each joint are from published work. Ground shares and speeds rest on few studies. The shoulder blade's share and slide, the bends at rest, the foot's roll and lift, the bob and nod, and the sizes of the sway, hip drop and back bend are this kit's choice.

The joint ranges (`joints.LIMITS_FOUR`, `SPREAD_FOUR`) are the means and standard deviations of 20 dogs. The rig keeps which table each leg has. On toes: past a mean is a note, two deviations further a must fix (for a cat too, though no cat was measured). A hoof or a whole foot has no table: a joint folding the wrong way is a should fix, and a dog's mean passed only a note.

## What is weak

- The sizes of sway, hip drop and back bend have no source. There is no yaw of the shoulders and hips against each other beyond the sway.
- Feet are stiff: no fetlock sinking under load, no toes spreading or bending at push-off. Left and right are exact copies, and the head only nods.
- The joint angles were not held against published curves of a walk or trot.
- `notes` compares the leg bones from the elbow and knee down: thick feet can still touch, and a folded fore foot can cut its own upper arm. Look at the clip.
- An animal given tail points but no tail mesh has tail bones outside its skin, and `bind` gives them a little of the rump. A rig check that asks for bones inside the skin names them, and may name a long head.
- At few frames a cycle wrist and hock turn 40 degrees in a frame, and the trot's feet stand a smaller share than the table's.
- `four.bind` gives each lower bone its own skin and blends only about a leg's thickness at a joint: a soft, boneless lower leg (a plush toy) needs its weights painted.
- `four.bind` takes leg weights off the belly, the flank and the neck along lines drawn from the rig (house). A very deep or very fat body may need them painted.
- Three legs, six legs and birds are not built: a leg left out is the other one mirrored.

## Pitfalls

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| An animal's leg bends like a person's, with a backward knee by the paw | The hock, which is the ankle, was taken for the knee | Put the knee high by the flank, pointing forward; the backward joint lower down is the hock | `fourlegs.fit`, `fourlegs.notes` |
| The feet of a walk move in pairs, or in the wrong order | Each leg was keyed by eye | `fourlegs.gait`; a walk is left hind, left front, right hind, right front | `fourlegs.notes` |
| A standing paw or hoof creeps over the ground | Smoothed weights of the long bone above reach into the short foot, or the clip was changed by hand | `fourlegs.bind` makes each foot rigid; key the gait again | `fourlegs.notes` |
| The front legs swing from the middle of the chest | The elbow was drawn high inside the body | Draw the elbow at the bottom of the chest | `fourlegs.notes` |
| An animal is faulted against a person's joints, or a person against a dog's | The skeleton was built by hand with people's names, or the other way round | Fit an animal with `fourlegs.fit`: the table goes with the rig, not with its names | `joints.check` |
