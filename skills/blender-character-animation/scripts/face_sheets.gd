extends Node
## Face sheets from Blender (sheet.py) in Godot 4. Add this node under the imported character and give it the side file that
## sheet.write() made (fox.faces.json beside fox.glb). Every frame of the game it reads where each sheet's bone is and moves the
## picture to that frame. No shader of your own: it moves the UVs of the imported material.

@export_file("*.json") var side_file := ""

var _sheets := []


func _ready() -> void:
	if side_file != "":
		setup(get_parent(), side_file)


## root: the imported character. Returns the number of sheets found; each one not found is reported.
func setup(root: Node, path: String) -> int:
	_sheets.clear()
	var said = JSON.parse_string(FileAccess.get_file_as_string(path))
	if said == null or not said.has("sheets"):
		push_error("face sheets: %s is not a side file of sheet.write()" % path)
		return 0
	for s in said["sheets"]:
		var skeleton: Skeleton3D = null
		var bone := -1
		for k in root.find_children("*", "Skeleton3D", true, false):
			if k.find_bone(s["node"]) >= 0:
				skeleton = k
				bone = k.find_bone(s["node"])
		var material: BaseMaterial3D = null
		for mesh in root.find_children("*", "MeshInstance3D", true, false):
			for i in mesh.mesh.get_surface_count():
				var m = mesh.get_active_material(i)
				if m is BaseMaterial3D and m.resource_name == s["material"]:
					material = m.duplicate()          # each character has a face of its own
					mesh.set_surface_override_material(i, material)
		if skeleton == null or material == null:
			push_error("face sheets: no bone \"%s\" or no material \"%s\" under %s" % [s["node"], s["material"], root.name])
			continue
		_sheets.append({"skeleton": skeleton, "bone": bone, "material": material, "frames": int(s["frames"]), "step": float(s["step"]),
			"rest": Vector3(s["rest"][0], s["rest"][1], s["rest"][2]), "axis": Vector3(s["axis"][0], s["axis"][1], s["axis"][2])})
	update()
	return _sheets.size()


func _process(_delta: float) -> void:
	update()


func update() -> void:
	for s in _sheets:
		var moved: Vector3 = s["skeleton"].get_bone_pose_position(s["bone"]) - s["rest"]
		var frame := clampi(roundi(moved.dot(s["axis"]) / s["step"]), 0, s["frames"] - 1)
		s["material"].uv1_offset.x = float(frame) / float(s["frames"])
