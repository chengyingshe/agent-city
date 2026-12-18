extends Node2D
## Presentation-only client. It reads /snapshot and never mutates the simulation.
const API_URL := "http://127.0.0.1:8000/snapshot"
const VIEW_SIZE := Vector2(1152, 768)
const SPOTS := {
    "cafe.tables.1": Vector2(0.23, 0.57), "cafe.terrace.2": Vector2(0.43, 0.64),
    "cafe.tables.3": Vector2(0.62, 0.59), "cafe.terrace.4": Vector2(0.78, 0.55),
    "cafe.tables.5": Vector2(0.23, 0.82)
}
const SCENE_IDS := ["home", "school", "company", "gym", "bar", "hospital", "factory", "cafe", "park", "supermarket", "library", "station"]
const SCENE_NAMES := {"home":"住宅", "school":"学校", "company":"公司", "gym":"健身房", "bar":"酒吧", "hospital":"医院", "factory":"工厂", "cafe":"咖啡馆", "park":"公园", "supermarket":"超市", "library":"图书馆", "station":"车站"}
const SCENE_ASSETS := {"home":"assets/maps/home-map-v2.jpg", "school":"assets/maps/school-map-v2.jpg", "company":"assets/maps/company-map-v2.jpg", "gym":"assets/maps/gym-map-v2.jpg", "bar":"assets/maps/bar-map-v2.jpg", "hospital":"assets/maps/hospital-map-v2.jpg", "factory":"assets/maps/factory-map-v2.jpg", "cafe":"assets/maps/cafe-map-v2.jpg", "park":"assets/maps/park-map-v2.jpg", "supermarket":"assets/maps/supermarket-map-v2.jpg", "library":"assets/maps/library-map-v2.jpg", "station":"assets/maps/station-map-v2.jpg"}
const SCENE_KEYS := [KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8, KEY_9, KEY_0, KEY_MINUS, KEY_EQUAL]
const COLORS := [Color("#ffffff"), Color("#d9ecff"), Color("#ffe2e2"), Color("#e5ffd7"), Color("#f1ddff")]
const OCCUPATION_PROTOTYPES := {"student":"student", "teacher":"teacher", "engineer":"engineer", "doctor":"doctor", "bartender":"bartender", "operator":"factory-worker", "technician":"factory-worker", "trainer":"trainer", "designer":"office-worker", "accountant":"clerk"}
const PROTOTYPE_ROOT := "res://assets/characters/"
var agents: Array[Node2D] = []
var request: HTTPRequest
var using_fixture := false
var refresh_clock := 0.0
var capture_clock := 0.0
var capture_index := 0
var tilemap_capture_index := 0
var direction_evidence := false
var current_scene := "cafe"
var full_evidence := false
var tilemap_evidence := false
var collision_debug := false
var overview_evidence := false
var scene_evidence := false
var scene_capture_index := 0
var requested_scene := ""
var full_capture_index := 0
var capture_pending := ""
var scene_agents: Array = []
var scene_events: Array = []
var scene_metrics := {"tick": 0, "minute": 0, "events": 0, "population": 120, "p95": 0.0}
const CAPTURE_NAMES := ["godot-cafe-directions.png", "godot-cafe-directions-2.png", "godot-cafe-directions-3.png"]
const FULL_CAPTURE_NAMES := ["godot-full-overview.png", "godot-full-school.png", "godot-full-company.png", "godot-full-bar.png", "godot-full-park.png", "godot-full-activity.png"]
const FULL_CAPTURE_SCENES := ["overview", "school", "company", "bar", "park", "cafe"]
const EVIDENCE_DIRECTIONS := ["south", "north", "west", "northwest", "southeast"]
const MAP_PATH := "res://assets/cafe-map.json"
const TILEMAP_CAPTURE_NAMES := ["godot-cafe-tilemap-live-1.png", "godot-cafe-tilemap-live-2.png"]
const SCENE_EVIDENCE_SCENES := ["school", "company", "bar", "park"]
const SCENE_EVIDENCE_NAMES := ["godot-school-v2-route.png", "godot-company-v2-route.png", "godot-bar-v2-route.png", "godot-park-v2-route.png"]
var cafe_map: Dictionary = {}
var scene_maps: Dictionary = {}
var active_map: Dictionary = {}
var active_astar := AStarGrid2D.new()
var active_collision := {}
var active_path_lengths: Dictionary = {}
var cafe_astar := AStarGrid2D.new()
var cafe_collision := {}
var cafe_path_lengths: Dictionary = {}
var cafe_map_valid := false

