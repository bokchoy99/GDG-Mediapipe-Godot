extends Node2D

@onready var udp_receiver: UDPReceiver = $UDPReceiver
@onready var player: Fighter = $Player
@onready var bot: Fighter = $Bot
@onready var bot_ai: BotAI = $BotAI

@onready var p1_hp_bar: ProgressBar = $CanvasLayer/TopHUD/P1Panel/P1HPBar
@onready var p1_hp_label: Label = $CanvasLayer/TopHUD/P1Panel/P1HPLabel
@onready var p1_ult_bar: ProgressBar = $CanvasLayer/TopHUD/P1Panel/P1UltBar
@onready var p1_ult_label: Label = $CanvasLayer/TopHUD/P1Panel/P1UltLabel
@onready var p2_hp_bar: ProgressBar = $CanvasLayer/TopHUD/P2Panel/P2HPBar
@onready var p2_hp_label: Label = $CanvasLayer/TopHUD/P2Panel/P2HPLabel
@onready var p2_ult_bar: ProgressBar = $CanvasLayer/TopHUD/P2Panel/P2UltBar
@onready var p2_ult_label: Label = $CanvasLayer/TopHUD/P2Panel/P2UltLabel
@onready var timer_label: Label = $CanvasLayer/TopHUD/CenterPanel/TimerLabel
@onready var diff_button: Button = $CanvasLayer/TopHUD/CenterPanel/DiffButton
@onready var pause_button: Button = $CanvasLayer/TopHUD/CenterPanel/PauseButton

@onready var gesture_status_label: Label = $CanvasLayer/GestureHUD/StatusLabel
@onready var gesture_move_label: Label = $CanvasLayer/GestureHUD/MoveLabel
@onready var gesture_fingers_label: Label = $CanvasLayer/GestureHUD/FingersLabel
@onready var camera_preview: TextureRect = $CanvasLayer/CameraPanel/CameraPreview
@onready var camera_placeholder: Label = $CanvasLayer/CameraPanel/PlaceholderLabel

@onready var banner_label: Label = $CanvasLayer/BannerLabel
@onready var start_panel: Panel = $CanvasLayer/StartPanel
@onready var start_button: Button = $CanvasLayer/StartPanel/StartButton
@onready var pause_panel: Panel = $CanvasLayer/PausePanel
@onready var resume_button: Button = $CanvasLayer/PausePanel/VBox/ResumeButton
@onready var restart_button: Button = $CanvasLayer/PausePanel/VBox/RestartButton
@onready var home_button: Button = $CanvasLayer/PausePanel/VBox/HomeButton
@onready var game_over_panel: Panel = $CanvasLayer/GameOverPanel
@onready var winner_label: Label = $CanvasLayer/GameOverPanel/VBox/WinnerLabel
@onready var stats_label: Label = $CanvasLayer/GameOverPanel/VBox/StatsLabel
@onready var rematch_button: Button = $CanvasLayer/GameOverPanel/VBox/RematchButton

const MATCH_DURATION: float = 60.0
var time_left: float = MATCH_DURATION
var match_running: bool = true
var is_paused: bool = false
var _pause_key_lock: bool = false

var projectiles: Array[SpellProjectile] = []
var floating_texts: Array[Dictionary] = []
var screen_shake: float = 0.0
var banner_timer: float = 0.0
var _last_udp_action: String = "IDLE"
var _diff_modes: Array[String] = ["ง่าย", "ปกติ", "โหด"]
var _diff_idx: int = 1
var _thai_font: Font


func _ready() -> void:
	var sf := SystemFont.new()
	sf.font_names = PackedStringArray(["Leelawadee UI", "Tahoma", "Noto Sans Thai", "Arial"])
	_thai_font = sf
	var theme := Theme.new()
	theme.default_font = _thai_font
	for child in $CanvasLayer.get_children():
		if child is Control:
			child.theme = theme

	player.fighter_name = "ผู้เล่น (P1)"
	bot.fighter_name = "บอท"

	_style_bar(p1_hp_bar, Color(0.16, 0.78, 0.45), Color(0.1, 0.14, 0.22))
	_style_bar(p1_ult_bar, Color(0.65, 0.35, 0.95), Color(0.1, 0.14, 0.22))
	_style_bar(p2_hp_bar, Color(0.92, 0.28, 0.28), Color(0.1, 0.14, 0.22))
	_style_bar(p2_ult_bar, Color(0.65, 0.35, 0.95), Color(0.1, 0.14, 0.22))

	player.cast_spell.connect(_on_fighter_cast_spell)
	player.hp_changed.connect(_on_hp_changed)
	player.ult_changed.connect(_on_ult_changed)
	player.move_banner.connect(_on_move_banner)

	bot.cast_spell.connect(_on_fighter_cast_spell)
	bot.hp_changed.connect(_on_hp_changed)
	bot.ult_changed.connect(_on_ult_changed)
	bot.move_banner.connect(_on_move_banner)

	udp_receiver.gesture_received.connect(_on_udp_gesture)
	udp_receiver.video_frame_received.connect(_on_video_frame)
	rematch_button.pressed.connect(_show_start_guide)
	start_button.pressed.connect(_on_start_pressed)
	pause_button.pressed.connect(_toggle_pause)
	resume_button.pressed.connect(_toggle_pause)
	restart_button.pressed.connect(_on_restart_pressed)
	home_button.pressed.connect(_show_start_guide)
	diff_button.pressed.connect(_cycle_difficulty)

	bot_ai.setup(bot, player)
	_show_start_guide()


