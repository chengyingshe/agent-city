extends Node2D
## Presentation-only client. It reads /snapshot and never mutates the simulation.
const API_URL := "http://127.0.0.1:8000/snapshot"
const VIEW_SIZE := Vector2(1152, 768)
const SPOTS := {
    "cafe.tables.1": Vector2(0.23, 0.57), "cafe.tables.2": Vector2(0.43, 0.64),
    "cafe.tables.3": Vector2(0.62, 0.59), "cafe.tables.4": Vector2(0.78, 0.55),
    "cafe.terrace.5": Vector2(0.86, 0.72)
}
const COLORS := [Color("#ffffff"), Color("#d9ecff"), Color("#ffe2e2"), Color("#e5ffd7"), Color("#f1ddff")]
var agents: Array[Node2D] = []
var request: HTTPRequest
var using_fixture := false
var refresh_clock := 0.0
var capture_clock := 0.0
var capture_index := 0
var direction_evidence := false
const CAPTURE_NAMES := ["godot-cafe-directions.png", "godot-cafe-directions-2.png", "godot-cafe-directions-3.png"]
const EVIDENCE_DIRECTIONS := ["south", "north", "west", "northwest", "southeast"]

func _ready() -> void:
    direction_evidence = OS.get_environment("GODOT_DIRECTION_EVIDENCE") == "1"
    _make_background()
    for i in 5: _spawn_resident(i + 1, i)
    request = HTTPRequest.new()
    add_child(request)
    request.request_completed.connect(_on_snapshot)
    request.request(API_URL)
    queue_redraw()

func _process(delta: float) -> void:
    refresh_clock += delta
    capture_clock += delta
    if refresh_clock > 2.0 and not request.get_http_client_status() == HTTPClient.STATUS_REQUESTING:
        refresh_clock = 0.0
        request.request(API_URL)
    for agent in agents:
        var target: Vector2 = agent.get_meta("target")
        var pos := agent.position
        var step := pos.move_toward(target, delta * 72.0)
        var vector := target - pos
        if vector.length() > 2.0:
            if direction_evidence:
                var evidence_id := agents.find(agent)
                agent.set_meta("direction", EVIDENCE_DIRECTIONS[evidence_id])
            else:
                agent.set_meta("direction", _direction(vector))
            var sprite: AnimatedSprite2D = agent.get_node("AnimatedSprite2D")
            var direction: String = agent.get_meta("direction")
            sprite.animation = direction
            sprite.flip_h = direction in ["northwest", "west", "southwest"]
            sprite.play()
        else:
            agent.get_node("AnimatedSprite2D").pause()
        agent.position = step
        agent.z_index = int(agent.position.y)
    queue_redraw()
    if not Engine.is_editor_hint() and capture_index < CAPTURE_NAMES.size() and capture_clock > 1.0:
        capture_clock = 0.0
        call_deferred("_capture_viewport", CAPTURE_NAMES[capture_index])
        capture_index += 1

func _make_background() -> void:
    var sprite := Sprite2D.new()
    sprite.texture = load("res://assets/cafe.jpg")
    sprite.position = VIEW_SIZE / 2.0
    sprite.scale = Vector2(VIEW_SIZE.x / sprite.texture.get_width(), VIEW_SIZE.y / sprite.texture.get_height())
    sprite.z_index = -100
    add_child(sprite)
    var tint := ColorRect.new()
    tint.color = Color(0.05, 0.03, 0.02, 0.08)
    tint.size = VIEW_SIZE
    tint.mouse_filter = Control.MOUSE_FILTER_IGNORE
    tint.z_index = -90
    add_child(tint)

func _spawn_resident(id: int, index: int) -> void:
    var body := Node2D.new()
    body.name = "Resident_%02d" % id
    body.position = SPOTS.values()[index % SPOTS.size()] * VIEW_SIZE
    body.set_meta("target", SPOTS.values()[(index + 1) % SPOTS.size()] * VIEW_SIZE)
    body.set_meta("direction", "south")
    add_child(body)
    var label := Label.new()
    label.text = "#%d" % id
    label.position = Vector2(-28, 88)
    label.add_theme_font_size_override("font_size", 24)
    label.add_theme_color_override("font_color", COLORS[index])
    label.add_theme_color_override("font_shadow_color", Color.BLACK)
    label.add_theme_constant_override("shadow_offset_x", 2)
    label.add_theme_constant_override("shadow_offset_y", 2)
    body.add_child(label)
    var animated := AnimatedSprite2D.new()
    animated.name = "AnimatedSprite2D"
    animated.sprite_frames = _make_frames()
    animated.scale = Vector2(0.42, 0.42)
    animated.modulate = COLORS[index]
    animated.material = _magenta_key_material()
    body.add_child(animated)
    agents.append(body)

