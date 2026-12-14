extends Node
## udp_receiver.gd — Sprint 4A: MediaPipe UDP Bridge (JSON Port 5005 + Camera JPEG Port 5006)

signal gesture_received(data: Dictionary)
signal camera_frame_received(texture: ImageTexture)
signal connection_status_changed(is_connected: bool)

@export var udp_port: int = 5005
@export var video_udp_port: int = 5006

var _udp := PacketPeerUDP.new()
var _video_udp := PacketPeerUDP.new()
var _is_listening: bool = false
var _is_video_listening: bool = false
var _last_packet_time: float = 0.0
var _connected: bool = false
var _camera_tex: ImageTexture = null

var latest_data: Dictionary = {
	"hand_detected": false,
	"action": "IDLE",
	"move_name": "Waiting / รอสัญญาณกล้อง",
	"spell_type": "NONE",
	"fingers": [0, 0, 0, 0, 0],
	"wrist": {"x": 0.5, "y": 0.5},
	"move_dir": "CENTER"
}


func _ready() -> void:
	var err := _udp.bind(udp_port, "127.0.0.1")
	if err == OK:
		_is_listening = true
		print("[UDP] Listening JSON on 127.0.0.1:%d" % udp_port)
	else:
		push_warning("[UDP] Failed to bind port %d (err=%d)" % [udp_port, err])

	var verr := _video_udp.bind(video_udp_port, "127.0.0.1")
	if verr == OK:
		_is_video_listening = true
		print("[UDP] Listening Camera JPEG on 127.0.0.1:%d" % video_udp_port)
	else:
		push_warning("[UDP] Failed to bind video port %d (err=%d)" % [video_udp_port, verr])


func _process(_delta: float) -> void:
	if _is_listening:
		var packet_received := false
		while _udp.get_available_packet_count() > 0:
			var raw_bytes := _udp.get_packet()
			var json_str := raw_bytes.get_string_from_utf8()
			var parsed = JSON.parse_string(json_str)
			if typeof(parsed) == TYPE_DICTIONARY:
				latest_data = parsed
				packet_received = true

		if packet_received:
			_last_packet_time = Time.get_ticks_msec() / 1000.0
			if not _connected:
				_connected = true
				connection_status_changed.emit(true)
			gesture_received.emit(latest_data)
		elif _connected and (Time.get_ticks_msec() / 1000.0 - _last_packet_time) > 1.5:
			_connected = false
			connection_status_changed.emit(false)

	# อ่านเฟรมภาพกล้องล่าสุดจาก MediaPipe (JPEG bytes)
	if _is_video_listening and _video_udp.get_available_packet_count() > 0:
		var latest_jpg: PackedByteArray
		while _video_udp.get_available_packet_count() > 0:
			latest_jpg = _video_udp.get_packet()
		if latest_jpg.size() > 0:
			var img := Image.new()
			if img.load_jpg_from_buffer(latest_jpg) == OK:
				if _camera_tex == null or _camera_tex.get_width() != img.get_width() or _camera_tex.get_height() != img.get_height():
					_camera_tex = ImageTexture.create_from_image(img)
				else:
					_camera_tex.update(img)
				camera_frame_received.emit(_camera_tex)


func _exit_tree() -> void:
	if _is_listening:
		_udp.close()
	if _is_video_listening:
		_video_udp.close()
