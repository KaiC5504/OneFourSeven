extends TestCase
## FilmedShots with no table: the sample break watched to its summary, pause and the steps,
## Your shot and its result line, Again, Show me, Next and Watch, the pro shots, the strip and
## marks in every state, and what it logs. Main's part is played by the test: it reads the
## signals and reports each shot back through shot_finished.

const SAMPLE := "res://tests/data/film_break_sample.json"
const SCHEMA_PATH := "res://data/log_schema.json"
const STOP_1 := Vector2(0.5, 0.1)
const STOP_3 := Vector2(-0.3, 0.2)
const WATCHING: Array[String] = ["back", "pause", "forward", "your_shot", "close"]

var _got: Array = []
var _log_start := 0


func test_watching_a_break_to_the_summary() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	_mark_log()
	film.open(sample, 1, true)
	check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "shot 1 set up, shown, marked and played")
	check_eq(_first("set_up"), [1, "watch"], "watched")
	_check_strip(_first("strip"), shots[0], 3, true, 0, "", WATCHING, "shot 1", ["back"])
	check_eq(_first("marks"), {"path": true, "ring": null}, "the path and no ring")
	check_eq(_first("play"), 1, "its strike")
	check_eq([film.state()["mode"], film.state()["phase"], film.state()["n"]], ["watching", "moving", 1], "state")
	var breaks: Array[int] = [4, 11, 16]
	for i in 3:
		_got.clear()
		film.shot_finished(_filmed())
		check_eq(_kinds(), ["strip"], "shot %d finished" % (i + 1))
		check_eq(_last("strip").get("break_points"), breaks[i], "shot %d's points count once it has finished" % (i + 1))
		_got.clear()
		film.advance(0.5)
		check_eq(_got, [], "a moment's pause after shot %d" % (i + 1))
		film.advance(0.31)
		if i < 2:
			check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "then shot %d" % (i + 2))
			check_eq(_first("set_up"), [i + 2, "watch"], "watched")
			_check_strip(_first("strip"), shots[i + 1], 3, true, breaks[i], "", WATCHING, "shot %d" % (i + 2))
	check_eq(_kinds(), ["summary", "closed"], "after the last, the summary and the close")
	check_eq(_first("summary"), {"points": 16, "title": "Sample break", "player": "A. Player", "opponent": "B. Opponent",
			"event": "Test event", "year": 2026}, "the break's own words and its points")
	check_eq(_first("closed"), "summary", "closed by the summary")
	var state := film.state()
	check_eq([state["open"], state["mode"], state["why"], state["controls"]], [false, "closed", "summary", PackedStringArray()],
			"closed")
	check_eq(_logged("film.opened"), [{"set": "film_break_sample", "shots": 3.0, "at": 1.0}], "film.opened")
	var shown := _logged("film.shot")
	check_eq(shown.map(func(d: Dictionary) -> Array: return [d["set"], d["n"], d["position"], d["how"]]), [
			["film_break_sample", 1.0, shots[0]["position"], "watch"], ["film_break_sample", 2.0, shots[1]["position"], "watch"],
			["film_break_sample", 3.0, shots[2]["position"], "watch"]], "film.shot for each")
	check_eq(_logged("film.closed"), [{"set": "film_break_sample", "at": 3.0, "why": "summary"}], "film.closed")
	check_eq(_logged("film.control"), [], "no control taken")
	_got.clear()
	check(not film.press("back") and not film.press("close"), "nothing on offer once closed")
	film.shot_finished(_filmed())
	check_eq(_got, [], "and a late result changes nothing")
	film.free()


func test_the_break_counts_the_pot_as_it_drops() -> void:
	var film := _film()
	var sample := _sample()
	var object := int(sample["shots"][0]["object_ball"])
	film.open(sample, 1, true)
	_got.clear()
	film.ball_potted(object + 1)
	check_eq(_got, [], "another ball dropping counts nothing")
	film.ball_potted(object)
	check_eq(_kinds(), ["strip"], "the shot's own ball")
	check_eq(_last("strip").get("break_points"), 4, "counts as it drops, the balls still moving")
	_got.clear()
	film.ball_potted(object)
	film.shot_finished(_filmed())
	check_eq([_got, film.state()["break_points"]], [[], 4], "once: the balls stopping change nothing")
	film.open(sample, 1, false)
	_got.clear()
	film.ball_potted(object)
	check_eq(_got, [], "his own attempt is not the break's")
	film.press("show_me")
	film.ball_potted(object)
	check_eq(_last("strip").get("break_points"), 4, "Show me counts it at the drop as watching does")
	film.free()


