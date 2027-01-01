# The review views: one question, one picture

The sheet looks at a finished pass. These look at one thing while it is being made, when it is cheap to change. Each writes one stamped
picture and returns its path; the path carries `.findings`, which `finding.first` and `review.sheet(findings=...)` take.

## Which view answers which question

| Question | View | When | What it finds by itself |
|---|---|---|---|
| Does this mask select what I meant? | `review.mask(obj, name)` | As soon as a mask is built: slope and height on a terrain, a painted zone, a toon step, before it mixes anything | All black or all white (must fix), one even grey, a stray point, values outside 0 to 1, a group a modifier removed |
| Which areas does each material or object take? | `review.regions(named={'water': .1})` | After a scene's materials are given out, with the names the brief uses | A named region missing or below its share (must fix) |
| Can the shapes be told apart? | `review.blackout(subject=objs)` | Before any light or colour | A subject that runs into other shapes, black all over, an empty frame |
| Is the form right, is the scatter dense enough, where are the gaps? | `review.clay()`, `review.clay(scatter=False)` | With the scatter on; without it to see the ground | A clay view that no lamp lights |
| Did each step of the build add something? | `review.stages(builder)` | Blocks, planes, softened, finished, before the next stage is begun | Nothing: look |
| Do these models belong to one world? | `review.lineup([a, b, c])` | Before they are put in one scene | One model twenty times another |
| Does the material hold up? | `review.three_lights(obj_or_material)` | Before a material is accepted; bark on the ball and the trunk before it goes on a tree | Burnt out or black under one of the lights |
| What is built outside the picture, and why? | `review.top_with_camera()` | After the layout, before detail | Objects wholly outside the frame |

`review.sheet` adds the blackout, the view from above, the regions and the masks you name, where they apply, to the right of
its eight panels. With more than 500 things drawn (a big scatter) or 500,000 faces (a dense sculpt) it leaves out all of them but the
masks, and says so: call them on their own. The line-up, the stages and the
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

- `clay`, `blackout` and `top_with_camera` draw your scene through a camera of their own and put everything back. `mask`, `regions`, `stages`,
  `lineup` and `three_lights` draw plain mesh copies in a scene of their own, which is thrown away.
- A scene with no lamp at all that comes out near black (a toon scene, a room lit by a glowing panel) gets a sun for the clay view, and the
  picture says so. Glowing meshes give no light in clay. Where the lamps burn the grey to white, the exposure is lowered for that
  picture, and it says by how much.
- The shape panel of `review.sheet` leaves the set out and names it on the panel; the numbers about the subject are of the same shape.
  `ground=` changes this panel as it changes the blackout. With too many things to look for the set, the panel says so. A sheet without
  blackout and top view says why.
- The turned views of the sheet keep one distance. What the shot holds whole should stay whole: all three step back together (an
  orthographic camera widens), the focus goes along, and the panels say how far. The camera stops in front of what is in its way, and when a
  step would show less of the subject than none, none is taken. "Still cut" is a should fix: look at the three with care. Without
  `subject=`, the group that fills most of the shot counts; in a large scene, name the subject.
- A scene that puts nothing into the render (only a rig, an empty, a lamp, a mesh without faces, a curve without thickness) is refused. A
  fog is drawn, but has no shape and no clay.
- Missing picture files, and picture nodes with no picture, are looked for in what is drawn (the materials that faces use, instances, cards
  the camera does not see), the world, lamps and the compositor. Not looked at: Displace and other modifiers, geometry nodes, Grease Pencil
  fills, strips of the sequencer.
- Near white in tones is reported as burnt out. One even colour that is not white is taken as chosen (flat toon) and only noted.
- `clay(scatter=False)` takes out whatever comes ten or more times: instances, collections, shared meshes. Fence posts and the leaves of a
  tree count too. The picture names what was taken; `keep=[...]` holds it back.
- Hair curves, point clouds, volumes, particle hair and drawn (Grease Pencil) lines have no faces to copy: `regions`, `stages`, `lineup` and
  `three_lights` say which were left out. A fog or smoke box is not painted by any view.
- The set (ground, sweep, walls, ceiling, sky) is found by a rule of thumb: large beside what stands in it, and along the top or bottom of
  the frame or down both sides; an upright wall at one side or behind everything; a floor under everything, and what lies flat on it (a rug).
  Flat pieces of one material that touch are one. Without a subject only flat things, and things the camera or most other things stand
  inside, can be set. The blackout and the view from above name what they took. A wall turned with its turn applied to the mesh is not seen
  as flat. Pass `ground=[...]` to say it yourself, or `ground=[]` for none. In the blackout the set stays grey and still hides what is behind it.
- From above, lighter is higher and a dark line marks every step in height; no lamp is used. A ceiling above the camera with nothing on it
  is left out, and a room or roof the camera stands in is cut open.
- `regions` draws every surface solid. Glass, water and leaf cards cut out by alpha count as their whole shape, and what lies behind them is
  not seen: a region missing because of that is a should fix, not a must fix.
- `mask` reads vertex groups and attributes. A mask that only exists inside a material's nodes (a rim, a toon step) is not read: store it as
  an attribute, or wire it to an emission and render that.
- `stages` removes what its builder makes. What the builder changes in objects that were there before stays changed.
- `review.lineup` looks from the front: a long animal facing the camera shows its width, not its length. Turn it first.
- `review.three_lights` uses lamps of its own and your view transform and exposure. A material that depends on the scene (world reflections,
  coordinates of another object, light linking) looks different in the scene.
- Masks and regions are drawn with the Standard view, so that AgX does not shift their values.
