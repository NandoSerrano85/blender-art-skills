# Loads a .glb with face sheets as a game would, adds face_sheets.gd with its side file, and shows frames of the clip.
#   godot --headless --path PROJ --script face_godot.gd -- fox.glb 1,9,11                      prints RESULT {"offsets": [[...], ...]}
#   godot --path PROJ --script face_godot.gd -- fox.glb 1,9,11 PICTURE 0,45,80 [far]          also saves PICTURE_<frame>_<angle>.png
extends SceneTree


func _initialize() -> void:
	_run()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var scene: Node = load("res://" + args[0]).instantiate()
	root.add_child(scene)
	var sheets: Node = load("res://face_sheets.gd").new()
	scene.add_child(sheets)
	var found: int = sheets.setup(scene, "res://" + args[0].get_basename() + ".faces.json")
	var player: AnimationPlayer = scene.find_children("*", "AnimationPlayer", true, false)[0]
	var clip: String = player.get_animation_list()[0]
	player.play(clip)
	player.pause()
	var materials := []
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		for i in mesh.mesh.get_surface_count():
			var m = mesh.get_surface_override_material(i)
			if m != null:
				materials.append(m)
	var camera: Camera3D = null
	if args.size() > 2:
		root.size = Vector2i(360, 360)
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
		root.add_child(camera)
		camera.make_current()
	var offsets := []
	for frame in args[1].split(","):
		player.seek((int(frame) - 1) / 24.0, true)
		await process_frame
		sheets.update()
		var row := []
		for m in materials:
			row.append(m.uv1_offset.x)
		offsets.append(row)
		if camera != null:
			var away := 4.0
			if args.size() > 4:
				# The head here is 1 unit high. As a head of 24 cm seen from 10 m, with the near plane at 5 cm: 42 units off, near 0.2.
				camera.projection = Camera3D.PROJECTION_PERSPECTIVE
				camera.near = 0.2
				camera.far = 200.0
				away = 42.0
				camera.fov = rad_to_deg(2.0 * atan(0.625 / away))
			for angle in args[3].split(","):
				var a := deg_to_rad(float(angle))
				camera.position = Vector3(away * sin(a), 0.52, away * cos(a))
				camera.rotation = Vector3(0, a, 0)
				for i in 3:
					await process_frame
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png("%s_%s_%s.png" % [args[2], frame, angle])
	var mip := []
	for m in materials:
		mip.append(m.albedo_texture.get_image().has_mipmaps())
	print("RESULT " + JSON.stringify({"sheets": found, "offsets": offsets, "mipmaps": mip}))
	quit()
