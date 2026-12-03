extends TestCase
## The solo frame on the real scene (practice design 8): the Practice menu's row and the start
## choice, a frame from each start, what the scoreboard and the referee's line show of a pot, a
## named colour, a miss, a foul and an in-off, Retake, Undo and Redo with the free table's buttons,
## Restart and Quit in the pause menu, the end at the black with its summary, and the harness's
## commands. The referee is the real engine's; strokes are found by predicting candidates and
## asking it (judge_preview), and the frame played to the black is the stand-in's choosing.

const MainScript := preload("res://scripts/main.gd")
const HarnessScript := preload("res://scripts/autoload/harness.gd")
const VALUES := {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}
## Inside the D, clear of the baulk colours.
const IN_THE_D := Vector2(-1.2, 0.1)
const SPEEDS: Array[float] = [0.9, 1.5, 2.4, 3.4]
const SOFT: Array[float] = [0.12, 0.2]
## Open tables tried for the strokes a test needs before it gives up.
const TABLES_TRIED := 12
const STROKE_CONTROLS: Array[String] = ["SpinWidget", "ElevationControl", "StrokeCue", "PullCue"]

var _log_start := 0
var _shots := 0


func test_the_row_opens_the_start_choice_and_back_returns_to_the_menu() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var menu: PracticeMenu = hud.get_node("PracticeMenu")
	var choice: SoloSetup = hud.get_node("SoloSetup")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	check(menu.texts()["solo"]["enabled"] and menu.texts()["solo"]["line"] == PracticeMenu.LINES["solo"],
			"the solo frame's row can be chosen: %s" % [menu.texts()["solo"]])
	_mark_log()
	menu.control("solo").pressed.emit()
	check_eq(_logged("practice.opened"), [{"row": "solo"}], "the row is logged")
	check(choice.visible and not menu.visible, "the start choice in the menu's place")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "solo_setup"], "mode and screen")
	check_eq(choice.texts().keys(), ["rack", "open"], "Full rack and Open table")
	check((main.get_node("CameraRig") as CameraRig).is_held(), "over the whole table")
	check(not (main.get_node("Match") as MatchController).is_active(), "nothing has started")
	choice.control("back").pressed.emit()
	check(menu.visible and not choice.visible, "Back returns to the menu")
	check_eq(main.harness_state()["screen"], "practice", "its screen")
	check_eq(_screens(), [["practice", "solo_setup"], ["solo_setup", "practice"]], "each change of screen is logged")
	menu.control("solo").pressed.emit()
	choice.control("back").pressed.emit()
	menu.control("back").pressed.emit()
	check((hud.get_node("HomeScreen") as Control).visible and not choice.visible, "and from there Home")
	check_eq(_logged("app.error"), [], "with no error")
	main.free()


