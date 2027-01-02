# What a game needs beside the clips: sockets, events, properties

`motion.export_gltf`, `motion.export_fbx` and `export.prop`/`scene` (blender-export) take these along, and `rig_check.gltf_report` and `fbx_report` list them. The notes of an export name what stayed behind.

## Sockets

`m.socket(rig, bone, name, at=None, turn=(0, 0, 0))` puts an empty on a bone, written as a node under that joint: where a sword hangs, where an effect starts.

- `at` is a point of the rig at rest, in the space the bones were drawn in; left out, the head of the bone. `hands.grip(rig, side, diameter)` answers in that space, where that script is present.
- `turn` is degrees about the rig's x, y, z, or a Quaternion. At (0, 0, 0) the socket's axes are the rig's, so a thing modelled upright at the origin sits upright in it.
- Calling it again with the same name moves it. Each character of a scene may have a `socket_hand.R`: its own file says that name.
- Any empty already parented to a bone is a socket too. Godot writes a dot in a name as `_`.
- Carried and drawn are two sockets (a hip and a hand) and two events; the engine moves the sword from one to the other.

## Events

`m.event(clip, name, frame)` keeps a pose marker, so it shows in the Action Editor. The export writes `<name>.events.json` (`<name>.fbx.events.json` for FBX) beside the file, in seconds from the clip's start:

```json
{"format": "blender-art-skills events", "version": 1, "file": "fox.glb", "clips": {"walk": {"length": 1.0, "events": [{"name": "step", "time": 0.25}]}}}
```

In the engine, fire each event when its time was passed since the last frame. Do not look at a flag once a frame: the error builds up and a short step is missed.

## Properties

Only the names in `props=` are written, from the rig, the meshes and the sockets: `m.export_gltf(path, rig, props=('material_kind',))`. In a .glb they are the node's `extras`, which Godot reads as metadata. Godot 4.6 kept none of the user properties of an FBX here.

## When something is wrong

| What you see | Why | Put it right | Caught by |
|---|---|---|---|
| The sword's attachment point is not in the game | The empty is not on a bone, or is on a helper bone that no export writes | `motion.socket` on a deform bone | `motion.export_gltf` |
| An attached thing is off its place on some frames, in Godot only | The import's animation optimizer drops keys it takes to be near enough: 12 mm at a socket on one frame of a 60 degree swing (Godot 4.6); bones move by it too | Import settings of the file, AnimationPlayer, Optimizer off | eye |
| A footstep sound never plays | The marker lies before the first key or after the last | Move it into the clip's frames | `motion.export_gltf`, `rig_check.gltf_report` |
| A footstep sounds twice at the turn of a loop | Events on both the first and the last frame, which are one moment in a loop | Keep the one on the first frame | eye |
| A custom property is not in the file | Only the names in `props=` are written, and only from objects, not from mesh data or bones | Put it on the object and name it | `motion.export_gltf` |
