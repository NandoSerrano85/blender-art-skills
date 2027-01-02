# What a game needs beside the clips: sockets, events, properties

`motion.export_gltf`, `motion.export_fbx` and `export.prop`/`scene` (blender-export) take these along, and `rig_check.gltf_report` and `fbx_report` list them. The notes of an export name what stayed behind.

## Sockets

`m.socket(rig, bone, name, at=None, turn=(0, 0, 0))` puts an empty on a bone, written as a node under that joint: where a sword hangs, where an effect starts.

- `at` is a point of the rig at rest, in the space the bones were drawn in; left out, the head of the bone. The palm is near the end of the hand bone: `at=r.data.bones['hand.R'].tail_local`.
- `turn` is degrees about the rig's x, y, z, or a Quaternion. At (0, 0, 0) the socket's axes are the rig's, so a thing modelled upright at the origin sits upright in it, from a .glb and from an .fbx.
- `like=thing` instead of `at=` and `turn=` puts the socket where a thing is that already sits right in the hand, turned as it is, in the pose the rig is in: the game then shows the hold that Blender shows. An uneven scale on the rig leaks into the socket: apply it first. In an .fbx of a scene or prop, an empty with keys, a driver or a constraint of its own keeps Blender's axes (the note says so).
- Calling it again with the same name moves it. Each character of a scene may have a `socket_hand.R`: its own file says that name.
- Any empty already parented to a bone is a socket too. Godot writes a dot in a name as `_`. Keys of the empty itself are not written.
- A copy of a socket (Shift+D) keeps its name: call `m.socket` with a name of its own for it.
- Carried and drawn are two sockets (a hip and a hand) and two events; the engine moves the sword from one to the other.

## Events

`m.event(clip, name, frame)` keeps a pose marker, so it shows in the Action Editor. In a clip of `w = m.gait(rig, 'walk')` the left foot lands on `w['start']`, the right one half a cycle on, on `w['start'] + w['frames'] // 2`. The export writes `<name>.events.json` (`<name>.fbx.events.json` for FBX, `<name>.gltf.events.json` for .gltf) beside the file, in seconds from the clip's start (on the clock of the written file). When no clip has an event any more, the next export writes the file with none:

```json
{"format": "blender-art-skills events", "version": 1, "file": "fox.glb", "clips": {"walk": {"length": 1.0, "events": [{"name": "step", "time": 0.25}]}}}
```

The FBX takes are called `<rig>|<clip>` (`hero|walk`), in the events file and in Godot alike.

## In Godot

Two import settings first, for every clip of the kit, not only for sockets, or positions are off by up to 2 cm on a run: in the Import dock set Animation, FPS to the frame rate of the scene (Godot reads a .glb at 30 whatever the clip has), then in Advanced Import Settings, AnimationPlayer, set Optimizer, Enabled off (it drops keys it takes to be near enough).

The node `socket_hand.R` is `socket_hand_R` there, under `Skeleton3D`. On a `Node3D` whose child `Fox` is the character:

```gdscript
extends Node3D
@onready var player: AnimationPlayer = $Fox.find_child("AnimationPlayer")
@onready var clips: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://fox.events.json"))["clips"]
var clip := ""; var before := 0.0

func _ready() -> void:
	$Fox.find_child("socket_hand_R").add_child(load("res://sword.glb").instantiate())
	player.get_animation("walk").loop_mode = Animation.LOOP_LINEAR          # Godot imports a clip without its loop
	player.play("walk")

func _process(_delta: float) -> void:
	if player.assigned_animation == "": return
	var now := player.current_animation_position if player.is_playing() else player.get_animation(player.assigned_animation).length + 0.001          # past a last-frame time, which is rounded
	if player.assigned_animation != clip: clip = player.assigned_animation; before = -1.0
	for e in clips.get(clip, {}).get("events", []):          # what was passed since the last frame, also over the turn of a loop
		if (e.time > before and e.time <= now) if now >= before else (e.time > before or e.time <= now): fire(e.name)
	before = now

func fire(event: String) -> void:
	print("EVENT ", event)          # play the footstep here
```

Do not look at a flag once a frame: the error builds up and a short step is missed.

## Properties

Only the names in `props=` are written, from the rig, the meshes and the sockets (an .fbx also gets those of bones): `m.export_gltf(path, rig, props=('material_kind',))`. In an .fbx a dict or a nested list arrives as JSON text. In a .glb they are the node's `extras`, which Godot reads as metadata. Godot 4.6 kept none of the user properties of an FBX here.

## When something is wrong

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The sword's attachment point is not in the game | The empty is not on a bone, or is on a helper bone that no export writes | `motion.socket` on a deform bone | `motion.export_gltf` |
| An attached thing, or a foot, is off its place on some frames, in Godot only | Its import reads a .glb at 30 frames a second, and its optimizer drops keys: up to 19 mm on a run (Godot 4.6) | Both import settings under In Godot | eye |
| A footstep sound never plays | The marker lies before the first key or after the last | Move it into the clip's frames | `motion.export_gltf`, `rig_check.gltf_report` |
| A footstep sounds twice at the turn of a loop | Events on both the first and the last frame, which are one moment in a loop | Keep the one on the first frame | `motion.export_gltf` |
| A custom property is not in the file | Only the names in `props=` are written, and not from mesh data | Put it on the object and name it | `motion.export_gltf` |