func test_a_frame_from_the_full_rack() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var bar: FreeTableBar = hud.get_node("FreeTableBar")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var placer: CuePlacer = hud.get_node("CuePlacer")
	_open_start_choice(main)
	_mark_log()
	(hud.get_node("SoloSetup") as SoloSetup).control("rack").pressed.emit()
	check(m.is_active() and m.is_solo(), "a solo frame starts: " + m.refusal())
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["match", "match"], "on the match's screen")
	check(not (hud.get_node("SoloSetup") as Control).visible and not (hud.get_node("PracticeMenu") as Control).visible,
			"the start choice is gone")
	check_eq((main.harness_state()["balls"] as Array).size(), 22, "the full rack")
	var started := _logged("solo.started")
	check(started.size() == 1 and started[0]["start"] == "rack" and not started[0].has("table"), "solo.started: %s" % [started])
	check_eq(board.texts(), {"name": "Solo", "points": 0, "break": 0, "highest_break": 0, "remaining": 147, "on": "Red"},
			"the scoreboard in its one-player form")
	check(board.visible and board.is_solo(), "showing")
	_check_rewind(main, false, false, false, "at the start")
	check(bar.visible and bar.is_rewind_only(), "the bar is the rewind buttons alone")
	for id: String in ["menu", "overview"]:
		check(not bar.button(id).is_visible_in_tree(), "no %s button" % id)
	check(not bar.row_rect().intersects(board.covered_rect()), "beside the scoreboard: %s, %s" % [bar.row_rect(), board.covered_rect()])
	check(m.placing() and placer.is_placing(), "the cue ball is his to place in the D")
	_check_shown(main, [], "while it is placed")
	placer.drop(IN_THE_D)
	placer.button("confirm").pressed.emit()
	check(not m.placing() and m.strike_blocked() == "", "placed, he may break off")
	_check_shown(main, ["SpinWidget", "ElevationControl", "StrokeCue"], "his stroke")
	check((main.get_node("AimControl") as AimControl).enabled, "the aim is his")
	_check_alone(main, "a frame from the rack")
	await tree.process_frame
	await tree.process_frame
	_check_still(main, "waiting for his break-off")

	(hud.get_node("Scoreboard") as Scoreboard).pause_button().pressed.emit()
	var pause: PauseMenu = hud.get_node("PauseMenu")
	pause.button("quit").pressed.emit()
	pause.button("confirm").pressed.emit()
	check((hud.get_node("PracticeMenu") as Control).visible, "Quit returns to the Practice menu")
	(hud.get_node("PracticeMenu") as PracticeMenu).control("back").pressed.emit()
	(hud.get_node("HomeScreen") as HomeScreen).button("free_table").pressed.emit()
	check(bar.visible and not bar.is_rewind_only() and bar.button("menu").is_visible_in_tree(),
			"the free table has its whole bar back")
	check(bar.button("retake").disabled and bar.button("undo").disabled, "with its own history")
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_a_pot_a_named_colour_and_a_miss_from_an_open_table() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var ring: Nomination = main.get_node("Nomination")
	_open_start_choice(main)
	_mark_log()
	(hud.get_node("SoloSetup") as SoloSetup).control("open").pressed.emit()
	check(m.is_active() and m.is_solo(), "Open table starts a solo frame: " + m.refusal())
	var started := _logged("solo.started")
	check(started.size() == 1 and started[0]["start"] == "open" and (m.engine.exhibitions() as PackedStringArray).has(
			str(started[0].get("table", ""))), "from one of the open tables: %s" % [started])
	check(not m.placing() and m.frame().get("cue_in_hand") == false, "the cue ball where it lies")
	check_eq(board.texts().get("on"), "Red", "red on")
	check((m.balls.size() == 22), "every ball on the table")

	# A table that gives a red, then a colour to pot and one to miss.
	var found := _red_then(main, false, func(colour: String) -> Dictionary:
		var pre := m.frame()
		var pot := _find(m, [_place(m, colour)], colour, func(post: Dictionary) -> bool:
			return _score(post) == _score(pre) + int(VALUES[colour]) and _fouls(post) == _fouls(pre))
		return pot)
	if found.is_empty():
		main.free()
		return
	var colour: String = found["colour"]
	check_eq([board.texts()["points"], board.texts()["break"], board.texts()["on"]], [1, 1, "Colour"],
			"the red on the scoreboard, a colour on")
	var cameras := _logged("shot.camera")
	check(not cameras.is_empty() and cameras.back().has("sequence"), "the shot cycle's camera: %s" % [cameras])
	var results := _logged("shot.result")
	check(not results.is_empty() and results.back().has("next_ball") and int(results.back()["points"]) == 1
			and int(results.back()["break"]) == 1, "shot.result with the referee's points and the next ball: %s" % [results])
	_check_rewind(main, true, false, true, "after a stroke")
	check_eq(m.frame().get("on"), {"kind": "any_colour"}, "a colour of his choice")
	check_eq(m.strike_blocked(), "nominate" if m.nominated().is_empty() else "", "to be named before the stroke")
	if not m.nominated().is_empty():
		check(m.nominate_none("harness") and m.strike_blocked() == "nominate" and not main._may_strike("stroke"),
				"with none named the stroke may not be played")
	var red := _place(m, "red")
	check(main._may_play(_place(m, colour)) and not main._may_play(red), "a colour may be played, a red may not: the guides go red on it")

	# Naming it by the aim, as a player does: the ring goes round it.
	var at := _xy(m, _place(m, colour))
	main.setup.set_aim((at - _xy(m, m.cue_ball)).angle())
	var first := Nomination.first_on_line(m.balls, m.cue_ball, main.setup.aim_rad, float(OfsTable.dimensions()["ball_radius"]))
	if first == _place(m, colour):
		check_eq(m.nominated(), colour, "the aim names the colour")
		check(ring.is_marking(), "with its ring")
	var value := int(VALUES[colour])
	check(main.harness_solo_shot(found["strike"], colour, null).has("shot_id"), "the colour is played")
	check(not ring.is_marking(), "the ring is off while it plays")
	main.skip_shot()
	await _until_stopped(main)
	check_eq([board.texts()["points"], board.texts()["break"], board.texts()["highest_break"], board.texts()["on"]],
			[1 + value, 1 + value, 1 + value, "Red"], "the colour counts and the break goes on")
	check(_place(m, colour) >= 0, colour + " is re-spotted")
	check_eq(m.nominated(), "", "the nomination lasted one stroke")
	check(_logged("match.nominated").any(func(line: Dictionary) -> bool: return line["ball"] == colour), "match.nominated logged")

	# A miss: a red struck that goes nowhere.
	var pre := m.frame()
	var reds: Array[int] = []
	for place in m.balls.size():
		if m.balls[place]["ball"] == "red":
			reds.append(place)
	var miss := _find(m, reds, "", func(post: Dictionary) -> bool:
		return _score(post) == _score(pre) and _fouls(post) == _fouls(pre) and not post["cue_in_hand"])
	check(not miss.is_empty(), "a red struck and not potted")
	if not miss.is_empty():
		_mark_log()
		main.harness_solo_shot(miss, "", null)
		main.skip_shot()
		await _until_stopped(main)
		check_eq([board.texts()["points"], board.texts()["break"], board.texts()["highest_break"], board.texts()["on"]],
				[1 + value, 0, 1 + value, "Red"], "a miss: the break is over, the points and the highest break kept")
		check_eq((hud.get_node("RefereeLine") as RefereeLine).text(), "", "and nothing is called")
		check(m.person_to_play() and m.frame().get("pending") == "none", "he plays on")
	_check_alone(main, "an open table")
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_a_foul_and_an_in_off_are_called_and_the_cue_ball_is_placed() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var referee: RefereeLine = hud.get_node("RefereeLine")
	var placer: CuePlacer = hud.get_node("CuePlacer")
	check(main.harness_start_solo("rack", "", 11, true).get("solo") == true, "starts")
	check(m.place_cue(IN_THE_D), "the cue ball in the D")
	var pre := m.frame()
	var aims: Array[float] = []
	for pocket in _pockets():
		for offset: float in [0.0, -0.01, 0.01, -0.02, 0.02]:
			aims.append((pocket - IN_THE_D).angle() + offset)
	var in_off := _find_aims(m, aims, "", func(post: Dictionary) -> bool:
		return post["cue_in_hand"] == true and _fouls(post) == _fouls(pre) + 1)
	check(not in_off.is_empty(), "an in-off from the D")
	if in_off.is_empty():
		main.free()
		return
	_mark_log()
	check(main.harness_solo_shot(in_off, "", IN_THE_D).has("shot_id"), "played")
	check(referee.text().begins_with("FOUL"), "the referee calls the foul: \"%s\"" % referee.text())
	var calls := _logged("match.call")
	check(calls.size() == 1 and (calls[0]["calls"] as Array).has("foul"), "match.call: %s" % [calls])
	check_eq([board.texts()["points"], board.texts()["break"]], [0, 0], "its points go to nobody")
	check(m.placing() and placer.is_placing(), "the cue ball is his to place")
	check(placer.covered_rect().has_area(), "the placer is up")
	_check_shown(main, [], "while it is placed")
	check(not (hud.get_node("ChoiceStrip") as ChoiceStrip).is_offering(), "no choice is offered")
	_check_rewind(main, true, false, true, "with the cue ball in hand")

	placer.drop(IN_THE_D)
	placer.button("confirm").pressed.emit()
	check(not m.placing() and placer.button("move") != null, "placed, with Move to change it")
	pre = m.frame()
	var nothing := _miss_everything(m)
	check(not nothing.is_empty(), "a stroke that hits nothing")
	if nothing.is_empty():
		main.free()
		return
	_mark_log()
	main.harness_solo_shot(nothing, "", null)
	check(referee.text().begins_with("FOUL"), "a second foul is called: \"%s\"" % referee.text())
	check_eq(board.texts()["points"], 0, "and again nobody scores")
	check_eq(_fouls(m.frame()), 2, "both counted against him")
	check(not m.placing() and not placer.covered_rect().has_area(), "the cue ball stays where it stopped")
	check(m.person_to_play(), "he plays on")
	_check_alone(main, "after fouls")
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_retake_after_a_foul_puts_back_the_frame_and_the_controls() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var referee: RefereeLine = hud.get_node("RefereeLine")
	var bar: FreeTableBar = hud.get_node("FreeTableBar")
	var rig: CameraRig = main.get_node("CameraRig")
	var setup: ShotSetup = main.setup
	var found := _red_then(main, true, func(_colour: String) -> Dictionary:
		return _miss_everything(m, -0.3))
	if found.is_empty():
		main.free()
		return
	var frame := m.frame()
	var state := m.match_state()
	var balls := m.balls.duplicate(true)
	var foul: Dictionary = found["strike"]
	check(main.harness_solo_shot(foul, found["colour"], null).has("shot_id"), "a foul with a colour named")
	check(referee.text().begins_with("FOUL"), "called: \"%s\"" % referee.text())
	check_eq([board.texts()["points"], board.texts()["break"], board.texts()["on"]], [1, 0, "Red"],
			"the red's point kept, the break gone, a red on")
	check_eq(_fouls(m.frame()), 1, "a foul against him")
	_check_rewind(main, true, false, true, "after the foul")
	setup.set_aim(foul["aim_rad"] + 1.0)
	setup.set_tip(0.2, 0.1)
	_mark_log()
	bar.button("retake").pressed.emit()
	check_eq(m.match_state(), state, "the whole frame as it was")
	check_eq(m.frame(), frame, "the frame view too")
	check_eq([board.texts()["points"], board.texts()["break"], board.texts()["on"]], [1, 1, "Colour"],
			"score, break and ball on are back on the scoreboard")
	check_eq(m.balls, balls, "the balls")
	check(_same(main.harness_state()["balls"], balls), "and on the table")
	check(is_equal_approx(setup.aim_rad, wrapf(float(foul["aim_rad"]), -PI, PI)) or is_equal_approx(setup.aim_rad, float(foul["aim_rad"])),
			"the aim as he struck it: %f, struck %f" % [setup.aim_rad, foul["aim_rad"]])
	check_eq([setup.tip_x, setup.tip_y, setup.elevation_rad, setup.speed_m_s], [float(foul["tip_x"]), float(foul["tip_y"]),
			float(foul["elevation_rad"]), float(foul["speed_m_s"])], "tip, elevation and pace as he struck it")
	check_eq(setup.strike_mode, String(Settings.get_value("strike_mode")), "the strike mode stays the setting's")
	check_eq(referee.text(), "", "the call is gone with the stroke")
	# Named again, and only as the aim names one: the stroke's own declaration went with it.
	var on_line := Nomination.first_on_line(m.balls, m.cue_ball, setup.aim_rad, float(OfsTable.dimensions()["ball_radius"]))
	var named := Nomination.tapped(m.balls, on_line, m.nominations())
	check_eq(m.nominated(), named, "the colour is to be named again")
	check_eq(m.strike_blocked(), "nominate" if named.is_empty() else "", "before the stroke")
	_check_rewind(main, true, true, true, "after the retake")
	check(not rig.is_held() and rig.view_name() == "aim", "the camera stays behind the cue ball: no swoop")
	check_eq(_logged("solo.rewind"), [{"match_id": m.match_id(), "kind": "retake", "from_stroke": 2.0, "to_stroke": 1.0}],
			"solo.rewind")
	bar.button("redo").pressed.emit()
	check_eq([board.texts()["points"], board.texts()["break"], board.texts()["on"]], [1, 0, "Red"], "redo: the foul again")
	_check_rewind(main, true, false, true, "after the redo")
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_a_retake_with_the_cue_ball_in_hand_places_it_again_and_keeps_the_aim() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var placer: CuePlacer = hud.get_node("CuePlacer")
	var bar: FreeTableBar = hud.get_node("FreeTableBar")
	var setup: ShotSetup = main.setup
	check(main.harness_start_solo("rack", "", 5, true).get("solo") == true, "starts")
	check(m.place_cue(IN_THE_D), "the cue ball in the D")
	var nothing := _miss_everything(m, 0.2)
	check(not nothing.is_empty(), "a stroke that hits nothing")
	if nothing.is_empty():
		main.free()
		return
	check(main.harness_solo_shot(nothing, "", IN_THE_D).has("shot_id"), "struck from the D")
	check(not m.placing(), "the cue ball is in play")
	bar.button("retake").pressed.emit()
	check(m.placing() and placer.is_placing(), "retaken: the cue ball is in hand again")
	check(_xy(m, m.cue_ball).distance_to(IN_THE_D) < 1e-9, "where he had placed it: %s" % _xy(m, m.cue_ball))
	check_eq([setup.tip_y, setup.speed_m_s], [float(nothing["tip_y"]), float(nothing["speed_m_s"])], "his cue as it was")
	placer.button("confirm").pressed.emit()
	check(is_equal_approx(setup.aim_rad, float(nothing["aim_rad"])), "confirmed where it lay, the aim is the retaken one: %f, %f"
			% [setup.aim_rad, nothing["aim_rad"]])
	check_eq(m.strike_blocked(), "", "and he may strike")
	check_eq(_logged("app.error"), [], "with no error")
	main.free()