func test_pause_holds_after_the_shot_and_resume_goes_on() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	_mark_log()
	film.open(sample, 1, true)
	_got.clear()
	check(film.press("pause"), "pause while shot 1 moves")
	check_eq(_kinds(), ["strip"], "only the strip changes")
	_check_strip(_last("strip"), shots[0], 3, true, 0, "", ["back", "resume", "forward", "your_shot", "close"], "paused",
			["back"])
	check_eq([film.state()["mode"], film.state()["phase"]], ["paused", "moving"], "the shot in hand still plays")
	film.shot_finished(_filmed())
	check_eq(_last("strip").get("break_points"), 4, "it finishes and counts")
	_got.clear()
	film.advance(5.0)
	check_eq(_got, [], "paused: the next does not start")
	check_eq([film.state()["phase"], film.state()["wait_s"]], ["done", 0.0], "held")
	check(film.press("resume"), "resume")
	check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "resume goes straight to the next")
	check_eq(_first("set_up"), [2, "watch"], "shot 2")
	film.shot_finished(_filmed())
	film.advance(0.4)
	_got.clear()
	film.press("pause")
	film.advance(2.0)
	check_eq(_kinds(), ["strip"], "a pause in the moment between shots holds there too")
	check(film.press("back"), "step back while paused")
	check_eq(_kinds(), ["strip", "set_up", "strip", "marks"], "shot 1 set up, not played")
	check_eq(_first("set_up"), [1, "watch"], "as watched")
	_check_strip(_last("strip"), shots[0], 3, true, 0, "", ["back", "resume", "forward", "your_shot", "close"],
			"paused at shot 1", ["back"])
	check_eq([film.state()["mode"], film.state()["phase"]], ["paused", "ready"], "waiting for resume")
	_got.clear()
	film.press("resume")
	check_eq(_kinds(), ["strip", "play"], "resume plays it")
	check_eq(_first("play"), 1, "shot 1")
	check_eq(_logged("film.control").map(func(d: Dictionary) -> Array: return [d["n"], d["control"]]),
			[[1.0, "pause"], [1.0, "resume"], [2.0, "pause"], [2.0, "back"], [1.0, "resume"]], "each control logged")
	film.free()


func test_back_and_forward_at_the_ends() -> void:
	var film := _film()
	var sample := _sample()
	_mark_log()
	film.open(sample, 1, true)
	_got.clear()
	check_eq([film.state()["controls"][0], film.state()["dimmed"]], ["back", PackedStringArray(["back"])],
			"back stays in place at the first shot, dimmed")
	check(not film.press("back"), "and does nothing")
	check_eq(_got, [], "nothing happens")
	check_eq(_logged("film.control"), [], "and nothing is logged")
	check(film.press("forward"), "forward while shot 1 moves")
	check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "shot 1 abandoned for shot 2, still watching")
	check_eq(_first("set_up"), [2, "watch"], "shot 2")
	film.press("forward")
	check_eq([film.state()["controls"], film.state()["dimmed"]], [PackedStringArray(["back", "pause", "forward",
			"your_shot", "close"]), PackedStringArray()], "forward stays live at the last shot while watching")
	film.press("pause")
	film.press("back")
	check_eq([film.state()["mode"], film.state()["n"], film.state()["phase"]], ["paused", 2, "ready"], "stepping keeps paused")
	_got.clear()
	film.press("forward")
	check_eq(_kinds(), ["set_up", "strip", "marks"], "forward while paused sets up, does not play")
	_got.clear()
	film.press("forward")
	check_eq(_kinds(), ["summary", "closed"], "forward at the last shot gives the summary")
	film.open(sample, 3, true)
	_got.clear()
	film.press("forward")
	check_eq(_kinds(), ["summary", "closed"], "also while watching it")

	film.open(sample, 1, false)
	check_eq([film.state()["controls"], film.state()["dimmed"]], [PackedStringArray(["back", "forward", "show_me", "watch",
			"close"]), PackedStringArray(["back"])], "your shot at the first: back dimmed")
	check(not film.press("back"), "no back")
	film.press("forward")
	check_eq([film.state()["mode"], film.state()["n"]], ["yours", 2], "forward stays the player's")
	check_eq([film.state()["controls"], film.state()["dimmed"]], [PackedStringArray(["back", "forward", "show_me", "watch",
			"close"]), PackedStringArray()], "in the middle")
	film.press("forward")
	check_eq([film.state()["controls"], film.state()["dimmed"]], [PackedStringArray(["back", "forward", "show_me", "watch",
			"close"]), PackedStringArray(["forward"])], "at the last: forward dimmed")
	_got.clear()
	check(not film.press("forward"), "no forward past the last")
	check_eq(_got, [], "nothing happens")
	film.press("back")
	check_eq([film.state()["mode"], film.state()["n"]], ["yours", 2], "back stays the player's")
	film.free()


