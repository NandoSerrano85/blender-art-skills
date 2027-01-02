# Can a person get there: walk.py

## What is measured

The level as it renders (children, modifiers, instances) is cut into upright lines 15 cm apart, and 5 cm apart along walls, edges and
anywhere a few centimetres decide. On each line, every face that is level enough is a floor. A person can stand there when nothing is
nearer than half their width between a step and their height over it (the distance to each face is exact), and the place is not inside
a closed solid. A place refused by less than 4 cm is moved straight away from the thing and judged again, so that a door as wide as the
walker is found wherever it falls. Neighbouring places join when the rise is no more than a step, or the slope no more than the limit.
A thing beside the walker counts only when it is higher than a step plus its distance, so that the treads of a stair going up do not.

A goal is reached from a place within `radius` (0.4 m) of it with no wall between, and where a floor lies at the goal's own height, only
from within a step of that floor. A goal held up to 1.5 m over its floor is meant for the floor below it. The ground is not part of a
house: `house.build` alone has nothing to stand on outside it.

## What stopped the walker

One limit is lifted at a time: headroom, width, step, slope; a door is tried by leaving the leaves out. When no one of these opens the
way, more than one thing is in it: the first on the way is named, and the message says so. Where that cannot be found either, the reason
given is the thing standing most in the way, or "not certain". A low thing in a narrow place can be read either way: look at the picture.

Things that render but are hidden in the viewport, and modifiers on in one and off in the other, are a `must fix` by name: the check sees
the viewport, and its answer may be wrong. A closed shell round the level (a sky, a fog or water volume) makes all of it solid: it is
named, pass it in `through=`.

## The walkers

| `person=` | width | height | step | slope |
|---|---|---|---|---|
| `adult` | 0.60 m | 1.80 m | 30 cm | 35° |
| `child` (about 8) | 0.45 m | 1.35 m | 22 cm | 35° |
| `chibi` (2.5 heads, 1 m) | 0.60 m | 1.05 m | 16 cm | 35° |
| `wheelchair` | 0.75 m | 1.40 m | 1.5 cm | 4.8° |

Give your own as `person={'width': .5}` (the rest from the adult) or `walk.person('child', height=1.2)`.

**(M)** measured on the bodies of the character kit with the arms hanging (`figure.body`, `arms=88`): an adult of 1.75 m is 0.49 m wide
and 0.31 deep, a child of 8 (1.32 m) 0.34 by 0.23, a chibi of 1 m 0.54 wide with a head of 0.31 without hair. **(H)** our choice: the
width in motion is the body plus about 5 cm of sway on each side (the chibi's hands already stand out); the height has a few
centimetres over the body. The adult's step is what one walks up without a hand, more than a stair may be (`house_check.stairs` judges
stairs: a rise of 22 cm at most). The child's is the adult's scaled by the leg; the chibi's is set so that it climbs the house kit's own
steps of 15 cm. A slope of 35° is under the 42° of the steepest private stair.

**(S)**, read in a web search's summary and not in the rule's own text: a wheelchair ramp is at most 1 in 12 (4.8°), a threshold at
most 13 mm high, a door's clear opening at least 815 mm in the United States (ADA 2010, [access-board.gov](https://www.access-board.gov/ada/chapter/ch04/))
and 775 mm for an entrance in England (Approved Document M). The preset's 0.75 m passes both.

## Close to the limit

A goal that would be reached with 4 cm less width, 3 cm less height, 1 cm more step or 3 % more slope is a `note`, not a `must fix`.

## What it does not do

- A walker goes both ways: no jumping down, climbing, swimming, ladders or lifts. Nothing opens a door by itself: a shut leaf is named
  (`shut door (house door 4 leaf)`); turn it, or pass `doors='open'` to leave every leaf out, as a game that opens its doors. A leaf is an
  object marked as one by `house.py` or by a kit piece on the `doors` layer; a slab of your own is a thing like any other.
- A floor narrower than 30 cm is a ledge: the top of a wall or a thin beam is not walked. Beyond that the floor is asked for under the
  middle of the walker only, so a plank of 30 cm is walked, and so is the very edge of a wide floor beside a drop.
- A crack is strided over: see the cell sizes below.
- A wall between a place and the goal is found by the faces between. A face of an open surface (a sheet, a box with a side missing) is a
  wall by itself, so a goal inside an open box is reached only from its open side.
- Under a sloping roof or a wide table `width` or `step` may mean headroom.
- A surface with no closed shape (a sheet, a leaf) is in the way but has no inside. A solid with a hole in its mesh is treated so too.
- Grass and flowers of blender-nature are walked through; a tree is not, and its branches are never floors. Mark anything else that is
  walked through with `obj['walk through'] = True`, or name it in `through=`. People of the kit and scale figures are walked through.
- It is a check and a sketch, not an engine's navigation mesh. A `-navmesh` mesh for Godot is not written.

## Cell sizes

Measured for the adult (0.6 m), each at several places on the grid.

| `cell=` | gap strided over | door of 0.60 m and up | door of 0.57 m |
|---|---|---|---|
| 0.05 | up to 2 cm, at times 4 | reached | close to the limit |
| 0.10 | up to 3 cm, at times 8 | reached | close to the limit |
| 0.15 (usual) | up to 5 cm, at times 12 | reached | close to the limit |
| 0.30 | up to 10 cm, at times 25 | 0.60 and 0.61 at times "close" | at times a fault |

At 0.30 the answer is wrong in both directions (it also steps past a thin fence higher than the step): use it to find gross faults only,
and trust neither its yes nor its no.

## Streets from the modular kit

Streets placed with `kit.place` (pull request 194) can be checked as they stand: its door pieces are leaves, `doors='open'` included.
Their pieces are open-sided and full of small faces, so they cost far more than a house of `house.py`: on the example street of ten
houses (60 × 60 m with its ground, 95 000 triangles) all eleven front doors are reached from the street with `doors='open'` in about 75 s,
and with the doors shut each is named in about 2 minutes. Give fewer `objs=` or goals in the district in question for a quicker answer. One
dense object is enough to be slow (a ball of 82 000 triangles: about 40 s and 1 GB): give `objs=` with a simple stand-in for it.

## Size limit and cost (Blender 5.3.1, one processor core)

A level may have 2 000 000 cells, about 210 × 210 m at `cell=.15` and twice that a side at `cell=.3`; a larger one is refused before the
work starts, and one over 2500 m² prints its size first. On such a level, why a goal is not reached is asked only round the place that
is blocked (2500 m² at most), not over the whole level again; where the way through lies outside that window, the mark and the reason
can be wrong, though the goal is rightly not reached.

The picture of a dense level can take longer than the check, as it judges the other limits too.

| Level | All goals reached | A goal not reached |
|---|---|---|
| A cottage on its ground | about 1.5 s | about 10 s |
| 200 × 200 m of ground, 200 sheds | 27 s, 1.9 GB | 30 s, 1.9 GB |
| the same cut in two halves by a wall with one narrow gap | | 44 s, 2.0 GB |

The last is the hard case: both sides are large, and the search has to run the length of the wall. For a large level give `objs=` the
district in question, or `cell=.3` to find gross faults.