func _ready() -> void:
    direction_evidence = OS.get_environment("GODOT_DIRECTION_EVIDENCE") == "1"
    full_evidence = OS.get_environment("GODOT_FULL_EVIDENCE") == "1"
    tilemap_evidence = OS.get_environment("GODOT_TILEMAP_EVIDENCE") == "1"
    collision_debug = OS.get_environment("GODOT_COLLISION_DEBUG") == "1"
    overview_evidence = OS.get_environment("GODOT_OVERVIEW_EVIDENCE") == "1"
    scene_evidence = OS.get_environment("GODOT_SCENE_EVIDENCE") == "1"
    requested_scene = OS.get_environment("GODOT_SCENE_ID")
    print("CAFE_EVIDENCE_MODE tilemap=" + str(tilemap_evidence))
    _load_scene_maps()
    _load_cafe_map()
    _activate_scene_map("cafe")
    _validate_all_scene_routes()
    _build_cafe_tile_layers()
    _make_background()
    if overview_evidence:
        _switch_scene("overview")
    elif requested_scene != "" and SCENE_IDS.has(requested_scene):
        _switch_scene(requested_scene)
    else:
        for i in 5: _spawn_resident(i + 1, i)
    request = HTTPRequest.new()
    add_child(request)
    request.request_completed.connect(_on_snapshot)
    request.request(API_URL)
    _validate_cafe_routes()
    queue_redraw()
    if requested_scene != "":
        capture_pending = "godot-%s-v2-route.png" % requested_scene

func _unhandled_input(event: InputEvent) -> void:
    if event is InputEventKey and event.pressed and not event.echo:
        if event.keycode == KEY_C and current_scene == "cafe":
            collision_debug = not collision_debug
            _set_collision_debug_visibility()
            queue_redraw()
            return
        var key_index := SCENE_KEYS.find(event.keycode)
        if key_index >= 0 and key_index < SCENE_IDS.size():
            _switch_scene(SCENE_IDS[key_index])

func _switch_scene(scene_id: String) -> void:
    if scene_id == "overview":
        current_scene = scene_id
        _show_overview_grid()
        _set_tile_layers_visible(false)
        _clear_residents()
        queue_redraw()
        return
    if not SCENE_IDS.has(scene_id):
        return
    current_scene = scene_id
    _activate_scene_map(scene_id)
    _set_tile_layers_visible(scene_id == "cafe")
    var grid := get_node_or_null("OverviewGrid")
    if grid: grid.free()
    var background := get_node_or_null("SceneBackground") as Sprite2D
    if background: background.visible = true
    var texture := load("res://" + SCENE_ASSETS[scene_id]) as Texture2D
    if texture:
        if background:
            background.texture = texture
            background.scale = Vector2(VIEW_SIZE.x / texture.get_width(), VIEW_SIZE.y / texture.get_height())
    _clear_residents()
    for i in range(5):
        var resident_id := i + 1
        if i < scene_agents.size(): resident_id = int(scene_agents[i].get("id", resident_id))
        _spawn_resident(resident_id, i)
    queue_redraw()

func _clear_residents() -> void:
    for child in get_children():
        if child.name.begins_with("Resident_"):
            child.free()
    agents.clear()

func _show_overview_grid() -> void:
    var background := get_node_or_null("SceneBackground") as Sprite2D
    if background: background.visible = false
    var grid := Node2D.new()
    grid.name = "OverviewGrid"
    add_child(grid)
    var counts := {}
    for row in scene_agents:
        var place := str(row.get("place", "unknown"))
        counts[place] = int(counts.get(place, 0)) + 1
    for index in SCENE_IDS.size():
        var thumb := Sprite2D.new()
        thumb.texture = load("res://" + SCENE_ASSETS[SCENE_IDS[index]])
        thumb.position = Vector2(155 + (index % 4) * 280, 145 + (index / 4) * 190)
        thumb.scale = Vector2(0.22, 0.22)
        grid.add_child(thumb)
        var label := Label.new()
        label.text = "%s  %s · %d人" % [SCENE_IDS[index], SCENE_NAMES[SCENE_IDS[index]], int(counts.get(SCENE_IDS[index], 0))]
        label.position = thumb.position + Vector2(-105, 72)
        label.add_theme_font_size_override("font_size", 18)
        grid.add_child(label)