func test_your_shot_potted_with_the_distance() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	film.open(sample, 1, true)
	_mark_log()
	_got.clear()
	check(film.press("your_shot"), "Your shot while shot 1 moves")
	check_eq(_kinds(), ["set_up", "strip", "marks"], "set up for the player, nothing played")
	check_eq(_first("set_up"), [1, "yours"], "as his")
	_check_strip(_first("strip"), shots[0], 3, false, 0, "", ["back", "forward", "show_me", "watch", "close"], "your shot",
			["back"])
	check_eq(_first("marks"), {"path": false, "ring": STOP_1}, "no path; the ring at the film's stop")
	_got.clear()
	film.shot_finished(_filmed())
	check_eq(_got, [], "the abandoned filmed shot's result is ignored")
	check_eq(_logged("app.error").size(), 1, "and said")
	film.shot_finished(_player([3], false, STOP_1 + Vector2(0.0, 0.34), "p-1"))
	check_eq(_kinds(), ["strip"], "the result")
	_check_strip(_last("strip"), shots[0], 3, false, 0, "Potted · 34 cm from his white",
			["again", "show_me", "next", "watch", "close"], "after the attempt")
	check_eq([film.state()["mode"], film.state()["phase"]], ["yours", "after"], "state")
	var attempts := _logged("film.attempt")
	check_eq(attempts.size(), 1, "film.attempt")
	if attempts.size() == 1:
		check_eq([attempts[0]["set"], attempts[0]["n"], attempts[0]["position"], attempts[0]["shot_id"], attempts[0]["potted"],
				attempts[0]["in_off"]], ["film_break_sample", 1.0, shots[0]["position"], "p-1", true, false], "its fields")
		# Vector2 is single precision.
		check_near(float(attempts[0].get("stop_m", -1.0)), 0.34, 1e-6, "the distance from the film's stop")
	check_eq(_logged("film.control").map(func(d: Dictionary) -> String: return d["control"]), ["your_shot"], "the control")
	_got.clear()
	_mark_log()
	film.shot_finished(_player([3], false, STOP_1, "p-2"))
	check_eq(_got, [], "a stroke from the leave is not an attempt")
	check_eq(_logged("film.attempt"), [], "and not logged as one")
	check_eq(_logged("app.error"), [], "nor as a fault")
	film.free()


func test_the_result_line_for_a_miss_an_in_off_and_no_filmed_stop() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	_mark_log()
	film.open(sample, 1, false)
	check_eq(_first("set_up"), [1, "yours"], "a break opened not watching is the player's")
	film.shot_finished(_player([], false, Vector2(1.0, 0.1), "miss"))
	check_eq(_last("strip").get("result"), "Missed", "nothing potted")
	film.press("again")
	film.shot_finished(_player([5, 7], false, STOP_1, "other"))
	check_eq(_last("strip").get("result"), "Missed", "another ball potted, not the brown")
	film.press("again")
	film.shot_finished(_player([3.0, 0.0], true, Vector2.ZERO, "in-off"))
	check_eq(_last("strip").get("result"), "In-off", "an in-off is not a pot: it says so")
	film.press("again")
	film.shot_finished(_player([3.0], false, [0.5, 0.1], "json"))
	check_eq(_last("strip").get("result"), "Potted · on his white", "indices and the stop as the harness sends them")
	film.press("again")
	film.shot_finished(_player([3], false, STOP_1 + Vector2(-0.346, 0.0), "rounded"))
	check_eq(_last("strip").get("result"), "Potted · 35 cm from his white", "to the nearest centimetre")
	film.press("next")
	check_eq(_last("marks"), {"path": false, "ring": null}, "shot 2: no stop filmed, no ring")
	film.shot_finished(_player([1], false, Vector2(0.2, 0.2), "no-stop"))
	_check_strip(_last("strip"), shots[1], 3, false, 4, "Potted", ["again", "show_me", "next", "watch", "close"],
			"potted with no stop to measure from")
	var attempts := _logged("film.attempt")
	check_eq(attempts.map(func(d: Dictionary) -> Array: return [d["shot_id"], d["potted"], d["in_off"], d.has("stop_m")]), [
			["miss", false, false, true], ["other", false, false, true], ["in-off", false, true, false],
			["json", true, false, true], ["rounded", true, false, true], ["no-stop", true, false, false]],
			"each attempt logged")
	if attempts.size() == 6:
		check_near(float(attempts[0]["stop_m"]), 0.5, 1e-6, "a miss still measures the white")
	film.free()


