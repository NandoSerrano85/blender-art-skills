extends SceneTree
# Runs the script that references/game-data.md gives for Godot, as a game would: a character with its clip looping, stepped by hand.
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
	var clip := player.get_animation_list()[0]
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	player.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	player.play(clip)
	for step in 25:
		player.advance(0.0 if step == 0 else 0.09); hero._process(0.09)
	var socket: Node = hero.find_child("socket_hand_R", true, false)
	print("HUNG ", socket.get_child_count())
	return true
