extends Node2D
## main.gd — 1600x900 Big Screen, 50/50 Split Arena & Right-Side Live MediaPipe Camera

@onready var udp_receiver: Node = $UDPReceiver
@onready var arena_camera: Camera2D = $ArenaCamera
@onready var player: CharacterBody2D = $Player
@onready var boss: CharacterBody2D = $Boss

@onready var player_hp_bar: ProgressBar = $HUD/TopBar/PlayerCard/VBox/HPBar
@onready var player_mana_bar: ProgressBar = $HUD/TopBar/PlayerCard/VBox/ManaBar
@onready var boss_hp_bar: ProgressBar = $HUD/TopBar/BossCard/VBox/BossHPBar
@onready var boss_title: Label = $HUD/TopBar/BossCard/VBox/BossLabel
@onready var gesture_badge: Label = $HUD/TopBar/CenterCard/VBox/GestureLabel
@onready var udp_status_label: Label = $HUD/TopBar/CenterCard/VBox/UDPStatus
@onready var pause_btn: Button = $HUD/TopBar/CenterCard/VBox/ControlsRow/PauseButton
@onready var restart_btn: Button = $HUD/TopBar/CenterCard/VBox/ControlsRow/RestartTopButton

@onready var camera_feed_rect: TextureRect = $HUD/RightCameraPanel/VBox/CameraFrame/CameraTexture
@onready var camera_placeholder: Label = $HUD/RightCameraPanel/VBox/CameraFrame/CameraPlaceholder
@onready var zone_label: Label = $HUD/RightCameraPanel/VBox/ZoneStatusLabel

@onready var start_overlay: PanelContainer = $HUD/StartOverlay
@onready var start_preview_label: Label = $HUD/StartOverlay/VBox/LivePreviewLabel
@onready var start_btn: Button = $HUD/StartOverlay/VBox/StartButton

@onready var end_overlay: PanelContainer = $HUD/EndOverlay
@onready var end_title: Label = $HUD/EndOverlay/VBox/ResultLabel
@onready var play_again_btn: Button = $HUD/EndOverlay/VBox/RestartButton

var _shake_amount: float = 0.0
var _game_started: bool = false
var _is_paused: bool = false


func _ready() -> void:
	$HUD.process_mode = Node.PROCESS_MODE_ALWAYS
	$UDPReceiver.process_mode = Node.PROCESS_MODE_ALWAYS

	end_overlay.visible = false
	start_overlay.visible = true
	get_tree().paused = true

	udp_receiver.gesture_received.connect(_on_gesture_received)
	udp_receiver.camera_frame_received.connect(_on_camera_frame_received)
	udp_receiver.connection_status_changed.connect(_on_udp_status_changed)

	player.stats_changed.connect(_on_player_stats_changed)
	player.player_died.connect(_on_player_died)
	player.screen_shake_requested.connect(func(s: float): _shake_amount = maxf(_shake_amount, s))

	boss.boss_stats_changed.connect(_on_boss_stats_changed)
	boss.boss_defeated.connect(_on_boss_defeated)

	start_btn.pressed.connect(_on_start_pressed)
	pause_btn.pressed.connect(_on_pause_pressed)
	restart_btn.pressed.connect(_on_restart_pressed)
	play_again_btn.pressed.connect(_on_restart_pressed)
	_update_pause_button()
	queue_redraw()


func _process(delta: float) -> void:
	if not _game_started or _is_paused:
		arena_camera.offset = Vector2.ZERO
		return
	if _shake_amount > 0.1:
		arena_camera.offset = Vector2(randf_range(-_shake_amount, _shake_amount), randf_range(-_shake_amount, _shake_amount))
		_shake_amount = lerpf(_shake_amount, 0.0, 10.0 * delta)
	else:
		arena_camera.offset = Vector2.ZERO


