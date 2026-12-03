extends TestCase
## ShotStrip (practice design 6.1): each part shown or hidden as reveal, result and break_points
## say; the controls shown in the order asked; the signal's argument; missing and malformed keys;
## and that it fits the phone left of the power cue.

const HudScript := preload("res://scripts/hud.gd")
const SHOT := {"number": 12, "of": 36, "ball": "black", "hint": "Screw back off the side cushion for the next red",
		"tip": Vector2(-0.3, -0.5), "pace": 0.62, "reveal": true, "break_points": 49, "result": ""}
## The phone in landscape, in canvas units: 440 pt tall at 2 units a point, safe insets 62 pt left
## and right and 21 pt at the bottom.
const CANVAS := Vector2(1912.0, 880.0)
const SAFE := Rect2(124.0, 0.0, 1664.0, 838.0)


func _shot(changes: Dictionary = {}) -> Dictionary:
	var info := SHOT.duplicate()
	info.merge(changes, true)
	return info


func test_revealed_shot_shows_the_tip_the_words_and_the_pace() -> void:
	var strip := ShotStrip.new()
	check(not strip.visible, "hidden until a shot is shown")
	strip.show_shot(_shot())
	check(strip.visible, "shown")
	var shown := strip.shown()
	check_eq(shown["title"], "12 of 36 · Black", "title")
	check_eq(shown["line"], "low · a touch of left", "the tip in words")
	check_eq(shown["tip_dot"], true, "the dot on the ball")
	check_eq(shown["tip"], Vector2(-0.3, -0.5), "the dot's place")
	check_near(float(shown["pace"]), 0.62, 1e-6, "pace")
	check_eq(shown["break"], "49", "break")
	strip.free()


func test_hidden_shot_shows_the_hint_instead() -> void:
	var strip := ShotStrip.new()
	strip.show_shot(_shot({"reveal": false}))
	var shown := strip.shown()
	check_eq(shown["title"], "12 of 36 · Black", "title stays")
	check_eq(shown["line"], SHOT["hint"], "the hint in the words' place")
	check_eq(shown["tip_dot"], false, "no dot")
	check_eq(shown["pace"], -1.0, "no pace")
	check_eq(shown["break"], "49", "the break still shows")
	strip.show_shot(_shot())
	check_eq(strip.shown()["line"], "low · a touch of left", "revealed again")
	check_eq(strip.shown()["tip_dot"], true, "the dot back")
	strip.free()


func test_result_takes_the_hints_place() -> void:
	var strip := ShotStrip.new()
	var result := "Potted · 34 cm from his white"
	strip.show_shot(_shot({"reveal": false, "result": result}))
	var shown := strip.shown()
	check_eq(shown["line"], result, "the result, not the hint")
	check_eq(shown["tip_dot"], false, "still hidden")
	check_eq(shown["pace"], -1.0, "still no pace")
	strip.show_shot(_shot({"reveal": true, "result": "Missed"}))
	shown = strip.shown()
	check_eq(shown["line"], "Missed", "the result over the words")
	check_eq(shown["tip_dot"], true, "the dot shows with it")
	check_near(float(shown["pace"]), 0.62, 1e-6, "the pace shows with it")
	strip.show_shot(_shot({"reveal": false, "result": ""}))
	check_eq(strip.shown()["line"], SHOT["hint"], "an empty result gives the hint back")
	strip.free()


func test_break_hidden_at_minus_one() -> void:
	var strip := ShotStrip.new()
	strip.show_shot(_shot({"break_points": -1}))
	check_eq(strip.shown()["break"], "", "hidden")
	strip.show_shot(_shot({"break_points": 0}))
	check_eq(strip.shown()["break"], "0", "a break of nothing yet")
	strip.show_shot(_shot({"break_points": 147.0}))
	check_eq(strip.shown()["break"], "147", "a JSON number")
	strip.free()


func test_pace_is_held_to_the_bar() -> void:
	var strip := ShotStrip.new()
	strip.show_shot(_shot({"pace": 1.4}))
	check_near(float(strip.shown()["pace"]), 1.0, 1e-9, "over full")
	strip.show_shot(_shot({"pace": 0.0}))
	check_near(float(strip.shown()["pace"]), 0.0, 1e-9, "none")
	strip.free()