func _process(delta: float) -> void:
    refresh_clock += delta
    capture_clock += delta
    if refresh_clock > 2.0 and not request.get_http_client_status() == HTTPClient.STATUS_REQUESTING:
        refresh_clock = 0.0
        request.request(API_URL)
    for agent in agents:
        var target: Vector2 = agent.get_meta("target")
        var route: Array = agent.get_meta("route", [])
        if not route.is_empty():
            target = route[0]
            if agent.position.distance_to(target) < 3.0:
                route.pop_front()
                agent.set_meta("route", route)
                if not route.is_empty(): target = route[0]
        var pos := agent.position
        var step := pos.move_toward(target, delta * 72.0)
        var vector := target - pos
        var activity_state := str(agent.get_meta("activity", "walking")).to_lower()
        if vector.length() > 2.0 and _is_walking_state(activity_state):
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
            var idle_sprite: AnimatedSprite2D = agent.get_node("AnimatedSprite2D")
            if _is_walking_state(activity_state):
                idle_sprite.animation = "south"
                idle_sprite.play()
                agent.position = step
                agent.z_index = int(agent.position.y)
                continue
            var activity_name := "activity.jpg"
            if str(agent.get_meta("prototype", "barista")) == "barista": activity_name = "character-sheet-test.jpg"
            var activity_texture := load(PROTOTYPE_ROOT + str(agent.get_meta("prototype", "barista")) + "/" + activity_name) as Texture2D
            var activity_animation := "sleeping" if activity_state in ["sleeping", "sleep"] else "activity"
            if activity_texture and idle_sprite.sprite_frames.has_animation(activity_animation):
                idle_sprite.animation = activity_animation
                idle_sprite.play()
            else:
                idle_sprite.pause()
        agent.position = step
        agent.z_index = int(agent.position.y)
    queue_redraw()
    if capture_pending != "" and capture_clock > 0.8:
        capture_clock = 0.0
        var pending_name := capture_pending
        capture_pending = ""
        _capture_viewport(pending_name)
    if tilemap_evidence and tilemap_capture_index < 1 and capture_pending == "" and capture_clock > 1.5:
        capture_clock = 0.0
        capture_pending = "godot-cafe-v2-collision-on.png" if collision_debug else "godot-cafe-v2-collision-off.png"
        tilemap_capture_index = 1
    elif overview_evidence and capture_index == 0 and capture_pending == "" and capture_clock > 1.5:
        capture_clock = 0.0
        capture_pending = "godot-city-v2-overview.png"
        capture_index = 1
    elif scene_evidence and scene_capture_index < SCENE_EVIDENCE_SCENES.size() and capture_pending == "" and capture_clock > 1.5:
        capture_clock = 0.0
        _switch_scene(SCENE_EVIDENCE_SCENES[scene_capture_index])
        capture_pending = SCENE_EVIDENCE_NAMES[scene_capture_index]
        scene_capture_index += 1
    elif not Engine.is_editor_hint() and full_evidence and full_capture_index < FULL_CAPTURE_NAMES.size() and capture_pending == "" and capture_clock > 1.5:
        capture_clock = 0.0
        _switch_scene(FULL_CAPTURE_SCENES[full_capture_index])
        capture_pending = FULL_CAPTURE_NAMES[full_capture_index]
        full_capture_index += 1
    elif not Engine.is_editor_hint() and not full_evidence and not tilemap_evidence and not overview_evidence and not scene_evidence and capture_index < CAPTURE_NAMES.size() and capture_clock > 1.0:
        capture_clock = 0.0
        capture_pending = CAPTURE_NAMES[capture_index]
        capture_index += 1
    if full_evidence and full_capture_index == FULL_CAPTURE_NAMES.size() and capture_pending == "" and capture_clock > 0.8:
        _finish_capture_run()
    if requested_scene != "" and capture_pending == "" and capture_clock > 1.0:
        _finish_capture_run()
    if scene_evidence and scene_capture_index == SCENE_EVIDENCE_SCENES.size() and capture_pending == "" and capture_clock > 1.0:
        _finish_capture_run()

func _make_background() -> void:
    var sprite := Sprite2D.new()
    sprite.name = "SceneBackground"
    sprite.texture = load("res://" + SCENE_ASSETS["cafe"])
    if sprite.texture == null:
        push_error("cafe background asset could not be loaded")
        return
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

func _load_cafe_map() -> void:
    var file := FileAccess.open(MAP_PATH, FileAccess.READ)
    if file == null: return
    cafe_map = JSON.parse_string(file.get_as_text())
    if typeof(cafe_map) != TYPE_DICTIONARY: return
    cafe_collision.clear()
    for segment in cafe_map.get("layers", {}).get("collision", []):
        _fill_collision_segment(segment)
    var size := Vector2i(int(cafe_map.get("width", 36)), int(cafe_map.get("height", 24)))
    cafe_astar.region = Rect2i(Vector2i.ZERO, size)
    cafe_astar.cell_size = Vector2(float(cafe_map.get("tile_size", 32)), float(cafe_map.get("tile_size", 32)))
    cafe_astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
    cafe_astar.update()
    for cell in cafe_collision.keys(): cafe_astar.set_point_solid(cell, true)
    cafe_map_valid = true

