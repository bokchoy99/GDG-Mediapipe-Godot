extends Node2D
class_name Fighter

signal cast_spell(fighter: Fighter, spell_type: String, move_name: String, spawn_pos: Vector2)
signal hp_changed(fighter: Fighter, new_hp: int, max_hp: int)
signal ult_changed(fighter: Fighter, new_ult: int)
signal move_banner(fighter: Fighter, move_name: String, is_ultimate: bool)

@export var fighter_id: int = 1
@export var fighter_name: String = "Player"
@export var facing: float = 1.0
@export var base_color: Color = Color(0.2, 0.72, 1.0)

const MAX_HP: int = 100
const MAX_ULT: int = 100

var hp: int = MAX_HP
var ult_charge: int = 0
var base_pos: Vector2 = Vector2.ZERO

# Combat states
var is_shielding: bool = false
var is_dodging: bool = false
var shield_timer: float = 0.0
var dodge_timer: float = 0.0
var attack_cd: float = 0.0
var shield_cd: float = 0.0
var dodge_cd: float = 0.0
var hurt_flash: float = 0.0
var cast_anim: float = 0.0
var _time: float = 0.0
var _rapid_queue: int = 0
var _rapid_timer: float = 0.0
var _rapid_name: String = ""

# Stats for post-match summary
var hits_landed: int = 0
var ult_count: int = 0
var last_move_name: String = "Power Blast!"


func _ready() -> void:
	base_pos = position


func reset_fighter() -> void:
	hp = MAX_HP
	ult_charge = 0
	is_shielding = false
	is_dodging = false
	shield_timer = 0.0
	dodge_timer = 0.0
	attack_cd = 0.0
	shield_cd = 0.0
	dodge_cd = 0.0
	hurt_flash = 0.0
	cast_anim = 0.0
	_rapid_queue = 0
	hits_landed = 0
	ult_count = 0
	position = base_pos
	hp_changed.emit(self, hp, MAX_HP)
	ult_changed.emit(self, ult_charge)
	queue_redraw()


func _process(delta: float) -> void:
	_time += delta
	if attack_cd > 0.0:
		attack_cd = maxf(0.0, attack_cd - delta)
	if shield_cd > 0.0:
		shield_cd = maxf(0.0, shield_cd - delta)
	if dodge_cd > 0.0:
		dodge_cd = maxf(0.0, dodge_cd - delta)
	if hurt_flash > 0.0:
		hurt_flash = maxf(0.0, hurt_flash - delta)
	if cast_anim > 0.0:
		cast_anim = maxf(0.0, cast_anim - delta)

	if is_shielding:
		shield_timer -= delta
		if shield_timer <= 0.0:
			is_shielding = false

	if is_dodging:
		dodge_timer -= delta
		position.y = lerpf(position.y, base_pos.y - 115.0, 14.0 * delta)
		if dodge_timer <= 0.0:
			is_dodging = false
	else:
		var idle_bob := sin(_time * 4.0 + float(fighter_id)) * 4.0
		position.y = lerpf(position.y, base_pos.y + idle_bob, 10.0 * delta)

	# Handle multi-shot RAPID ultimate
	if _rapid_queue > 0:
		_rapid_timer -= delta
		if _rapid_timer <= 0.0:
			_rapid_queue -= 1
			_rapid_timer = 0.14
			var offset_y := randf_range(-28.0, 28.0)
			cast_spell.emit(self, "RAPID", _rapid_name, position + Vector2(facing * 45.0, -35.0 + offset_y))

	queue_redraw()


func perform_action(action: String, move_name: String = "", spell_type: String = "FIREBALL") -> bool:
	if hp <= 0:
		return false

	match action:
		"ATTACK":
			if attack_cd > 0.0 or is_shielding or is_dodging:
				return false
			attack_cd = 0.48
			cast_anim = 0.22
			var m_name := move_name if move_name != "" else "Power Blast!"
			last_move_name = m_name
			add_ult_charge(15)
			cast_spell.emit(self, "FIREBALL", m_name, position + Vector2(facing * 46.0, -38.0))
			move_banner.emit(self, m_name, false)
			return true

		"SHIELD":
			if shield_cd > 0.0 or is_shielding or is_dodging:
				return false
			is_shielding = true
			shield_timer = 0.85
			shield_cd = 1.45
			var m_name := move_name if move_name != "" else "Aegis Barrier!"
			move_banner.emit(self, m_name, false)
			return true

		"DODGE":
			if dodge_cd > 0.0 or is_dodging:
				return false
			is_shielding = false
			is_dodging = true
			dodge_timer = 0.65
			dodge_cd = 1.25
			add_ult_charge(10)
			var m_name := move_name if move_name != "" else "Shadow Blink!"
			move_banner.emit(self, m_name, false)
			return true

		"ULTIMATE":
			if ult_charge < MAX_ULT or is_dodging:
				return false
			ult_charge = 0
			ult_changed.emit(self, ult_charge)
			attack_cd = 0.6
			cast_anim = 0.4
			ult_count += 1
			var m_name := move_name if move_name != "" else "Secret Ultimate!"
			var s_type := spell_type if spell_type in ["METEOR", "RAPID", "DRAIN", "CHAOS"] else "METEOR"
			last_move_name = m_name
			move_banner.emit(self, m_name, true)

			if s_type == "RAPID":
				_rapid_queue = 3
				_rapid_timer = 0.0
				_rapid_name = m_name
			else:
				cast_spell.emit(self, s_type, m_name, position + Vector2(facing * 52.0, -40.0))
			return true

	return false


