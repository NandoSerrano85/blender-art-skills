extends Node
## Face sheets from Blender (sheet.py) in Godot 4. Add this node under the imported character and give it the side file that
## sheet.write() made (fox.faces.json beside fox.glb). Every frame of the game it asks the AnimationPlayer which clip is on and
## where, and shows the drawing keyed there; a clip with no face keys holds the last drawing. Without a player or with a stopped one
## it reads the sheet's bone, so a face can be posed by hand. No shader of your own: it moves the UVs of the imported material.

@export_file("*.json") var side_file := ""

var _sheets := []
var _unknown := {}                      # clips already reported as not in the side file
var player: AnimationPlayer = null     # found under the character; set your own after setup() if there are several


func _ready() -> void:
	if side_file != "":
		setup(get_parent(), side_file)


## root: the imported character. Returns the number of sheets found; each one not found is reported.
func setup(root: Node, path: String) -> int:
	_sheets.clear()
	_unknown.clear()
	var said = JSON.parse_string(FileAccess.get_file_as_string(path))
	var again := "export again with sheet.write()"
	if not (said is Dictionary) or said.get("format") != "face sheets" or not str(said.get("version", "")).begins_with("1.") or not (said.get("sheets") is Array):
		push_error("face sheets: %s is not a side file that this script reads: %s" % [path, again])
		return 0
	var players := root.find_children("*", "AnimationPlayer", true, false)
	player = players[0] if players.size() > 0 else null
	for s in said["sheets"]:
		var lacks := ["material", "frames", "node", "rest", "axis", "step", "clips"].filter(func(k): return not (s is Dictionary and s.has(k)))
		if lacks.size() > 0:
			push_error("face sheets: a sheet in %s has no %s: %s" % [path, ", ".join(lacks), again])
			continue
		var skeleton: Skeleton3D = null
		var bone := -1
		for k in root.find_children("*", "Skeleton3D", true, false):
			for name in [s["node"], str(s["node"]).replace(":", "_").replace("/", "_")]:     # Godot cleans these from bone names
				if bone < 0 and k.find_bone(name) >= 0:
					skeleton = k
					bone = k.find_bone(name)
		var material: BaseMaterial3D = null
		for mesh in root.find_children("*", "MeshInstance3D", true, false):
			if mesh.mesh == null:
				continue
			for i in mesh.mesh.get_surface_count():
				var m = mesh.get_active_material(i)
				if m is BaseMaterial3D and m.resource_name == s["material"]:
					material = m.duplicate()          # each character has a face of its own
					mesh.set_surface_override_material(i, material)
		if skeleton == null or material == null:
			push_error("face sheets: no bone \"%s\" or no material \"%s\" under %s" % [s["node"], s["material"], root.name])
			continue
		_sheets.append({"skeleton": skeleton, "bone": bone, "material": material, "frames": int(s["frames"]), "step": float(s["step"]), "clips": s["clips"],
			"rest": Vector3(s["rest"][0], s["rest"][1], s["rest"][2]), "axis": Vector3(s["axis"][0], s["axis"][1], s["axis"][2])})
	update()
	return _sheets.size()


func _process(_delta: float) -> void:
	update()


func update() -> void:
	var clip := ""
	var at := 0.0
	if player != null and player.is_animation_active():       # false before the first play and after stop()
		clip = player.assigned_animation.get_file()     # during a crossfade this is the clip being faded to
		at = player.current_animation_position
	for s in _sheets:
		var frame: int
		var keys = _keys(s["clips"], clip) if clip != "" else null
		if keys == null:
			if clip != "" and not _unknown.has(clip):
				_unknown[clip] = true
				push_warning("face_sheets: the side file has no clip \"%s\": the bone is read, which slides. Export again with sheet.write()" % clip)
			var moved: Vector3 = s["skeleton"].get_bone_pose_position(s["bone"]) - s["rest"]
			frame = roundi(moved.dot(s["axis"]) / s["step"])
		elif keys.size() == 0:
			continue          # a clip with no face keys holds the last drawing; in a fade the bone would slide through others
		else:
			frame = int(keys[0][1])
			for k in keys:
				if float(k[0]) <= at + 0.0001:
					frame = int(k[1])
		s["material"].uv1_offset.x = float(clampi(frame, 0, s["frames"] - 1)) / float(s["frames"])


## The keys of a clip by the name Godot gave it; null when the side file has no such clip. An empty list: a clip with no face keys.
func _keys(clips: Dictionary, clip: String):
	if clips.has(clip):
		return clips[clip]
	for name in clips:
		if _clean(str(name)) == clip:
			return clips[name]
	for name in clips:
		if _godot(_clean(str(name))) == clip:
			return clips[name]
	return null


## The signs that Godot replaces in the name of an imported clip.
func _clean(name: String) -> String:
	for c in [".", ":", "@", "/", "\"", "%", ",", "["]:
		name = name.replace(c, "_")
	return name


## Godot takes "$loop", "-loop", "_loop" and the same with "cycle" out of a clip's name, in any letter case, and keeps a number after them.
func _godot(name: String) -> String:
	for word in ["loop", "cycle"]:
		var what := name
		while what.length() > 0 and (what[what.length() - 1] in "0123456789_" or what.unicode_at(what.length() - 1) <= 32):
			what = what.substr(0, what.length() - 1)
		var after := name.substr(what.length())
		if what.findn("$" + word) != -1:
			return what.replacen("$" + word, "") + after
		if what.to_lower().ends_with("-" + word) or what.to_lower().ends_with("_" + word):
			return what.substr(0, what.length() - word.length() - 1) + after
	return name
