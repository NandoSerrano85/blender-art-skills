---
name: blender-character-animation
description: Rig and animate characters, creatures and props in Blender with Python - skeletons from a list of points, dependable skin weights, posing in plain degrees, anticipation and follow-through, tails, ears and hair that arrive late, squash and stretch, clean seamless loops, anime timing on twos, contact sheets, and export to WebP, GIF, MP4 or glTF. Hides the Blender 5 change to slotted actions. Use whenever something made in Blender has to move - an idle, walk, wave, jump, avatar animation, looping GIF or game clip, a run with a sword, an attack, a spell, flight or telekinesis - and when motion looks stiff, floaty, robotic or jumps at the loop.
---

# Blender character animation

## Running the scripts

They are plain Python for Blender 5.0 and later (tested on 5.0, 5.1, 5.2 LTS and 5.3). Blender 4 and older are not supported: the scripts stop with an error there. Any agent can use them, in whichever way it can reach Blender:

- **Blender from a terminal:** `blender -b -P your_scene.py`, with `sys.path.insert(0, '<this skill>/scripts')` at the top.
- **No Blender installed:** `pip install bpy` (it needs the Python version that the package names), then run the file with that Python.
- **A Blender MCP or add-on that runs code:** if Blender is on the same computer, add the path as above. If it is on another one, send the text of the script first, for example `exec(compile(text, 'build.py', 'exec'), globals())`, then your own code. Work in a new scene or a saved copy, never over someone's open work.

```python
import motion as m
r = m.rig('fox', bones)                                # {name: (head, tail, parent)}, or .bones from figure.body()
m.bind(eye, r, 'head')                                 # rigid parts: eyes, helmet, buttons
m.bind_chain(tail, r, ['tail.1', 'tail.2', 'tail.3'])  # tubes: tails, sleeves, hair
m.bind_auto(body, r);  m.copy_weights(body, shirt, r)  # one-skin figures, then the clothes on them
m.carry_weights(cage, light, r)                        # a finer skin of the same shape takes the weights of a coarser, bound one
m.hinge(r);  m.twist(r, 'forearm.L')                   # after binding: knees and elbows stay full (Rig notes); two bones share the turn of the wrist, or it wrings thin (74% of its girth without, 91% with)
m.clip(r, 'idle')                                      # before the first pose, because the keys go into the clip that is current; again with a new name before the poses of the next clip
m.pose(r, 'head', {1: (0,0,0), 9: (12,0,0), 14: (-6,0,0), 25: (0,0,0)})     # frame: degrees about the world's x, y, z
m.follow(r, ['tail.1', 'tail.2', 'tail.3'], loop=24);  m.check_loop(r, 24, posed=True)      # posed: the skeleton as it stands, not only the curves; loop_notes: the same as findings
m.ik(r, 'shin.L')                                      # a foot that stays put: move its handle 'shin.L.ik' with pose(move=...)
m.export_gltf('/tmp/fox.glb', r)                       # for games and the web: this character only, clips from time 0, and a report of what the file holds
m.export_fbx('/tmp/fox.fbx', r)                        # for Unreal, Unity, Maya: metres, triangles, pictures inside the file, and the same kind of report
m.moments(r, 'idle', '/tmp/moments.png')               # the frames that matter on one sheet: first, extremes, take-off and landing, fastest, and the seam of the loop
m.foot_strip(r, 'shin.L', '/tmp/foot.png', 1, 24)      # the planted foot on every frame: a ring where it is, a line where it first stood
paths = m.frames('/tmp/f', 1, 24);  m.strip(paths, '/tmp/sheet.png');  m.join(paths, '/tmp/idle.webp')      # m.frames('/tmp/f', at=[1, 9, 14]): only those frames
m.join(paths, '/tmp/look.webp', times=3)               # the file to open and watch
```