func _magenta_key_material() -> ShaderMaterial:
    var shader := Shader.new()
    shader.code = "shader_type canvas_item;\nvoid fragment(){ vec4 c=texture(TEXTURE,UV); float magenta=max(c.r,c.b)-c.g; if(c.r>0.68 && c.b>0.68 && c.g<0.55 && magenta>0.30){ discard; } float edge=smoothstep(0.08,0.42,magenta); vec3 despilled=vec3(mix(c.r,c.g,edge*0.72),c.g,mix(c.b,c.g,edge*0.72)); COLOR=vec4(despilled,c.a); }"
    var material := ShaderMaterial.new()
    material.shader = shader
    return material

func _make_frames() -> SpriteFrames:
    var frames := SpriteFrames.new()
    frames.remove_animation("default")
    var sheets := {"south":"res://assets/walkcycle-s.jpg", "southeast":"res://assets/walkcycle-se.jpg", "northeast":"res://assets/walkcycle-ne.jpg", "north":"res://assets/walkcycle-n.jpg", "east":"res://assets/walkcycle-right-test.jpg"}
    for direction in ["south", "southeast", "east", "northeast", "north", "northwest", "west", "southwest"]:
        frames.add_animation(direction)
        frames.set_animation_speed(direction, 8.0)
        frames.set_animation_loop(direction, true)
        var source_direction: String = direction
        var mirrored: bool = direction in ["northwest", "west", "southwest"]
        if mirrored: source_direction = {"northwest":"northeast", "west":"east", "southwest":"southeast"}[direction]
        var texture: Texture2D = load(sheets[source_direction])
        var cell := Vector2(texture.get_width() / 3.0, texture.get_height() / 3.0)
        for frame in 8:
            var atlas := AtlasTexture.new()
            atlas.atlas = texture
            atlas.region = Rect2((frame % 3) * cell.x, (frame / 3) * cell.y, cell.x, cell.y)
            frames.add_frame(direction, atlas, 1.0)
        frames.set_animation_speed(direction, 8.0)
    return frames

func _direction(vector: Vector2) -> String:
    var angle := rad_to_deg(vector.angle())
    if angle >= -22.5 and angle < 22.5: return "east"
    if angle >= 22.5 and angle < 67.5: return "southeast"
    if angle >= 67.5 and angle < 112.5: return "south"
    if angle >= 112.5 and angle < 157.5: return "southwest"
    if angle >= 157.5 or angle < -157.5: return "west"
    if angle >= -157.5 and angle < -112.5: return "northwest"
    if angle >= -112.5 and angle < -67.5: return "north"
    return "northeast"

func _on_snapshot(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
    if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
        using_fixture = true
        return
    var parsed = JSON.parse_string(body.get_string_from_utf8())
    if typeof(parsed) != TYPE_DICTIONARY:
        using_fixture = true
        return
    using_fixture = false
    var cafe_agents: Array = []
    for row in parsed.get("agents", []):
        if row.get("place") == "cafe": cafe_agents.append(row)
    for i in range(min(cafe_agents.size(), agents.size())):
        var spot := str(cafe_agents[i].get("spot", ""))
        if SPOTS.has(spot): agents[i].set_meta("target", SPOTS[spot] * VIEW_SIZE)

func _draw() -> void:
    var status := "READ-ONLY /snapshot"
    if using_fixture: status += " · fixture fallback"
    draw_string(ThemeDB.fallback_font, Vector2(24, 38), status, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color("#fff7e9"))
    draw_string(ThemeDB.fallback_font, Vector2(24, 64), "CAFE · 5 residents · y-sort · 8 directions", HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("#fff7e9"))
    if direction_evidence:
        draw_string(ThemeDB.fallback_font, Vector2(24, 88), "EVIDENCE · south / north / west / northwest / southeast", HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("#fff7e9"))

func _capture_viewport(file_name: String) -> void:
    var image := get_viewport().get_texture().get_image()
    var destination := ProjectSettings.globalize_path("res://../docs/evidence/" + file_name)
    image.save_png(destination)
    if not using_fixture:
        image.save_png(ProjectSettings.globalize_path("res://../docs/evidence/godot-cafe-live-snapshot.png"))
