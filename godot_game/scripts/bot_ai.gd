extends Node
class_name BotAI

@export var difficulty: String = "ปกติ" # ง่าย, ปกติ, โหด

var _think_timer: float = 0.0
var _bot: Fighter
var _player: Fighter


func setup(bot_fighter: Fighter, player_fighter: Fighter) -> void:
	_bot = bot_fighter
	_player = player_fighter
	_think_timer = 1.2


func step(delta: float, active_projectiles: Array[SpellProjectile]) -> void:
	if _bot == null or _bot.hp <= 0 or _player == null or _player.hp <= 0:
		return

	_think_timer -= delta
	if _think_timer > 0.0:
		return

	var interval := 1.45
	var defense_chance := 0.30
	var attack_chance := 0.65
	match difficulty:
		"ง่าย":
			interval = 2.20
			defense_chance = 0.15
			attack_chance = 0.55
		"ปกติ":
			interval = 1.45
			defense_chance = 0.30
			attack_chance = 0.65
		"โหด":
			interval = 0.85
			defense_chance = 0.55
			attack_chance = 0.78

	_think_timer = interval + randf_range(-0.15, 0.25)

	var incoming_threat: SpellProjectile = null
	for p in active_projectiles:
		if p.active and p.owner_id == 1 and p.position.x > 640.0 and p.position.x < _bot.position.x:
			incoming_threat = p
			break

	if incoming_threat != null and randf() < defense_chance:
		if incoming_threat.pierces_shield or randf() < 0.4:
			if _bot.perform_action("DODGE", "Dodge"):
				return
		else:
			if _bot.perform_action("SHIELD", "เกราะ"):
				return

	if _bot.ult_charge >= Fighter.MAX_ULT:
		if _bot.perform_action("ULTIMATE", "Ultimate", "METEOR"):
			return

	if randf() < attack_chance:
		_bot.perform_action("ATTACK", "Attack", "FIREBALL")
