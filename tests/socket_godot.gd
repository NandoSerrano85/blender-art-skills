extends SceneTree
# Where the plain nodes of an exported character stand in Godot 4 at moments of a clip, where the tip of an upright thing hung on each socket
# would be, and what metadata (glTF extras, FBX user properties) arrived on its nodes. tests/test_handover.py runs it; by hand:
#
#   godot --headless --path look --script socket_godot.gd -- hero.glb 0.5 0.75          seconds into the first clip
#
# It prints one line: {"at": [{name: {"origin", "x", "y", "z", "tip"}}, one for each moment], "meta": {name: values}}.
var frames := 0; var scene: Node; var at := []

func _initialize() -> void:
	var a := OS.get_cmdline_user_args()
	var packed = load("res://" + a[0])
	if packed == null: return
	scene = packed.instantiate(); root.add_child(scene)
	for s in scene.find_children("socket*", "Node3D", true, false):
		var tip := Node3D.new(); tip.name = "tip"; tip.position = Vector3(0, 1, 0); s.add_child(tip)          # a blade a metre long, modelled upright

func seek(time: float) -> void:
	for p in scene.find_children("*", "AnimationPlayer", true, false):
		for n in p.get_animation_list():
			if n == "RESET": continue
			p.play(n); p.seek(time, true); p.pause(); return

func _process(_delta: float) -> bool:
	if scene == null: return true
	var a := OS.get_cmdline_user_args()
	frames += 1
	if frames % 4 == 1: seek(float(a[1 + at.size()]))
	if frames % 4 != 0: return false                      # a bone's children follow it on the next frames
	var nodes := {}
	for n in scene.find_children("*", "Node3D", true, false):
		if n.name == "tip": continue
		var t: Transform3D = n.global_transform
		nodes[str(n.name)] = {"origin": [t.origin.x, t.origin.y, t.origin.z], "x": [t.basis.x.x, t.basis.x.y, t.basis.x.z], "y": [t.basis.y.x, t.basis.y.y, t.basis.y.z], "z": [t.basis.z.x, t.basis.z.y, t.basis.z.z]}
		var tip = n.get_node_or_null("tip")
		if tip: nodes[str(n.name)]["tip"] = [tip.global_position.x, tip.global_position.y, tip.global_position.z]
	at.append(nodes)
	if at.size() < a.size() - 1: return false
	var meta := {}
	for n in scene.find_children("*", "Node", true, false):
		var held := {}
		for k in n.get_meta_list():
			if k == "extras": held.merge(n.get_meta(k))
			else: held[str(k)] = n.get_meta(k)
		if not held.is_empty(): meta[str(n.name)] = held
	print("RESULT ", JSON.stringify({"at": at, "meta": meta}))
	return true
