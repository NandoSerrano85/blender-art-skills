extends SceneTree
# Place the pieces of a modular kit (blender-architecture, kit.py) again in Godot 4 with GridMap, from the town's .glb and the list that
# kit.listing gives, and say whether every piece came to stand where Blender put it. With a screen it also saves pictures of the GridMap
# town under one sun with shadows, in two tones from the sheet and its shade picture.
#
#   python examples/town.py kit glb && printf 'config_version=5\n' > kit/project.godot && cp skills/blender-architecture/scripts/kit_godot.gd kit/
#   godot --headless --import --path kit
#   godot --headless --path kit --script kit_godot.gd -- town.glb town.json                       facts only
#   godot --path kit --script kit_godot.gd -- town.glb town.json shade.png      pictures: kit_eye.png, kit_above.png
#
# Use the Forward+ renderer for the pictures (the default): under --rendering-driver opengl3 the shadowed sun came out washed out here.
#
# The mapping: a Blender cell (x, y, level) is the GridMap cell (x, level, -y - 1), cell_size (2, 3, 2), centred in x and z and not in y,
# the GridMap 0.3 above the ground; a turn about Blender's Z is the same turn about Godot's Y. One GridMap holds one piece a cell, so the
# pieces are dealt into as many GridMaps as the fullest cell needs.

var args: PackedStringArray; var frames := 0; var camera: Camera3D; var shot := 0
const VIEWS := [["kit_eye.png", Vector3(-4.5, 1.6, 3.4), Vector3(8, 3.0, 2.4), 62.0], ["kit_above.png", Vector3(-14, 30, 26), Vector3(3, 1.0, 2.5), 40.0]]

const TONES := """
shader_type spatial;
render_mode ambient_light_disabled, specular_disabled, cull_back;
uniform sampler2D lit : source_color, filter_linear_mipmap;
uniform sampler2D shade : source_color, filter_linear_mipmap;
varying vec3 bright; varying vec3 dark;
void fragment() { ALBEDO = vec3(1.0); bright = texture(lit, UV).rgb * COLOR.rgb; dark = texture(shade, UV).rgb * COLOR.rgb; }
void light() { float sun = step(0.02, dot(NORMAL, LIGHT)) * step(0.5, ATTENUATION); DIFFUSE_LIGHT = mix(dark, bright, sun); }
"""


func _initialize() -> void:
	args = OS.get_cmdline_user_args()


func _clean(n: String) -> String:
	return n.replace(".", "_").replace(":", "_").replace("@", "_")


func _build() -> Dictionary:
	var scene: Node3D = load("res://" + args[0]).instantiate(); root.add_child(scene)
	var listed: Array = JSON.parse_string(FileAccess.get_file_as_string("res://" + args[1]))
	var found := {}
	for mi in scene.find_children("*", "MeshInstance3D", true, false): found[str(mi.name)] = mi
	var library := MeshLibrary.new(); var items := {}; var meshes := {}; var maps: Array = []; var worst := 0.0; var missing: Array = []; var copied: Array = []
	var wanted: Array = []
	for e in listed:
		var node: MeshInstance3D = found.get(_clean(e.name))
		if node == null: missing.append(e.name); continue
		var piece: String = e.piece
		if not items.has(piece):
			var id := items.size(); items[piece] = id; meshes[piece] = node.mesh
			library.create_item(id); library.set_item_name(id, piece); library.set_item_mesh(id, node.mesh)
			var shift := Transform3D(Basis(), Vector3(e.offset[0], e.offset[2], -e.offset[1]))
			library.set_item_mesh_transform(id, shift)
			# a file has no collision: without a shape a player falls through. The mesh's own triangles; a door gets none, a game moves it
			if not piece.begins_with("door"): library.set_item_shapes(id, [node.mesh.create_trimesh_shape(), shift])
		elif meshes[piece] != node.mesh: copied.append(e.name)
		var cell := Vector3i(int(e.cell[0]), int(e.cell[2]), -int(e.cell[1]) - 1)
		var k := 0
		while k < maps.size() and maps[k].get_cell_item(cell) != GridMap.INVALID_CELL_ITEM: k += 1
		if k == maps.size():
			var g := GridMap.new(); g.mesh_library = library; g.cell_size = Vector3(2, 3, 2); g.cell_center_y = false; g.position = Vector3(0, 0.3, 0)
			root.add_child(g); maps.append(g)
		var grid: GridMap = maps[k]
		grid.set_cell_item(cell, items[piece], grid.get_orthogonal_index_from_basis(Basis(Vector3.UP, deg_to_rad(e.turn))))
		wanted.append([grid, cell, piece, node])
	for w in wanted:
		var grid: GridMap = w[0]; var cell: Vector3i = w[1]; var id: int = items[w[2]]; var node: MeshInstance3D = w[3]
		var placed: Transform3D = Transform3D(Basis(), grid.position) * Transform3D(grid.get_cell_item_basis(cell), grid.map_to_local(cell)) * library.get_item_mesh_transform(id)
		var there: Transform3D = node.global_transform
		var off: float = placed.origin.distance_to(there.origin)
		for i in 3: off = max(off, (placed.basis[i] - there.basis[i]).length())
		worst = max(worst, off)
	var shaped := 0
	for id in library.get_item_list(): shaped += 1 if library.get_item_shapes(id).size() > 0 else 0
	var facts := {"shaped": shaped, "doors": items.keys().filter(func(n): return n.begins_with("door")).size(), "listed": listed.size(), "placed": wanted.size(), "missing": missing.size(), "copied_meshes": copied.size(), "items": items.size(), "gridmaps": maps.size(), "worst_off": snappedf(worst, 0.0001)}
	scene.visible = false
	return facts