func _load_scene_maps() -> void:
    for scene_id in SCENE_IDS:
        var path := "res://assets/scene-maps/%s-map.json" % scene_id
        var file := FileAccess.open(path, FileAccess.READ)
        if file:
            var parsed = JSON.parse_string(file.get_as_text())
            if typeof(parsed) == TYPE_DICTIONARY:
                scene_maps[scene_id] = parsed

func _activate_scene_map(scene_id: String) -> void:
    active_map = scene_maps.get(scene_id, cafe_map if scene_id == "cafe" else {})
    active_collision.clear()
    active_path_lengths.clear()
    if active_map.is_empty(): return
    for segment in active_map.get("layers", {}).get("collision", []):
        _fill_active_collision(segment)
    active_astar = AStarGrid2D.new()
    active_astar.region = Rect2i(Vector2i.ZERO, Vector2i(int(active_map.get("width", 48)), int(active_map.get("height", 32))))
    var tile_size := float(active_map.get("tile_size", 32))
    active_astar.cell_size = Vector2(tile_size, tile_size)
    active_astar.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
    active_astar.update()
    for cell in active_collision.keys(): active_astar.set_point_solid(cell, true)
    var spots: Dictionary = active_map.get("spots", {})
    var keys: Array = spots.keys()
    for i in range(min(2, max(0, keys.size() - 1))):
        var a: Array = spots[keys[i]]
        var b: Array = spots[keys[i + 1]]
        active_path_lengths["%s->%s" % [keys[i], keys[i + 1]]] = active_astar.get_id_path(Vector2i(a[0], a[1]), Vector2i(b[0], b[1])).size()
    print("SCENE_ROUTE_DIAGNOSTIC scene=%s collision_cells=%d routes=%s" % [scene_id, active_collision.size(), str(active_path_lengths)])
    var report_path := ProjectSettings.globalize_path("res://../docs/evidence/godot-scene-route-diagnostics.txt")
    var report := FileAccess.open(report_path, FileAccess.READ_WRITE)
    if report == null: report = FileAccess.open(report_path, FileAccess.WRITE)
    if report:
        report.seek_end()
        report.store_string("scene=%s collision_cells=%d routes=%s reachable=%d/%d\n" % [scene_id, active_collision.size(), str(active_path_lengths), _active_reachable_count(), active_path_lengths.size()])

func _validate_all_scene_routes() -> void:
    var report_path := ProjectSettings.globalize_path("res://../docs/evidence/godot-scene-route-diagnostics.txt")
    var report := FileAccess.open(report_path, FileAccess.WRITE)
    if report: report.store_string("Godot 4.4 scene route diagnostics\n")
    for scene_id in SCENE_IDS:
        if scene_id == "cafe": continue
        _activate_scene_map(scene_id)

func _fill_active_collision(segment: Array) -> void:
    if segment.size() != 4: return
    for y in range(min(int(segment[1]), int(segment[3])), max(int(segment[1]), int(segment[3])) + 1):
        for x in range(min(int(segment[0]), int(segment[2])), max(int(segment[0]), int(segment[2])) + 1): active_collision[Vector2i(x, y)] = true