func test_result_line() -> void:
	check_eq(FilmedShots.result_line(true, true, null), "In-off", "the filmed ball and the white in")
	check_eq(FilmedShots.result_line(false, true, null), "In-off", "the white in alone")
	check_eq(FilmedShots.result_line(false, true, 0.2), "In-off", "whatever the distance says")
	check_eq(FilmedShots.result_line(false, false, 0.4), "Missed", "the filmed ball stays up")
	check_eq(FilmedShots.result_line(true, false, null), "Potted", "no filmed stop to measure from")
	check_eq(FilmedShots.result_line(true, false, 0.346), "Potted · 35 cm from his white", "to the nearest centimetre")
	check_eq(FilmedShots.result_line(true, false, 0.0), "Potted · on his white", "where the film's white stopped")
	check_eq(FilmedShots.result_line(true, false, 0.0049), "Potted · on his white", "under half a centimetre off")
	check_eq(FilmedShots.result_line(true, false, 0.006), "Potted · 1 cm from his white", "a centimetre off")


func test_again_show_me_next_and_watch() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	_mark_log()
	film.open(sample, 1, false)
	film.shot_finished(_player([], false, Vector2.ZERO, "a"))
	_got.clear()
	check(film.press("again"), "Again")
	check_eq(_kinds(), ["set_up", "strip", "marks"], "the position back")
	check_eq(_first("set_up"), [1, "yours"], "his")
	_check_strip(_first("strip"), shots[0], 3, false, 0, "", ["back", "forward", "show_me", "watch", "close"], "ready again",
			["back"])
	_got.clear()
	check(film.press("show_me"), "Show me before an attempt")
	check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "the filmed strike plays")
	check_eq(_first("set_up"), [1, "show_me"], "shown on request")
	_check_strip(_first("strip"), shots[0], 3, true, 0, "", ["again", "next", "watch", "close"], "showing")
	check_eq(_first("marks"), {"path": true, "ring": STOP_1}, "the path and the ring")
	_got.clear()
	film.shot_finished(_filmed())
	check_eq(_kinds(), ["strip", "marks"], "when it finishes the shot is his again, the film's leave on the table")
	_check_strip(_first("strip"), shots[0], 3, true, 4, "", ["again", "show_me", "next", "watch", "close"], "after Show me")
	check_eq(_first("marks"), {"path": false, "ring": STOP_1}, "no path")
	check_eq([film.state()["mode"], film.state()["phase"]], ["yours", "after"], "his, after")
	_got.clear()
	film.press("again")
	_check_strip(_first("strip"), shots[0], 3, true, 0, "", ["back", "forward", "show_me", "watch", "close"],
			"once shown, the strike stays revealed for this shot", ["back"])
	film.shot_finished(_player([3], false, STOP_1, "b"))
	film.press("show_me")
	_got.clear()
	check(film.press("again"), "Again while Show me plays")
	check_eq(_first("set_up"), [1, "yours"], "abandons it for the position")
	film.shot_finished(_player([3], false, STOP_1, "c"))
	_got.clear()
	check(film.press("next"), "Next")
	check_eq(_first("set_up"), [2, "yours"], "shot 2, his")
	_check_strip(_first("strip"), shots[1], 3, false, 4, "", ["back", "forward", "show_me", "watch", "close"], "not revealed")
	_got.clear()
	check(film.press("watch"), "Watch")
	check_eq(_kinds(), ["set_up", "strip", "marks", "play"], "watching from this shot")
	check_eq(_first("set_up"), [2, "watch"], "shot 2")
	check_eq(film.state()["mode"], "watching", "watching")
	film.shot_finished(_filmed())
	_got.clear()
	film.advance(0.8)
	check_eq(_first("set_up"), [3, "watch"], "and on to the next")
	check_eq(_logged("film.control").map(func(d: Dictionary) -> String: return d["control"]),
			["again", "show_me", "again", "show_me", "again", "next", "watch"], "the controls logged")
	check_eq(_logged("film.shot").map(func(d: Dictionary) -> String: return d["how"]),
			["yours", "yours", "show_me", "yours", "show_me", "yours", "yours", "watch", "watch"], "every set-up logged")
	film.free()


