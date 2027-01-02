# Loads a .glb with face sheets as a game would, adds face_sheets.gd with its side file, and shows its frames. It never calls update():
# the script's own _process has to move the face.
#   godot --headless --path PROJ --script face_godot.gd -- fox.glb STEPS           STEPS: a JSON file, a list of things to do (below)
#   godot --path PROJ --script face_godot.gd -- fox.glb STEPS PICTURE 0,45,80 [far]    also saves PICTURE_<n>_<angle>.png at each "shown"
# Steps: ["play", clip] ["at", seconds] ["fade", clip, seconds] ["stop"] ["bone", name, steps] ["shown"] (reads the offsets of both
# characters) ["setup", side file] (a third character: how many sheets it finds).
extends SceneTree


func _initialize() -> void:
	_run()


func _character(file: String, side: String) -> Dictionary:
	var scene: Node = load("res://" + file).instantiate()
	root.add_child(scene)
	var sheets: Node = load("res://face_sheets.gd").new()
	scene.add_child(sheets)
	var found: int = sheets.setup(scene, "res://" + side)
	return {"scene": scene, "sheets": sheets, "found": found, "player": scene.find_children("*", "AnimationPlayer", true, false)[0]}


func _offsets(scene: Node) -> Array:
	var row := []
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var m = mesh.get_surface_override_material(i)
			if m != null:
				row.append(m.uv1_offset.x)
	return row


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var side: String = args[0].get_basename() + ".faces.json"
	var one := _character(args[0], side)
	var two := _character(args[0], side)          # a second character: its face is its own
	var player: AnimationPlayer = one["player"]
	var camera: Camera3D = null
	var angles := []
	if args.size() > 2:
		two["scene"].visible = false
		var world := WorldEnvironment.new()
		world.environment = Environment.new()
		world.environment.background_mode = Environment.BG_COLOR
		world.environment.background_color = Color(0.25, 0.25, 0.25)
		root.add_child(world)
		camera = Camera3D.new()
		camera.projection = Camera3D.PROJECTION_ORTHOGONAL
		camera.size = 1.25
		camera.near = 0.05
		camera.far = 100.0
		if args.size() > 4:
			# The head here is 1 unit high. As a head of 24 cm seen from 10 m, with the near plane at 5 cm: 42 units off, near 0.2.
			camera.projection = Camera3D.PROJECTION_PERSPECTIVE
			camera.near = 0.2
			camera.far = 200.0
			camera.fov = rad_to_deg(2.0 * atan(0.625 / 42.0))
		root.add_child(camera)
		camera.make_current()
		angles = Array(args[3].split(","))
	var shown := []
	var setups := []
	var mipmaps := []
	for s in JSON.parse_string(FileAccess.get_file_as_string("res://" + args[1])):
		match s[0]:
			"play":
				player.play(s[1])
				player.pause()
			"at":
				player.seek(float(s[1]), true)
			"fade":
				player.play(s[1], 1.0)
				player.seek(float(s[2]), true)
				player.pause()
			"stop":
				player.stop()
			"bone":
				for k in one["scene"].find_children("*", "Skeleton3D", true, false):
					var i: int = k.find_bone(s[1])
					if i >= 0:
						k.set_bone_pose_position(i, k.get_bone_rest(i).origin + k.get_bone_rest(i).basis.x.normalized() * float(s[2]))
			"setup":
				setups.append(_character(args[0], s[1])["found"])
			"shown":
				await process_frame
				await process_frame
				shown.append([_offsets(one["scene"]), _offsets(two["scene"])])
				if camera != null:
					for angle in angles:
						var away := 42.0 if args.size() > 4 else 4.0
						var a := deg_to_rad(float(angle))
						camera.position = Vector3(away * sin(a), 0.52, away * cos(a))
						camera.rotation = Vector3(0, a, 0)
						for i in 3:
							await process_frame
						await RenderingServer.frame_post_draw
						root.get_texture().get_image().save_png("%s_%d_%s.png" % [args[2], shown.size() - 1, angle])
	for mesh in one["scene"].find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var m = mesh.get_surface_override_material(i)
			if m != null:
				mipmaps.append(m.albedo_texture.get_image().has_mipmaps())
	print("RESULT " + JSON.stringify({"sheets": one["found"], "shown": shown, "setups": setups, "mipmaps": mipmaps}))
	quit()
