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
	check_eq(shown["line"], "low · a touch of left", "the tip in words, as TipWords says them")
	check_eq((strip.get_node("Row/Text/Line") as Label).text, "Low · a touch of left", "drawn with a capital")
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


func test_a_dimmed_control_stays_in_place() -> void:
	var strip := ShotStrip.new()
	strip.set_controls(PackedStringArray(["back", "forward", "show_me", "close"]), PackedStringArray(["back", "next"]))
	check_eq(_visible_buttons(strip), PackedStringArray(["back", "forward", "show_me", "close"]), "all four show")
	check(strip.button("back").disabled and not strip.button("forward").disabled, "back dimmed, forward live")
	check(not strip.button("next").disabled, "a control not shown is not dimmed")
	check_eq([strip.dimmed_controls(), strip.shown()["dimmed"]], [PackedStringArray(["back"]), PackedStringArray(["back"])],
			"said")
	strip.set_controls(PackedStringArray(["back", "forward", "show_me", "close"]))
	check(not strip.button("back").disabled, "live again")
	check_eq(strip.dimmed_controls(), PackedStringArray(), "none dimmed")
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


func test_back_is_the_only_chevron() -> void:
	check_eq(ShotStrip.Glyph.sign_for("close"), "chevron", "Back leaves with a chevron")
	check_eq([ShotStrip.Glyph.sign_for("back"), ShotStrip.Glyph.sign_for("forward")], ["previous", "next"],
			"the steps have skip signs")
	check_eq([ShotStrip.Glyph.sign_for("pause"), ShotStrip.Glyph.sign_for("resume")], ["pause", "play"], "pause and play")
	var strip := ShotStrip.new()
	for control in ShotStrip.CONTROLS:
		var glyphs := strip.button(control).get_children().filter(func(n: Node) -> bool: return n is ShotStrip.Glyph)
		var drawn := ShotStrip.Glyph.sign_for(control)
		check_eq(glyphs.size(), 0 if drawn.is_empty() else 1, "%s: a drawn sign only where it has one" % control)
		if not glyphs.is_empty():
			check_eq((glyphs[0] as ShotStrip.Glyph).kind, control, "%s draws its own sign" % control)
		check(drawn == "chevron" or not strip.button(control).text.contains("‹"), "%s: no chevron in its words" % control)
	check(not strip.button("back").tooltip_text.is_empty() and not strip.button("forward").tooltip_text.is_empty(),
			"the steps keep their tooltips")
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
	var cue: Rect2 = HudScript.layout(SAFE, Vector2.ZERO, CANVAS, "", false)["cue"]
	# The most buttons FilmedShots gives each mode, and whether the view button shares the row.
	var sets: Array = [
		[PackedStringArray(["back", "pause", "forward", "your_shot", "close"]), true],
		[PackedStringArray(["back", "forward", "show_me", "watch", "close"]), false],
		[PackedStringArray(["again", "show_me", "next", "watch", "close"]), false],
		[PackedStringArray(["again", "next", "watch", "close"]), true],
	]
	strip.show_shot(_shot())
	await tree.process_frame
	for pair: Array in sets:
		var controls: PackedStringArray = pair[0]
		var area := HudScript.film_strip_area(SAFE, cue, pair[1])
		check_eq(area.end.x, cue.position.x - HudScript.GAP - (WatchButton.SIZE.x + HudScript.GAP if pair[1] else 0.0),
				"%s: up to the power cue, less the view button's room while it shows" % [controls])
		strip.set_controls(controls)
		strip.place_in(area)
		var least := strip.get_combined_minimum_size()
		check(least.x <= area.size.x, "%s fit in %.0f units, need %.0f" % [controls, area.size.x, least.x])
		check_eq(strip.size, Vector2(area.size.x, ShotStrip.HEIGHT), "%s: as wide as the area" % [controls])
		check_eq(strip.position, area.position, "%s: at the area's top-left" % [controls])
		check_eq(strip.covered_rect(), Rect2(area.position, strip.size), "covered")
	strip.show_shot({})
	await tree.process_frame
	check_eq(strip.get_combined_minimum_size().y, ShotStrip.HEIGHT, "one height with buttons whatever it shows")
	host.queue_free()
	await tree.process_frame


func test_with_no_buttons_as_tall_as_the_scoreboard() -> void:
	var host := Control.new()
	host.size = CANVAS
	tree.root.add_child(host)
	var strip := ShotStrip.new()
	host.add_child(strip)
	check_eq(ShotStrip.BARE_HEIGHT, Scoreboard.HEIGHT, "the scoreboard's height")
	# Watch a 147's stroke: the most it shows with no buttons.
	strip.show_shot({"number": 36, "ball": "yellow", "reveal": true, "tip": Vector2(0.3, 0.3), "pace": 1.0})
	strip.set_controls(PackedStringArray())
	strip.place_in(Rect2(140.0, 16.0, 660.0, 0.0))
	await tree.process_frame
	await tree.process_frame
	check_eq([strip.get_combined_minimum_size().y, strip.size.y], [ShotStrip.BARE_HEIGHT, ShotStrip.BARE_HEIGHT],
			"no buttons: the scoreboard's height")
	var ball := strip.get_node("Row/Ball") as Control
	for part: Control in [ball, strip.get_node("Row/Text") as Control, strip.get_node("Row/Pace") as Control]:
		var inside := Rect2(part.global_position, part.size)
		check(inside.position.y >= strip.global_position.y and inside.end.y <= strip.global_position.y + strip.size.y,
				"%s inside the strip: %s in %s" % [part.name, inside, strip.covered_rect()])
	check_eq(ball.global_position.y + ball.size.y / 2.0, strip.global_position.y + strip.size.y / 2.0, "the ball centred")
	strip.set_controls(PackedStringArray(["back", "forward", "close"]))
	strip.place_in(Rect2(140.0, 16.0, 1374.0, 0.0))
	check_eq(strip.size.y, ShotStrip.HEIGHT, "buttons back: a finger's height again")
	strip.set_controls(PackedStringArray())
	strip.place_in(Rect2(140.0, 16.0, 660.0, 0.0))
	check_eq(strip.size.y, ShotStrip.BARE_HEIGHT, "and none again")
	host.queue_free()
	await tree.process_frame


