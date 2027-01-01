# Running with a sword: drawn and sheathed

What makes these runs read, taken from animation videos stepped through frame by frame on 31 December 2026. `scripts/runs.py` builds three of them. Angles are read off the screen by eye, to about 5 degrees; timings to about one frame of a 30 a second video. No file, rig or motion data from the videos is used.

## The one idea

**The legs run, the weapon does not.** In an ordinary run the arms swing against the legs. With a sword, the arm that holds it stops swinging: the hand is locked near the hip and the legs do all the work under a still trunk. If the sword arm pumps like the other one, the sword looks weightless and the blade cuts through the legs.

| | Drawn: `trail` | Sheathed, about to draw: `ready` | Sheathed, travelling: `travel` |
|---|---|---|---|
| Says | Closing in, blade already out | One stroke is coming | Going somewhere, armed |
| Cycle at 24 a second (the same time from about 18 a second up) | 12 frames | 14 frames | 16 frames |
| One foot down, share of the cycle | 33 % | 36 % | 37 % |
| Trunk forward | 35 to 45 degrees | 40 to 45 degrees | 10 to 20 degrees |
| Sword hand | Behind the hip, elbow a little bent, locked | On the grip, in front of the hip | Free: swings against the legs |
| Other hand | Up before the chest, bent, hardly moves | On the mouth of the scabbard | On the mouth of the scabbard, keeps it from bouncing |
| Blade or scabbard | Down and back, the point low beside the heel | Scabbard up behind, about 45 degrees | Scabbard back and a little down |
| Chest against hips | A little, 5 degrees each way | Almost none, 3 | Normal, 9 |
| Rise and fall | Small, about 5 cm at the head | Smallest, about 2.5: it glides | Normal, about 6 |

`travel` is not from a video: none of those watched shows it. It is an ordinary run with the scabbard hand fixed. Judge it by eye before trusting it as far as the other two.

## Drawn

- **The blade swings once a cycle, not once a step.** It hangs steepest as the foot on the *other* side lands and trails out behind half a cycle later: 15 to 20 degrees in all. That slow swing is what gives it weight. Two swings a cycle look like a rattle.
- **Keep the point off the ground and outside the foot.** The blade leans outward from the hand, so the heel can kick up inside it.
- **The free hand balances.** It stays in front of the chest and moves a few centimetres.
- **The head stays up** while the trunk leans: the neck gives back most of the lean.
- Other carries seen: arm straight out behind with the blade level (lighter, more anime, about 22 frames at 30 a second); upright with the blade held up in front and the arms pumping (a soldier, not a duellist); on the shoulder; overhead; both hands in front. Change the pose of the hand, keep the legs.

## Sheathed

- **Hands, hilt, scabbard and hips are one block.** Key the scabbard to the hips first, then put the hands on it. Hands keyed by themselves drift off the hilt between keys.
- **Tip up when both hands hold it:** pushing the hilt down and forward to draw lifts the other end behind the back. It also clears the rear leg, which reaches far back in a low run.
- **Long, low strides.** With the arms still, only the length of the stride shows speed: the rear leg goes almost straight out behind.
- **Sheathed must stay sheathed.** The sword follows the scabbard exactly. To draw, end the run on a frame with the hand on the grip and start the draw there.

## Legs

The three share one shape of step, with its own length, height and share of the cycle on the ground. One foot is down for 33 to 37 % of the cycle (studies of running give 31 to 39 %), so both feet are in the air twice a cycle. The body is lowest in the middle of a stance and highest in the middle of a flight. The hips go over the planted foot and the other hip drops a little. The heel folds up under the seat as the leg comes through, the knee no further than 125 degrees. The planted foot passes under the body at one speed: `run()` returns that speed, and the character must move at it or the feet skate.

## Building it

```python
import figure as f, motion as m, runs
body = f.body(1.6, 6);  rig = m.rig('hero', runs.with_sword(body.bones))
m.bind_auto(body.mesh, rig, [b for b in body.bones if b != 'root'])      # not the sword bones: they would pull on the hip
m.bind(blade, rig, 'sword');  m.bind(sheath, rig, 'scabbard')            # along the bones: guard at the head, point at the tail, hilt behind the guard
for style, clip in (('trail', 'run_drawn'), ('ready', 'run_sheathed_ready'), ('travel', 'run_sheathed')):
    print(clip, runs.run(rig, style, clip=clip)['speed'])
m.export_gltf('/tmp/hero.glb', rig)
```