func test_the_pro_shots_open_as_the_players() -> void:
	var film := _film()
	var pro := FilmBreak.from_practice(Practice.load_all())
	var shots: Array = pro["shots"]
	var last := shots.size()
	_mark_log()
	film.open(pro, 1, true)
	check_eq(_first("set_up"), [1, "yours"], "his, though asked to watch")
	_check_strip(_first("strip"), shots[0], last, false, -1, "", ["back", "forward", "show_me", "close"], "pro shot 1",
			["back"])
	for control: String in ["watch", "pause", "your_shot", "resume", "back", "next", "again"]:
		check(not film.press(control), "no %s" % control)
	for i in last - 1:
		film.press("forward")
	check_eq([film.state()["n"], film.state()["controls"], film.state()["dimmed"]], [last,
			PackedStringArray(["back", "forward", "show_me", "close"]), PackedStringArray(["forward"])], "stepped to the last")
	var shot: Dictionary = shots[last - 1]
	film.shot_finished(_player([shot["object_ball"]], false, Vector2.ZERO, "pro"))
	_check_strip(_last("strip"), shot, last, false, -1, "Potted · %d cm from his white" % roundi(shot["stop"].length() * 100.0)
			if shot.has("stop") else "Potted", ["again", "show_me", "next", "close"], "after the attempt at the last", ["next"])
	film.press("show_me")
	check_eq([film.state()["controls"], film.state()["dimmed"]], [PackedStringArray(["again", "next", "close"]),
			PackedStringArray(["next"])], "showing the last")
	check(not film.press("next"), "no next past the last")
	film.shot_finished(_filmed())
	_check_strip(_last("strip"), shot, last, true, -1, "", ["again", "show_me", "next", "close"], "after Show me, no break count",
			["next"])
	_got.clear()
	check(film.press("close"), "close")
	check_eq(_got, [["closed", "back"]], "closed by Back")
	check_eq(_logged("film.opened"), [{"set": FilmBreak.PRO_SHOTS, "shots": float(last), "at": 1.0}], "opened")
	check_eq(_logged("film.closed"), [{"set": FilmBreak.PRO_SHOTS, "at": float(last), "why": "back"}], "closed")
	check(not _logged("film.control").any(func(d: Dictionary) -> bool: return d["control"] == "close"),
			"close is film.closed, not a control")
	film.free()


func test_a_set_that_cannot_be_played_closes_with_an_error() -> void:
	var film := _film()
	_mark_log()
	film.open({"error": "missing", "set": "broken"}, 1, true)
	check_eq(_got, [["closed", "error"]], "a set that failed to load closes at once")
	check_eq(_logged("film.closed"), [{"set": "broken", "at": 1.0, "why": "error"}], "logged")
	var broken := {
		"no strike": func(s: Array) -> void: s[1].erase("strike"),
		"strike aim_rad": func(s: Array) -> void: s[1]["strike"] = {"aim_rad": NAN},
		"object_ball": func(s: Array) -> void: s[1]["object_ball"] = 99,
		"cue_ball": func(s: Array) -> void: s[1].erase("cue_ball"),
		"no balls": func(s: Array) -> void: s[1]["balls"] = [],
		"stop": func(s: Array) -> void: s[1]["stop"] = [0.1, 0.2],
		"snooker ball": func(s: Array) -> void: s[1]["ball"] = "cue",
		"no hint": func(s: Array) -> void: s[1].erase("hint"),
	}
	for why: String in broken:
		var sample := _sample()
		(broken[why] as Callable).call(sample["shots"])
		_got.clear()
		_mark_log()
		film.open(sample, 1, true)
		check_eq(_got, [["closed", "error"]], "%s: closed, nothing set up" % why)
		var errors := _logged("film.error")
		check(errors.size() == 1 and errors[0]["n"] == 2.0 and errors[0]["position"] == sample["shots"][1]["position"]
				and str(errors[0]["why"]).contains(why), "%s: film.error names the shot and why: %s" % [why, errors])
		check_eq(_logged("film.closed").size(), 1, "%s: film.closed" % why)
		check_eq(_logged("film.opened"), [], "%s: never opened" % why)
	for at: int in [0, 4]:
		_got.clear()
		_mark_log()
		film.open(_sample(), at, true)
		check_eq(_got, [["closed", "error"]], "opened at %d" % at)
		var errors := _logged("film.error")
		check(errors.size() == 1 and str(errors[0]["why"]).contains("shot %d of 3" % at), "logged: %s" % [errors])
	_got.clear()
	film.open({"set": "empty", "shots": []}, 1, true)
	check_eq(_got, [["closed", "error"]], "no shots")
	film.free()