func test_controls_show_in_the_order_given() -> void:
	var strip := ShotStrip.new()
	check_eq(strip.shown_controls(), PackedStringArray(), "none at first")
	strip.set_controls(PackedStringArray(["back", "pause", "forward", "your_shot", "close"]))
	check_eq(strip.shown_controls(), PackedStringArray(["back", "pause", "forward", "your_shot", "close"]), "watching")
	check_eq(_visible_buttons(strip), PackedStringArray(["back", "pause", "forward", "your_shot", "close"]),
			"the buttons on screen, left to right")
	strip.set_controls(PackedStringArray(["close", "again", "show_me", "next", "watch"]))
	check_eq(_visible_buttons(strip), PackedStringArray(["close", "again", "show_me", "next", "watch"]),
			"reordered")
	check(not strip.button("pause").visible, "pause hidden")
	strip.set_controls(PackedStringArray(["back", "resume", "resume", "rewind", "forward"]))
	check_eq(_visible_buttons(strip), PackedStringArray(["back", "resume", "forward"]),
			"a name twice shown once, an unknown name left out")
	strip.set_controls(PackedStringArray())
	check_eq(_visible_buttons(strip), PackedStringArray(), "none")
	strip.free()


func test_every_control_has_a_button() -> void:
	var strip := ShotStrip.new()
	for control in ShotStrip.CONTROLS:
		var b := strip.button(control)
		check(b != null, "a button for %s" % control)
		if b != null:
			check_eq(b.focus_mode, Control.FOCUS_NONE, "%s never takes the keyboard" % control)
			check(b.custom_minimum_size.y >= SettingsPanel.TOUCH, "%s is a finger tall" % control)
	check(strip.button("rewind") == null, "no button for an unknown name")
	check_eq(strip.button("your_shot").text, "Your shot", "words")
	check_eq(strip.button("close").text, "Back", "close says Back")
	strip.free()


func test_pressed_names_the_control() -> void:
	var strip := ShotStrip.new()
	strip.set_controls(PackedStringArray(ShotStrip.CONTROLS))
	var got: Array[String] = []
	strip.pressed.connect(func(control: String) -> void: got.append(control))
	for control in ShotStrip.CONTROLS:
		strip.button(control).pressed.emit()
	check_eq(got, ShotStrip.CONTROLS, "each press names its control")
	strip.free()


func test_missing_keys_leave_parts_empty() -> void:
	var strip := ShotStrip.new()
	strip.show_shot({})
	var shown := strip.shown()
	check_eq(shown["title"], "", "no title")
	check_eq(shown["line"], "", "no line")
	check_eq(shown["tip_dot"], false, "no dot")
	check_eq(shown["pace"], -1.0, "no pace")
	check_eq(shown["break"], "", "no break")
	strip.show_shot({"ball": "pink", "reveal": true})
	shown = strip.shown()
	check_eq(shown["title"], "Pink", "the ball alone")
	check_eq(shown["tip_dot"], false, "revealed with no tip: no dot")
	check_eq(shown["pace"], -1.0, "revealed with no pace: no bar")
	strip.show_shot({"number": 3, "hint": "Stun", "reveal": true})
	check_eq(strip.shown()["line"], "Stun", "no tip to put in words: the hint")
	strip.free()


func test_malformed_keys_leave_parts_empty() -> void:
	var strip := ShotStrip.new()
	strip.show_shot({"number": "twelve", "of": [36], "ball": 7, "hint": {}, "tip": "low", "pace": NAN,
			"reveal": "yes", "break_points": "49", "result": 1})
	var shown := strip.shown()
	check_eq(shown["title"], "", "no title")
	check_eq(shown["line"], "", "no line")
	check_eq(shown["tip_dot"], false, "no dot")
	check_eq(shown["pace"], -1.0, "no pace")
	check_eq(shown["break"], "", "no break")
	strip.show_shot({"tip": [0.5, 0.0], "reveal": true})
	check_eq(strip.shown()["line"], "right", "a tip as JSON gives it")
	check_eq(strip.shown()["tip"], Vector2(0.5, 0.0), "its place")
	strip.free()


func test_title() -> void:
	check_eq(ShotStrip.title_for(12, 36, "black"), "12 of 36 · Black", "number, of and ball")
	check_eq(ShotStrip.title_for(12, 0, "Black"), "12 · Black", "no of")
	check_eq(ShotStrip.title_for(0, 36, "pink"), "Pink", "no number")
	check_eq(ShotStrip.title_for(3, 9, ""), "3 of 9", "no ball")


