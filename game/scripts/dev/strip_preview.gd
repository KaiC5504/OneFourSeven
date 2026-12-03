extends Control
## ShotStrip and PathDots over the table in each state of the filmed shots screen (practice design
## 6.1 to 6.4), drawn at the iPhone 17 Pro Max's 2868x1320 pixels with its canvas and landscape safe
## area whatever the window is (Windows clamps a window to the screen):
##   python scripts/background.py <godot> --path game --resolution 1912x880 res://scenes/dev/strip_preview.tscn -- --mute --no-link --out=<folder>
## saves <folder>/strip_<state>.png for every state, then quits; --states=watching,result picks
## some. Without --out it shows the first state asked for, scaled to the window, and stays.
## States: watching (the break playing, its path dotted), paused (the same from the full-table view),
## your_shot (before an attempt: the hint, the ring, the shot controls), result (after one: the
## result line, the white off the ring), show_me (the filmed strike shown again, dots and ring) and
## pro (the first pro shot: no break count, Back dimmed). Each has the controls FilmedShots gives
## that shot, and the view button where the game shows it, placed as main places them.
## Both shots are filmed practice shots predicted on this table; the break's numbers are examples.

const HudScript := preload("res://scripts/hud.gd")
const STATES: Array[String] = ["watching", "paused", "your_shot", "result", "show_me", "pro"]
const BREAK_SHOT := "film_trump_screw_left"
const PRO_SHOT := "selby_blue"
const PHONE_PIXELS := Vector2i(2868, 1320)
## project.godot's canvas, which the phone's screen stretches 1.5 times.
const CANVAS := Vector2i(1912, 880)
## The phone in landscape: 440 pt tall, safe insets 62 pt left and right (Dynamic Island) and
## 21 pt at the bottom (home indicator).
const PHONE_HEIGHT_PT := 440.0
const INSET_SIDE_PT := 62.0
const INSET_BOTTOM_PT := 21.0
const SETTLE_FRAMES := 12
## Long enough for the camera's swoop back from the full-table view (CameraRig.RETURN_S).
const SWOOP_S := 1.6
## The attempt shown after a shot: the filmed strike struck softer.
const ATTEMPT_SPEED := 0.8

var _phone := SubViewport.new()
var _stage := Stage.new()
var _table := TableView.new()
var _balls := BallsView.new()
var _rig := CameraRig.new()
var _dots := PathDots.new()
var _strip := ShotStrip.new()
var _watch := WatchButton.new()
var _spin := SpinWidget.new()
var _elevation := ElevationControl.new()
var _pull := PullControl.new()
var _setup := ShotSetup.new()
## Position name: the practice shot with its prediction (path, potted, stop, ball, after).
var _shots := {}
var _out := ""
var _states: Array[String] = []


func _ready() -> void:
	set_anchors_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_IGNORE
	_states.assign(STATES)
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--out="):
			_out = arg.substr(6)
		elif arg.begins_with("--states="):
			_states.assign(arg.substr(9).split(",", false))
	for state in _states:
		if not STATES.has(state):
			Log.warn("app", "app.error", {"kind": "message",
					"message": "strip_preview: no state '%s'; known: %s" % [state, ", ".join(STATES)]})
	_states = _states.filter(func(state: String) -> bool: return STATES.has(state))
	_build_scene()
	for shot in Practice.load_all():
		if shot["position"] == BREAK_SHOT or shot["position"] == PRO_SHOT:
			_shots[shot["position"]] = _predicted(shot)
	if not _shots.has(BREAK_SHOT) or not _shots.has(PRO_SHOT):
		Log.warn("app", "app.error", {"kind": "message", "message":
				"strip_preview: the practice shots %s and %s did not load (run scripts/sync_data.py)" % [BREAK_SHOT, PRO_SHOT]})
		get_tree().quit(1)
		return
	if _out.is_empty():
		_show(_states[0] if not _states.is_empty() else STATES[0])
	else:
		_capture_all()