func test_a_refused_strike_and_results_out_of_turn() -> void:
	var film := _film()
	var sample := _sample()
	var shots: Array = sample["shots"]
	film.open(sample, 1, true)
	_mark_log()
	_got.clear()
	film.shot_finished(_player([3], false, STOP_1, "x"))
	check_eq(_got, [], "a player's result while watching is ignored")
	var warned := _logged("app.error")
	check(warned.size() == 1 and str(warned[0]["message"]).contains("ignored"), "and said: %s" % [warned])
	film.shot_finished({"error": "the simulator refused the strike"})
	var errors := _logged("film.error")
	check_eq(errors, [{"set": "film_break_sample", "n": 1.0, "position": shots[0]["position"],
			"why": "the simulator refused the strike"}], "film.error")
	check_eq([film.state()["phase"], film.state()["break_points"]], ["done", 0], "finished without counting")
	film.advance(0.8)
	check_eq(film.state()["n"], 2, "the break goes on")
	film.press("your_shot")
	_got.clear()
	film.shot_finished({"error": "refused"})
	check_eq(_got, [], "a refused stroke of his leaves the shot his to play")
	check_eq(film.state()["phase"], "ready", "still ready")
	film.press("show_me")
	film.shot_finished({"error": "refused"})
	check_eq([film.state()["mode"], film.state()["phase"]], ["yours", "after"], "a refused Show me hands it back")
	check_eq(_logged("film.error").size(), 3, "each refusal logged")
	_mark_log()
	film.press("again")
	film.shot_finished({"demo": false, "potted": "no"})
	check_eq(_last("strip").get("result"), "Missed", "a result missing its fields still ends the attempt")
	warned = _logged("app.error")
	check(warned.size() == 1 and str(warned[0]["message"]).contains("cue_potted, cue_stop, shot_id"),
			"and names what it lacked: %s" % [warned])
	film.free()


func test_controls_not_on_offer_and_close() -> void:
	var film := _film()
	film.open(_sample(), 2, true)
	_mark_log()
	_got.clear()
	for control: String in ["resume", "again", "show_me", "next", "watch", "bogus", ""]:
		check(not film.press(control), "%s not on offer while watching" % control)
	check_eq(_got, [], "nothing happens")
	check_eq(_logged("film.control"), [], "nothing logged")
	check(film.press("close"), "close")
	check_eq(_got, [["closed", "back"]], "closed")
	check_eq(_logged("film.closed"), [{"set": "film_break_sample", "at": 2.0, "why": "back"}], "film.closed")
	check_eq(_logged("film.control"), [], "close is not logged as a control")
	check(not film.state()["open"] and not film.press("forward"), "closed")
	film.free()


func test_the_pause_runs_in_the_tree() -> void:
	var film := _film()
	tree.root.add_child(film)
	await tree.process_frame
	film.open(_sample(), 1, true)
	check(not film.is_processing(), "nothing to wait for while the shot moves")
	film.shot_finished(_filmed())
	check(film.is_processing(), "the pause runs")
	_got.clear()
	var started := Time.get_ticks_msec()
	while _got.is_empty() and Time.get_ticks_msec() - started < 3000:
		await tree.process_frame
	check_eq(_first("set_up"), [2, "watch"], "the next shot on its own")
	check(not film.is_processing(), "and the node idles again")
	film.free()


