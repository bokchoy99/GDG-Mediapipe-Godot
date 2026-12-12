extends Node
class_name UDPReceiver

signal gesture_received(data: Dictionary)

@export var listen_port: int = 5005

var _udp := PacketPeerUDP.new()
var is_listening: bool = false
var last_packet_time: float = -10.0

var latest_data: Dictionary = {
	"hand_detected": false,
	"hands_count": 0,
	"action": "IDLE",
	"move_name": "Waiting for Python...",
	"spell_type": "NONE",
	"fingers": [0, 0, 0, 0, 0],
}


func _ready() -> void:
	var err := _udp.bind(listen_port, "127.0.0.1")
	if err == OK:
		is_listening = true
		print("[UDPReceiver] Listening on 127.0.0.1:%d" % listen_port)
	else:
		push_warning("[UDPReceiver] Failed to bind port %d (err=%d)" % [listen_port, err])


func _process(_delta: float) -> void:
	if not is_listening:
		return

	while _udp.get_available_packet_count() > 0:
		var raw := _udp.get_packet().get_string_from_utf8()
		var parsed = JSON.parse_string(raw)
		if typeof(parsed) == TYPE_DICTIONARY:
			latest_data = parsed
			last_packet_time = Time.get_ticks_msec() / 1000.0
			gesture_received.emit(parsed)


func is_connected_recent() -> bool:
	return (Time.get_ticks_msec() / 1000.0 - last_packet_time) < 1.5


func _exit_tree() -> void:
	if is_listening:
		_udp.close()