func _style_bar(bar: ProgressBar, fill_col: Color, bg_col: Color) -> void:
	var bg := StyleBoxFlat.new()
	bg.bg_color = bg_col
	bg.set_corner_radius_all(5)
	var fill := StyleBoxFlat.new()
	fill.bg_color = fill_col
	fill.set_corner_radius_all(5)
	bar.add_theme_stylebox_override("background", bg)
	bar.add_theme_stylebox_override("fill", fill)


func _show_start_guide() -> void:
	match_running = false
	is_paused = false
	start_panel.visible = true
	pause_panel.visible = false
	game_over_panel.visible = false


func _on_start_pressed() -> void:
	start_panel.visible = false
	pause_panel.visible = false
	_start_match()


func _toggle_pause() -> void:
	if not match_running:
		return
	is_paused = not is_paused
	pause_panel.visible = is_paused


func _on_restart_pressed() -> void:
	is_paused = false
	pause_panel.visible = false
	_start_match()


func _start_match() -> void:
	for p in projectiles:
		if is_instance_valid(p):
			p.queue_free()
	projectiles.clear()
	floating_texts.clear()

	time_left = MATCH_DURATION
	match_running = true
	is_paused = false
	pause_panel.visible = false
	banner_timer = 0.0
	banner_label.visible = false
	game_over_panel.visible = false

	player.reset_fighter()
	bot.reset_fighter()
	_update_timer_ui()


func _cycle_difficulty() -> void:
	_diff_idx = (_diff_idx + 1) % _diff_modes.size()
	var mode := _diff_modes[_diff_idx]
	bot_ai.difficulty = mode
	diff_button.text = "บอท: " + mode
	p2_hp_label.text = "บอท (%s): %d / %d" % [bot_ai.difficulty, bot.hp, Fighter.MAX_HP]


func _process(delta: float) -> void:
	_update_gesture_hud()

	if screen_shake > 0.0:
		screen_shake = maxf(0.0, screen_shake - delta * 25.0)
		position = Vector2(randf_range(-screen_shake, screen_shake), randf_range(-screen_shake, screen_shake))
	else:
		position = Vector2.ZERO

	if banner_timer > 0.0:
		banner_timer -= delta
		if banner_timer <= 0.0:
			banner_label.visible = false

	# Update floating combat texts
	for i in range(floating_texts.size() - 1, -1, -1):
		floating_texts[i]["pos"].y -= 48.0 * delta
		floating_texts[i]["life"] -= delta
		if floating_texts[i]["life"] <= 0.0:
			floating_texts.remove_at(i)

	if not match_running:
		if start_panel.visible and (Input.is_key_pressed(KEY_SPACE) or Input.is_key_pressed(KEY_ENTER)):
			_on_start_pressed()
		elif not start_panel.visible and Input.is_key_pressed(KEY_R):
			_show_start_guide()
		queue_redraw()
		return

	var pause_key := Input.is_key_pressed(KEY_P) or Input.is_key_pressed(KEY_ESCAPE)
	if pause_key and not _pause_key_lock:
		_toggle_pause()
	_pause_key_lock = pause_key

	if is_paused:
		return

	# Match Timer
	time_left = maxf(0.0, time_left - delta)
	_update_timer_ui()
	if time_left <= 0.0:
		_end_match()
		return

	# Keyboard Fallback Controls (for testing without webcam)
	_handle_keyboard_input()

	# Bot AI
	bot_ai.step(delta, projectiles)

	# Clean up & check projectile collisions
	_process_projectiles()
	queue_redraw()


