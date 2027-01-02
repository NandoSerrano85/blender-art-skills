extends SceneTree
# Draw a head's face map in Godot 4 from its .glb, its look file and the shader of references/face-map.md, one picture for each sun.
# tests/test_faces_map.py holds the pictures against Blender's.
#   godot --path DIR --script look_face.gd -- job.json
# job.json: {glb, look, shader, suns: [[x, y, z] in glTF axes], size: [w, h], view: height in metres, centre: [x, y, z], out: prefix}
var job: Dictionary; var mats := []; var axes := []; var frame := 0; var sun := 0

func _initialize() -> void:
	job = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))

func setup() -> void:
	var doc := GLTFDocument.new(); var state := GLTFState.new()
	if doc.append_from_file(job.glb, state) != OK:
		push_error("no glb"); quit(1); return
	var scene: Node = doc.generate_scene(state); root.add_child(scene)
	var look: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(job.look))
	var shader := Shader.new(); shader.code = FileAccess.get_file_as_string(job.shader)
	var entries := {}
	for e in look.materials: entries[e.name] = e
	for mi: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		for s in mi.mesh.get_surface_count():
			var e: Dictionary = entries.get(mi.mesh.surface_get_material(s).resource_name, {})
			if e.get("kind", "") != "toon": continue   # a flat colour stays as the .glb has it
			var m := ShaderMaterial.new(); m.shader = shader
			for k in ["base", "shadow"]: m.set_shader_parameter(k, Color.html(e[k]))
			for k in ["at", "soft"]: m.set_shader_parameter(k, e[k])
			if e.has("face_map"):
				var f: Dictionary = e.face_map
				var picture := Image.load_from_file(job.look.get_base_dir().path_join(f.picture))
				m.set_shader_parameter("face_picture", ImageTexture.create_from_image(picture))
				m.set_shader_parameter("size", f.size); m.set_shader_parameter("noon", Vector2(f.noon[0], f.noon[1]))
				var node: Node3D = scene if f.node == null else scene.find_child(f.node[-1], true, false)
				axes.append([m, node, Vector3(f.left[0], f.left[1], f.left[2]), Vector3(f.forward[0], f.forward[1], f.forward[2]), f.node == null])
			else:                                              # a plain toon part: the map's share is nothing
				var black := Image.create(3, 1, false, Image.FORMAT_RGB8); black.fill(Color.BLACK)
				m.set_shader_parameter("face_picture", ImageTexture.create_from_image(black))
			mats.append(m); mi.set_surface_override_material(s, m)
	var cam := Camera3D.new(); cam.projection = Camera3D.PROJECTION_ORTHOGONAL; cam.size = job.view; root.add_child(cam)
	var c := Vector3(job.centre[0], job.centre[1], job.centre[2]); cam.position = c + Vector3(0, 0, 3); cam.near = 0.05; cam.far = 20; cam.current = true
	var env := Environment.new(); env.background_mode = Environment.BG_COLOR; env.background_color = Color.BLACK
	var we := WorldEnvironment.new(); we.environment = env; root.add_child(we)
	root.size = Vector2i(job.size[0], job.size[1]); root.msaa_3d = Viewport.MSAA_DISABLED

func aim() -> void:
	var l: Array = job.suns[sun]
	for m: ShaderMaterial in mats: m.set_shader_parameter("sun", Vector3(l[0], l[1], l[2]))
	for a in axes:
		var turn: Basis = Basis.IDENTITY if a[4] else (a[1] as Node3D).global_basis.orthonormalized()
		a[0].set_shader_parameter("head_left", turn * (a[2] as Vector3)); a[0].set_shader_parameter("head_forward", turn * (a[3] as Vector3))

func _process(_delta: float) -> bool:
	frame += 1
	if frame == 1: setup(); aim(); return false
	if frame % 4 != 0: return false
	root.get_texture().get_image().save_png("%s%d.png" % [job.out, sun])
	sun += 1
	if sun >= job.suns.size():
		print("DREW ", sun); return true
	aim(); return false
