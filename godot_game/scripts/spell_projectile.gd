extends Node2D
class_name SpellProjectile

var owner_id: int = 1
var spell_type: String = "FIREBALL"
var move_name: String = "Power Blast!"
var direction: float = 1.0
var speed: float = 680.0
var damage: int = 12
var pierces_shield: bool = false
var lifesteal: bool = false
var is_ultimate: bool = false
var color: Color = Color(0.2, 0.8, 1.0)
var radius: float = 18.0
var active: bool = true

var _age: float = 0.0
var _trail: Array[Vector2] = []


func setup(p_owner_id: int, p_pos: Vector2, p_dir: float, p_spell: String, p_move_name: String) -> void:
	owner_id = p_owner_id
	position = p_pos
	direction = p_dir
	spell_type = p_spell
	move_name = p_move_name

	match spell_type:
		"METEOR":
			speed = 540.0
			damage = 30
			pierces_shield = true
			is_ultimate = true
			radius = 34.0
			color = Color(1.0, 0.45, 0.1)
		"RAPID":
			speed = 860.0
			damage = 9
			is_ultimate = true
			radius = 15.0
			color = Color(1.0, 0.35, 0.75)
		"DRAIN":
			speed = 640.0
			damage = 22
			lifesteal = true
			is_ultimate = true
			radius = 24.0
			color = Color(0.7, 0.25, 1.0)
		"CHAOS":
			speed = 600.0
			damage = 34
			pierces_shield = true
			is_ultimate = true
			radius = 36.0
			color = Color(0.2, 1.0, 0.65)
		"REFLECT":
			speed = 780.0
			damage = 8
			radius = 13.0
			color = Color(1.0, 0.9, 0.25)
		_:
			# FIREBALL (Basic Attack)
			speed = 680.0
			damage = 12
			radius = 17.0
			color = Color(0.25, 0.85, 1.0) if owner_id == 1 else Color(1.0, 0.35, 0.25)


func _process(delta: float) -> void:
	if not active:
		return
	_age += delta
	_trail.append(position)
	if _trail.size() > 8:
		_trail.pop_front()

	position.x += direction * speed * delta
	if spell_type == "CHAOS":
		position.y += sin(_age * 16.0) * 140.0 * delta

	if position.x < -80.0 or position.x > 1360.0:
		active = false
		queue_free()
	else:
		queue_redraw()


func _draw() -> void:
	# Trail
	for i in range(_trail.size()):
		var t_pos := _trail[i] - position
		var ratio := float(i + 1) / float(_trail.size())
		var c := color
		c.a = ratio * 0.35
		draw_circle(t_pos, radius * ratio * 0.8, c)

	# Outer glow
	var glow := color
	glow.a = 0.35
	draw_circle(Vector2.ZERO, radius * 1.45, glow)

	# Core
	draw_circle(Vector2.ZERO, radius, color)
	draw_circle(Vector2.ZERO, radius * 0.5, Color.WHITE)

	if is_ultimate:
		draw_arc(Vector2.ZERO, radius * 1.65, _age * 6.0, _age * 6.0 + PI * 1.5, 24, Color.WHITE, 2.5)