## Every hint of the break and the pro shots whole on the phone, in every state FilmedShots shows
## it (its controls, both steps among them, the break, the view button as main shows it), the strip
## placed as main places it, with the island on either side or not yet known.
func test_every_hint_shows_whole_on_the_phone() -> void:
	var sets: Array[Dictionary] = [FilmBreak.load_break(FilmBreak.DIR.path_join("osullivan_1997.json")),
			FilmBreak.from_practice(Practice.load_all())]
	var hinted := {}
	for film_set in sets:
		check(not film_set.has("error"), "%s loads: %s" % [film_set.get("set"), film_set.get("error", "")])
		if film_set.has("error"):
			continue
		for entry: Array in _hint_states(film_set):
			var info: Dictionary = entry[0]
			hinted[JSON.stringify([film_set["set"], info["number"], info["hint"], info["controls"],
					info["break_points"] >= 0, entry[1]])] = [film_set["set"], info, entry[1]]
	var counted := {}
	var stepless := PackedStringArray()
	for key: String in hinted:
		counted[hinted[key][0]] = int(counted.get(hinted[key][0], 0)) + 1
		var controls: PackedStringArray = hinted[key][1]["controls"]
		if not (controls.has("back") and controls.has("forward")):
			stepless.append("%s %d" % [hinted[key][0], hinted[key][1]["number"]])
	check(int(counted.get("osullivan_1997", 0)) >= 36 and int(counted.get(FilmBreak.PRO_SHOTS, 0)) >= 9,
			"every shot's hint in hand: %s" % counted)
	check(stepless.is_empty(), "both step buttons on the strip with every hint: missing at %s" % ", ".join(stepless))
	var host := Control.new()
	host.size = CANVAS
	tree.root.add_child(host)
	var strip := ShotStrip.new()
	host.add_child(strip)
	var line := strip.get_node("Row/Text/Line") as Label
	var font := line.get_theme_font("font")
	var cut := PackedStringArray()
	for housing: String in ["left", "right", ""]:
		var cue: Rect2 = HudScript.layout(SAFE, Vector2.ZERO, CANVAS, housing, false)["cue"]
		for key: String in hinted:
			var info: Dictionary = hinted[key][1]
			var view: bool = hinted[key][2]
			strip.show_shot(info)
			strip.set_controls(info["controls"], info["dimmed"])
			var area := HudScript.film_strip_area(SAFE, cue, view)
			strip.place_in(area)
			await tree.process_frame
			await tree.process_frame
			check_eq(line.text, info["hint"], "the hint is the line")
			var need := font.get_string_size(line.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, strip.line_font_size()).x
			if need > line.size.x or strip.covered_rect().end.x > area.end.x:
				cut.append("%s %d (island %s, %s): \"%s\" needs %.0f at %d, has %.0f; strip ends at %.0f of %.0f" % [
						hinted[key][0], info["number"], housing if not housing.is_empty() else "unknown",
						",".join(info["controls"]), info["hint"], need, strip.line_font_size(), line.size.x,
						strip.covered_rect().end.x, area.end.x])
	check(cut.is_empty(), "hints cut short or a strip past its room:\n  " + "\n  ".join(cut))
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


## [strip info, view button shown] for each time FilmedShots puts a shot's hint on the strip:
## opened as the player's, taken over while watching, and again after an attempt.
func _hint_states(film_set: Dictionary) -> Array:
	var film := FilmedShots.new()
	var seen: Array = []
	film.strip_changed.connect(func(info: Dictionary) -> void:
		if not bool(info["reveal"]) and String(info["result"]).is_empty():
			seen.append([info, film.view_shown()]))
	var is_break := String(film_set["set"]) != FilmBreak.PRO_SHOTS
	for n in range(1, (film_set["shots"] as Array).size() + 1):
		film.open(film_set, n, false)
		film.shot_finished({"demo": false, "shot_id": "hint-check", "potted": [], "cue_potted": false,
				"cue_stop": Vector2.ZERO})
		film.press("again")
		if is_break:
			film.open(film_set, n, true)
			film.press("your_shot")
	film.free()
	return seen


func _visible_buttons(strip: ShotStrip) -> PackedStringArray:
	var out := PackedStringArray()
	for child in strip.button("back").get_parent().get_children():
		if child is Button and (child as Button).visible:
			out.append(String(child.name))
	return out