- Change a value by name: `runs.run(rig, 'trail', lean=25, frames=14)`. A left-handed fighter: `with_sword(bones, side='R')` and `run(..., hand='L')`.
- `notes` in the result says what came out wrong: a limb short of its place (`reach`: lower `hips`, or shorten `front` and `back`), legs too short, the point of the sword in the ground, an upper arm that whips round (much more `twist` or `roll` than the style has, the more so with much `lean`), a forearm wrung about itself (arms drawn level or higher, or flat against the body: draw them hanging, 15 to 60 degrees off it).
- **Elbows fold on their hinge**, so part of the turn lies between upper arm and forearm: up to about 65 degrees in the sword arm of `trail` and `ready`. That thins the skin below the elbow to 85 % of its width (6 heads). `motion.twist(rig, 'forearm.R', of='forearm.R')`, after binding and before the run, keeps 96 %.
- **Made for 5 to 8 heads.** Legs under 38 % of the height (about 4.5 heads down), as on a chibi, leave no room beside the thighs and `run()` says so. The blade is 0.42 of the height, and less on short legs (`with_sword(length=)`).
- The keys are linear: a planted foot does not slide sideways between frames (it lifts up to 7 mm), so slow motion and motion blur hold.
- **Keep runs on ones.** `motion.on_twos` drops one or both of the moments with both feet in the air, and the run looks like a walk or limps.
- What cannot work is refused before a clip is started: a scabbard on the sword hand's side, a constraint, an IK chain or a driver that moves a bone the run keys, a bone set to Euler angles, a rig not upright and facing -Y in its own axes.
- The sword bone hangs from the root, so a clip can move it between hand and scabbard without a switch. In an engine that attaches weapons to a hand socket, use the bone while a clip from here plays.
- Hair, sash and coat come after, with `motion.follow`: with the arms still, they carry the speed.

## Checking the feet

The run is in place, so `rig_check.slide` alone reads the whole stride as skating. Carry the rig forward at the speed `run()` returned, check, and take the carrier away (`r` is what `run()` returned; the rig has no parent and starts on frame 1):

```python
import bpy, motion as m, rig_check
scene = bpy.context.scene;  way = (rig.matrix_world.to_3x3() @ m.Vector((0, -1, 0))).normalized()
car = bpy.data.objects.new('travel', None);  scene.collection.objects.link(car);  rig.parent = car
m.key(car, 'location', {1: (0, 0, 0), 1 + r['frames']: way * r['speed'] * r['frames'] * scene.render.fps_base / scene.render.fps}, ease='LINEAR')
found = rig_check.slide(rig, ['toe.L', 'toe.R'], 1, 1 + r['frames'])
action = car.animation_data.action;  rig.parent = None;  bpy.data.objects.remove(car);  bpy.data.actions.remove(action)
```

## Videos

| Video | Channel | Used for |
|---|---|---|
| [Sword Run](https://www.youtube.com/watch?v=GTDzteHad70) | OrionsEgg | `trail`: four views at once, stepped through one cycle and a half |
| [Jetstream Sam Attack Animation & Run Cycle](https://www.youtube.com/watch?v=3QJwH1yq92I) | HappyLMegas | `ready`: three views, stepped through a cycle and a half |
| [Running with a sword animation](https://www.youtube.com/watch?v=i9PKf_r_aRs) | Dory | The level blade behind, and its one swing a cycle |
| [Sword Running Animation](https://www.youtube.com/watch?v=pFQS-0JaG7M) | Magik Maciej | The upright, pumping carry |
| [run cycle with sword](https://www.youtube.com/watch?v=_d5N3OQm7Ng) | Levi | Blade low and out to the side |
| [Sword Running Animations For Purchase](https://www.youtube.com/watch?v=wdtLFecpuNk) | Raise Creation | The range of carries (sampled, not stepped) |
| [Running animation with a sword](https://www.youtube.com/shorts/4TgoqXckQOY) | YouTube short | A big sword held out in front (sampled) |