func _handle_keyboard_input() -> void:
	if Input.is_key_pressed(KEY_J):
		player.perform_action("ATTACK", "Attack", "FIREBALL")
	elif Input.is_key_pressed(KEY_K):
		player.perform_action("SHIELD", "เกราะ")
	elif Input.is_key_pressed(KEY_L):
		player.perform_action("DODGE", "Dodge")
	elif Input.is_key_pressed(KEY_SPACE):
		player.perform_action("ULTIMATE", "Ultimate", "METEOR")


func _on_video_frame(tex: ImageTexture) -> void:
	camera_preview.texture = tex
	camera_placeholder.visible = false


func _on_udp_gesture(data: Dictionary) -> void:
	if not match_running or is_paused:
		return
	var action: String = str(data.get("action", "IDLE"))
	var move_name: String = str(data.get("move_name", ""))
	var spell_type: String = str(data.get("spell_type", "FIREBALL"))

	# Trigger on action change or continuous attack if cooldown ready
	if action in ["ATTACK", "SHIELD", "DODGE", "ULTIMATE"]:
		if action != _last_udp_action or action == "ATTACK":
			player.perform_action(action, move_name, spell_type)
	_last_udp_action = action


func _on_fighter_cast_spell(caster: Fighter, spell_type: String, move_name: String, spawn_pos: Vector2) -> void:
	var proj := SpellProjectile.new()
	add_child(proj)
	proj.setup(caster.fighter_id, spawn_pos, caster.facing, spell_type, move_name)
	projectiles.append(proj)


func _process_projectiles() -> void:
	# Clean inactive
	for i in range(projectiles.size() - 1, -1, -1):
		if not is_instance_valid(projectiles[i]) or not projectiles[i].active:
			projectiles.remove_at(i)

	# Spell Clash (projectile vs projectile)
	for i in range(projectiles.size()):
		var a := projectiles[i]
		if not a.active:
			continue
		for j in range(i + 1, projectiles.size()):
			var b := projectiles[j]
			if not b.active or a.owner_id == b.owner_id:
				continue
			if a.position.distance_to(b.position) < (a.radius + b.radius):
				if a.is_ultimate and b.is_ultimate:
					_spawn_floating_text((a.position + b.position) * 0.5, "BEAM CLASH!!", Color.YELLOW)
					screen_shake = 12.0
					a.active = false
					b.active = false
					a.queue_free()
					b.queue_free()
				elif a.is_ultimate and not b.is_ultimate:
					b.active = false
					b.queue_free()
				elif b.is_ultimate and not a.is_ultimate:
					a.active = false
					a.queue_free()
				else:
					_spawn_floating_text((a.position + b.position) * 0.5, "CLASH!", Color.WHITE)
					a.active = false
					b.active = false
					a.queue_free()
					b.queue_free()

	# Hit detection against fighters
	for p in projectiles:
		if not is_instance_valid(p) or not p.active:
			continue
		var target := bot if p.owner_id == 1 else player
		var attacker := player if p.owner_id == 1 else bot
		var hit_center := target.position + Vector2(0, -40)
		if p.position.distance_to(hit_center) < (p.radius + 32.0):
			var res := target.receive_hit(p)
			p.active = false
			p.queue_free()

			match res["result"]:
				"DODGED":
					_spawn_floating_text(hit_center, "Dodge!", Color.VIOLET)
				"BLOCKED":
					_spawn_floating_text(hit_center, "เกราะกันได้!", Color.CYAN)
				"HIT":
					attacker.hits_landed += 1
					var dmg: int = res["damage"]
					_spawn_floating_text(hit_center, "-%d" % dmg, Color(1.0, 0.35, 0.3))
					screen_shake = 10.0 if p.is_ultimate else 4.5
					if p.lifesteal:
						attacker.heal(12)
						_spawn_floating_text(attacker.position + Vector2(0, -85), "+12 HP!", Color.GREEN)

			if target.hp <= 0:
				_end_match()
				return


func _on_hp_changed(fighter: Fighter, new_hp: int, max_hp: int) -> void:
	if fighter.fighter_id == 1:
		p1_hp_bar.value = new_hp
		p1_hp_label.text = "ผู้เล่น (P1) — พลังชีวิต HP: %d / %d" % [new_hp, max_hp]
	else:
		p2_hp_bar.value = new_hp
		p2_hp_label.text = "บอท (%s) — พลังชีวิต HP: %d / %d" % [bot_ai.difficulty, new_hp, max_hp]