func _dress() -> void:
	var sheet: Texture2D = null
	for g in root.find_children("*", "GridMap", true, false):
		var library: MeshLibrary = g.mesh_library
		for id in library.get_item_list():
			var mesh := library.get_item_mesh(id)
			if sheet == null: sheet = (mesh.surface_get_material(0) as BaseMaterial3D).albedo_texture
		break
	var image := Image.load_from_file("res://" + args[2]); image.generate_mipmaps()
	var code := Shader.new(); code.code = TONES
	var mat := ShaderMaterial.new(); mat.shader = code; mat.set_shader_parameter("lit", sheet); mat.set_shader_parameter("shade", ImageTexture.create_from_image(image))
	for g in root.find_children("*", "GridMap", true, false):
		for id in g.mesh_library.get_item_list():
			var mesh: Mesh = g.mesh_library.get_item_mesh(id)
			for s in mesh.get_surface_count(): mesh.surface_set_material(s, mat)
	var ground := MeshInstance3D.new(); var plane := PlaneMesh.new(); plane.size = Vector2(400, 400); ground.mesh = plane
	var earth := StandardMaterial3D.new(); earth.albedo_color = Color("#c2bca6"); earth.roughness = 1.0; ground.material_override = earth; root.add_child(ground)
	var sun := DirectionalLight3D.new(); sun.shadow_enabled = true; sun.directional_shadow_max_distance = 90.0; root.add_child(sun)
	sun.look_at_from_position(Vector3(0.42, 0.6, 0.68) * 40.0, Vector3.ZERO)
	var env := WorldEnvironment.new(); var e := Environment.new(); e.background_mode = Environment.BG_COLOR; e.background_color = Color("#abbdd6")
	# The buildings take their shade from the sheet. Whatever the engine lights itself (this ground, a figure, a prop) takes it from these
	# two: ambient alone is the colour in shadow, ambient and sun together give the surface's own colour, as Blender's toon shows it.
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR; e.ambient_light_color = Color("#c5c3f2"); e.ambient_light_energy = 1.0; env.environment = e; root.add_child(env)
	sun.light_color = Color("#dfe179"); sun.light_energy = 1.0
	camera = Camera3D.new(); root.add_child(camera); camera.current = true


func _aim() -> void:
	var v: Array = VIEWS[shot]; camera.fov = v[3]; camera.look_at_from_position(v[1], v[2])


func _process(_delta: float) -> bool:
	frames += 1
	if frames == 1:
		print("RESULT ", JSON.stringify(_build()))
		if DisplayServer.get_name() == "headless" or args.size() < 3: return true
		_dress(); _aim(); return false
	if frames % 10 == 0:
		root.get_texture().get_image().save_png("res://" + VIEWS[shot][0]); print("SAVED ", VIEWS[shot][0])
		shot += 1
		if shot == VIEWS.size(): return true
		_aim()
	return false
