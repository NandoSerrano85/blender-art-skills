# The face shadow map

Genshin-style face shading is known practice: one grey picture in the face's UVs says at which angle of the sun each spot turns from lit to shade. [PrimoToon](https://github.com/festivities/PrimoToon) (GPL-3) was read for the method; no code of it is here. `scripts/face_map.py` is ours.

## When to use which

| Way | Use it when | What it costs |
|---|---|---|
| Egg normals (`toon.round_normals`) | Any light, no drawn shapes wanted | A crescent wherever the light is; under a high sun the lower face goes dark |
| Normals in a few flat directions, edges cut along each shape (by hand; not built) | A fixed light, a few shapes that may snap | The mesh has to carry the shapes; shape keys disturb them |
| Face map (`face_map`) | A free camera and a sun that moves | One picture and symmetric UVs for each head; the shade follows drawn shapes, not the surface |

## First use

```python
import toon as t, face_map, figure as f
t.setup(); t.light((.5, -.6, .6))
h = f.Head()                                          # any kit head; toward -Y
m = face_map.build(h, path='out/mio_face.png')        # masks for each angle, UVs, one 16-bit picture
skin = face_map.toon('skin', '#f8d9c6', m, shadow='#d99c98')
h.mesh.data.materials.clear(); h.mesh.data.materials.append(skin)
f.ears(h, t.toon('ears', '#f8d9c6', '#d99c98'))       # ears and neck: toon.toon with the same colours, at and soft
face_map.check(m, skin)
```

Turn `toon.light` and the face follows; turn or nod the head and the shapes go with it. To choose, render the face with the sun every 15 degrees round it, at heights 15, 45 and 80. `shapes=` takes your own, one for each angle in `angles=`: either shapes written like `face_map.SHAPES`, or black and white pictures in the face's UVs (white is lit). The lit part must only shrink from one to the next. `build` takes out any patch of light or shade that would stand alone and be smaller than about a twenty-fifth of the face each way, at every angle, so a small dot in your own shapes disappears; `check` names one in a picture that has it. The nose's shade is the exception: it is meant to be small, so a shape gives it apart (`nose=`, outlines in head heights across and up from the tip), and `check` holds it between `NOSE_LEAST` and `NOSE_MOST` while it stands alone. `noon=` is the shape under a sun overhead or underneath. For a rigged head give `bone=(armature, 'head')`; every material of one head takes the same `bone=`.

Keep what `build` returns: `toon` and `check` need it. After the file is opened again, make the head by the same call once more, hand it the old mesh and build again (materials made before read the new picture): `h = face_map.head_of(bpy.data.objects['head'], f.Head(name='spare'))`. Call `toon` again after renaming a bone or the picture, or building at another size. Each head has materials of its own (`skin mio`, `skin ren`): one material holds one head's picture. Eye sockets or anything else that moves the head's points are made before `build`. A painted mask is saved before its path is given. `size=512` takes a few seconds; 1024 takes about half a minute.