`pose` turns bones about the world's axes at rest, whichever way they were drawn: for a figure facing -Y, x nods, z turns, y tilts (also on an imported person whose bones have Y up; any other rig that is turned in its object: its own axes). On a person's rig it refuses what no measured person does, unless `meant=True` (numbers and sources: `references/joints.md`). `walk` and `jump` key plain bones, and stop at Euler bones, IK and control rigs.
```python
import joints, gait;  joints.raise_arm(r, 'L', {1: 0, 12: 90}, elbow=90, turn=90)      # collarbone included; also bend_elbow, bend_knee, look(r, {1: (0,0,0), 12: (10,50,0)}), bend(r, {1: 0, 20: 60}, hang=True) for hanging arms
joints.check(r);  joints.balance(r)                              # the whole clip against what joints do; would this held pose fall over? Bones under other names: names={'leg.L': 'L_UpLeg', ...}
w = gait.walk(r);  gait.walk_notes(r)                            # one cycle on the spot: move the figure at w['speed']; travel=True walks off. The notes judge any walk. Likewise gait.jump(r, height=.3) and jump_notes(r). Both leave the scene's frame range: set frame_end to w['end'] - 1 before a render
```
**Walk, jog and sprint from a table** (a game's clips; 0.4 to 9 m/s on an adult; any age; chibis from 3 heads, whose hands pass through their thighs): `w = m.gait(r, 'jog', speed=2.5)`, then `m.gait_notes(r)`. For a walk at its own pace take `gait.walk`, which follows a measured table joint by joint; take `m.gait` for another speed and for runs. The standing foot goes back at exactly `w['speed']`; `travel=True` moves the figure. A run for a game: 60 frames a second, or the exported feet cut into the floor between frames. Moves with a story (a limp, a sneak) are held keys. Numbers: `references/joints.md`, "Computed gaits".

## Order of work

1. **Say it as beats.** "It notices the light, leans in, jumps back." Each beat needs one clear pose.
2. **Key poses only,** held, no in-betweens. Look at the contact sheet. If the story is not clear in four pictures, movement will not make it clear.
3. **Timing.** Move the poses in time before adding any. A blink takes 3 to 5 frames, a head turn 8 to 12, a step 12 to 16, a hop 16 to 24, at 24 a second. Holds are part of the action: about half of good acting is stillness.
4. **Anticipation and settling.** A small move the opposite way first, a small overshoot after. The bigger the action, the longer the wind-up.
5. **Offsets.** Nothing starts or stops together. Hips lead, then chest, head, arms, fingers, each two or three frames later.
6. **Follow-through** last, with `follow()`: tails, ears, hair, straps. Then loop, check, render.

## What makes motion alive

- **Weight:** gather quickly, hang at the top, land hard. Equal spacing looks like floating.
- **Arcs:** hands and heads travel in curves. Straight paths belong to machines.
- **Squash and stretch** keeps volume (`stretch=` does). Ten percent for realism, thirty for cartoon. Stretch along the motion, squash on contact, only for a frame or two.
- **Eyes lead.** They move two to four frames before the head, and a blink hides a large turn.
- **Idle is not breathing alone.** Chest and shoulders rise a little, the head counters it, weight shifts once, something looks around.
- **Exaggerate, then take back a fifth.** Motion shrinks on small screens. For an avatar at 100 pixels, double what looks right at full size.

## Loops

First and last key hold the same value, and the clip is rendered one frame short of the repeat. A clip for a game is the opposite: it keeps the repeated pose as its last key. `check_loop` compares both position and speed at the join; with `posed=True` also of the skeleton as constraints, IK and drivers leave it, which is where a loop with sound curves still jumps. Springs start from rest and so never close by themselves: `follow` runs the clip four times and keeps the last. If a movement truly travels (a wheel, a windmill), end on a turn that looks the same as the start, with linear keys: a quarter turn for four blades.

## Running with a sword

`runs.run(rig, 'trail')` keys a run with the sword drawn, `'ready'` one with it sheathed and both hands on it, `'travel'` one with it sheathed and one arm free, on a `figure.body` rig built with `runs.with_sword(body.bones)`. It returns the speed at which the feet do not skate, and in `notes` what came out wrong; it is made for figures of 5 to 8 heads. The rule behind all three: the legs run, the hand on the weapon stays locked near the hip. Before changing them or keying another carry, read `references/sword-runs.md`.

## Attacks and spells

Four poses: wind-up, swing, hit, settle. The strike is 1 to 4 frames for every weapon; a heavy one has a longer wind-up and a longer hold, never a slower swing. For timings by weapon, casting, and a sword with magic on it, read `references/combat.md`. For hovering, flying and moving things with the mind, read `references/flight-and-telekinesis.md`.

## Anime timing

`on_twos(r)` holds every drawing for two frames (a figure that travels then slides its standing foot a little). Leave the camera and effects on ones. Use threes for calm moments and ones for the fastest action. Do not use it for soft 3D looks: there it reads as a stutter. A drawn face that changes by swapping pictures (a blink, mouth shapes) is a face sheet: `sheet.py`, `references/face-sheets.md`.

## Rig notes

- Few bones, well placed: hips, spine, chest, neck, head, a collarbone and three bones to an arm, three and a toe to a leg. Joints sit where the body's are, not in the middle of the flesh: the hip joint in the front half of the pelvis, the pelvis bone starting between the hip joints, the ankle over the back third of the foot. `figure.body` gives these; `joints.raise_arm` lifts the collarbone with the arm, as a person does.
- Name sides from the character's own left (+X when it faces -Y), with `.L` and `.R`. Four-legged animals: read `references/four-legs.md`, then `fourlegs.fit(body)`, `fourlegs.bind(body, rig)`, `fourlegs.gait(rig, 'walk')` or `'trot'`, `fourlegs.notes(rig, mesh=body)`; `joints.check` knows an animal's rig from a person's.
- Feet that must stay put need `ik`, or keys on the hips that keep the ankles still. `rig_check.slide(r, ['foot.L'], 1, 24)` measures the skating, and `motion.foot_strip` shows it and adds up a slow creep that stays under the line on each frame. A limb must be drawn slightly bent, or IK cannot tell which way it folds.
- Bones that only steer (handles, a root nothing is bound to) go in `rig(..., helpers=[...])`, so an export leaves them out.
- Blender's own Rigify is right for a human that a person will animate by hand. This script's rigs are for motion written by code.
- `bind_auto` holds at every joint on the kit's default builds from 3.5 to 8 heads: collarbone, shoulders, hips, trunk, ankles and toes included (ten builds across that range are tested). Other builds hold less well (under 3.5 heads the knee folds; arms built far below the A-pose stretch an edge at the shoulder). The light skin subdivided (`figure.retopo(body)`, the default) stretches one edge under the arm in a shrug when bound directly: bind the lightest one (`subdivide=0`) and `carry_weights` onto it instead, which holds everywhere from five heads up. On a rig of five bones or more a point follows at most four, and a bone under 3 % of a point gives its share to its parent; a rig of up to four bones is left as it is, and a limb as thick as it is long folds at a full bend whatever the weights: `rig_check.stress(r, body)` bends every joint the way it really goes and names the bone, so keep those poses smaller. Legs fused into one skin cannot be parted by weights at all: `figure_check.parted` finds them.
- **Knees and elbows:** skin alone shrinks a bent joint (bent 90 degrees a knee keeps .85 of its girth, the outline round it, and .72 of its thickness, what a side view shows; at 130 .72 and .45) and `stress` does not see it; `rig_check.girth(r, body)` measures both. `motion.hinge(r)` after binding adds one half-turn bone to each knee and elbow (girth .94 or more at 90, .88 or more at 130; a knee's also moves out over the kneecap as it bends from 40 to 110 degrees) and shares the weights of the skin and of every garment the rig bends; clothes bound later take them with `copy_weights`; `motion.unhinge(r)` takes them off. Use it for heroes and anything the camera comes close to; leave crowds without, and do not ask `girth` of them: it costs four bones (a four-clip figure: glb +1.4 %, fbx +7 %). Exports bake the bones into every clip, and the report says when a clip does not. A half bone follows turning only: a stretched shin is not followed, and `animation_data_clear` deletes a knee's drivers (call `hinge` again; `girth` says it). An engine's retargeting moves the usual bones and not these: bake the clips first, or add the same half turn there. The front of a bent knee is full, not drawn: a kneecap or a pointed elbow is a matter for the mesh or a corrective shape. A wide skirt needs its own bones, or simulation.

## Export

Transparent stills and loops: WebP. GIF has no half transparency and 256 colours. MP4 is written by ffmpeg, or by Blender itself where that is missing. For games: `export_gltf(path, r)` writes one character with its named clips starting at time 0 and only the deforming bones, and returns what the file really holds (joints, clips, whether each loop closes, shape keys, how each material arrives, lights, any extension a reader must have). Blender's own defaults start every clip a frame late and export every action in the file. The file does not hold a look that Blender works out: a cel material arrives white and glowing, and an outline made by a modifier is not written. The notes say so, and with toon materials or outlines the export also writes `<name>.look.json` beside the file, the look as data for the engine (the look-file reference of blender-cel-shading describes it).

Where FBX is asked for, `export_fbx(path, r)` (or `export_fbx(path, None, meshes)` for a prop) sets what Blender's defaults get wrong: the file counts in metres with no scale on any node, faces are triangles cut as Blender draws them (so normals set by hand, weighted or sharp arrive, and the file is compared with the scene), pictures are inside the file, no leaf bones. Before writing it names what must be put right first: a scale not applied, faces inside out, a picture that exists only in memory, names that clash. Opening the file again in Blender proves little, because Blender undoes its own unit trick: read `rig_check.fbx_report(path)`. The file was opened in Godot 4.6 and again in Blender; Unity, Unreal and Maya were not run, so look at the first import there.

## Check

```python
import rig_check
rig_check.check(r, game=True)        # out of Edit Mode; game=True for engines; meshes=[] before a mesh. Bend, depth, sides: a person's names only
rig_check.stress(r, body)            # (first rig_check.girth(r, body): bent knees and elbows keep their girth) bend every joint and measure where the skin folds or tears; it says which bones it bent as a person's joints
rig_check.poses(r, body)             # eighteen whole poses, and fists if there are fingers: arms overhead, sitting, deep squat, wrists turned ... two joints together fail where one alone holds
# not a person (a horse, a robot arm)? natural=False bends every bone both ways; natural={'L_UpArm': 'upper arm'} names the joints instead of reading names
rig_check.motion_notes(r)            # keys that spin the long way or sit too far apart, a clip with no slot or no name
```

Then look, in this order:

1. `moments()`: is each extreme clear on its own, and is the picture between last and first black? What glows there jumps. Read its notes too: they say when black means nothing, and how many turns did not fit.
2. `foot_strip()` for each foot that should stand still: does the ring stay on the red line?
3. `strip()`: spacing uneven where it should be, no frame where the model breaks.
4. Open the file that `join(paths, 'look.webp', times=3)` writes: real size, real speed, three times round. If you cannot watch a moving picture, say so and hand the person that file; the three sheets are what you have judged.

Put right everything a batch shows, then render the same batch again. Frames remember the scene they show: `strip` and `join` refuse frames older than the last edit, so a review is always of what is there now. Size, samples and the engine's quality settings do not count as an edit; a picture painted over is not seen, so render again after that. Beginning the next clip leaves the frames of the last one good, unless it keys something that the last one leaves alone, such as the place of the rig: key that in both.

## Learn and improve

Before starting, read `references/lessons.md` (short, newest first). When something looks wrong, find the symptom in `references/pitfalls.md`.

When work with this skill goes wrong in a way the scripts did not catch, or a check raises a false alarm, fix it at the strongest level that works: the script, so that it cannot happen; else the check, so that it is reported; else one line in this file. Write a lesson only when none of those can be done yet. A lesson says what was seen, the cause, what to do, and its proof: a test that fails without the fix, or a measured number. Delete a lesson once code makes it automatic; the file holds at most 25.

In the repository, `python tools/learn.py` (add, accept, retire, lint, status) keeps the file in order, and `python tests/run.py` shows on a scorecard what got better and what got worse. With the skill installed alone, add the lesson by hand, in the same form, at the top of the file.