func _film() -> FilmedShots:
	var film := FilmedShots.new()
	film.set_up.connect(func(shot: Dictionary, how: String) -> void: _got.append(["set_up", [shot["n"], how]]))
	film.play.connect(func(shot: Dictionary) -> void: _got.append(["play", shot["n"]]))
	film.strip_changed.connect(func(info: Dictionary) -> void: _got.append(["strip", info]))
	film.marks_changed.connect(func(marks: Dictionary) -> void: _got.append(["marks", marks]))
	film.summary.connect(func(info: Dictionary) -> void: _got.append(["summary", info]))
	film.closed.connect(func(why: String) -> void: _got.append(["closed", why]))
	return film


## The sample break with the film's stop where the tests want one: shots 1 and 3, not 2.
func _sample() -> Dictionary:
	var film := FilmBreak.load_break(SAMPLE)
	var shots: Array = film["shots"]
	shots[0]["stop"] = STOP_1
	shots[1].erase("stop")
	shots[2]["stop"] = STOP_3
	return film


func _filmed() -> Dictionary:
	return {"demo": true, "shot_id": "filmed", "potted": [], "cue_potted": false, "cue_stop": Vector2.ZERO}


func _player(potted: Array, cue_potted: bool, cue_stop: Variant, shot_id: String) -> Dictionary:
	return {"demo": false, "shot_id": shot_id, "potted": potted, "cue_potted": cue_potted, "cue_stop": cue_stop}


func _kinds() -> Array:
	return _got.map(func(e: Array) -> String: return e[0])


func _first(kind: String) -> Variant:
	for e: Array in _got:
		if e[0] == kind:
			return e[1]
	return null


func _last(kind: String) -> Variant:
	for k in range(_got.size() - 1, -1, -1):
		if _got[k][0] == kind:
			return _got[k][1]
	return {}


func _check_strip(info: Variant, shot: Dictionary, of: int, reveal: bool, break_points: int, result: String,
		controls: Array, what: String, dimmed: Array = []) -> void:
	if not info is Dictionary:
		failures.append("%s: no strip info" % what)
		return
	var strike: Dictionary = shot["strike"]
	var limit := Physics.param("miscue_limit", 0.55)
	var expected := {"number": int(shot["n"]), "of": of, "ball": shot["ball"], "hint": shot["hint"],
			"tip": Vector2(float(strike["tip_x"]), float(strike["tip_y"])) / limit,
			"pace": PullControl.power_for_speed(float(strike["speed_m_s"]), Physics.param("max_cue_speed_m_s", 10.0)),
			"reveal": reveal, "break_points": break_points, "result": result, "controls": PackedStringArray(controls),
			"dimmed": PackedStringArray(dimmed)}
	check_eq(info, expected, what)


func _mark_log() -> void:
	OfsLog.flush()
	_log_start = FileAccess.get_file_as_bytes(OfsLog.file_path()).size()


## The data of each `event` logged since _mark_log, each line also checked against the schema's
## subsystem, levels and fields.
func _logged(event: String) -> Array[Dictionary]:
	OfsLog.flush()
	var schema: Dictionary = (JSON.parse_string(FileAccess.get_file_as_string(SCHEMA_PATH)) as Dictionary)["events"]
	var text := FileAccess.get_file_as_bytes(OfsLog.file_path()).slice(_log_start).get_string_from_utf8()
	var found: Array[Dictionary] = []
	for line in text.split("\n", false):
		var parsed: Variant = JSON.parse_string(line)
		if not parsed is Dictionary or (parsed as Dictionary).get("event") != event:
			continue
		var entry: Dictionary = parsed
		var data: Dictionary = entry.get("data", {})
		var declared: Dictionary = schema.get(event, {})
		check_eq(entry["subsystem"], declared.get("subsystem"), "%s subsystem" % event)
		check((declared.get("levels", []) as Array).has(entry["level"]), "%s level %s" % [event, entry["level"]])
		var fields: Dictionary = declared.get("fields", {})
		for field: String in fields:
			if fields[field].get("required", false):
				check(data.has(field), "%s has %s: %s" % [event, field, data])
		for field: String in data:
			check(fields.has(field), "%s.%s is in the schema" % [event, field])
		found.append(data)
	return found