func add_ult_charge(amount: int) -> void:
	ult_charge = mini(MAX_ULT, ult_charge + amount)
	ult_changed.emit(self, ult_charge)


func heal(amount: int) -> void:
	hp = mini(MAX_HP, hp + amount)
	hp_changed.emit(self, hp, MAX_HP)


func receive_hit(proj: SpellProjectile) -> Dictionary:
	# Returns {"result": "DODGED"|"BLOCKED"|"HIT", "damage": int}
	if is_dodging:
		return {"result": "DODGED", "damage": 0}

	if is_shielding and not proj.pierces_shield:
		add_ult_charge(22)
		# Reflect a mini bolt!
		cast_spell.emit(self, "REFLECT", "Reflect!", position + Vector2(facing * 45.0, -38.0))
		return {"result": "BLOCKED", "damage": 0}

	var dmg := proj.damage
	if is_shielding and proj.pierces_shield:
		dmg = int(round(float(dmg) * 0.65))

	hp = maxi(0, hp - dmg)
	hurt_flash = 0.25
	add_ult_charge(12)
	hp_changed.emit(self, hp, MAX_HP)
	return {"result": "HIT", "damage": dmg}


func _draw() -> void:
	var body_col := Color.WHITE if hurt_flash > 0.0 else base_color
	if is_dodging:
		body_col.a = 0.55

	# Shadow on floor
	var floor_offset := base_pos.y - position.y
	var shadow_scale := clampf(1.0 - floor_offset / 180.0, 0.35, 1.0)
	draw_set_transform(Vector2(0, floor_offset + 8), 0.0, Vector2(shadow_scale, 0.3))
	draw_circle(Vector2.ZERO, 34.0, Color(0, 0, 0, 0.45))
	draw_set_transform(Vector2.ZERO, 0.0, Vector2.ONE)

	# Wizard Robe / Body
	var robe := PackedVector2Array([
		Vector2(-24, 6),
		Vector2(24, 6),
		Vector2(16, -42),
		Vector2(-16, -42),
	])
	draw_colored_polygon(robe, body_col.darkened(0.25))

	# Head
	draw_circle(Vector2(0, -58), 20.0, body_col)

	# Eyes
	var eye_x := facing * 7.0
	draw_circle(Vector2(eye_x, -60), 4.0, Color.WHITE)
	draw_circle(Vector2(eye_x + facing * 1.5, -60), 2.0, Color(0.08, 0.1, 0.15))

	# Wizard Hat / Horn
	var hat := PackedVector2Array([
		Vector2(-24, -70),
		Vector2(24, -70),
		Vector2(-facing * 6.0, -104),
	])
	draw_colored_polygon(hat, body_col.lightened(0.15))

	# Staff / Casting Hand
	var hand_x := facing * (28.0 + (16.0 if cast_anim > 0.0 else 0.0))
	draw_line(Vector2(facing * 12.0, -32.0), Vector2(hand_x, -42.0), Color(0.85, 0.72, 0.45), 5.0)
	var orb_col := Color(1.0, 0.9, 0.2) if ult_charge >= MAX_ULT else body_col.lightened(0.4)
	draw_circle(Vector2(hand_x, -44.0), 8.0, orb_col)

	# Ultimate Ready Aura
	if ult_charge >= MAX_ULT:
		var pulse := 46.0 + sin(_time * 8.0) * 5.0
		draw_arc(Vector2(0, -42), pulse, 0.0, TAU, 32, Color(1.0, 0.85, 0.15, 0.75), 3.0)

	# Shield Bubble
	if is_shielding:
		draw_circle(Vector2(facing * 8.0, -40.0), 54.0, Color(0.2, 0.85, 1.0, 0.24))
		draw_arc(Vector2(facing * 8.0, -40.0), 54.0, -PI * 0.65, PI * 0.65, 24, Color(0.4, 0.95, 1.0, 0.95), 4.0)