func test_tip_dot_on_the_spin_balls_scale() -> void:
	var ball := ShotStrip.TipBall.new()
	ball.size = Vector2(80.0, 80.0)
	ball.show_tip(Vector2.ZERO, true)
	check_eq(ball.dot_at(), Vector2(40.0, 40.0), "centre ball in the middle")
	ball.show_tip(Vector2(0.0, -0.5), true)
	check(ball.dot_at().y > 40.0, "low is below the middle")
	ball.show_tip(Vector2(-0.5, 0.0), true)
	check(ball.dot_at().x < 40.0, "left is left")
	ball.show_tip(Vector2(3.0, 0.0), true)
	check(ball.dot_at().x <= 80.0 - ShotStrip.TipBall.DOT_RADIUS + 1e-3, "kept on the ball")
	ball.free()


func test_fits_the_phone_left_of_the_power_cue() -> void:
	var host := Control.new()
	host.size = CANVAS
	tree.root.add_child(host)
	var strip := ShotStrip.new()
	host.add_child(strip)
	var rects := HudScript.layout(SAFE, Vector2.ZERO, CANVAS, "", false)
	var left := SAFE.position.x + HudScript.EDGE
	var area := Rect2(left, SAFE.position.y + HudScript.EDGE,
			(rects["cue"] as Rect2).position.x - HudScript.GAP - left, 0.0)
	var sets: Array[PackedStringArray] = [
		PackedStringArray(["back", "pause", "forward", "your_shot", "close"]),
		PackedStringArray(["back", "forward", "show_me", "watch", "close"]),
		PackedStringArray(["back", "forward", "again", "show_me", "next", "watch", "close"]),
	]
	strip.show_shot(_shot())
	await tree.process_frame
	for controls in sets:
		strip.set_controls(controls)
		strip.place_in(area)
		var least := strip.get_combined_minimum_size()
		check(least.x <= area.size.x, "%s fit in %.0f units, need %.0f" % [controls, area.size.x, least.x])
		check_eq(strip.size, Vector2(area.size.x, ShotStrip.HEIGHT), "%s: as wide as the area" % [controls])
		check_eq(strip.position, area.position, "%s: at the area's top-left" % [controls])
		check_eq(strip.covered_rect(), Rect2(area.position, strip.size), "covered")
	strip.set_controls(PackedStringArray())
	strip.show_shot({})
	await tree.process_frame
	check_eq(strip.get_combined_minimum_size().y, ShotStrip.HEIGHT, "one height whatever it shows")
	host.queue_free()
	await tree.process_frame


func test_a_long_hint_steps_down_before_it_is_trimmed() -> void:
	var host := Control.new()
	host.size = CANVAS
	tree.root.add_child(host)
	var strip := ShotStrip.new()
	host.add_child(strip)
	strip.set_controls(PackedStringArray(["back", "forward", "show_me", "watch", "close"]))
	strip.show_shot(_shot({"reveal": false, "hint": "Deep screw. Baulk and side cushions, then back to the reds."}))
	strip.place_in(Rect2(140.0, 16.0, 1576.0, 0.0))
	await tree.process_frame
	await tree.process_frame
	var line := strip.get_node("Row/Text/Line") as Label
	var font := line.get_theme_font("font")
	check(font.get_string_size(line.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, ShotStrip.LINE_FONT_SIZES[0]).x > line.size.x,
			"too long for the largest size")
	check(strip.line_font_size() < ShotStrip.LINE_FONT_SIZES[0], "stepped down")
	check(font.get_string_size(line.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, strip.line_font_size()).x <= line.size.x,
			"whole at %d" % strip.line_font_size())
	strip.show_shot(_shot())
	await tree.process_frame
	check_eq(strip.line_font_size(), ShotStrip.LINE_FONT_SIZES[0], "the words at the largest size")
	host.queue_free()
	await tree.process_frame


func test_only_buttons_take_touches() -> void:
	var strip := ShotStrip.new()
	check_eq(strip.mouse_filter, Control.MOUSE_FILTER_IGNORE, "the strip itself")
	var stack: Array[Node] = [strip]
	while not stack.is_empty():
		var node: Node = stack.pop_back()
		stack.append_array(node.get_children())
		if node is Control and not node is BaseButton:
			check_eq((node as Control).mouse_filter, Control.MOUSE_FILTER_IGNORE, "%s passes touches on" % node.name)
	strip.free()


func _visible_buttons(strip: ShotStrip) -> PackedStringArray:
	var out := PackedStringArray()
	for child in strip.button("back").get_parent().get_children():
		if child is Button and (child as Button).visible:
			out.append(String(child.name))
	return out