func test_undo_twice_redo_once_and_a_new_stroke_drops_the_redo() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var bar: FreeTableBar = hud.get_node("FreeTableBar")
	var board: Scoreboard = hud.get_node("Scoreboard")
	check(main.harness_start_solo("open", "", 5, true).get("solo") == true, "starts")
	var states: Array[Dictionary] = [m.match_state()]
	var strikes: Array[Dictionary] = []
	for n in 3:
		var soft := _miss_everything(m, -0.1 * (n + 1))
		check(not soft.is_empty(), "stroke %d" % (n + 1))
		if soft.is_empty():
			main.free()
			return
		strikes.append(soft)
		main.harness_solo_shot(soft, "", null)
		states.append(m.match_state())
	check_eq(m.frame().get("strokes"), 3, "three strokes")
	_check_rewind(main, true, false, true, "after three strokes")
	_mark_log()
	bar.button("undo").pressed.emit()
	bar.button("undo").pressed.emit()
	check_eq(m.frame().get("strokes"), 1, "undo twice: one stroke played")
	check_eq(_frame_of(m.match_state()), _frame_of(states[1]), "the frame the first stroke left")
	check(is_equal_approx(main.setup.tip_y, float(strikes[1]["tip_y"])), "the cue as the second stroke was struck")
	_check_rewind(main, true, true, true, "after two undos")
	bar.button("redo").pressed.emit()
	check_eq(m.frame().get("strokes"), 2, "redo once: two")
	check(is_equal_approx(main.setup.tip_y, float(strikes[2]["tip_y"])), "the cue as the third was struck")
	_check_rewind(main, true, true, true, "after the redo")
	check_eq(board.texts()["points"], 0, "the scoreboard follows")
	var rewinds: Array = _logged("solo.rewind").map(func(line: Dictionary) -> Array:
		return [line["kind"], int(line["from_stroke"]), int(line["to_stroke"])])
	check_eq(rewinds, [["undo", 3, 2], ["undo", 2, 1], ["redo", 1, 2]], "solo.rewind for each")

	# The keys do as the buttons do, as on the free table.
	main._unhandled_input(_action("undo"))
	check_eq(m.frame().get("strokes"), 1, "Ctrl+Z undoes")
	main._unhandled_input(_action("redo"))
	check_eq(m.frame().get("strokes"), 2, "Ctrl+Y redoes")

	var other := _miss_everything(m, 0.25)
	main.harness_solo_shot(other, "", null)
	check_eq(m.frame().get("strokes"), 3, "a new stroke from there")
	_check_rewind(main, true, false, true, "the redo is gone")
	for n in 3:
		bar.button("undo").pressed.emit()
	check_eq(m.frame().get("strokes"), 0, "back to the start")
	_check_rewind(main, false, true, false, "at the start only Redo")
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_restart_and_quit_from_the_pause_menu() -> void:
	var main: MainScript = await _spawn()
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var pause: PauseMenu = hud.get_node("PauseMenu")
	var referee: RefereeLine = hud.get_node("RefereeLine")
	check(main.harness_start_solo("open", "", 9, true).get("solo") == true, "starts")
	var table := str(m.solo_state()["table"])
	var balls := m.balls.duplicate(true)
	var first := m.match_id()
	main.harness_solo_shot(_miss_everything(m), "", null)
	check(referee.text().begins_with("FOUL"), "a foul on the line")
	main.setup.set_tip(0.2, -0.2)
	_mark_log()
	board.pause_button().pressed.emit()
	check(pause.visible and pause.is_solo(), "the pause menu in its solo form")
	check_eq(main.harness_state()["screen"], "pause", "its screen")
	for id: String in ["resume", "restart", "settings", "quit"]:
		check(pause.button(id).is_visible_in_tree(), "it has %s" % id)
	for id: String in ["concede_frame", "concede_match", "claim_frame"]:
		check(not pause.button(id).is_visible_in_tree(), "and no %s" % id)
	pause.button("restart").pressed.emit()
	check_eq(pause.confirming(), "restart", "Restart asks first")
	check_eq(m.match_id(), first, "nothing yet")
	pause.button("confirm").pressed.emit()
	check(not pause.visible and main.harness_state()["screen"] == "match", "restarted: back on the frame's screen")
	check(m.is_active() and m.is_solo() and m.match_id() != first, "a new frame")
	check_eq([m.solo_state()["table"], m.frame().get("strokes")], [table, 0], "the same table, no stroke played")
	check_eq(m.balls, balls, "as it was set")
	check(_same(main.harness_state()["balls"], balls), "and on the table")
	check_eq([board.texts()["points"], board.texts()["break"]], [0, 0], "the scoreboard starts again")
	check_eq(referee.text(), "", "nothing on the referee's line")
	check_eq([main.setup.tip_x, main.setup.tip_y], [0.0, 0.0], "centre ball")
	_check_rewind(main, false, false, false, "a new history")
	var solo_lines: Array = _lines().filter(func(line: Dictionary) -> bool: return str(line["event"]).begins_with("solo.")).map(
			func(line: Dictionary) -> Array: return [line["event"], line["data"].get("why", "")])
	check_eq(solo_lines, [["solo.ended", "restart"], ["solo.started", ""]], "ended by restart, not quit, then started")
	check(m.process_mode != Node.PROCESS_MODE_DISABLED, "and nothing is held")

	board.pause_button().pressed.emit()
	pause.button("resume").pressed.emit()
	check(not pause.visible and main.harness_state()["screen"] == "match", "Resume")
	main.harness_solo_shot(_miss_everything(m), "", null)
	var id := m.match_id()
	_mark_log()
	board.pause_button().pressed.emit()
	pause.button("quit").pressed.emit()
	check_eq(pause.confirming(), "quit", "Quit asks first")
	pause.button("confirm").pressed.emit()
	check(not m.is_active() and not m.is_solo(), "the frame is left")
	check((hud.get_node("PracticeMenu") as Control).visible and not (hud.get_node("HomeScreen") as Control).visible,
			"for the Practice menu")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "practice"], "mode and screen")
	check(not board.visible and not (hud.get_node("FreeTableBar") as Control).visible, "its scoreboard and buttons gone")
	var ended := _logged("solo.ended")
	check(ended.size() == 1 and ended[0]["why"] == "quit" and ended[0]["match_id"] == id, "solo.ended by quit: %s" % [ended])
	check_eq(_logged("app.error"), [], "with no error")
	_check_no_opponent(main)
	main.free()


