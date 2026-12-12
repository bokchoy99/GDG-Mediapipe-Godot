extends Node
class_name UDPReceiver

signal gesture_received(data: Dictionary)
signal video_frame_received(texture: ImageTexture)

@export var listen_port: int = 5005
@export var video_port: int = 5006

var _udp := PacketPeerUDP.new()
var _video_udp := PacketPeerUDP.new()
var is_listening: bool = false
var is_video_listening: bool = false
var last_packet_time: float = -10.0

var _img := Image.new()
var _tex: ImageTexture = null

var latest_data: Dictionary = {
	"hand_detected": false,
	"hands_count": 0,
	"action": "IDLE",
	"move_name": "รอท่ามือ...",
	"spell_type": "NONE",
	"fingers": [0, 0, 0, 0, 0],
}


func _ready() -> void:
	var err := _udp.bind(listen_port, "127.0.0.1")
	if err == OK:
		is_listening = true
		print("[UDPReceiver] Listening JSON on 127.0.0.1:%d" % listen_port)
	else:
		push_warning("[UDPReceiver] Failed to bind port %d (err=%d)" % [listen_port, err])

	var verr := _video_udp.bind(video_port, "127.0.0.1")
	if verr == OK:
		is_video_listening = true
		print("[UDPReceiver] Listening Video on 127.0.0.1:%d" % video_port)
	else:
		push_warning("[UDPReceiver] Failed to bind video port %d (err=%d)" % [video_port, verr])


func _process(_delta: float) -> void:
	if is_listening:
		while _udp.get_available_packet_count() > 0:
			var raw := _udp.get_packet().get_string_from_utf8()
			var parsed = JSON.parse_string(raw)
			if typeof(parsed) == TYPE_DICTIONARY:
				latest_data = parsed
				last_packet_time = Time.get_ticks_msec() / 1000.0
				gesture_received.emit(parsed)

	if is_video_listening:
		var latest_bytes := PackedByteArray()
		while _video_udp.get_available_packet_count() > 0:
			latest_bytes = _video_udp.get_packet()
		if latest_bytes.size() > 0:
			if _img.load_jpg_from_buffer(latest_bytes) == OK:
				if _tex == null:
					_tex = ImageTexture.create_from_image(_img)
				else:
					_tex.update(_img)
				video_frame_received.emit(_tex)


func is_connected_recent() -> bool:
	return (Time.get_ticks_msec() / 1000.0 - last_packet_time) < 1.5


func _exit_tree() -> void:
	if is_listening:
		_udp.close()
	if is_video_listening:
		_video_udp.close()