func _build_cafe_tile_layers() -> void:
    if not cafe_map_valid: return
    var tile_size := int(cafe_map.get("tile_size", 32))
    var palette := Image.create(tile_size * 4, tile_size, false, Image.FORMAT_RGBA8)
    for y in tile_size:
        for x in tile_size:
            palette.set_pixel(x, y, Color(0.84, 0.67, 0.48, 0.12))
            palette.set_pixel(tile_size + x, y, Color(0.28, 0.13, 0.10, 0.42))
            palette.set_pixel(tile_size * 2 + x, y, Color(0.12, 0.36, 0.20, 0.48))
            palette.set_pixel(tile_size * 3 + x, y, Color(0.75, 0.16, 0.10, 0.62))
    var texture := ImageTexture.create_from_image(palette)
    var tileset := TileSet.new()
    tileset.tile_size = Vector2i(tile_size, tile_size)
    var source := TileSetAtlasSource.new()
    source.texture = texture
    source.texture_region_size = Vector2i(tile_size, tile_size)
    for column in 4: source.create_tile(Vector2i(column, 0))
    tileset.add_source(source, 0)
    _add_tile_layer("CafeGround", 0, tileset, 0)
    _add_tile_layer("CafeWalls", 1, tileset, 1)
    _add_tile_layer("CafeFurniture", 2, tileset, 2)
    _add_tile_layer("CafeCollision", 3, tileset, 3)
    for y in int(cafe_map.get("height", 24)):
        for x in int(cafe_map.get("width", 36)):
            get_node("CafeGround").set_cell(Vector2i(x, y), 0, Vector2i(0, 0))
    for cell in _segment_cells(cafe_map.get("layers", {}).get("walls", [])):
        get_node("CafeWalls").set_cell(cell, 0, Vector2i(1, 0))
    for cell_data in cafe_map.get("layers", {}).get("furniture", []):
        get_node("CafeFurniture").set_cell(Vector2i(cell_data[0], cell_data[1]), 0, Vector2i(2, 0))
    for cell in cafe_collision.keys(): get_node("CafeCollision").set_cell(cell, 0, Vector2i(3, 0))
    _build_cafe_collision_bodies(tile_size)
    _set_collision_debug_visibility()

func _set_collision_debug_visibility() -> void:
    var layer := get_node_or_null("CafeCollision") as TileMapLayer
    if layer: layer.visible = collision_debug
    var bodies := get_node_or_null("CafeCollisionBodies") as Node2D
    if bodies: bodies.visible = collision_debug

func _set_tile_layers_visible(visible: bool) -> void:
    for node_name in ["CafeGround", "CafeWalls", "CafeFurniture", "CafeCollision", "CafeCollisionBodies"]:
        var node := get_node_or_null(node_name) as CanvasItem
        if node:
            node.visible = visible
    _set_collision_debug_visibility()

func _add_tile_layer(node_name: String, layer_z: int, tileset: TileSet, tile_column: int) -> void:
    var layer := TileMapLayer.new()
    layer.name = node_name
    layer.tile_set = tileset
    layer.z_index = -50 + layer_z * 5
    add_child(layer)

func _segment_cells(segments: Array) -> Array:
    var cells: Array = []
    for segment in segments:
        if segment.size() != 4: continue
        for y in range(min(int(segment[1]), int(segment[3])), max(int(segment[1]), int(segment[3])) + 1):
            for x in range(min(int(segment[0]), int(segment[2])), max(int(segment[0]), int(segment[2])) + 1):
                cells.append(Vector2i(x, y))
    return cells

func _build_cafe_collision_bodies(tile_size: int) -> void:
    var root := Node2D.new()
    root.name = "CafeCollisionBodies"
    root.z_index = -10
    add_child(root)
    for cell in cafe_collision.keys():
        var body := StaticBody2D.new()
        body.position = (Vector2(cell) + Vector2(0.5, 0.5)) * tile_size
        body.collision_layer = 1
        body.collision_mask = 1
        var shape := CollisionShape2D.new()
        var rectangle := RectangleShape2D.new()
        rectangle.size = Vector2(tile_size, tile_size)
        shape.shape = rectangle
        body.add_child(shape)
        root.add_child(body)

func _validate_cafe_routes() -> void:
    cafe_path_lengths.clear()
    if not cafe_map_valid: return
    var spots: Dictionary = cafe_map.get("spots", {})
    var keys: Array = spots.keys()
    for index in range(keys.size()):
        var start_data: Array = spots[keys[index]]
        var end_data: Array = spots[keys[(index + 1) % keys.size()]]
        var path := cafe_astar.get_id_path(Vector2i(start_data[0], start_data[1]), Vector2i(end_data[0], end_data[1]))
        cafe_path_lengths["%s->%s" % [keys[index], keys[(index + 1) % keys.size()]]] = path.size()
    var report := "map_valid=%s collision_cells=%d routes=%s" % [str(cafe_map_valid), cafe_collision.size(), str(cafe_path_lengths)]
    print("CAFE_TILEMAP_DIAGNOSTIC " + report)
    var evidence_path := ProjectSettings.globalize_path("res://../docs/evidence/godot-cafe-tilemap-runtime.txt")
    var evidence := FileAccess.open(evidence_path, FileAccess.WRITE)
    if evidence:
        evidence.store_string("CAFE_TILEMAP_DIAGNOSTIC " + report + "\n")
        evidence.store_string("all_routes_reachable=" + str(_all_routes_reachable()) + "\n")

