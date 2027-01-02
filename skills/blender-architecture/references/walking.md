# Can a person get there: walk.py

## What is measured

The level as it renders (children, modifiers, instances) is cut into upright lines 15 cm apart, and 5 cm apart along walls, edges and
anywhere a few centimetres decide. On each line, every face that is level enough is a floor. A person can stand there when nothing is
nearer than half their width between a step and their height over it (the distance to each face is exact), and the place is not inside
a closed solid. A place refused by less than 4 cm is moved straight away from the thing and judged again, so that a door as wide as the
walker is found wherever it falls. Neighbouring places join when the rise is no more than a step, or the slope no more than the limit.
A thing beside the walker counts only when it is higher than a step plus its distance, so that the treads of a stair going up do not.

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
- A crack of up to about 5 cm is strided over, a wider gap is not.
- A surface with no closed shape (a sheet, a leaf) is in the way but has no inside. A solid with a hole in its mesh is treated so too.
- Grass and flowers of blender-nature are walked through; a tree is not, and its branches are never floors. Mark anything else that is
  walked through with `obj['walk through'] = True`, or name it in `through=`. People of the kit and scale figures are walked through.
- It is a check and a sketch, not an engine's navigation mesh. A `-navmesh` mesh for Godot is not written.

## Streets from the modular kit

Streets placed with `kit.place` (pull request 194) can be checked as they stand: its door pieces are leaves, `doors='open'` included.
Their pieces are open-sided and full of small faces, so they cost far more than a house of `house.py`: on the example street of ten
houses (60 × 60 m with its ground, 95 000 triangles) all eleven front doors are reached from the street with `doors='open'` in about 2.5
minutes, and with the doors shut each is named in a little over 3. Give fewer `objs=` or goals in the district in question for a quicker answer.

## Size limit and cost (Blender 5.3.1, one processor core)

A level may have 2 000 000 cells, about 210 × 210 m at `cell=.15` and twice that a side at `cell=.3`; a larger one is refused before the
work starts, and one over 2500 m² prints its size first. On such a level, why a goal is not reached is asked only round the place that
is blocked (2500 m² at most), not over the whole level again.

| Level | All goals reached | A goal not reached |
|---|---|---|
| A cottage on its ground | about 1.5 s | about 10 s |
| 200 × 200 m of ground, 200 sheds | 28 s, 1.9 GB | 32 s, 1.9 GB |
| the same cut in two halves by a wall with one narrow gap | | 60 s, 2.0 GB |

The last is the hard case: both sides are large, and the search has to run the length of the wall. For a large level give `objs=` the
district in question, or `cell=.3` for a first look.
