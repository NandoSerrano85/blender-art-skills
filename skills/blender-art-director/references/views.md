# The review views: one question, one picture

The sheet looks at a finished pass. These look at one thing while it is being made, when it is cheap to change. Each writes one stamped
picture and returns its path; the path carries `.findings`, which `finding.first` and `review.sheet(findings=...)` take.

## Which view answers which question

| Question | View | When | What it finds by itself |
|---|---|---|---|
| Does this mask select what I meant? | `review.mask(obj, name)` | As soon as a mask is built: slope and height on a terrain, a painted zone, a toon step, before it mixes anything | All black or all white (must fix), one even grey, values outside 0 to 1 |
| Which areas does each material or object take? | `review.regions(named={'water': .1})` | After a scene's materials are given out, with the names the brief uses | A named region missing or below its share (must fix) |
| Can the shapes be told apart? | `review.blackout(subject=objs)` | Before any light or colour | A subject that runs into other shapes, black all over, an empty frame |
| Is the form right, is the scatter dense enough, where are the gaps? | `review.clay()`, `review.clay(scatter=False)` | With the scatter on; without it to see the ground | A clay view that no lamp lights |
| Did each step of the build add something? | `review.stages(builder)` | Blocks, planes, softened, finished, before the next stage is begun | Nothing: look |
| Do these models belong to one world? | `review.lineup([a, b, c])` | Before they are put in one scene | One model twenty times another |
| Does the material hold up? | `review.three_lights(obj_or_material)` | Before a material is accepted; bark on the ball and the trunk before it goes on a tree | Burnt out or black under one of the lights |
| What is built outside the picture, and why? | `review.top_with_camera()` | After the layout, before detail | Objects the camera does not see at all |

`review.sheet` adds the blackout, the view from above, the regions and the masks you name, where they apply, to the right of
its eight panels. The line-up, the stages and the
three lights need to be told what to show, so they stay their own calls.

## Review checklist

1. Every mask was looked at alone when it was made.
2. Everything the brief names is in the regions view with the share it needs.
3. In the blackout the subject can be named and stands free.
4. In clay the scatter has the density meant, no bare patches by accident, nothing floating.
5. Each material was seen under the three lights.
6. In the line-up every model has its real height.
7. From above, nothing costly stands outside the camera's view without a reason.
8. The sheet has no must fix left, and you have written down the three worst faults you see.

## How they work, and what they do not show

- `clay`, `blackout` and `top_with_camera` draw your scene through a camera of their own and put everything back. A scene with no lamps at all that
  comes out near black (toon materials) gets a sun for the clay view only. `mask`, `regions`, `stages`,
  `lineup` and `three_lights` draw plain mesh copies in a scene of their own, which is thrown away.
- Hair curves, point clouds and volumes have no mesh to copy: `regions` says which were left out; `stages`, `lineup` and `three_lights` leave
  them out in silence when the object has faces too.
- The set (ground, sweep, walls, sky) is found by a rule of thumb: much larger than what stands in it, and along the top or bottom of the
  frame or down both sides. The blackout names what it took. Pass `ground=[...]` to say it yourself, or `ground=[]` for none.
- `mask` reads vertex groups and attributes. A mask that only exists inside a material's nodes (a rim, a toon step) is not read: store it as
  an attribute, or wire it to an emission and render that.
- `review.lineup` looks from the front: a long animal facing the camera shows its width, not its length. Turn it first.
- `review.three_lights` uses lamps of its own and your view transform and exposure. A material that depends on the scene (world reflections,
  coordinates of another object, light linking) looks different in the scene.
- Masks and regions are drawn with the Standard view, so that AgX does not shift their values.