func _all_routes_reachable() -> bool:
    for value in cafe_path_lengths.values():
        if int(value) == 0: return false
    return not cafe_path_lengths.is_empty()

func _fill_collision_segment(segment: Array) -> void:
    if segment.size() != 4: return
    var from := Vector2i(int(segment[0]), int(segment[1]))
    var to := Vector2i(int(segment[2]), int(segment[3]))
    for y in range(min(from.y, to.y), max(from.y, to.y) + 1):
        for x in range(min(from.x, to.x), max(from.x, to.x) + 1): cafe_collision[Vector2i(x, y)] = true

func _map_point(cell: Vector2i) -> Vector2:
    return (Vector2(cell) + Vector2(0.5, 0.75)) * float(active_map.get("tile_size", 32))

func _route_for(agent: Node2D, destination: Vector2) -> Array:
    if active_map.is_empty(): return []
    var tile_size := float(active_map.get("tile_size", 32))
    var start := Vector2i(floor(agent.position.x / tile_size), floor(agent.position.y / tile_size))
    var target := Vector2i(floor(destination.x / tile_size), floor(destination.y / tile_size))
    if active_collision.has(target): return []
    var ids := active_astar.get_id_path(start, target)
    var points: Array = []
    for id in ids: points.append(_map_point(id))
    if not points.is_empty(): points.pop_front()
    return points

func _spawn_resident(id: int, index: int) -> void:
    var body := Node2D.new()
    body.name = "Resident_%02d" % id
    var spot_ids: Array = active_map.get("spots", {}).keys()
    if spot_ids.is_empty(): spot_ids = SPOTS.keys()
    var initial_spot: String = spot_ids[index % spot_ids.size()]
    var next_spot: String = spot_ids[(index + 1) % spot_ids.size()]
    body.position = _spot_position(initial_spot)
    body.set_meta("target", _spot_position(next_spot))
    body.set_meta("route", [])
    body.set_meta("direction", "south")
    add_child(body)
    var label := Label.new()
    var row: Dictionary = {}
    for candidate in scene_agents:
        if int(candidate.get("id", -1)) == id:
            row = candidate
            break
    var occupation := str(row.get("persona", {}).get("occupation", "barista"))
    var prototype: String = OCCUPATION_PROTOTYPES.get(occupation, ["barista", "senior", "librarian", "clerk"][index % 4])
    var activity := str(row.get("currently", row.get("activity", "walking")))
    body.set_meta("prototype", prototype)
    body.set_meta("activity", activity)
    label.text = "#%d  %s · %s" % [id, prototype, activity]
    label.position = Vector2(-28, 88)
    label.add_theme_font_size_override("font_size", 24)
    label.add_theme_color_override("font_color", COLORS[index])
    label.add_theme_color_override("font_shadow_color", Color.BLACK)
    label.add_theme_constant_override("shadow_offset_x", 2)
    label.add_theme_constant_override("shadow_offset_y", 2)
    body.add_child(label)
    var animated := AnimatedSprite2D.new()
    animated.name = "AnimatedSprite2D"
    animated.sprite_frames = _make_frames(prototype)
    animated.scale = Vector2(0.42, 0.42)
    animated.modulate = COLORS[index]
    animated.material = _magenta_key_material()
    body.add_child(animated)
    agents.append(body)

func _spot_position(spot_id: String) -> Vector2:
    if active_map.get("spots", {}).has(spot_id):
        var cell: Array = active_map["spots"][spot_id]
        return _map_point(Vector2i(cell[0], cell[1]))
    return SPOTS.get(spot_id, Vector2(0.5, 0.5)) * VIEW_SIZE

func _magenta_key_material() -> ShaderMaterial:
    var shader := Shader.new()
    shader.code = "shader_type canvas_item;\nvoid fragment(){ vec4 c=texture(TEXTURE,UV); float magenta=max(c.r,c.b)-c.g; if(c.r>0.68 && c.b>0.68 && c.g<0.55 && magenta>0.30){ discard; } float edge=smoothstep(0.08,0.42,magenta); vec3 despilled=vec3(mix(c.r,c.g,edge*0.72),c.g,mix(c.b,c.g,edge*0.72)); COLOR=vec4(despilled,c.a); }"
    var material := ShaderMaterial.new()
    material.shader = shader
    return material