func _build_scene() -> void:
	_phone.name = "Phone"
	_phone.size = PHONE_PIXELS
	_phone.size_2d_override = CANVAS
	_phone.size_2d_override_stretch = true
	_phone.own_world_3d = true
	_phone.msaa_3d = get_viewport().msaa_3d
	_phone.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	add_child(_phone)
	var screen := TextureRect.new()
	screen.texture = _phone.get_texture()
	screen.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	screen.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	screen.set_anchors_preset(PRESET_FULL_RECT)
	add_child(screen)
	_stage.name = "Stage"
	_phone.add_child(_stage)
	_stage.setup()
	var shape := Physics.table_shape()
	if shape.is_empty():
		shape = TableView.shape_from_json(FileAccess.get_file_as_string(Physics.TABLE_SHAPE_PATH))
	_table.name = "Table"
	_phone.add_child(_table)
	_table.build(shape, OfsTable.dimensions())
	_stage.set_table_bounds(_table.bounds())
	_balls.name = "Balls"
	_phone.add_child(_balls)
	_balls.set_pockets(shape.get("pockets", []))
	_dots.name = "PathDots"
	_phone.add_child(_dots)
	var camera := Camera3D.new()
	camera.name = "Camera3D"
	_rig.add_child(camera)
	_rig.name = "CameraRig"
	_phone.add_child(_rig)
	_rig.set_table_bounds(_table.bounds())
	camera.current = true
	_stage.dress_camera(camera)
	for control: Control in [_spin, _elevation, _pull]:
		_phone.add_child(control)
		control.call("bind", _setup)
	_phone.add_child(_strip)
	_phone.add_child(_watch)
	_stage.capture_reflections()


func _capture_all() -> void:
	Perf.set_active(&"strip_preview", true)
	while _stage.is_processing():
		await get_tree().process_frame
	DirAccess.make_dir_recursive_absolute(_out)
	for state in _states:
		var swoop := _show(state)
		if swoop:
			await get_tree().create_timer(SWOOP_S).timeout
		for i in SETTLE_FRAMES:
			await RenderingServer.frame_post_draw
		var path := _out.path_join("strip_%s.png" % state)
		var error := _phone.get_texture().get_image().save_png(path)
		if error != OK:
			Log.error("app", "app.error", {"kind": "message", "file": path,
					"message": "strip_preview: %s wasn't saved: %s" % [path, error_string(error)]})
	Perf.set_active(&"strip_preview", false)
	get_tree().quit()


## Sets the table, the marks, the strip and the camera for `state`; true when the camera has to
## swoop back from the full-table view first.
func _show(state: String) -> bool:
	var pro := state == "pro"
	var shot: Dictionary = _shots[PRO_SHOT if pro else BREAK_SHOT]
	var strike: Dictionary = shot["strike"]
	var info := {"number": 1 if pro else 12, "of": 9 if pro else 36, "ball": shot["ball"], "hint": shot["hint"],
			"tip": Vector2(float(strike["tip_x"]), float(strike["tip_y"])) / Physics.param("miscue_limit", 0.55),
			"pace": PullControl.power_for_speed(float(strike["speed_m_s"]), Physics.param("max_cue_speed_m_s", 6.5)),
			"reveal": state in ["watching", "paused", "show_me"], "break_points": -1 if pro else 49, "result": ""}
	var balls: Array[Dictionary] = shot["balls"]
	var controls := PackedStringArray()
	var dimmed := PackedStringArray()
	var dotted := false
	var ringed := true
	var full_table := false
	match state:
		"watching", "paused":
			controls = PackedStringArray(["back", "pause" if state == "watching" else "resume", "forward", "your_shot",
					"close"])
			dotted = true
			ringed = false
			full_table = state == "paused"
		"your_shot":
			controls = PackedStringArray(["back", "forward", "show_me", "watch", "close"])
		"result":
			var attempt: Dictionary = shot["attempt"]
			balls = attempt["after"]
			info["result"] = FilmedShots.result_line(String(attempt["ball"]) == String(shot["ball"]), false,
					(attempt["stop"] as Vector2).distance_to(shot["stop"]))
			controls = PackedStringArray(["again", "show_me", "next", "watch", "close"])
			full_table = true
		"show_me":
			controls = PackedStringArray(["again", "next", "watch", "close"])
			dotted = true
		"pro":
			controls = PackedStringArray(["back", "forward", "show_me", "close"])
			dimmed = PackedStringArray(["back"])
	_balls.build(balls)
	if dotted:
		_dots.show_path(shot["path"], shot["potted"])
	else:
		_dots.show_path(PackedVector2Array(), PackedVector2Array())
	if ringed:
		_dots.show_ring(shot["stop"])
	else:
		_dots.clear()
		if dotted:
			_dots.show_path(shot["path"], shot["potted"])
	_strip.show_shot(info)
	_strip.set_controls(controls, dimmed)
	var playing := state in ["your_shot", "result", "pro"]
	for control: Control in [_spin, _elevation, _pull]:
		control.visible = playing
	_watch.visible = not playing
	_place()
	var cue: Dictionary = shot["balls"][int(shot["cue_ball"])]
	_rig.follow(Vector2(float(cue["x"]), float(cue["y"])), float(strike["aim_rad"]))
	var swoop := _rig.is_held() and not full_table
	_rig.hold(full_table)
	if full_table:
		_rig.show_broadcast()
	return swoop