func _on_ult_changed(fighter: Fighter, new_ult: int) -> void:
	var ready_col := Color(0.98, 0.8, 0.1) if new_ult >= Fighter.MAX_ULT else Color(0.65, 0.35, 0.95)
	if fighter.fighter_id == 1:
		p1_ult_bar.value = new_ult
		_style_bar(p1_ult_bar, ready_col, Color(0.1, 0.14, 0.22))
		p1_ult_label.text = "เกจ Ultimate: %d%% %s" % [new_ult, "(พร้อมใช้!)" if new_ult >= Fighter.MAX_ULT else ""]
	else:
		p2_ult_bar.value = new_ult
		_style_bar(p2_ult_bar, ready_col, Color(0.1, 0.14, 0.22))
		p2_ult_label.text = "เกจ Ultimate: %d%% %s" % [new_ult, "(พร้อมใช้!)" if new_ult >= Fighter.MAX_ULT else ""]


func _on_move_banner(fighter: Fighter, move_name: String, is_ultimate: bool) -> void:
	if is_ultimate:
		banner_label.text = "%s: %s" % [fighter.fighter_name, move_name]
		banner_label.modulate = Color(1.0, 0.9, 0.2) if fighter.fighter_id == 1 else Color(1.0, 0.45, 0.3)
		banner_label.visible = true
		banner_timer = 1.6
	else:
		_spawn_floating_text(fighter.position + Vector2(0, -110), move_name, Color(0.85, 0.95, 1.0))


func _spawn_floating_text(pos: Vector2, text: String, col: Color) -> void:
	floating_texts.append({
		"pos": pos,
		"text": text,
		"color": col,
		"life": 0.9,
	})


func _update_timer_ui() -> void:
	timer_label.text = "%02d" % int(ceilf(time_left))


func _update_gesture_hud() -> void:
	var connected := udp_receiver.is_connected_recent()
	var data := udp_receiver.latest_data
	if connected:
		gesture_status_label.text = "กล้อง CV: เชื่อมต่อแล้ว (UDP :5005)"
		gesture_status_label.modulate = Color(0.3, 1.0, 0.5)
	else:
		gesture_status_label.text = "กล้อง CV: รอเชื่อมต่อ... (คีย์บอร์ด: J=Attack K=เกราะ L=Dodge Space=Ultimate)"
		gesture_status_label.modulate = Color(1.0, 0.78, 0.3)

	var mv := str(data.get("move_name", "-"))
	gesture_move_label.text = "ท่าปัจจุบัน: %s" % mv
	var f = data.get("fingers", [0, 0, 0, 0, 0])
	gesture_fingers_label.text = "นิ้ว [โป้ง,ชี้,กลาง,นาง,ก้อย]: %s" % str(f)


func _end_match() -> void:
	match_running = false
	game_over_panel.visible = true
	if player.hp > bot.hp:
		winner_label.text = "คุณชนะ!!"
		winner_label.modulate = Color(0.3, 0.95, 1.0)
	elif bot.hp > player.hp:
		winner_label.text = "บอทชนะ!"
		winner_label.modulate = Color(1.0, 0.4, 0.35)
	else:
		winner_label.text = "เสมอ!"
		winner_label.modulate = Color.YELLOW

	stats_label.text = (
		"เวลาที่เหลือ: %d วินาที\n" % int(ceilf(time_left))
		+ "โจมตีโดน: %d ครั้ง  |  ใช้ Ultimate: %d ครั้ง\n\nกด [R] หรือปุ่มด้านล่างเพื่อกลับหน้าแรก" % [player.hits_landed, player.ult_count]
	)


func _draw() -> void:
	# Arena Sky Gradient
	draw_rect(Rect2(0, 0, 1280, 720), Color(0.06, 0.08, 0.14))
	draw_rect(Rect2(0, 380, 1280, 340), Color(0.09, 0.11, 0.19))

	# Decorative Cyber Grid
	for gx in range(0, 1281, 80):
		draw_line(Vector2(gx, 0), Vector2(gx, 540), Color(0.16, 0.22, 0.35, 0.22), 1.0)
	for gy in range(80, 541, 80):
		draw_line(Vector2(0, gy), Vector2(1280, gy), Color(0.16, 0.22, 0.35, 0.22), 1.0)

	# Arena Main Floor & Platforms
	draw_rect(Rect2(120, 540, 1040, 26), Color(0.18, 0.24, 0.36))
	draw_line(Vector2(120, 540), Vector2(1160, 540), Color(0.35, 0.78, 1.0), 3.0)

	# Center Divider
	draw_line(Vector2(640, 140), Vector2(640, 535), Color(1.0, 1.0, 1.0, 0.08), 2.0)

	# Floating Combat Texts
	var font := _thai_font if _thai_font != null else ThemeDB.fallback_font
	for ft in floating_texts:
		var c: Color = ft["color"]
		c.a = clampf(ft["life"] * 1.4, 0.0, 1.0)
		draw_string(font, ft["pos"], ft["text"], HORIZONTAL_ALIGNMENT_CENTER, -1, 22, c)