func _make_frames(prototype: String = "barista") -> SpriteFrames:
    var frames := SpriteFrames.new()
    frames.remove_animation("default")
    var root := PROTOTYPE_ROOT + prototype + "/"
    var sheets := {"south":root + ("walkcycle-s.jpg" if prototype == "barista" else "walk-s.jpg"), "southeast":root + ("walkcycle-se.jpg" if prototype == "barista" else "walk-se.jpg"), "northeast":root + ("walkcycle-ne.jpg" if prototype == "barista" else "walk-ne.jpg"), "north":root + ("walkcycle-n.jpg" if prototype == "barista" else "walk-n.jpg"), "east":root + ("walkcycle-right-test.jpg" if prototype == "barista" else "walk-e.jpg")}
    for direction in ["south", "southeast", "east", "northeast", "north", "northwest", "west", "southwest"]:
        frames.add_animation(direction)
        frames.set_animation_speed(direction, 8.0)
        frames.set_animation_loop(direction, true)
        var source_direction: String = direction
        var mirrored: bool = direction in ["northwest", "west", "southwest"]
        if mirrored: source_direction = {"northwest":"northeast", "west":"east", "southwest":"southeast"}[direction]
        var texture: Texture2D = load(sheets[source_direction])
        if texture == null: continue
        var cell := Vector2(texture.get_width() / 3.0, texture.get_height() / 3.0)
        for frame in 8:
            var atlas := AtlasTexture.new()
            atlas.atlas = texture
            atlas.region = Rect2((frame % 3) * cell.x, (frame / 3) * cell.y, cell.x, cell.y)
            frames.add_frame(direction, atlas, 1.0)
        frames.set_animation_speed(direction, 8.0)
    frames.add_animation("activity")
    frames.set_animation_speed("activity", 2.0)
    frames.set_animation_loop("activity", true)
    var activity_name := "activity.jpg"
    if prototype == "barista": activity_name = "character-sheet-test.jpg"
    var activity_texture: Texture2D = load(root + activity_name)
    if activity_texture:
        var activity_cell := Vector2(activity_texture.get_width() / 3.0, activity_texture.get_height() / 3.0)
        for frame in 8:
            var activity_atlas := AtlasTexture.new()
            activity_atlas.atlas = activity_texture
            activity_atlas.region = Rect2((frame % 3) * activity_cell.x, (frame / 3) * activity_cell.y, activity_cell.x, activity_cell.y)
            frames.add_frame("activity", activity_atlas, 1.0)
        frames.add_animation("sleeping")
        frames.set_animation_speed("sleeping", 1.0)
        frames.set_animation_loop("sleeping", true)
        var sleeping_atlas := AtlasTexture.new()
        sleeping_atlas.atlas = activity_texture
        sleeping_atlas.region = Rect2((5 % 3) * activity_cell.x, (5 / 3) * activity_cell.y, activity_cell.x, activity_cell.y)
        frames.add_frame("sleeping", sleeping_atlas, 1.0)
    return frames

func _finish_capture_run() -> void:
    get_tree().quit()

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

func _is_walking_state(activity_state: String) -> bool:
    return activity_state in ["walking", "walk", "running", "commuting"]