To draw your own masks: across the picture, the middle column is the middle of the face and the two edges lie 110 degrees round the head to each side (the character's left is to the right); from bottom to top it runs from 0.05 head heights under the chin to 0.05 over the crown. The eyes, nose and mouth sit at `head.face` heights: `row = (z + 0.05) / 1.10 * size`, counted from the bottom, and an array given to `build` has row 0 at the bottom.

## In an engine

Export the head with custom properties, then `toon.look`. The look file's material entry gets `face_map`: the picture (a PNG beside it), `texcoord` (0 or 1: which set of UVs the picture lies in), `size`, `noon`, and the axes `left` and `forward` in the coordinates of `node` (or of the world when `node` is null). When `node` is a bone, the entry also has `bone` (its name) and `skeleton` (the path of the armature's node): ask the skeleton for it, because the kit's mesh and bone are both called `head` and an engine renames one of them. The head's custom properties (its node's `extras` in the `.glb`) hold the same axes, numbers, bone and skeleton; `picture_ends` is how the PNG's file name ends, after the look file's name. The PNG splits each 16-bit value into red (high byte) and green (low byte), because Godot 4 reads 8 bits a channel of any PNG. Load it as numbers: no sRGB, no mipmaps, no VRAM compression.

A rig that hangs on a bone of another rig has no node of its own name in Godot, and the function below stops on it: hang it on the other rig's object, or take its `Skeleton3D` by hand.

### Godot 4.6

The shader draws the look file's `toon` fields `base`, `shadow`, `at` and `soft` with the face map. Set `second_uv` to `texcoord == 1`, and every frame `sun` (the direction to the sun) and the two axes in world coordinates, which this gives for a look file's `face_map`:

```gdscript
static func face_axes(scene: Node, f: Dictionary) -> Array:
	var turn := Basis.IDENTITY
	if f.has("bone"):
		var rig: Node = scene.find_child(f.skeleton[-1].validate_node_name(), true, false)   # Godot turns . into _ in node names
		var skeleton: Skeleton3D = rig if rig is Skeleton3D else rig.find_children("*", "Skeleton3D", false, false)[0]   # its own, not a rig that hangs below it
		var bone := skeleton.find_bone(f.bone)
		for i in skeleton.get_bone_count():   # Godot renames a bone whose name a mesh has: head_2
			if bone < 0 and skeleton.get_bone_name(i).trim_prefix(f.bone + "_").is_valid_int(): bone = i
		turn = skeleton.global_basis * skeleton.get_bone_global_pose(bone).basis
	elif f.node != null:
		turn = (scene.find_child(f.node[-1].validate_node_name(), true, false) as Node3D).global_basis
	turn = turn.orthonormalized()
	return [turn * Vector3(f.left[0], f.left[1], f.left[2]), turn * Vector3(f.forward[0], f.forward[1], f.forward[2])]
```

```gdshader
shader_type spatial;
render_mode unshaded;

uniform vec3 base : source_color;
uniform vec3 shadow : source_color;
uniform float at = 0.02;
uniform float soft = 0.012;
uniform sampler2D face_picture : filter_linear, repeat_disable;
uniform float size = 512.0;
uniform bool second_uv = false;   // texcoord == 1
uniform vec2 noon = vec2(0.14, 0.52);
uniform vec3 sun;
uniform vec3 head_left;
uniform vec3 head_forward;

varying vec3 world_normal;

void vertex() {
	world_normal = (MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz;
}

float read(float square, float u, float v) {
	vec2 c = texture(face_picture, vec2((square + u) / 3.0, v)).rg;
	return (c.r * 65280.0 + c.g * 255.0) / 65535.0;
}

void fragment() {
	vec3 l = normalize(sun);
	vec3 left = normalize(head_left);
	vec3 forward = normalize(head_forward);
	float lf = dot(l, forward);
	float ls = dot(l, left);
	float level = length(vec2(lf, ls));
	float turn = atan(abs(ls), lf) / PI;
	// glTF puts v = 0 at the top of the picture, and so does Godot: UV is read as it arrives
	vec2 uv = second_uv ? UV2 : UV;
	float half_texel = 0.5 / size;
	float u = clamp(uv.x, half_texel, 1.0 - half_texel);
	float v = uv.y;
	float mirrored = ls < 0.0 ? 1.0 - u : u;
	float low = 1.0 - smoothstep(noon.x, noon.y, level);
	// while noon is mixed in, a sun near straight ahead or behind reads both sides: nothing jumps as it crosses over
	float across = smoothstep(0.0, 0.3, abs(ls) / max(level, 0.000001));
	float both = min(low * 30.0, 1.0) * (1.0 - across) * 0.5;
	float when = mix(read(0.0, mirrored, v), read(0.0, 1.0 - mirrored, v), both);
	float over = (read(1.0, u, v) - 0.5) * 64.0;
	float mine = clamp(mix(clamp((when - turn) * PI, -1.0, 1.0), over, low), -1.0, 1.0);
	float lit = mix(dot(normalize(world_normal), l), mine, read(2.0, u, v));
	ALBEDO = mix(shadow, base, smoothstep(at - soft * 0.5, at + soft * 0.5, lit));
}
```

Colours come out as in Blender with a linear tonemapper and no glow.

## What it does not do

- The ears, the neck and everything else stay on normals. Where the map hands over to them (a band along the side of the face) the two can disagree: `check` measures it.
- Toward noon the light comes down the face, forehead first and chin last, between about 59 and 82 degrees up; the socket, nose, lip and jaw marks keep the size they are drawn. With the sun behind, up to about a fifth of the face changes over 2 degrees (about 7 seconds of a 20-minute day), and a tenth of a degree changes up to about 3 %. Between 66 and 76 degrees up the bridge of the nose keeps a narrow bar of shade on a few angles, and with a side sun the forehead line has a corner: hair hides it.
- Near overhead every direction of the sun shows the same noon shape, and from straight underneath too.
- A fringe casts no shadow on the face by itself. Give the face `face_map.toon(..., paint='shade')`, then `toon.fringe_shade(head, hair)`.
