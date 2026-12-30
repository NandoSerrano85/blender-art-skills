extends SceneTree
# Open exported files in a game engine (Godot 4), say what each mesh became, play every clip to a point, and save a picture when there is a screen.
# For what a file check cannot see. tests/test_viewers.py runs it in the suite (facts only, no screen); it also works by hand.
#
#   mkdir look && printf 'config_version=5\n' > look/project.godot && cp scene.glb tests/look_godot.gd look/
#   godot --headless --import --path look                                    the engine's own import; a file it cannot read fails here
#   godot --headless --path look --script look_godot.gd -- scene.glb 1       facts only: 1 is the end of every clip, 0 the start
#   godot --path look --script look_godot.gd -- scene.glb 1 side             with a screen: also saves scene_godot_1.0_side.png in the folder
#
# It prints one line of JSON: for every mesh its size in metres and its parts (material, unshaded or lit, which faces are culled, colour, glow), its shape-key values
# after the clips were applied, whether it is skinned; every clip with its tracks; how far each bone was turned and where it rests in the world;
# and every node that carries a scale.
# Without a screen, a virtual one does: xvfb-run with a software Vulkan driver (Mesa lavapipe) was enough.
var path := ""; var at := 0.0; var root3: Node3D; var frames := 0; var report := {}; var side := false

func _initialize() -> void:
	var a := OS.get_cmdline_user_args(); path = a[0]; at = float(a[1]) if a.size() > 1 else 0.0; side = a.size() > 2 and a[2] == "side"

func setup() -> void:
	var packed = load("res://" + path)
	if packed == null:
		print("RESULT ", JSON.stringify({"file": path, "loaded": false, "error": "the import made no scene"})); return
	var scene: Node = packed.instantiate()
	root3 = Node3D.new(); root.add_child(root3); root3.add_child(scene)
	var clips := []
	for p in scene.find_children("*", "AnimationPlayer", true, false):
		for n in p.get_animation_list():
			var an: Animation = p.get_animation(n); var tracks := []
			for i in an.get_track_count(): tracks.append("%s (%d)" % [str(an.track_get_path(i)), an.track_get_type(i)])
			clips.append({"name": n, "length": an.length, "tracks": tracks})
		for n in p.get_animation_list():                       # every clip in turn: a clip leaves what it does not move as the one before set it
			p.play(n); p.seek(at * p.get_animation(n).length * 0.999, true); p.advance(0)
		p.pause()
	var meshes := []
	for mi in scene.find_children("*", "MeshInstance3D", true, false):
		var m: Mesh = mi.mesh; var parts := []
		for s in m.get_surface_count():
			var mat := m.surface_get_material(s); var d := {"material": mat.resource_name if mat else "none", "points": m.surface_get_arrays(s)[Mesh.ARRAY_VERTEX].size()}
			if mat is BaseMaterial3D:
				d["unshaded"] = mat.shading_mode == BaseMaterial3D.SHADING_MODE_UNSHADED; d["cull"] = ["back", "front", "off"][mat.cull_mode]
				d["colour"] = "#" + mat.albedo_color.to_html(false); d["glow"] = ("#" + mat.emission.to_html(false) + " x%.2f" % mat.emission_energy_multiplier) if mat.emission_enabled else "none"
			parts.append(d)
		var keys := {}
		for i in mi.get_blend_shape_count(): keys[str(m.get_blend_shape_name(i))] = snappedf(mi.get_blend_shape_value(i), 0.001)
		var bx: AABB = mi.global_transform * mi.get_aabb()
		meshes.append({"name": mi.name, "parts": parts, "shape_keys": keys, "skinned": mi.skin != null, "bones": mi.skin.get_bind_count() if mi.skin else 0, "size": [snappedf(bx.size.x, 0.001), snappedf(bx.size.y, 0.001), snappedf(bx.size.z, 0.001)]})
	var bones := {}; var places := {}
	for sk in scene.find_children("*", "Skeleton3D", true, false):
		for i in sk.get_bone_count():
			bones[sk.get_bone_name(i)] = snappedf(rad_to_deg(sk.get_bone_pose_rotation(i).get_angle()), 0.1)
			var o: Vector3 = (sk.global_transform * sk.get_bone_global_rest(i)).origin; places[sk.get_bone_name(i)] = [snappedf(o.x, 0.001), snappedf(o.y, 0.001), snappedf(o.z, 0.001)]
	var scaled := {}
	for n in scene.find_children("*", "Node3D", true, false):
		if absf(n.scale.x - 1.0) > 0.001 or absf(n.scale.y - 1.0) > 0.001 or absf(n.scale.z - 1.0) > 0.001: scaled[str(n.name)] = snappedf(n.scale.x, 0.001)
	report = {"file": path.get_file(), "loaded": true, "at": at, "meshes": meshes, "clips": clips, "bone_turn_degrees": bones, "bone_rest_metres": places, "scaled_nodes": scaled}
	if DisplayServer.get_name() == "headless":
		print("RESULT ", JSON.stringify(report)); return
	var box := AABB(); var first_box := true
	for mi in scene.find_children("*", "MeshInstance3D", true, false):
		var b: AABB = mi.global_transform * mi.get_aabb(); box = b if first_box else box.merge(b); first_box = false
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = max(max(box.size.x, box.size.z) / 1.5, box.size.y) * 1.5 + 0.5
	root3.add_child(cam); cam.global_position = box.get_center() + (Vector3(1, 0, 0) if side else Vector3(0, 0, 1)) * (box.size.length() * 2 + 2); cam.look_at(box.get_center()); cam.far = 1000; cam.current = true
	var sun := DirectionalLight3D.new(); root3.add_child(sun); sun.rotation_degrees = Vector3(-40, -30, 0)
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color(0.2, 0.6, 0.9); env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; env.ambient_light_color = Color(0.3, 0.3, 0.3)
	var we := WorldEnvironment.new(); we.environment = env; root3.add_child(we)
	root.size = Vector2i(900, 600); report["view_height"] = cam.size

func _process(_delta: float) -> bool:
	frames += 1
	if frames == 1:
		setup(); return report.is_empty() or DisplayServer.get_name() == "headless"
	if frames < 12: return false
	var img := root.get_texture().get_image(); var out := path.get_basename() + "_godot_%s%s.png" % [str(at), "_side" if side else ""]
	img.save_png(ProjectSettings.globalize_path("res://" + out)); report["picture"] = out.get_file(); print("RESULT ", JSON.stringify(report)); return true