func _on_snapshot(result: int, response_code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
    if result != HTTPRequest.RESULT_SUCCESS or response_code != 200:
        using_fixture = true
        return
    var parsed = JSON.parse_string(body.get_string_from_utf8())
    if typeof(parsed) != TYPE_DICTIONARY:
        using_fixture = true
        return
    using_fixture = false
    scene_agents = parsed.get("agents", [])
    scene_events = parsed.get("events", [])
    scene_metrics = parsed.get("clock", {"tick": 0, "minute": 0})
    scene_metrics["events"] = scene_events.size()
    if current_scene == "overview":
        _show_overview_grid()
        _clear_residents()
    var active_agents: Array = []
    for row in scene_agents:
        if row.get("place") == current_scene: active_agents.append(row)
    for i in range(min(active_agents.size(), agents.size())):
        var spot := str(active_agents[i].get("spot", ""))
        var activity_state := str(active_agents[i].get("currently", active_agents[i].get("activity", "walking"))).to_lower()
        agents[i].set_meta("activity", activity_state)
        var label: Label = agents[i].get_child(0)
        label.text = "#%d  %s · %s" % [int(active_agents[i].get("id", i + 1)), str(agents[i].get_meta("prototype", "barista")), activity_state]
        if _is_walking_state(activity_state):
            var destination: Vector2 = _spot_position(spot)
            agents[i].set_meta("target", destination)
            agents[i].set_meta("route", _route_for(agents[i], destination))
        else:
            agents[i].set_meta("target", agents[i].position)
        if not full_evidence and current_scene != "cafe" and current_scene != "overview":
            _switch_scene(current_scene)

func _draw() -> void:
    if current_scene == "cafe" and not cafe_map.is_empty(): _draw_cafe_tile_layers()
    var status := "READ-ONLY /snapshot"
    if using_fixture: status += " · fixture fallback"
    draw_string(ThemeDB.fallback_font, Vector2(24, 38), status, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color("#fff7e9"))
    var resident_text := "12 场景总览 · 居民仅按场景人数统计" if current_scene == "overview" else "%s · 5 residents · y-sort · 8 directions" % current_scene.to_upper()
    draw_string(ThemeDB.fallback_font, Vector2(24, 64), resident_text, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("#fff7e9"))
    var scene_name: String = "12场景总览" if current_scene == "overview" else SCENE_NAMES[current_scene]
    draw_string(ThemeDB.fallback_font, Vector2(24, 112), "SCENE %s · %s · TICK %s · EVENTS %s · POP %s" % [current_scene.to_upper(), scene_name, str(scene_metrics.get("tick", 0)), str(scene_metrics.get("events", 0)), str(scene_agents.size())], HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("#fff7e9"))
    draw_string(ThemeDB.fallback_font, Vector2(24, 136), "1-0/-/= 切换 12 场景 · READ-ONLY /snapshot + /events", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("#fff7e9"))
    if current_scene != "overview" and not active_map.is_empty():
        draw_string(ThemeDB.fallback_font, Vector2(24, 160), "GRID %sx%s · COLLISION %d · ROUTES %d/%d REACHABLE" % [str(active_map.get("width", 0)), str(active_map.get("height", 0)), active_collision.size(), _active_reachable_count(), active_path_lengths.size()], HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("#fff7e9"))
    if current_scene == "cafe" and cafe_map_valid:
        draw_string(ThemeDB.fallback_font, Vector2(24, 160), "TILEMAP 32px · COLLISION %d · ROUTES %d/%d REACHABLE" % [cafe_collision.size(), _reachable_route_count(), cafe_path_lengths.size()], HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color("#fff7e9"))
    if direction_evidence:
        draw_string(ThemeDB.fallback_font, Vector2(24, 88), "EVIDENCE · south / north / west / northwest / southeast", HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color("#fff7e9"))

func _draw_cafe_tile_layers() -> void:
    var tile := float(cafe_map.get("tile_size", 32))
    var width := int(cafe_map.get("width", 36))
    var height := int(cafe_map.get("height", 24))
    for y in height:
        for x in width:
            var cell := Vector2i(x, y)
            var color := Color(0.84, 0.67, 0.48, 0.16) if (x + y) % 2 == 0 else Color(0.72, 0.52, 0.34, 0.16)
            if collision_debug and cafe_collision.has(cell): color = Color(0.35, 0.16, 0.14, 0.72)
            draw_rect(Rect2(Vector2(x, y) * tile, Vector2(tile, tile)), color)
    for spot in cafe_map.get("spots", {}).keys():
        var cell_data: Array = cafe_map["spots"][spot]
        var center := _map_point(Vector2i(cell_data[0], cell_data[1]))
        draw_circle(center, 8.0, Color("#f4d35e"))
        draw_string(ThemeDB.fallback_font, center + Vector2(10, 5), spot.get_slice(".", 2), HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color("#3a2720"))

func _reachable_route_count() -> int:
    var count := 0
    for value in cafe_path_lengths.values():
        if int(value) > 0: count += 1
    return count

func _active_reachable_count() -> int:
    var count := 0
    for value in active_path_lengths.values():
        if int(value) > 0: count += 1
    return count

func _capture_viewport(file_name: String) -> void:
    if file_name == "godot-full-activity.png":
        for agent in agents:
            var activity_sprite: AnimatedSprite2D = agent.get_node("AnimatedSprite2D")
            if activity_sprite.sprite_frames.has_animation("activity"):
                activity_sprite.animation = "activity"
                activity_sprite.play()
    var viewport_texture := get_viewport().get_texture()
    if viewport_texture == null:
        push_error("viewport capture unavailable: texture is null for " + file_name)
        return
    var image := viewport_texture.get_image()
    if image == null:
        push_error("viewport capture unavailable: image is null for " + file_name)
        return
    var destination := ProjectSettings.globalize_path("res://../docs/evidence/" + file_name)
    var save_status := image.save_png(destination)
    print("CAFE_VIEWPORT_CAPTURE file=%s status=%s size=%sx%s" % [file_name, str(save_status), str(image.get_width()), str(image.get_height())])
    if not using_fixture:
        image.save_png(ProjectSettings.globalize_path("res://../docs/evidence/godot-cafe-live-snapshot.png"))
