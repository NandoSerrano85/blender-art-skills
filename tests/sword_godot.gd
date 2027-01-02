extends SceneTree
# Runs the script that references/game-data.md gives for Godot, as a game would, stepped by hand: its walk looping, then a clip that ends.
var hero: Node3D; var player: AnimationPlayer; var frames := 0

func _initialize() -> void:
	hero = Node3D.new(); hero.set_script(load("res://hero.gd"))
	var fox: Node = load("res://fox.glb").instantiate(); fox.name = "Fox"; hero.add_child(fox)
	root.add_child(hero)

func _process(_delta: float) -> bool:
	frames += 1
	if frames < 2: return false
	hero.set_process(false)                              # stepped here, so that every step is the same
	player = hero.find_child("AnimationPlayer", true, false)
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.stop(); player.play("walk"); hero.set("clip", "")
	print("BEGIN")          # what was heard while the scene was being set up does not count
	for step in 25:
		player.advance(0.0 if step == 0 else 0.09); hero._process(0.09)
	print("THEN")
	player.play("swing")
	for step in 12:
		player.advance(0.0 if step == 0 else 0.09); hero._process(0.09)
	var socket: Node = hero.find_child("socket_hand_R", true, false)
	print("HUNG ", socket.get_child_count())
	return true