func _draw() -> void:
	# พื้นหลังหลักโทนสว่าง ฟ้าอ่อน (Google Sky-Blue 1600x900)
	draw_rect(Rect2(Vector2.ZERO, Vector2(1600, 900)), Color("#F0F7FF"))

	# กรอบสนามประลอง (x: 24..1164 = กว้าง 1140px, y: 118..876 = สูง 758px)
	# แบ่งครึ่ง 50 / 50 เป๊ะที่ x = 594 (ซ้าย 570px / ขวา 570px)
	var left_half := Rect2(Vector2(24, 118), Vector2(570, 758))
	var right_half := Rect2(Vector2(594, 118), Vector2(570, 758))
	var full_arena := Rect2(Vector2(24, 118), Vector2(1140, 758))

	draw_rect(left_half, Color(0.2588, 0.5216, 0.9569, 0.05))   # ฝั่ง Player (ฟ้าอ่อน)
	draw_rect(right_half, Color(0.9176, 0.2627, 0.2078, 0.035)) # ฝั่ง Boss (ชมพู/แดงจางๆ)

	# ตารางพื้นสนาม
	var grid_col := Color("#DCEBFA")
	for x in range(24, 1165, 48):
		draw_line(Vector2(x, 118), Vector2(x, 876), grid_col, 1.0)
	for y in range(118, 877, 48):
		draw_line(Vector2(24, y), Vector2(1164, y), grid_col, 1.0)

	# กรอบสนาม + เส้นแบ่งครึ่ง 50/50 + วงกลมกลางสนาม
	draw_rect(full_arena, Color("#AECBFA"), false, 3.0)
	draw_line(Vector2(594, 118), Vector2(594, 876), Color("#4285F4"), 3.0)
	draw_arc(Vector2(594, 497), 64.0, 0.0, TAU, 48, Color(0.2588, 0.5216, 0.9569, 0.35), 2.5)


func _on_camera_frame_received(tex: ImageTexture) -> void:
	camera_feed_rect.texture = tex
	camera_placeholder.visible = false


func _on_gesture_received(data: Dictionary) -> void:
	var action: String = str(data.get("action", "IDLE"))
	var move_name: String = str(data.get("move_name", "Ready / พร้อม"))
	var move_dir: String = str(data.get("move_dir", "CENTER"))
	gesture_badge.text = "%s  |  %s" % [action, move_name]
	zone_label.text = "Zone: %s   |   Pose: %s" % [move_dir, move_name]
	start_preview_label.text = "Live Camera: [%s]  %s  |  %s" % [move_dir, action, move_name]

	if _game_started and not _is_paused:
		player.apply_mediapipe_gesture(data)


func _on_udp_status_changed(is_connected: bool) -> void:
	if is_connected:
		udp_status_label.text = "MediaPipe UDP: CONNECTED (5005 + Video 5006)"
		udp_status_label.modulate = Color("#1E8E3E")
	else:
		udp_status_label.text = "MediaPipe UDP: WAITING (WASD + J/K/L/U)"
		udp_status_label.modulate = Color("#5F6368")
		camera_placeholder.visible = true


func _on_player_stats_changed(hp: int, max_hp: int, mana: float, max_mana: float) -> void:
	player_hp_bar.max_value = max_hp
	player_hp_bar.value = hp
	player_mana_bar.max_value = max_mana
	player_mana_bar.value = mana


func _on_boss_stats_changed(hp: int, max_hp: int, is_phase_2: bool) -> void:
	boss_hp_bar.max_value = max_hp
	boss_hp_bar.value = hp
	boss_title.text = "ARENA BOSS (PHASE 2!)" if is_phase_2 else "ARENA BOSS"


func _on_start_pressed() -> void:
	_game_started = true
	_is_paused = false
	start_overlay.visible = false
	get_tree().paused = false
	_update_pause_button()


func _on_pause_pressed() -> void:
	if not _game_started or end_overlay.visible:
		return
	_is_paused = not _is_paused
	get_tree().paused = _is_paused
	_update_pause_button()


func _update_pause_button() -> void:
	pause_btn.disabled = not _game_started or end_overlay.visible
	pause_btn.text = "▶ Resume" if _is_paused else "⏸ Pause"


func _on_player_died() -> void:
	_is_paused = true
	get_tree().paused = true
	end_title.text = "DEFEAT! Try Again"
	end_title.modulate = Color("#EA4335")
	end_overlay.visible = true
	_update_pause_button()


func _on_boss_defeated() -> void:
	_is_paused = true
	get_tree().paused = true
	end_title.text = "VICTORY! Boss Defeated!"
	end_title.modulate = Color("#1A73E8")
	end_overlay.visible = true
	_update_pause_button()


func _on_restart_pressed() -> void:
	end_overlay.visible = false
	start_overlay.visible = false
	_game_started = true
	_is_paused = false
	get_tree().paused = false
	for child in get_children():
		if child is Area2D:
			child.queue_free()
	player.reset_player()
	boss.reset_boss()
	_update_pause_button()
