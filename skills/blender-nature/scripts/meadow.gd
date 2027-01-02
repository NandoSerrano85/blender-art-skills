# Loads an exported drawn meadow into a Godot 4 scene and gives it the paint's shader: Meadow.build("res://meadow.glb", sun) -> Node3D.
# begin and end, in metres from the camera, show the meshes between them only: for the levels of a tree.
# Put this file and meadow.gdshader in one folder of the project, with the four files of game.export.
extends RefCounted

const SQUARE := 9.0                  # metres: the grass is cut into squares, and a square that is far off is not drawn at all


static func build(path: String, sun: DirectionalLight3D = null, begin := 0.0, end := 0.0) -> Node3D:
	var stem := path.trim_suffix(".glb")
	var root := Node3D.new()
	var lost := "%s is missing or broken: keep the files of game.export together, and in an exported game see that the preset packs them"
	var data = JSON.parse_string(FileAccess.get_file_as_string(stem + ".meadow.json")) if FileAccess.file_exists(stem + ".meadow.json") else null
	if not data is Dictionary:
		push_error(lost % (stem + ".meadow.json"))
		return root
	if data.get("grass") != null:
		var file: String = path.get_base_dir().path_join(data["grass"]["glb"])
		if not ResourceLoader.exists(file):
			push_error(lost % file)
			data["grass"] = null
	var shader: Shader = preload("meadow.gdshader")
	if data.get("glb") != null and not ResourceLoader.exists(path): push_error(lost % path)
	elif data.get("glb") != null:
		var scene: Node = (load(path) as PackedScene).instantiate()
		root.add_child(scene)
		for mi in scene.find_children("*", "MeshInstance3D", true, false):
			_paint(mi.mesh, shader, data, false)
			mi.visibility_range_begin = begin
			mi.visibility_range_end = end
	var g = data.get("grass")
	if g != null:
		var tufts: Node = (load(path.get_base_dir().path_join(g["glb"])) as PackedScene).instantiate()
		var file := path.get_base_dir().path_join(g["places"])
		var said = JSON.parse_string(FileAccess.get_file_as_string(file)) if FileAccess.file_exists(file) else null
		var rows := PackedFloat32Array()
		if said is Dictionary and said.has("float32"): rows = Marshalls.base64_to_raw(said["float32"]).to_float32_array()
		var count := rows.size() / 14
		if count != int(g["count"]): push_error("%s: %d places where %d belong, so grass is missing. Put the file beside %s, and in an exported game see that the preset packs it." % [file, count, int(g["count"]), path])
		for k in g["meshes"].size():
			var source: MeshInstance3D = tufts.find_child(g["meshes"][k], true, false)
			_paint(source.mesh, shader, data, true)
			var squares := {}
			for i in count:
				if int(rows[i * 14 + 12]) != k: continue
				var square := Vector2i(floori(rows[i * 14 + 3] / SQUARE), floori(rows[i * 14 + 11] / SQUARE))
				if not squares.has(square): squares[square] = []
				squares[square].append(i)
			for square in squares:
				var mine: Array = squares[square]
				var many := MultiMesh.new()
				many.transform_format = MultiMesh.TRANSFORM_3D
				many.use_custom_data = true
				many.use_colors = true                      # white: without it the Compatibility renderer reads the vertex colour as black
				many.mesh = source.mesh
				many.instance_count = mine.size()
				for n in mine.size():
					var at: int = mine[n] * 14
					var basis := Basis(Vector3(rows[at], rows[at + 4], rows[at + 8]), Vector3(rows[at + 1], rows[at + 5], rows[at + 9]), Vector3(rows[at + 2], rows[at + 6], rows[at + 10]))
					var origin := Vector3(rows[at + 3], rows[at + 7], rows[at + 11])
					many.set_instance_transform(n, Transform3D(basis, origin))
					many.set_instance_color(n, Color.WHITE)
					many.set_instance_custom_data(n, Color(rows[at + 13] + minf(float(mine[n]) / count, 0.999), origin.x, origin.y, origin.z))
				var field := MultiMeshInstance3D.new()
				field.name = "grass_%d_%d_%d" % [k, square.x, square.y]
				field.multimesh = many
				field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF      # the shade between blades is in the paint, and a field costs no shadow pass
				field.visibility_range_end = float(g["far"][1]) + 1.5 * SQUARE          # past this every tuft of the square is folded away, so no edge is seen
				root.add_child(field)
		tufts.free()
	if sun == null: push_warning("Meadow.build got no sun: without a DirectionalLight3D the meadow is black, and it is not aimed as it was painted")
	else:
		var way := Vector3(data["sun_direction"][0], data["sun_direction"][1], data["sun_direction"][2])
		sun.look_at_from_position(way * 10.0, Vector3.ZERO, Vector3.UP if absf(way.y) < 0.99 else Vector3.FORWARD)
		sun.shadow_enabled = true
		sun.shadow_bias = 0.05                          # under these a stone shows stripes of its own shadow; the defaults (0.1 and 2.0) lift a trunk off its shadow
		sun.shadow_normal_bias = 1.2
	return root


static func _paint(mesh: Mesh, shader: Shader, data: Dictionary, grass: bool) -> void:
	for s in mesh.get_surface_count():
		var was := mesh.surface_get_material(s)
		var said: Dictionary = was.get_meta("extras", {}).get("meadow", {}) if was != null else {}
		if said.is_empty(): continue
		var m := ShaderMaterial.new()
		m.shader = shader
		m.resource_name = was.resource_name
		var kind: String = said["kind"]
		m.set_shader_parameter("kind", {"rock": 1, "leaf": 2, "grass": 3}.get(kind, 0))
		m.set_shader_parameter("grass", grass)
		m.set_shader_parameter("edge_fade", 1.0 if said.get("level", "") == "far" else 0.0)
		if was is BaseMaterial3D and was.albedo_texture != null:
			m.set_shader_parameter("textured", not said.has("card"))
			m.set_shader_parameter("card", said.has("card"))
			m.set_shader_parameter("paint", was.albedo_texture)
		m.set_shader_parameter("sun_tint", Color.html(data["sun"]))
		m.set_shader_parameter("shade_tint", Color.html(data["shade"]))
		m.set_shader_parameter("highlight", Color.html(said.get("highlight", said.get("dry", "#ffffff"))))
		if data.get("grass") != null:
			var low: Array = data["grass_low"]
			m.set_shader_parameter("grass_low", Vector3(low[0], low[1], low[2]))
			if kind == "turf": m.set_shader_parameter("far_ground", Vector3(data["far_ground"][0], data["far_ground"][1], data["far_ground"][2]))
		m.set_shader_parameter("grass_far", Vector2(data["grass"]["far"][0], data["grass"]["far"][1]) if data.get("grass") != null else Vector2(30, 40))
		mesh.surface_set_material(s, m)
