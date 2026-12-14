extends CharacterBody2D
## boss.gd — Sprint 4B: บอสประจำสนามประลอง (มี Phase 2 เมื่อ HP < 50%)

signal boss_stats_changed(hp: int, max_hp: int, is_phase_2: bool)
signal boss_defeated()

@export var max_hp: int = 200
# ฝั่งขวา 50% ของสนามประลอง (x: 594..1164)
@export var move_range_y: Vector2 = Vector2(175, 820)
@export var move_range_x: Vector2 = Vector2(720, 1090)

var hp: int = 200
var is_phase_2: bool = false
var _move_dir: float = 1.0
var _move_dir_x: float = -1.0
var _projectile_script := preload("res://scripts/projectile.gd")

@onready var shoot_timer: Timer = $ShootTimer


func _ready() -> void:
	add_to_group("boss")
	hp = max_hp
	shoot_timer.timeout.connect(_on_shoot_timer_timeout)
	boss_stats_changed.emit(hp, max_hp, is_phase_2)
	queue_redraw()


func _process(delta: float) -> void:
	if hp <= 0:
		return
	var spd_y := 220.0 if is_phase_2 else 135.0
	var spd_x := 120.0 if is_phase_2 else 55.0
	position.y += _move_dir * spd_y * delta
	position.x += _move_dir_x * spd_x * delta

	if position.y >= move_range_y.y:
		position.y = move_range_y.y
		_move_dir = -1.0
	elif position.y <= move_range_y.x:
		position.y = move_range_y.x
		_move_dir = 1.0

	if position.x >= move_range_x.y:
		position.x = move_range_x.y
		_move_dir_x = -1.0
	elif position.x <= move_range_x.x:
		position.x = move_range_x.x
		_move_dir_x = 1.0


func _on_shoot_timer_timeout() -> void:
	if hp <= 0:
		return
	if is_phase_2:
		# Phase 2: ยิงกระจาย 3 ทิศทาง!
		for angle_deg in [-14.0, 0.0, 14.0]:
			var dir := Vector2.LEFT.rotated(deg_to_rad(angle_deg))
			_spawn_boss_bolt(dir, 460.0)
	else:
		_spawn_boss_bolt(Vector2.LEFT, 380.0)


func _spawn_boss_bolt(dir: Vector2, spd: float) -> void:
	var proj := Area2D.new()
	proj.set_script(_projectile_script)
	proj.position = position + Vector2(-34, 0)
	proj.direction = dir
	proj.speed = spd
	proj.damage = 14
	proj.is_player_projectile = false
	proj.spell_type = "BOSS_BOLT"

	var col := CollisionShape2D.new()
	var shape := CircleShape2D.new()
	shape.radius = 10.0
	col.shape = shape
	proj.add_child(col)

	get_parent().add_child(proj)


func take_damage(amount: int) -> void:
	if hp <= 0:
		return
	hp = maxi(0, hp - amount)
	if not is_phase_2 and hp <= max_hp * 0.5:
		is_phase_2 = true
		shoot_timer.wait_time = 1.05
	boss_stats_changed.emit(hp, max_hp, is_phase_2)
	queue_redraw()
	if hp == 0:
		shoot_timer.stop()
		boss_defeated.emit()


func reset_boss() -> void:
	hp = max_hp
	is_phase_2 = false
	position = Vector2(940, 495)
	shoot_timer.wait_time = 1.65
	shoot_timer.start()
	boss_stats_changed.emit(hp, max_hp, is_phase_2)
	queue_redraw()


func _draw() -> void:
	var core_col := Color("#EA4335") if not is_phase_2 else Color("#D93025")
	var aura_col := Color(0.92, 0.26, 0.21, 0.18) if not is_phase_2 else Color(0.98, 0.74, 0.02, 0.28)

	draw_circle(Vector2(0, 32), 28.0, aura_col)
	draw_circle(Vector2.ZERO, 32.0, Color.WHITE)
	draw_circle(Vector2.ZERO, 27.0, core_col)
	# แกนพลังงานตรงกลาง
	draw_circle(Vector2(-8, -4), 6.0, Color("#FBBC04"))
	draw_circle(Vector2(-8, 8), 4.0, Color.WHITE)
