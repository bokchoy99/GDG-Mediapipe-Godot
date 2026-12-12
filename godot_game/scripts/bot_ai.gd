extends Node
class_name BotAI

@export var difficulty: String = "Normal" # Easy, Normal, Chaos

var _think_timer: float = 0.0
var _bot: Fighter
var _player: Fighter

const BOT_ULT_NAMES: Array[String] = [
	"404 Brain Not Found!",
	"Deadline Approaching!",
	"Infinite Loop Beam!",
	"Blue Screen Blast!",
]


func setup(bot_fighter: Fighter, player_fighter: Fighter) -> void:
	_bot = bot_fighter
	_player = player_fighter
	_think_timer = 0.5


func step(delta: float, active_projectiles: Array[SpellProjectile]) -> void:
	if _bot == null or _bot.hp <= 0 or _player == null or _player.hp <= 0:
		return

	_think_timer -= delta
	if _think_timer > 0.0:
		return

	# Decide reaction speed by difficulty
	var interval := 0.58
	var defense_chance := 0.48
	match difficulty:
		"Easy":
			interval = 0.90
			defense_chance = 0.25
		"Normal":
			interval = 0.55
			defense_chance = 0.50
		"Chaos":
			interval = 0.32
			defense_chance = 0.72

	_think_timer = interval + randf_range(-0.1, 0.15)

	# 1. Check incoming projectile from Player
	var incoming_threat: SpellProjectile = null
	for p in active_projectiles:
		if p.active and p.owner_id == 1 and p.position.x > 640.0 and p.position.x < _bot.position.x:
			incoming_threat = p
			break

	if incoming_threat != null and randf() < defense_chance:
		if incoming_threat.pierces_shield or randf() < 0.4:
			if _bot.perform_action("DODGE", "Robo Dash!"):
				return
		else:
			if _bot.perform_action("SHIELD", "Firewall Shield!"):
				return

	# 2. Fire Ultimate if ready
	if _bot.ult_charge >= Fighter.MAX_ULT:
		var ult_name := BOT_ULT_NAMES[randi() % BOT_ULT_NAMES.size()]
		var spells: Array[String] = ["METEOR", "RAPID", "DRAIN", "CHAOS"]
		var picked: String = spells[randi() % spells.size()]
		if _bot.perform_action("ULTIMATE", ult_name, picked):
			return

	# 3. Normal attack
	if randf() < 0.78:
		_bot.perform_action("ATTACK", "Bot Laser!", "FIREBALL")