func _place() -> void:
	var canvas := Vector2(CANVAS)
	var unit := canvas.y / PHONE_HEIGHT_PT
	var safe := Rect2(INSET_SIDE_PT * unit, 0.0, canvas.x - 2.0 * INSET_SIDE_PT * unit, canvas.y - INSET_BOTTOM_PT * unit)
	var rects := HudScript.layout(safe, Vector2.ZERO, canvas, "", false)
	for pair: Array in [[_spin, "spin"], [_elevation, "elevation"], [_pull, "cue"]]:
		var rect: Rect2 = rects[pair[1]]
		(pair[0] as Control).position = rect.position
		(pair[0] as Control).size = rect.size
	# As main._layout places them in the filmed shots.
	var cue_left := (rects["cue"] as Rect2).position.x
	_strip.place_in(HudScript.film_strip_area(safe, rects["cue"], _watch.visible))
	var top_row := Rect2(_strip.position, Vector2(cue_left - HudScript.GAP - _strip.position.x, _strip.size.y))
	var watch_area := Rect2(safe.position, Vector2(cue_left - HudScript.GAP + WatchButton.EDGE_MARGIN - safe.position.x,
			safe.size.y))
	watch_area.position.y += (top_row.size.y - WatchButton.SIZE.y) / 2.0
	_watch.place_in(watch_area)
	_rig.set_safe_area(safe)
	_rig.keep_clear([top_row, rects["spin"], rects["elevation"], rects["cue"]])
	_rig.set_aim_top(top_row.end.y)


## The shot with its filmed strike predicted: path (the cue ball's), potted (the potted ball's),
## ball (its name), stop (where the white comes to rest), after (the balls left on the table), and
## attempt, the same for a softer strike.
func _predicted(shot: Dictionary) -> Dictionary:
	var out := shot.duplicate()
	out.merge(_outcome(shot, 1.0), true)
	out["attempt"] = _outcome(shot, ATTEMPT_SPEED)
	return out


func _outcome(shot: Dictionary, speed_scale: float) -> Dictionary:
	var balls: Array[Dictionary] = shot["balls"]
	var cue_ball := int(shot["cue_ball"])
	var strike: Dictionary = (shot["strike"] as Dictionary).duplicate()
	strike["speed_m_s"] = float(strike["speed_m_s"]) * speed_scale
	var record: Variant = Physics.predict(balls, cue_ball, strike)
	var cue: Dictionary = balls[cue_ball]
	var start := Vector2(float(cue["x"]), float(cue["y"]))
	if record == null:
		Log.warn("app", "app.error", {"kind": "message", "message": "strip_preview: %s would not predict: %s"
				% [shot["position"], Physics.last_error()]})
		return {"path": PackedVector2Array([start]), "potted": PackedVector2Array(), "ball": "", "stop": start,
				"after": balls}
	var step := maxf(0.005, float(record.t_end()) / 400.0)
	var path: PackedVector2Array = record.path(cue_ball, step)
	var potted := PackedVector2Array()
	var ball := ""
	var after: Array[Dictionary] = []
	var finals: Array = record.final_balls()
	for i in finals.size():
		var final: Dictionary = finals[i]
		if int(final.get("pocket", -1)) < 0:
			after.append(final)
		elif i != cue_ball and ball.is_empty():
			ball = String(final.get("ball", ""))
			potted = record.path(i, step)
	return {"path": path, "potted": potted, "ball": ball, "stop": path[path.size() - 1] if not path.is_empty() else start,
			"after": after}
