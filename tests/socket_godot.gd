extends SceneTree
# Where the plain nodes of an exported character stand in Godot 4 on one moment of a clip, and what metadata (glTF extras, FBX user
# properties) arrived on its nodes. tests/test_handover.py runs it; by hand:
#
#   godot --headless --path look --script socket_godot.gd -- hero.glb 0.5          0.5: seconds into the first clip
#
# It prints one line: {"nodes": {name: {"origin", "x", "y", "z"}}, "meta": {name: values}}.
var frames := 0; var scene: Node

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	var packed = load("res://" + a[0])
	if packed == null: return
	scene = packed.instantiate(); root.add_child(scene)

func _process(_delta: float) -> bool:
	if scene == null: return true
	frames += 1
	if frames == 1:
		for p in scene.find_children("*", "AnimationPlayer", true, false):
			for n in p.get_animation_list():
				if n == "RESET": continue
				p.play(n); p.seek(float(OS.get_cmdline_user_args()[1]), true); p.pause(); break
	if frames < 4: return false                      # a bone's children follow it on the next frames
	var nodes := {}; var meta := {}
	for n in scene.find_children("*", "Node", true, false):
		if n is Node3D:
			var t: Transform3D = n.global_transform
			nodes[str(n.name)] = {"origin": [t.origin.x, t.origin.y, t.origin.z], "x": [t.basis.x.x, t.basis.x.y, t.basis.x.z], "y": [t.basis.y.x, t.basis.y.y, t.basis.y.z], "z": [t.basis.z.x, t.basis.z.y, t.basis.z.z]}
		var held := {}
		for k in n.get_meta_list():
			if k == "extras": held.merge(n.get_meta(k))
			else: held[str(k)] = n.get_meta(k)
		if not held.is_empty(): meta[str(n.name)] = held
	print("RESULT ", JSON.stringify({"nodes": nodes, "meta": meta}))
	return true