func test_the_frame_ends_at_the_black_with_its_summary_then_again_and_back() -> void:
	var main: MainScript = await _spawn()
	Settings.set_value("aim_next_ball", false)
	var hud := main.get_node("Hud")
	var m: MatchController = main.get_node("Match")
	var summary: SoloSummary = hud.get_node("SoloSummary")
	var board: Scoreboard = hud.get_node("Scoreboard")
	var bar: FreeTableBar = hud.get_node("FreeTableBar")
	check(main.harness_start_solo("open", "", 5, true).get("solo") == true, "starts")
	var table := str(m.solo_state()["table"])
	_mark_log()
	if not _play_out(main):
		main.free()
		return
	var frame := m.frame()
	check_eq([frame.get("over"), frame.get("end_reason")], [true, "black"], "over at the black")
	var figures: Dictionary = m.solo_state()["summary"]
	check(summary.visible, "the summary shows")
	check_eq(main.harness_state()["screen"], "solo_summary", "its screen")
	check_eq(summary.texts(), {"points": figures["points"], "highest_break": figures["highest_break"],
			"pots": "%d of %d" % [figures["pots"], figures["pot_attempts"]], "strokes": figures["strokes"]}, "with the frame's figures")
	check(int(figures["points"]) >= 27, "the colours at least: %s" % [figures])
	check(not board.visible and not bar.visible, "the scoreboard and the rewind buttons are off under it")
	check((main.get_node("CameraRig") as CameraRig).is_held(), "over the whole table")
	check_eq(main.harness_match_waiting(), {"waiting": "solo_summary", "person": true}, "the harness sees it")
	check(not str(main.harness_solo_rewind("undo").get("error", "")).is_empty(), "no rewind after the end")
	var ended := _logged("solo.ended")
	check(ended.size() == 1 and ended[0]["why"] == "black", "solo.ended at the black: %s" % [ended])
	_check_alone(main, "at the end")

	_mark_log()
	summary.control("again").pressed.emit()
	check(not summary.visible and m.is_active() and m.is_solo(), "Again: a new frame")
	check_eq([m.solo_state()["table"], m.frame().get("strokes")], [table, 0], "the same table from its start")
	check_eq(main.harness_state()["screen"], "match", "on the frame's screen")
	check(board.visible and bar.visible and not (main.get_node("CameraRig") as CameraRig).is_held(), "its scoreboard and buttons back")
	check_eq(board.texts()["points"], 0, "from nothing")
	check_eq(_logged("solo.ended").size(), 0, "a frame already ended is not ended again")
	check_eq(_logged("solo.started").size(), 1, "and a new one is started")

	if not _play_out(main):
		main.free()
		return
	_mark_log()
	summary.control("back").pressed.emit()
	check(not summary.visible and not m.is_solo(), "Back leaves the frame")
	check((hud.get_node("PracticeMenu") as Control).visible, "for the Practice menu")
	check_eq([main.harness_state()["mode"], main.harness_state()["screen"]], ["home", "practice"], "mode and screen")
	check_eq(_logged("solo.ended").size(), 0, "with nothing more to log")
	check_eq(_logged("app.error"), [], "and no error")
	var driver := m.get_node("OpponentDriver") as OpponentDriver
	check(driver.last_call.is_empty() and not driver.is_waiting(), "the game never asked for an opponent's stroke")
	main.free()


