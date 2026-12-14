extends CharacterBody2D
## player.gd — Sprint 3 & 4: ตัวละครผู้เล่น (รองรับทั้ง Keyboard Fallback และ MediaPipe UDP)

signal stats_changed(hp: int, max_hp: int, mana: float, max_mana: float)
signal player_died()
signal heal_triggered(amount: int)
signal screen_shake_requested(strength: float)

@export var max_hp: int = 100
@export var max_mana: float = 100.0
@export var move_speed: float = 400.0
# ฝั่งซ้าย 50% ของสนามประลอง (x: 54..564, y: 148..846)
@export var arena_bounds: Rect2 = Rect2(54, 148, 510, 698)

var hp: int = 100
var mana: float = 60.0
var is_shielding: bool = false
var is_invulnerable: bool = false
var shield_activated_time: float = -10.0

# สถานะสำหรับ Edge Trigger (Sprint 4B: กันท่าลั่นรัว 60 ครั้ง/วิ)
var _prev_action: String = "IDLE"
var _camera_move_dir: Vector2 = Vector2.ZERO
var _use_camera_control: bool = false
var _can_attack: bool = true
var _can_dodge: bool = true

var _projectile_script := preload("res://scripts/projectile.gd")

@onready var attack_timer: Timer = $AttackCooldown
@onready var dodge_timer: Timer = $DodgeCooldown
@onready var iframe_timer: Timer = $IFrameDuration


func _ready() -> void:
	add_to_group("player")
	hp = max_hp
	attack_timer.timeout.connect(func(): _can_attack = true)
	dodge_timer.timeout.connect(func(): _can_dodge = true)
	iframe_timer.timeout.connect(_end_iframes)
	stats_changed.emit(hp, max_hp, mana, max_mana)
	queue_redraw()


func _process(delta: float) -> void:
	# ฟื้นฟู Mana อัตโนมัติ
	if mana < max_mana:
		mana = minf(max_mana, mana + 8.0 * delta)
		stats_changed.emit(hp, max_hp, mana, max_mana)

	# 1. การเคลื่อนที่: คีย์บอร์ด (Fallback) หรือ 4 โซนขึ้น-ลง-ซ้าย-ขวา จากกล้อง
	var input_dir := Input.get_vector("move_left", "move_right", "move_up", "move_down")
	if input_dir != Vector2.ZERO:
		_use_camera_control = false
		velocity = input_dir * move_speed
		move_and_slide()
	elif _use_camera_control and _camera_move_dir != Vector2.ZERO:
		velocity = _camera_move_dir * move_speed
		move_and_slide()

	# จำกัดให้อยู่ในพื้นที่สนามประลอง
	position.x = clampf(position.x, arena_bounds.position.x, arena_bounds.end.x)
	position.y = clampf(position.y, arena_bounds.position.y, arena_bounds.end.y)

	# 2. Keyboard Fallback Actions (สำหรับเทสใน Sprint 3 ก่อนต่อกล้อง)
	if Input.is_action_just_pressed("attack"):
		_do_attack("FIREBALL")
	if Input.is_action_pressed("shield"):
		_set_shield(true)
	elif not _use_camera_control:
		_set_shield(false)
	if Input.is_action_just_pressed("dodge"):
		_do_dodge()
	if Input.is_action_just_pressed("ultimate"):
		_do_ultimate("METEOR")

	queue_redraw()


func apply_mediapipe_gesture(data: Dictionary) -> void:
	## เชื่อมข้อมูลจาก UDPReceiver (Sprint 4A & 4B)
	var hand_detected: bool = bool(data.get("hand_detected", false))
	var action: String = str(data.get("action", "IDLE"))
	var spell_type: String = str(data.get("spell_type", "FIREBALL"))
	var move_dir_str: String = str(data.get("move_dir", "CENTER"))

	_use_camera_control = hand_detected
	if hand_detected:
		match move_dir_str:
			"UP":
				_camera_move_dir = Vector2.UP
			"DOWN":
				_camera_move_dir = Vector2.DOWN
			"LEFT":
				_camera_move_dir = Vector2.LEFT
			"RIGHT":
				_camera_move_dir = Vector2.RIGHT
			_:
				_camera_move_dir = Vector2.ZERO
	else:
		_camera_move_dir = Vector2.ZERO

	# กางโล่ค้างได้ตราบใดที่ยังแบมืออยู่
	_set_shield(action == "SHIELD")

	# [Sprint 4B - Checkpoint 4B.1] Edge Trigger: ยิงเฉพาะตอนเปลี่ยนท่า (กันสแปม 60fps)
	var is_new_trigger := (action != _prev_action)
	_prev_action = action

	if action == "ATTACK" and (is_new_trigger or _can_attack):
		_do_attack(spell_type)
	elif action == "DODGE" and is_new_trigger:
		_do_dodge()
	elif action == "ULTIMATE" and is_new_trigger:
		_do_ultimate(spell_type)


