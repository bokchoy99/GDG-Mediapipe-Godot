extends Control
class_name HandGuide

const CARDS := [
	{
		"pose": "FIST",
		"title": "1. Attack",
		"sub": "กำหมัด (ทุกนิ้วงอ)\nยิงพลังโจมตี + เติมเกจ",
		"color": Color(0.25, 0.78, 1.0),
	},
	{
		"pose": "PALM",
		"title": "2. เกราะ",
		"sub": "แบมือ 5 นิ้ว\nกางโล่กัน + สะท้อนพลัง",
		"color": Color(0.2, 0.92, 0.75),
	},
	{
		"pose": "PEACE",
		"title": "3. Dodge",
		"sub": "ชู 2 นิ้ว (ชี้ + กลาง)\nกระโดดวาร์ปหลบการโจมตี",
		"color": Color(0.85, 0.45, 1.0),
	},
	{
		"pose": "ROCK",
		"title": "4. Ultimate",
		"sub": "ท่าร็อก / ไลก์ / พนม 2 มือ\nปล่อยท่าไม้ตายเมื่อเกจเต็ม!",
		"color": Color(1.0, 0.65, 0.15),
	},
]


func _draw() -> void:
	var font := get_theme_default_font()
	if font == null:
		font = ThemeDB.fallback_font

	var card_w := 215.0
	var card_h := 275.0
	var gap := 20.0
	var start_x := (size.x - (card_w * 4.0 + gap * 3.0)) * 0.5
	var start_y := 16.0

	for i in range(CARDS.size()):
		var c: Dictionary = CARDS[i]
		var col: Color = c["color"]
		var x := start_x + float(i) * (card_w + gap)
		var rect := Rect2(x, start_y, card_w, card_h)

		# Card background
		draw_rect(rect, Color(0.09, 0.12, 0.2, 0.95), true)
		draw_rect(rect, col, false, 2.5)

		# Cartoon hand center
		var cx := x + card_w * 0.5
		var cy := start_y + 112.0
		_draw_cartoon_hand(Vector2(cx, cy), c["pose"], col)

		# Title & Description
		draw_string(font, Vector2(x + 12, start_y + 196), c["title"], HORIZONTAL_ALIGNMENT_CENTER, card_w - 24, 22, col)
		var lines := str(c["sub"]).split("\n")
		for li in range(lines.size()):
			draw_string(font, Vector2(x + 10, start_y + 226 + float(li) * 22.0), lines[li], HORIZONTAL_ALIGNMENT_CENTER, card_w - 20, 14, Color(0.88, 0.92, 0.98))


func _draw_cartoon_hand(center: Vector2, pose: String, accent: Color) -> void:
	var skin := Color(1.0, 0.84, 0.72)
	var outline := Color(0.18, 0.12, 0.1)

	# Glow circle behind hand
	var bg := accent
	bg.a = 0.18
	draw_circle(center + Vector2(0, -8), 58.0, bg)
	draw_arc(center + Vector2(0, -8), 58.0, 0.0, TAU, 32, accent, 2.0)

	# Finger config: [index_up, middle_up, ring_up, pinky_up, thumb_out]
	var f_up := [false, false, false, false, false]
	match pose:
		"FIST":
			f_up = [false, false, false, false, false]
		"PALM":
			f_up = [true, true, true, true, true]
		"PEACE":
			f_up = [true, true, false, false, false]
		"ROCK":
			f_up = [true, false, false, true, true]

	# Draw 4 fingers (Index -> Pinky)
	var x_offsets: Array[float] = [-24.0, -8.0, 8.0, 24.0]
	var lengths: Array[float] = [44.0, 50.0, 46.0, 36.0]
	for idx in range(4):
		var fx: float = center.x + x_offsets[idx]
		var base_y: float = center.y - 10.0
		if f_up[idx]:
			var tip_y: float = base_y - lengths[idx]
			draw_line(Vector2(fx, base_y), Vector2(fx, tip_y), outline, 15.0)
			draw_line(Vector2(fx, base_y), Vector2(fx, tip_y), skin, 11.0)
			draw_circle(Vector2(fx, tip_y), 6.0, skin)
		else:
			# Curled finger knuckle
			draw_circle(Vector2(fx, base_y - 4.0), 8.5, outline)
			draw_circle(Vector2(fx, base_y - 4.0), 6.5, skin.darkened(0.08))

	# Palm
	draw_circle(center + Vector2(0, 10), 28.0, outline)
	draw_circle(center + Vector2(0, 10), 25.5, skin)

	# Thumb
	if f_up[4]:
		draw_line(center + Vector2(-20, 14), center + Vector2(-42, -6), outline, 14.0)
		draw_line(center + Vector2(-20, 14), center + Vector2(-42, -6), skin, 10.0)
		draw_circle(center + Vector2(-42, -6), 5.5, skin)
	else:
		draw_line(center + Vector2(-18, 6), center + Vector2(6, 4), outline, 13.0)
		draw_line(center + Vector2(-18, 6), center + Vector2(6, 4), skin.darkened(0.06), 9.0)