func test_the_harness_drives_a_solo_frame() -> void:
	var main: MainScript = await _spawn()
	var m: MatchController = main.get_node("Match")
	var harness: Node = HarnessScript.new()
	harness.scene_provider = func() -> Node: return main
	tree.root.add_child(harness)
	_mark_log()

	var r: Dictionary = await harness.run_command("solo_state", {})
	check(r["ok"] and r["result"] == {"solo": false, "screen": "home"}, "solo_state with none on: %s" % r)
	r = await harness.run_command("solo_shot", _strike(0.0, 1.0))
	check(not r["ok"] and str(r["error"]).contains("no solo frame"), "no stroke with none on: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "undo"})
	check(not r["ok"] and str(r["error"]).contains("no solo frame"), "nor a rewind: %s" % r)
	r = await harness.run_command("practice_row", {"row": "solo"})
	check(r["ok"] and r["result"]["screen"] == "solo_setup" and r["result"]["solo"]["solo"] == false,
			"practice_row opens the start choice: %s" % r)
	r = await harness.run_command("practice_row", {"row": "solo", "start": "triangle"})
	check(not r["ok"] and str(r["error"]).contains("triangle"), "an unknown start: %s" % r)
	r = await harness.run_command("practice_row", {"row": "solo", "start": "open"})
	check(r["ok"] and r["result"]["screen"] == "match" and r["result"]["solo"]["solo"] == true
			and r["result"]["solo"]["start"] == "open", "and with a start, the frame: %s" % [r.get("error")])
	check(_logged("practice.opened").size() == 2, "each a row chosen")

	r = await harness.run_command("start_solo", {"start": "sideways"})
	check(not r["ok"] and str(r["error"]).contains("sideways"), "start_solo: an unknown start: %s" % r)
	r = await harness.run_command("start_solo", {"start": "open", "layout": "nowhere"})
	check(not r["ok"] and str(r["error"]).contains("nowhere") and m.is_solo(), "an unknown table, the frame on kept: %s" % r)
	var names: PackedStringArray = m.engine.exhibitions()
	r = await harness.run_command("start_solo", {"start": "open", "layout": names[2], "seed": 3, "fast": true})
	check(r["ok"] and r["result"]["table"] == names[2] and r["result"]["screen"] == "match", "start_solo: %s" % [r.get("error")])
	r = await harness.run_command("solo_state", {})
	check(r["ok"], "solo_state: %s" % [r.get("error")])
	if r["ok"]:
		var state: Dictionary = r["result"]
		for key: String in ["solo", "start", "table", "index", "size", "can_retake", "can_undo", "can_redo", "ended", "summary",
				"screen", "match_id", "frame", "waiting", "blocked", "placing", "nominated", "nominations", "playing", "scoreboard",
				"referee", "buttons", "placer", "ring", "controls_shown", "shown_summary"]:
			check(state.has(key), "solo_state has %s" % key)
		check_eq([state["index"], state["size"], state["waiting"], state["blocked"]], [0, 1, "shot", ""], "at its start")
		check_eq(state["buttons"], {"retake": false, "undo": false, "redo": false}, "nothing to rewind")
		check_eq(state["scoreboard"].get("name"), "Solo", "the scoreboard's words")
		var sent: Variant = JSON.parse_string(JSON.stringify(state, "", true, true))
		check(sent is Dictionary and sent["frame"] is Dictionary, "it goes over the channel as JSON")

	r = await harness.run_command("solo_shot", {"aim_rad": 0.0})
	check(not r["ok"] and str(r["error"]).contains("tip_x"), "a whole strike is needed: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "retake"})
	check(not r["ok"] and str(r["error"]).contains("not on offer"), "nothing to retake yet: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "sideways"})
	check(not r["ok"] and str(r["error"]).contains("sideways"), "an unknown rewind: %s" % r)
	var soft := _miss_everything(m)
	r = await harness.run_command("solo_shot", soft)
	check(r["ok"] and not str(r["result"].get("shot_id", "")).is_empty(), "solo_shot: %s" % r)
	r = await harness.run_command("wait_idle", {"timeout_s": 5})
	r = await harness.run_command("solo_state", {})
	check(r["ok"] and r["result"]["index"] == 1 and str(r["result"]["referee"]).begins_with("FOUL")
			and r["result"]["buttons"] == {"retake": true, "undo": true, "redo": false}, "the stroke is judged and shown: %s" % [r.get("error")])
	r = await harness.run_command("match_state", {})
	check(r["ok"] and r["result"]["waiting"] == "shot" and r["result"]["frame"].get("solo") == true, "match_state reads it too")
	r = await harness.run_command("match_wait", {"timeout_s": 5})
	check(r["ok"] and r["result"]["waiting"] == "shot", "and match_wait: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "retake"})
	check(r["ok"] and r["result"]["index"] == 0 and r["result"]["buttons"]["redo"] == true and r["result"]["referee"] == "",
			"solo_rewind retake: %s" % [r.get("error")])
	r = await harness.run_command("solo_rewind", {"kind": "redo"})
	check(r["ok"] and r["result"]["index"] == 1, "redo: %s" % [r.get("error")])
	r = await harness.run_command("solo_rewind", {"kind": "undo"})
	check(r["ok"] and r["result"]["index"] == 0, "undo: %s" % [r.get("error")])
	r = await harness.run_command("solo_rewind", {"kind": "restart"})
	check(not r["ok"] and str(r["error"]).contains("pause menu"), "Restart is in the pause menu: %s" % r)
	var id := m.match_id()
	r = await harness.run_command("match_pause", {"on": true})
	check(r["ok"] and r["result"]["on"] == true, "match_pause opens it: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "undo"})
	check(not r["ok"] and str(r["error"]).contains("not on offer"), "no rewind under the menu: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "restart"})
	check(r["ok"] and r["result"]["screen"] == "match" and r["result"]["match_id"] != id and r["result"]["table"] == names[2],
			"restart from the pause menu: %s" % [r.get("error")])

	# In hand: the cue ball placed by solo_shot's cue.
	r = await harness.run_command("start_solo", {"start": "rack", "seed": 4, "fast": true})
	check(r["ok"] and r["result"]["placing"] == true and r["result"]["placer"] == true, "a rack: the cue ball in hand: %s" % [r.get("error")])
	var spot: Dictionary = m.balls[m.cue_ball]
	var break_off := _strike(0.0, 0.2)
	break_off["cue"] = [IN_THE_D.x, IN_THE_D.y]
	r = await harness.run_command("solo_shot", break_off)
	check(r["ok"], "solo_shot with cue: %s" % r)
	r = await harness.run_command("solo_rewind", {"kind": "undo"})
	check(r["ok"] and r["result"]["placing"] == true and _xy(m, m.cue_ball).distance_to(IN_THE_D) < 1e-9
			and _xy(m, m.cue_ball).distance_to(Vector2(float(spot["x"]), float(spot["y"]))) > 0.01,
			"it was struck from where it was placed: %s" % [r.get("error")])
	r = await harness.run_command("dump_state", {})
	check(r["ok"] and r["result"]["solo"]["solo"] == true and r["result"]["mode"] == "match", "dump_state has the solo frame")
	r = await harness.run_command("open_practice", {})
	check(r["ok"] and r["result"]["screen"] == "practice" and not m.is_solo(), "open_practice leaves it: %s" % r)
	r = await harness.run_command("match_continue", {})
	check(not r["ok"], "no summary to leave")
	var commands := {}
	for line: Dictionary in _logged("harness.command"):
		commands[line["command"]] = true
		check(JSON.stringify(line).length() < 4000, "%s is logged in short" % line["command"])
	for command: String in ["start_solo", "solo_shot", "solo_rewind", "solo_state", "practice_row"]:
		check(commands.has(command), "%s is logged" % command)
		check(HarnessScript.COMMANDS.has(command), "%s is a known command" % command)
	check_eq(_logged("app.error").filter(func(line: Dictionary) -> bool:
		return not str(line["message"]).contains("nowhere")), [], "no error but the unknown table's")
	_check_no_opponent(main)
	harness.free()
	main.free()


func test_the_harness_leaves_the_summary_by_match_continue() -> void:
	var main: MainScript = await _spawn()
	Settings.set_value("aim_next_ball", false)
	var m: MatchController = main.get_node("Match")
	var harness: Node = HarnessScript.new()
	harness.scene_provider = func() -> Node: return main
	tree.root.add_child(harness)
	check(main.harness_start_solo("open", "", 6, true).get("solo") == true, "starts")
	if not _play_out(main):
		harness.free()
		main.free()
		return
	var r: Dictionary = await harness.run_command("match_wait", {"timeout_s": 5})
	check(r["ok"] and r["result"]["waiting"] == "solo_summary", "match_wait at the summary: %s" % r)
	r = await harness.run_command("solo_state", {})
	check(r["ok"] and r["result"]["ended"] == "black" and r["result"]["screen"] == "solo_summary"
			and r["result"]["shown_summary"].get("points") == r["result"]["summary"].get("points"), "solo_state at the end: %s" % [r.get("error")])
	var id := m.match_id()
	r = await harness.run_command("solo_rewind", {"kind": "restart"})
	check(r["ok"] and r["result"]["match_id"] != id and r["result"]["screen"] == "match", "restart is the summary's Again: %s" % [r.get("error")])
	if _play_out(main):
		r = await harness.run_command("match_continue", {})
		check(r["ok"] and r["result"] == {"screen": "practice"} and not m.is_solo(), "match_continue is its Back: %s" % r)
	harness.free()
	main.free()


## The scene at Home.
func _spawn() -> MainScript:
	for key: String in Settings.DEFAULTS:
		Settings.set_value(key, Settings.DEFAULTS[key])
	var main := load("res://scenes/main.tscn").instantiate() as MainScript
	tree.root.add_child(main)
	await tree.process_frame
	_mark_log()
	return main


## Home, Practice, Solo frame.
func _open_start_choice(main: MainScript) -> void:
	var hud := main.get_node("Hud")
	(hud.get_node("HomeScreen") as HomeScreen).button("practice").pressed.emit()
	(hud.get_node("PracticeMenu") as PracticeMenu).control("solo").pressed.emit()


## Starts open tables until one gives a red to pot and then, with a colour named, a stroke `search`
## finds (search(colour) -> a strike); the red is played, skipped at once when `fast`. {colour,
## strike}, or {} after a failed check.
func _red_then(main: MainScript, fast: bool, search: Callable) -> Dictionary:
	var m: MatchController = main.get_node("Match")
	var names: PackedStringArray = m.engine.exhibitions() if m.ensure_engine() else PackedStringArray()
	for i in mini(TABLES_TRIED, names.size()):
		check(main.harness_start_solo("open", names[i], i, fast).get("solo") == true, "starts " + names[i])
		var pre := m.frame()
		var reds: Array[int] = []
		for place in m.balls.size():
			if m.balls[place]["ball"] == "red":
				reds.append(place)
		var red := _find(m, reds, "", func(post: Dictionary) -> bool:
			return _score(post) == 1 and _fouls(post) == _fouls(pre) and not post["cue_in_hand"])
		if red.is_empty():
			continue
		_mark_log()
		check(main.harness_solo_shot(red, "", null).has("shot_id"), "the red is played")
		main.skip_shot()
		check(not main.is_playing(), "and judged at once when skipped")
		for colour in m.nominations():
			var strike: Dictionary = search.call(colour)
			if not strike.is_empty():
				return {"colour": colour, "strike": strike}
	check(false, "none of %d open tables gave the strokes wanted" % TABLES_TRIED)
	return {}


## The cue ball at each ball listed, straight and into each pocket, at a few paces: the first
## predicted stroke whose frame after, as judge_preview gives it, `wanted` takes; {} when none.
func _find(m: MatchController, targets: Array[int], nominated: String, wanted: Callable) -> Dictionary:
	var from := _xy(m, m.cue_ball)
	var r := float(OfsTable.dimensions()["ball_radius"])
	var aims: Array[float] = []
	for place in targets:
		if place < 0:
			continue
		var at := _xy(m, place)
		aims.append((at - from).angle())
		for pocket in _pockets():
			aims.append((at - (pocket - at).normalized() * 2.0 * r - from).angle())
	return _find_aims(m, aims, nominated, wanted)


func _find_aims(m: MatchController, aims: Array[float], nominated: String, wanted: Callable,
		speeds: Array[float] = SPEEDS, tip_y: float = 0.0) -> Dictionary:
	for aim in aims:
		for speed in speeds:
			var strike := _strike(aim, speed, tip_y)
			var record: Variant = Physics.predict(m.balls, m.cue_ball, strike)
			if not record is OfsShotRecord:
				continue
			var preview: Dictionary = m.engine.judge_preview(record, {"nominated": nominated})
			if preview.get("ok") == true and wanted.call(preview["frame"]):
				return strike
	return {}


## A touch of the cue ball that reaches no ball and no pocket: a foul.
func _miss_everything(m: MatchController, tip_y: float = 0.0) -> Dictionary:
	var pre := m.frame()
	var aims: Array[float] = []
	for i in 24:
		aims.append(wrapf(TAU * i / 24.0, -PI, PI))
	return _find_aims(m, aims, m.nominated(), func(post: Dictionary) -> bool:
		return _fouls(post) == _fouls(pre) + 1 and not post["cue_in_hand"], SOFT, tip_y)


## Plays the frame on the table to its end with strokes the stand-in chooses, as the harness's
## autoplay would choose a match's; false after a failed check.
func _play_out(main: MainScript) -> bool:
	var m: MatchController = main.get_node("Match")
	var strokes := 0
	while m.is_active() and strokes < 400:
		strokes += 1
		_shots += 1
		var shot: Dictionary = m.engine.standin_shot(_shots, {"shot_id": "solo-main-%d" % _shots})
		if not bool(shot.get("ok", false)) or shot.has("decision"):
			check(false, "the stand-in gives a stroke: %s" % [shot])
			return false
		var cue: Variant = null
		if bool(shot.get("places_cue", false)):
			cue = Vector2(float(shot["cue"][0]), float(shot["cue"][1]))
		var played := main.harness_solo_shot(shot["strike"], str(shot.get("nominated", "")), cue)
		if not played.has("shot_id"):
			check(false, "stroke %d is played: %s" % [strokes, played])
			return false
	check(not m.is_active(), "the frame ended within 400 strokes")
	return not m.is_active()


## The rewind buttons: which can be pressed (Redo shows only when it can).
func _check_rewind(main: MainScript, undo: bool, redo: bool, retake: bool, when: String) -> void:
	var bar: FreeTableBar = main.get_node("Hud/FreeTableBar")
	check(bar.visible, "%s: the rewind buttons show" % when)
	check_eq([not bar.button("undo").disabled, bar.button("redo").visible and not bar.button("redo").disabled,
			not bar.button("retake").disabled], [undo, redo, retake], "%s: undo, redo, retake" % when)
	check_eq(main.harness_solo_state()["buttons"], {"retake": retake, "undo": undo, "redo": redo}, "%s: as the harness reads them" % when)


## Which stroke controls show (the rest hidden).
func _check_shown(main: MainScript, shown: Array, when: String) -> void:
	for control_name: String in STROKE_CONTROLS:
		check_eq((main.get_node("Hud/" + control_name) as Control).visible, shown.has(control_name),
				"%s: %s shown" % [when, control_name])


## No opponent's cue, choice or view button.
func _check_alone(main: MainScript, when: String) -> void:
	var hud := main.get_node("Hud")
	check(not (hud.get_node("WatchButton") as Control).visible, "%s: no view button" % when)
	check(not (hud.get_node("ChoiceStrip") as ChoiceStrip).is_offering(), "%s: no choice strip" % when)
	check(not (main.get_node("OpponentShow") as OpponentShow).is_showing() and not main._lining_up, "%s: no opponent's cue" % when)
	check(not (hud.get_node("ShotStrip") as Control).visible, "%s: no stroke strip" % when)


## The opponent was never asked to think or act.
func _check_no_opponent(main: MainScript) -> void:
	var driver := main.get_node("Match/OpponentDriver") as OpponentDriver
	check(driver.last_call.is_empty() and not driver.is_waiting(), "the opponent driver was never asked: " + driver.last_call)
	for event: String in ["opponent.think", "opponent.decision"]:
		check_eq(_logged(event).size(), 0, "no " + event)


## Nothing asks for frames: no node of the screen processes and Perf has nothing active.
func _check_still(main: MainScript, when: String) -> void:
	check(not main.is_processing(), "%s: the scene does not process" % when)
	for node_name: String in ["Match/OpponentDriver", "OpponentShow", "FilmedShots"]:
		check(not main.get_node(node_name).is_processing(), "%s: %s does not process" % [when, node_name])
	check(not (main.get_node("ShotPlayer") as ShotPlayer).is_playing(), "%s: no shot plays" % when)
	var active: Array = (Perf.get("_active") as Dictionary).keys()
	# The table's reflections are captured over the scene's first frames, and the camera may still
	# be on its way down from the menu's view.
	active.erase(&"reflection_capture")
	active.erase(&"camera")
	check_eq(active, [], "%s: nothing keeps the game drawing" % when)


func _frame_of(match_state: Dictionary) -> Dictionary:
	return match_state.get("frame", {})


func _score(frame: Dictionary) -> int:
	return int((frame.get("scores", [0, 0]) as Array)[0])


func _fouls(frame: Dictionary) -> int:
	return int((frame["stats"][0] as Dictionary).get("fouls", 0))


## Where `ball` is in the match's list; -1 when it is not on the table.
func _place(m: MatchController, ball: String) -> int:
	for place in m.balls.size():
		if m.balls[place]["ball"] == ball:
			return place
	return -1


func _xy(m: MatchController, place: int) -> Vector2:
	return Vector2(float(m.balls[place]["x"]), float(m.balls[place]["y"]))


func _pockets() -> Array[Vector2]:
	var out: Array[Vector2] = []
	for pocket: Dictionary in Physics.table_shape().get("pockets", []):
		var at: Array = pocket["drop_centre"]
		out.append(Vector2(float(at[0]), float(at[1])))
	return out


func _strike(aim: float, speed: float, tip_y: float = 0.0) -> Dictionary:
	return {"aim_rad": aim, "tip_x": 0.0, "tip_y": tip_y, "elevation_rad": 0.0, "speed_m_s": speed}


func _action(action: String) -> InputEventAction:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = true
	return event


func _same(a: Array, b: Array) -> bool:
	if a.size() != b.size():
		return false
	for i in a.size():
		if String(a[i]["ball"]) != String(b[i]["ball"]) or int(a[i]["index"]) != int(b[i]["index"]) \
				or float(a[i]["x"]) != float(b[i]["x"]) or float(a[i]["y"]) != float(b[i]["y"]):
			return false
	return true


func _until_stopped(main: MainScript) -> void:
	for i in 240:
		if not main.is_playing():
			return
		await tree.process_frame
	failures.append("a shot still playing after 240 frames")


func _screens() -> Array:
	var changes: Array = []
	for line in _logged("screen.changed"):
		changes.append([line["from"], line["to"]])
	return changes


func _mark_log() -> void:
	OfsLog.flush()
	_log_start = FileAccess.get_file_as_bytes(OfsLog.file_path()).size()


## Every line logged since _mark_log, read from the session file.
func _lines() -> Array[Dictionary]:
	OfsLog.flush()
	var out: Array[Dictionary] = []
	var text := FileAccess.get_file_as_bytes(OfsLog.file_path()).slice(_log_start).get_string_from_utf8()
	for line in text.split("\n", false):
		var parsed: Variant = JSON.parse_string(line)
		if parsed is Dictionary:
			out.append(parsed)
	return out


## The data of each `event` logged since _mark_log.
func _logged(event: String) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for line in _lines():
		if line.get("event") == event:
			found.append(line.get("data", {}))
	return found