func _set_shield(active: bool) -> void:
	if active and not is_shielding:
		shield_activated_time = Time.get_ticks_msec() / 1000.0
	is_shielding = active


func try_block_or_parry() -> String:
	if is_invulnerable:
		return "BLOCK"
	if not is_shielding:
		return "HIT"
	# [Sprint 4B Challenge] Perfect Parry ภายใน 0.30 วินาทีแรกที่กางโล่!
	var elapsed := (Time.get_ticks_msec() / 1000.0) - shield_activated_time
	if elapsed <= 0.30:
		screen_shake_requested.emit(8.0)
		return "PARRY"
	return "BLOCK"


func _do_attack(spell: String) -> void:
	if not _can_attack or is_shielding:
		return
	_can_attack = false
	attack_timer.start()
	_spawn_projectile(position + Vector2(28, 0), Vector2.RIGHT, spell, 12, 540.0)


func _do_dodge() -> void:
	if not _can_dodge:
		return
	_can_dodge = false
	dodge_timer.start()
	is_invulnerable = true
	iframe_timer.start()
	# พุ่งหลบขึ้น/ลงเล็กน้อย
	position.y = clampf(position.y - 55.0, arena_bounds.position.y, arena_bounds.end.y)


func _do_ultimate(spell: String) -> void:
	# [Sprint 4B Challenge] ระบบ Mana + ท่า Ultimate ตาม spell_type จาก Python
	if mana < 35.0:
		return
	mana -= 35.0
	stats_changed.emit(hp, max_hp, mana, max_mana)
	screen_shake_requested.emit(10.0)

	match spell:
		"RAPID":
			for i in range(5):
				var offset_y := (i - 2) * 18.0
				_spawn_projectile(position + Vector2(30, offset_y), Vector2.RIGHT, "RAPID", 8, 660.0)
		"DRAIN":
			_spawn_projectile(position + Vector2(30, 0), Vector2.RIGHT, "DRAIN", 18, 560.0)
			hp = mini(max_hp, hp + 12)
			heal_triggered.emit(12)
			stats_changed.emit(hp, max_hp, mana, max_mana)
		"CHAOS":
			_spawn_projectile(position + Vector2(30, 0), Vector2.RIGHT, "CHAOS", 32, 620.0)
		_:
			_spawn_projectile(position + Vector2(30, 0), Vector2.RIGHT, "METEOR", 26, 480.0)


func _spawn_projectile(pos: Vector2, dir: Vector2, spell: String, dmg: int, spd: float) -> void:
	var proj := Area2D.new()
	proj.set_script(_projectile_script)
	proj.position = pos
	proj.direction = dir.normalized()
	proj.spell_type = spell
	proj.damage = dmg
	proj.speed = spd
	proj.is_player_projectile = true

	var col := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 14.0 if spell in ["METEOR", "CHAOS"] else 10.0
	col.shape = shape
	proj.add_child(col)

	get_parent().add_child(proj)


func _end_iframes() -> void:
	is_invulnerable = false


func take_damage(amount: int) -> void:
	if is_invulnerable or hp <= 0:
		return
	hp = maxi(0, hp - amount)
	screen_shake_requested.emit(6.0)
	stats_changed.emit(hp, max_hp, mana, max_mana)
	if hp == 0:
		player_died.emit()


func reset_player() -> void:
	hp = max_hp
	mana = 60.0
	is_shielding = false
	is_invulnerable = false
	position = Vector2(280, 495)
	_camera_move_dir = Vector2.ZERO
	stats_changed.emit(hp, max_hp, mana, max_mana)
	queue_redraw()


func _draw() -> void:
	# วาดตัวละครนักเวทสไตล์ Google Light Theme
	var body_color := Color("#4285F4")  # Google Blue
	if is_invulnerable:
		body_color = Color(0.26, 0.52, 0.96, 0.45)

	# เงาใต้ตัว
	draw_circle(Vector2(0, 26), 20.0, Color(0.26, 0.52, 0.96, 0.16))
	# ตัวละคร + ขอบขาว
	draw_circle(Vector2.ZERO, 24.0, Color.WHITE)
	draw_circle(Vector2.ZERO, 20.0, body_color)
	# หมวก/สัญลักษณ์นักเวท
	var hat := PackedVector2Array([Vector2(-14, -14), Vector2(14, -14), Vector2(0, -36)])
	draw_colored_polygon(hat, Color("#1A73E8"))

	# วาดโล่พลังงาน (Aegis Barrier)
	if is_shielding:
		var elapsed := (Time.get_ticks_msec() / 1000.0) - shield_activated_time
		var shield_col := Color("#FBBC04") if elapsed <= 0.30 else Color("#4285F4")
		draw_arc(Vector2(14, 0), 36.0, -PI * 0.45, PI * 0.45, 24, shield_col, 5.0)
		draw_arc(Vector2(14, 0), 32.0, -PI * 0.45, PI * 0.45, 24, Color(shield_col.r, shield_col.g, shield_col.b, 0.35), 10.0)
