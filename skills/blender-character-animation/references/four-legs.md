# Four-legged animals

`scripts/fourlegs.py`: one skeleton, a walk, a trot and their checks. Canter, gallop, bound, birds and more than two pairs of legs are not built.

```python
import motion as m, fourlegs as four, joints
rig = four.fit(body)                        # obj['joints'] of lowpoly.from_side_outline; else points={'front.L': {...}, 'hind.L': {...}, 'neck': [...], ...}
four.bind(body, rig)                        # bind_auto, and each foot rigid on its last bone
m.bind_chain(tail, rig, ['tail.1', 'tail.2', 'tail.3'])       # a tail that is its own mesh
w = four.gait(rig, 'walk')                  # or 'trot'; travel=True walks off; speed= and stride= in metres
four.notes(rig, mesh=body); joints.check(rig, w['start'], w['start'] + w['frames'])
```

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
| Speed, as v² / (g × hip height) | .15 | .70 |

A standing foot goes back at exactly `w['speed']` (also kept as `act['speed']` for an engine). Speed follows the height of the hips, so a small animal steps faster. The heel rolls up about the toe as a foot leaves.

## Measured and chosen

The sources are in `research_notes/Four legs/note.md` of the repository. Footfall order and the direction of each joint are from published work. Ground shares and speeds rest on few studies. The joint ranges (`joints.LIMITS_FOUR`) were measured on dogs. The rig keeps which table each leg has: on toes, the dog's, and passing it is a must fix (for a cat too, though it was not measured on cats). A hoof or a whole foot has no table: a joint folding the wrong way is a should fix, and a dog's range passed is only a note. The shoulder blade's share, the bends at rest, the foot's roll and lift, the bob and nod are this kit's choice.

## What is weak

- The trunk moves in the side plane only. The shift of hips and chest over the standing legs in the walk is missing (no source gave its size), and so are yaw and side bending.
- A flat-footed hind leg (a bear) sinks the hips about an eighth of their height in the trot.
- At few frames a cycle the trot's feet stand a smaller share than the table's, and a knee or elbow can open fast before landing. Look at the clip.
- `four.bind` takes leg weights off the belly, the flank and the neck along lines drawn from the rig (house). A very deep or very fat body may need them painted.

## Pitfalls

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| An animal's leg bends like a person's, with a backward knee by the paw | The hock, which is the ankle, was taken for the knee | Put the knee high by the flank, pointing forward; the backward joint lower down is the hock | `fourlegs.fit`, `fourlegs.notes` |
| The feet of a walk move in pairs, or in the wrong order | Each leg was keyed by eye | `fourlegs.gait`; a walk is left hind, left front, right hind, right front | `fourlegs.notes` |
| A standing paw or hoof creeps over the ground | Smoothed weights of the long bone above reach into the short foot, or the clip was changed by hand | `fourlegs.bind` makes each foot rigid; key the gait again | `fourlegs.notes` |
| The front legs swing from the middle of the chest | The elbow was drawn high inside the body | Draw the elbow at the bottom of the chest | `fourlegs.notes` |
| An animal is faulted against a person's joints, or a person against a dog's | The skeleton was built by hand with people's names, or the other way round | Fit an animal with `fourlegs.fit`: the table goes with the rig, not with its names | `joints.check` |
