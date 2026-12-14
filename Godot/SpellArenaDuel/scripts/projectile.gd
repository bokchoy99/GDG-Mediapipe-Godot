extends Area2D
## projectile.gd — กระสุนเวทมนตร์ (รองรับ Player, Ultimate Spells, Boss และ Perfect Parry!)

@export var speed: float = 520.0
@export var damage: int = 12
@export var is_player_projectile: bool = true
@export var spell_type: String = "FIREBALL"

var direction: Vector2 = Vector2.RIGHT
var lifetime: float = 3.0
var is_parried: bool = false

# พาเลตต์สี Google สำหรับกระสุนแต่ละชนิด
const SPELL_COLORS := {
	"FIREBALL": Color("#4285F4"),  # Google Blue
	"METEOR": Color("#EA4335"),    # Google Red
	"RAPID": Color("#FBBC04"),     # Google Yellow
	"DRAIN": Color("#34A853"),     # Google Green
	"CHAOS": Color("#A142F4"),     # Google Purple
	"BOSS_BOLT": Color("#EA4335"), # Boss Red
}


func _ready() -> void:
	body_entered.connect(_on_body_entered)
	area_entered.connect(_on_area_entered)
	queue_redraw()


func _process(delta: float) -> void:
	position += direction * speed * delta
	lifetime -= delta
	if lifetime <= 0.0 or position.x < 24.0 or position.x > 1164.0 or position.y < 118.0 or position.y > 876.0:
		queue_free()


func _draw() -> void:
	var c: Color = SPELL_COLORS.get(spell_type, Color("#4285F4"))
	var radius := 10.0
	if spell_type == "METEOR" or spell_type == "CHAOS":
		radius = 18.0
	elif spell_type == "RAPID":
		radius = 7.0

	# วงแสงด้านนอก + แกนกลางสีขาว
	draw_circle(Vector2.ZERO, radius + 4.0, Color(c.r, c.g, c.b, 0.28))
	draw_circle(Vector2.ZERO, radius, c)
	draw_circle(Vector2.ZERO, radius * 0.45, Color.WHITE)


func _on_body_entered(body: Node2D) -> void:
	if is_player_projectile and body.has_method("take_damage") and body.is_in_group("boss"):
		body.take_damage(damage)
		queue_free()
	elif not is_player_projectile and body.has_method("take_damage") and body.is_in_group("player"):
		# เช็กโล่ & Perfect Parry (Sprint 4B Challenge)
		if body.has_method("try_block_or_parry"):
			var parry_result: String = body.try_block_or_parry()
			if parry_result == "PARRY":
				# สะท้อนกระสุนกลับไปหาบอสด้วยพลัง x2!
				is_player_projectile = true
				is_parried = true
				direction = -direction
				speed *= 1.4
				damage *= 2
				spell_type = "CHAOS"
				queue_redraw()
				return
			elif parry_result == "BLOCK":
				queue_free()
				return
		body.take_damage(damage)
		queue_free()


func _on_area_entered(_area: Area2D) -> void:
	pass
