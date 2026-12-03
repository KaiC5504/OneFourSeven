extends TestCase
## MatchController's solo frame (practice design, section 8): its two starts, play with no
## opponent, retake, undo and redo through OfsMatch's frame saves, the end at the final black,
## Restart and Quit. Play is judged by the real engine; the strokes are found by simulating
## candidates and asking the referee (judge_preview), or chosen by the stand-in as the harness's
## autoplay would. The last tests run the flow's bookkeeping against FakeMatchEngine, which
## records what is asked of it.

const SCHEMA_PATH := "res://data/log_schema.json"
const EXHIBITIONS_PATH := "res://data/exhibitions.json"
const FRAME_VIEW := "res://data/rules/example_frame_view.json"
const VALUES := {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}
## Inside the D, clear of the baulk colours.
const IN_THE_D := Vector2(-1.2, 0.1)
const SPEEDS: Array[float] = [0.9, 1.5, 2.4, 3.4]
## Open tables tried for a position a test needs before it gives up.
const TABLES_TRIED := 12

var _events: Array[Array] = []
var _log_start := 0
var _shots := 0


func test_a_solo_frame_from_the_rack() -> void:
	var c := _controller()
	_mark_log()
	check(c.start({"solo": true, "start": "rack", "seed": 7}), "starts: " + c.refusal())
	var config: Dictionary = c.match_state().get("config", {})
	check_eq(config.get("solo"), true, "the engine's config is solo")
	check_eq(int(config.get("best_of", 0)), 1, "best of 1")
	check(not config.has("layout"), "no open table")
	var frame := c.frame()
	check_eq(frame.get("solo"), true, "the frame says solo")
	check_eq(frame.get("striker"), 0, "the person breaks")
	check_eq(frame.get("cue_in_hand"), true, "with the cue ball in hand")
	check_eq(frame.get("on"), {"kind": "red"}, "red on")
	check_eq(frame.get("pending"), "none", "nothing pending")
	check_eq(c.balls.size(), 22, "the full rack")
	check_eq(_names(), ["table_changed:frame", "frame_changed", "history_changed", "turn_started"], "start's signals")
	check_eq(_last("history_changed"), ["history_changed", false, false, false], "nothing to rewind")
	check_eq(_last("turn_started"), ["turn_started", 0, true], "the person's stroke")
	check(c.is_solo() and c.is_active(), "a solo frame is on")
	check(c.placing(), "placing the cue ball")
	check_eq(c.strike_blocked(), "placing", "blocked until it is placed")
	check(not c.can_undo() and not c.can_redo() and not c.can_retake(), "no rewind yet")
	check_eq(c.solo_state(), {"solo": true, "start": "rack", "table": "", "index": 0, "size": 1, "can_retake": false,
			"can_undo": false, "can_redo": false, "ended": "", "summary": {}}, "solo_state")
	var lines := _logged("solo.started")
	check_eq(lines, [{"match_id": c.match_id(), "start": "rack"}] as Array[Dictionary], "solo.started, no table")
	var started := _logged("match.started")
	check(started.size() == 1 and (started[0]["config"] as Dictionary).get("solo") == true,
			"match.started's config says solo: %s" % [started])
	check(c.place_cue(IN_THE_D), "the cue ball is placed")
	c.confirm_cue()
	check_eq(c.strike_blocked(), "", "and he may break off")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_a_solo_frame_from_an_open_table() -> void:
	var c := _controller()
	var layouts: Array = (_fixture(EXHIBITIONS_PATH) as Dictionary)["layouts"]
	_mark_log()
	var drawn := {}
	for seed in range(1, 7):
		check(c.start({"solo": true, "start": "open", "seed": seed}), "starts with seed %d: %s" % [seed, c.refusal()])
		var table := str(c.solo_state().get("table"))
		drawn[table] = true
		check(c.start({"solo": true, "start": "open", "seed": seed}), "again with seed %d" % seed)
		check_eq(c.solo_state().get("table"), table, "the same seed draws the same table")
		var layout: Dictionary = layouts.filter(func(l: Dictionary) -> bool: return l["name"] == table).front()
		_check_layout(c, layout, "seed %d" % seed)
	check(drawn.size() >= 2, "different seeds draw different tables: %s" % [drawn.keys()])
	var chosen: Dictionary = layouts[3]
	_events.clear()
	check(c.start({"solo": true, "start": "open", "layout": chosen["name"]}), "a named table")
	check_eq(c.solo_state().get("table"), chosen["name"], "is the one played")
	check_eq(c.solo_state().get("start"), "open", "from an open table")
	_check_layout(c, chosen, chosen["name"])
	check_eq(c.frame().get("cue_in_hand"), false, "the cue ball where it lies")
	check(not c.placing(), "nothing to place")
	check_eq(_names(), ["table_changed:frame", "frame_changed", "history_changed", "turn_started"], "start's signals")
	var started := _logged("solo.started")
	check_eq(started.size(), 13, "solo.started for each start")
	if not started.is_empty():
		check_eq(started.back(), {"match_id": c.match_id(), "start": "open", "table": chosen["name"]}, "with its table")
	var ended := _logged("solo.ended")
	check_eq(ended.size(), 12, "each frame left for the next one logged as ended")
	check(ended.all(func(line: Dictionary) -> bool: return line["why"] == "quit"), "as quit")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_solo_configs_that_are_refused() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 3}), "a solo frame is on")
	var id := c.match_id()
	var frame := c.frame()
	var cases := {
		"an unknown start": [{"start": "triangle"}, "is not one of"],
		"a layout with the rack": [{"start": "rack", "layout": c.engine.exhibitions()[0]}, "is for an open table"],
		"an unknown table": [{"layout": "nowhere"}, "is not one of the"],
		"a layout that is not a name": [{"layout": 3}, "is not an open table's name"],
		"solo not a bool": [{"solo": "yes"}, "solo \"yes\" is not a bool"],
		"a level": [{"level": "beginner"}, "a solo frame has no opponent"],
		"an exhibition": [{"exhibition": 0}, "a solo frame has no opponent"],
		"start without solo": [{"solo": false}, "are a solo frame's"],
	}
	_mark_log()
	for name: String in cases:
		var given: Array = cases[name]
		var config := {"solo": true, "start": "open"}
		config.merge(given[0], true)
		check(not c.check_start(config), name + ": check_start refuses it")
		check(c.refusal().contains(given[1]), "%s: says why: %s" % [name, c.refusal()])
		check(not c.start(config), name + ": start refuses it")
		check(c.refusal().contains(given[1]), "%s: start says why: %s" % [name, c.refusal()])
	check_eq(c.match_id(), id, "the frame on stays")
	check_eq(c.frame(), frame, "as it was")
	check_eq(_logged("solo.started").size() + _logged("solo.ended").size(), 0, "nothing started or ended")
	check(c.start({"solo": true, "start": "rack", "best_of": 3, "first_breaker": "computer"}), "best of 3 is taken")
	var config: Dictionary = c.match_state()["config"]
	check_eq(int(config["best_of"]), 1, "as one frame")
	check_eq(c.frame().get("striker"), 0, "the person breaks all the same")
	_check_schema()
	c.free()


func test_a_red_then_a_nominated_colour_is_spotted_and_the_break_counts() -> void:
	var c := _controller()
	_mark_log()
	var found := _red_then(c, func(colour: String) -> Dictionary:
		var pre := c.frame()
		return _find(c, [_place(c, colour)], colour, func(post: Dictionary) -> bool:
			return _score(post) == _score(pre) + int(VALUES[colour]) and _fouls(post) == _fouls(pre)))
	if found.is_empty():
		return
	var colour: String = found["colour"]
	check_eq(_score(c.frame()), 1, "the red counts")
	check_eq(c.frame().get("break_points"), 1, "a break of 1")
	check_eq(c.frame().get("on"), {"kind": "any_colour"}, "a colour on")
	check_eq(c.frame().get("striker"), 0, "still his stroke")
	check_eq(c.strike_blocked(), "nominate", "a colour must be named")
	check(c.nominations().has(colour), "%s may be named: %s" % [colour, c.nominations()])
	check(c.nominate(colour, "harness"), "it is named")
	check_eq(c.nominated(), colour, "and held")
	_events.clear()
	_play(c, found["found"])
	var value := int(VALUES[colour])
	check_eq(_score(c.frame()), 1 + value, "the colour counts")
	check_eq(c.frame().get("break_points"), 1 + value, "the break goes on")
	check_eq(c.frame().get("highest_break"), 1 + value, "and is the highest")
	check_eq(c.frame().get("on"), {"kind": "red"}, "red on again")
	check(_place(c, colour) >= 0, colour + " is spotted again")
	check_eq(c.nominated(), "", "the nomination lasted one stroke")
	check_eq(_names(), ["table_changed:shot", "frame_changed", "history_changed", "turn_started"], "the stroke's signals")
	check_eq(_last("history_changed"), ["history_changed", true, false, true], "retake and undo open")
	check_eq(_last("turn_started"), ["turn_started", 0, true], "his stroke again")
	var nominated := _logged("match.nominated")
	check(nominated.any(func(line: Dictionary) -> bool: return line["ball"] == colour), "match.nominated logged")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_a_miss_ends_the_break_and_he_plays_on() -> void:
	var c := _controller()
	_mark_log()
	var found := _red_then(c, func(colour: String) -> Dictionary:
		var pre := c.frame()
		return _find(c, [_place(c, colour)], colour, func(post: Dictionary) -> bool:
			return _score(post) == _score(pre) and _fouls(post) == _fouls(pre) and not post["cue_in_hand"]))
	if found.is_empty():
		return
	check(c.nominate(found["colour"], "harness"), "the colour is named")
	_events.clear()
	_play(c, found["found"])
	var frame := c.frame()
	check_eq(frame.get("break_points"), 0, "the break is over")
	check_eq(frame.get("highest_break"), 1, "the highest break kept")
	check_eq(_score(frame), 1, "the score kept")
	check_eq(frame.get("striker"), 0, "still his stroke")
	check_eq(frame.get("on"), {"kind": "red"}, "a red on")
	check_eq(frame.get("pending"), "none", "nothing pending")
	check(not _names().has("choice_needed"), "no choice")
	check_eq(_last("turn_started"), ["turn_started", 0, true], "he plays on")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_a_foul_and_an_in_off_go_to_nobody() -> void:
	var c := _controller()
	_mark_log()
	check(c.start({"solo": true, "start": "rack", "seed": 11}), "starts")
	check(c.place_cue(IN_THE_D), "the cue ball is placed in the D")
	c.confirm_cue()
	var pre := c.frame()
	var aims: Array[float] = []
	var from := IN_THE_D
	for pocket in _pockets():
		for offset: float in [0.0, -0.01, 0.01, -0.02, 0.02]:
			aims.append((pocket - from).angle() + offset)
	var in_off := _find_aims(c, aims, "", func(post: Dictionary) -> bool:
		return post["cue_in_hand"] == true and _fouls(post) == _fouls(pre) + 1)
	check(not in_off.is_empty(), "an in-off from the D")
	if in_off.is_empty():
		return
	_events.clear()
	_play(c, in_off)
	var frame := c.frame()
	check(_names().has("calls_made"), "the referee calls it")
	var calls: Array = _last("calls_made")[1] if _names().has("calls_made") else []
	check(calls.any(func(call: Dictionary) -> bool: return call["kind"] == "foul"), "a foul: %s" % [calls])
	check_eq(frame.get("scores"), [0, 0], "its points go to nobody")
	check(int(frame.get("last_penalty", 0)) >= 4, "with its penalty: %s" % frame.get("last_penalty"))
	check_eq(frame.get("pending"), "none", "nothing pending")
	check_eq(frame.get("striker"), 0, "his stroke")
	check_eq(frame.get("cue_in_hand"), true, "the cue ball in hand")
	check(c.placing(), "to be placed in the D")
	check_eq(c.strike_blocked(), "placing", "before he strikes")
	check(not _names().has("choice_needed") and not _names().has("opponent_ready"), "no choice, no opponent")
	check_eq(_names().slice(-3), ["frame_changed", "history_changed", "turn_started"] as Array[String], "the turn is his")

	check(c.place_cue(IN_THE_D), "placed again")
	c.confirm_cue()
	pre = c.frame()
	var nothing := _miss_everything(c)
	check(not nothing.is_empty(), "a stroke that hits nothing")
	if nothing.is_empty():
		return
	_events.clear()
	_play(c, nothing)
	frame = c.frame()
	check_eq(frame.get("scores"), [0, 0], "a second foul, its points to nobody")
	check_eq(_fouls(frame), 2, "both counted against him")
	check_eq((frame["stats"][1] as Dictionary).get("points_from_fouls"), 0, "and nothing for anybody else")
	check_eq(frame.get("pending"), "none", "nothing pending")
	check_eq(frame.get("cue_in_hand"), false, "the cue ball where it stopped")
	check_eq(frame.get("break_points"), 0, "no break")
	check_eq(_last("turn_started"), ["turn_started", 0, true], "he plays on")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_retake_after_a_foul_puts_back_score_break_ball_on_and_balls() -> void:
	var c := _controller()
	var found := _red_then(c, func(colour: String) -> Dictionary:
		c.nominate(colour, "harness")
		return _miss_everything(c))
	if found.is_empty():
		return
	check(c.nominate(found["colour"], "harness"), "a colour named")
	var state := c.match_state()
	var frame := c.frame()
	var balls := c.balls.duplicate(true)
	var cue := c.cue_ball
	var setup := {"tip_y": -0.3, "speed_m_s": 0.15}
	_play(c, found["found"], setup)
	check(_fouls(c.frame()) == 1 and _score(c.frame()) == 1, "a foul, the red's point kept")
	check_eq(c.frame().get("break_points"), 0, "the break gone")
	check_eq(c.frame().get("on"), {"kind": "red"}, "red on")
	check(c.can_retake() and c.can_undo() and not c.can_redo(), "a retake is offered")
	_events.clear()
	_mark_log()
	var back := c.retake()
	check_eq(back, setup, "the cue as he struck it")
	check_eq(c.match_state(), state, "the whole frame as it was")
	check_eq(c.frame(), frame, "frame() as it was")
	check_eq(_score(c.frame()), 1, "the score")
	check_eq(c.frame().get("break_points"), 1, "the break")
	check_eq(c.frame().get("on"), {"kind": "any_colour"}, "the ball on")
	check_eq(c.balls, balls, "the balls")
	check_eq(c.cue_ball, cue, "the cue ball")
	check_eq(c.nominated(), "", "the colour is named again")
	check_eq(c.strike_blocked(), "nominate", "before the stroke")
	check_eq(_names(), ["table_changed:retake", "frame_changed", "history_changed", "turn_started"], "retake's signals")
	check_eq(_last("table_changed")[2], balls, "the balls put back")
	check_eq(_last("history_changed"), ["history_changed", true, true, true], "redo opens")
	check_eq(_logged("solo.rewind"), [{"match_id": c.match_id(), "kind": "retake", "from_stroke": 2, "to_stroke": 1}]
			as Array[Dictionary], "solo.rewind")
	check_eq(c.solo_state()["index"], 1, "one state back")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_undo_twice_then_redo_once() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 5}), "starts")
	var states: Array[Dictionary] = []
	var after: Array[Dictionary] = []
	for n in 3:
		states.append(_standin(c, {"n": n + 1}))
		after.append(c.match_state())
	check_eq(c.frame().get("strokes"), 3, "three strokes")
	check(c.can_undo() and not c.can_redo(), "undo open, redo not")
	_events.clear()
	_mark_log()
	check_eq(c.undo(), {"n": 3}, "undo gives the setup of the stroke played next from there")
	check_eq(c.match_state(), states[2], "the frame as the third stroke was struck")
	check_eq(_last("history_changed"), ["history_changed", true, true, true], "both ways open")
	check_eq(c.undo(), {"n": 2}, "undo again")
	check_eq(c.match_state(), states[1], "the frame as the second was struck")
	check_eq(c.redo(), {"n": 3}, "redo")
	check_eq(c.match_state(), states[2], "forward one")
	check_eq(_names(), ["table_changed:undo", "frame_changed", "history_changed", "turn_started", "table_changed:undo",
			"frame_changed", "history_changed", "turn_started", "table_changed:redo", "frame_changed", "history_changed",
			"turn_started"], "each rewind's signals")
	var rewinds: Array = _logged("solo.rewind").map(func(line: Dictionary) -> Array:
		return [line["kind"], int(line["from_stroke"]), int(line["to_stroke"])])
	check_eq(rewinds, [["undo", 3, 2], ["undo", 2, 1], ["redo", 1, 2]], "solo.rewind for each")
	check_eq(c.redo(), {}, "redo to the latest")
	check_eq(c.match_state(), after[2], "the frame the last stroke left")
	check(not c.can_redo(), "nothing more to redo")
	_mark_log()
	check_eq(c.redo(), {}, "redo refused")
	check(c.refusal().contains("nothing to redo"), "refusal says why: " + c.refusal())
	var refused := _logged("match.refused")
	check(refused.size() == 1 and refused[0]["kind"] == "redo", "match.refused logged: %s" % [refused])
	for n in 3:
		c.undo()
	check_eq(c.match_state(), states[0], "back to the start as the first stroke was struck")
	check(not c.can_undo() and not c.can_retake() and c.can_redo(), "at the start only redo")
	check_eq(c.undo(), {}, "undo refused at the start")
	check_eq(c.retake(), {}, "and retake")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_a_stroke_after_an_undo_drops_the_redo_tail() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 6}), "starts")
	_standin(c, {"n": 1})
	_standin(c, {"n": 2})
	var dropped := c.match_state()
	c.undo()
	check(c.can_redo(), "redo open after undo")
	var struck := c.match_state()
	var other := _miss_everything(c)
	check(not other.is_empty(), "another stroke")
	if other.is_empty():
		return
	_events.clear()
	_play(c, other, {"n": "other"})
	var left := c.match_state()
	check(not c.can_redo(), "the redo tail is gone")
	check_eq(_last("history_changed"), ["history_changed", true, false, true], "and said so")
	check_eq(c.solo_state()["size"], 3, "start, the first stroke's state, the new one's")
	check_eq(c.undo(), {"n": "other"}, "undo gives the new stroke's setup")
	check_eq(c.match_state(), struck, "the frame it was struck from")
	c.redo()
	check_eq(c.match_state(), left, "redo brings the new stroke back")
	check(c.match_state() != dropped, "not the one dropped")
	c.free()


func test_no_rewind_while_a_stroke_is_in_play() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 5}), "starts")
	_standin(c, {"n": 1})
	_standin(c, {"n": 2})
	c.undo()
	check(c.can_retake() and c.can_undo() and c.can_redo(), "all three open between strokes")
	var stroke := _standin_stroke(c)
	if stroke.is_empty():
		return
	var state := c.match_state()
	var frame := c.frame()
	var balls := c.balls.duplicate(true)
	var cue := c.cue_ball
	c.shot_started(stroke["shot_id"], {"n": 3})
	check_eq(c.strike_blocked(), "playing", "the stroke is in play")
	check(not c.can_retake() and not c.can_undo() and not c.can_redo(), "none open while it is")
	var solo := c.solo_state()
	check_eq([solo["can_retake"], solo["can_undo"], solo["can_redo"]], [false, false, false], "solo_state says so")
	_events.clear()
	_mark_log()
	for kind: String in ["retake", "undo", "redo"]:
		check_eq(c.call(kind), {}, kind + " refused")
		check_eq(c.refusal(), kind + ": a stroke is in play", "says why: " + c.refusal())
	var refused: Array = _logged("match.refused").map(func(line: Dictionary) -> Array: return [line["kind"], line["why"]])
	check_eq(refused, [["retake", "a stroke is in play"], ["undo", "a stroke is in play"], ["redo", "a stroke is in play"]],
			"match.refused for each")
	check_eq(_logged("solo.rewind"), [] as Array[Dictionary], "nothing put back")
	check_eq(_names(), [] as Array[String], "no signal")
	check_eq(c.match_state(), state, "the frame as it was struck")
	check_eq(c.frame(), frame, "frame() as it was")
	check_eq(c.balls, balls, "the balls")
	check_eq(c.cue_ball, cue, "the cue ball")
	check_eq([c.solo_state()["index"], c.solo_state()["size"]], [1, 3], "the history as it was")
	check_eq(c.strike_blocked(), "playing", "still in play")
	c.shot_finished(stroke["record"])
	check_eq(c.frame().get("strokes"), 2, "judged from the frame it was struck from")
	check(c.can_retake() and c.can_undo() and not c.can_redo(), "open again once it is judged, the redo tail gone")
	check_eq(c.retake(), {"n": 3}, "its retake gives its setup")
	check_eq(c.match_state(), state, "and the frame it was struck from")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_the_frame_ends_at_the_final_black() -> void:
	var c := _controller()
	var ended: Array[Dictionary] = []
	c.solo_ended.connect(func(summary: Dictionary) -> void: ended.append(summary))
	_mark_log()
	check(c.start({"solo": true, "start": "open", "seed": 5}), "starts")
	var strokes := 0
	while c.is_active() and strokes < 400:
		_standin(c, {"n": strokes})
		strokes += 1
		if strokes == 10:
			# A rewind on the way changes nothing that follows: the stroke is played again the same.
			c.retake()
	check(not c.is_active(), "the frame ended within 400 strokes")
	var frame := c.frame()
	check_eq(frame.get("over"), true, "over")
	check_eq(frame.get("end_reason"), "black", "at the black")
	check_eq(frame.get("winner"), 0, "his")
	check_eq(c.balls.size(), 1, "only the cue ball left")
	var stats: Dictionary = frame["stats"][0]
	var summary := {"points": _score(frame), "highest_break": int(frame["highest_break"]), "pots": int(stats["pots"]),
			"pot_attempts": int(stats["pot_attempts"]), "strokes": int(frame["strokes"])}
	check_eq(ended, [summary] as Array[Dictionary], "solo_ended once with the frame's figures")
	check(summary["points"] >= 27 and summary["highest_break"] >= 7, "the colours at least: %s" % [summary])
	check(summary["pots"] <= summary["pot_attempts"], "pots of attempts")
	check(not _names().has("frame_ended") and not _names().has("match_ended"), "no match summary")
	check_eq(_names().slice(-2), ["history_changed", "solo_ended"] as Array[String], "the end's signals")
	check_eq(_last("history_changed"), ["history_changed", false, false, false], "no rewind after the end")
	check_eq(c.waiting(), "match_summary", "its summary shows")
	check_eq(c.strike_blocked(), "inactive", "no stroke")
	check_eq(c.retake(), {}, "retake refused")
	check(c.refusal().contains("over"), "the frame is over: " + c.refusal())
	check_eq(c.solo_state()["ended"], "black", "solo_state says why")
	check_eq(c.solo_state()["summary"], summary, "and has the summary")
	var lines := _logged("solo.ended")
	check_eq(lines, [{"match_id": c.match_id(), "points": summary["points"], "highest_break": summary["highest_break"],
			"strokes": summary["strokes"], "why": "black"}] as Array[Dictionary], "solo.ended")
	var table := str(c.solo_state()["table"])
	check(c.restart(), "Again")
	check_eq(c.solo_state()["table"], table, "the same table")
	check_eq(c.frame().get("strokes"), 0, "from its start")
	check_eq(_logged("solo.ended").size(), 1, "no second solo.ended for a frame already ended")
	check_eq(_logged("solo.started").size(), 2, "a new solo frame started")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_restart_and_quit() -> void:
	var c := _controller()
	check(not c.restart(), "no restart with no solo frame")
	check(c.refusal().contains("no solo frame"), "says why: " + c.refusal())
	check(c.start({"solo": true, "start": "open", "seed": 9}), "starts")
	var first_id := c.match_id()
	var table := str(c.solo_state()["table"])
	var balls := c.balls.duplicate(true)
	_standin(c, {})
	_standin(c, {})
	var frame := c.frame()
	_events.clear()
	_mark_log()
	check(c.restart(), "Restart")
	check(c.match_id() != first_id, "a new frame")
	check_eq(c.solo_state()["table"], table, "the same table")
	check_eq(c.balls, balls, "as it was set")
	check_eq(c.frame().get("strokes"), 0, "no stroke played")
	check(not c.can_undo() and c.solo_state()["size"] == 1, "the history is new")
	check_eq(_names(), ["table_changed:frame", "frame_changed", "history_changed", "turn_started"], "start's signals")
	var events: Array = _lines().map(func(line: Dictionary) -> String: return line["event"]).filter(
			func(event: String) -> bool: return event.begins_with("solo."))
	check_eq(events, ["solo.ended", "solo.started"], "the old frame ended before the new one started")
	check_eq(_logged("solo.ended"), [{"match_id": first_id, "points": _score(frame), "highest_break":
			int(frame["highest_break"]), "strokes": 2, "why": "restart"}] as Array[Dictionary], "ended by restart")

	var rack := _controller()
	check(rack.start({"solo": true, "start": "rack", "seed": 21}), "a rack")
	var racked := rack.balls.duplicate(true)
	check(rack.restart(), "restarted")
	check_eq(rack.balls, racked, "the same rack from the same seed")
	rack.free()

	_standin(c, {})
	var id := c.match_id()
	_events.clear()
	_mark_log()
	c.abandon()
	check_eq(_names(), ["table_changed:ended"], "Quit leaves it")
	check(not c.is_active() and not c.is_solo(), "no solo frame")
	check_eq(c.solo_state(), {"solo": false}, "solo_state")
	var quit := _logged("solo.ended")
	check(quit.size() == 1 and quit[0]["why"] == "quit" and quit[0]["match_id"] == id and int(quit[0]["strokes"]) == 1,
			"ended by quit: %s" % [quit])
	check_eq(c.undo(), {}, "nothing to undo")
	check(c.refusal().contains("no solo frame"), "says why: " + c.refusal())
	c.abandon()
	check_eq(_logged("solo.ended").size(), 1, "left once")
	_check_schema()
	_check_no_opponent(c)
	c.free()


## main.gd drops a stroke still rolling, unjudged, before it calls restart() or abandon().
func test_restart_and_quit_with_a_stroke_in_play() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 9}), "starts")
	var first_id := c.match_id()
	var table := str(c.solo_state()["table"])
	var balls := c.balls.duplicate(true)
	_standin(c, {})
	_standin(c, {})
	var frame := c.frame()
	var stroke := _standin_stroke(c)
	if stroke.is_empty():
		return
	c.shot_started(stroke["shot_id"], {"n": 3})
	check_eq(c.strike_blocked(), "playing", "a third stroke in play")
	_events.clear()
	_mark_log()
	check(c.restart(), "Restart")
	check_eq(_logged("solo.ended"), [{"match_id": first_id, "points": _score(frame), "highest_break":
			int(frame["highest_break"]), "strokes": 2, "why": "restart"}] as Array[Dictionary],
			"solo.ended once, with the two strokes judged")
	check(c.match_id() != first_id, "a new frame")
	check_eq(c.solo_state()["table"], table, "the same table")
	check_eq(c.balls, balls, "as it was set")
	check_eq(c.frame().get("strokes"), 0, "no stroke played")
	check(c.person_to_play() and c.strike_blocked() != "playing", "no stroke in play")
	check_eq(c.nominated(), "", "nothing named")
	check_eq([c.solo_state()["index"], c.solo_state()["size"]], [0, 1], "the history is new")
	check(not c.can_undo() and not c.can_redo() and not c.can_retake(), "nothing to rewind")
	check_eq(_names(), ["table_changed:frame", "frame_changed", "history_changed", "turn_started"], "start's signals")
	check_eq(_logged("solo.started").size(), 1, "one frame started")
	_standin(c, {"n": 1})
	check_eq(c.frame().get("strokes"), 1, "its first stroke is stroke 1")
	check_eq([c.solo_state()["index"], c.solo_state()["size"]], [1, 2], "after its start")

	var id := c.match_id()
	frame = c.frame()
	stroke = _standin_stroke(c)
	if stroke.is_empty():
		return
	c.shot_started(stroke["shot_id"], {})
	_events.clear()
	_mark_log()
	c.abandon()
	check_eq(_names(), ["table_changed:ended"], "Quit leaves it")
	check(not c.is_active() and not c.is_solo(), "no solo frame")
	check_eq(c.strike_blocked(), "inactive", "nothing in play")
	check_eq(_logged("solo.ended"), [{"match_id": id, "points": _score(frame), "highest_break":
			int(frame["highest_break"]), "strokes": 1, "why": "quit"}] as Array[Dictionary],
			"solo.ended once, with the one stroke judged")
	check(c.shot_finished(stroke["record"]).is_empty(), "the dropped stroke is not judged if it ends late")
	c.abandon()
	check_eq(_logged("solo.ended").size(), 1, "left once")
	_check_schema()
	_check_no_opponent(c)
	c.free()


func test_nothing_is_conceded_claimed_or_chosen() -> void:
	var c := _controller()
	check(c.start({"solo": true, "start": "open", "seed": 4}), "starts")
	_mark_log()
	for kind: String in ["concede_frame", "concede_match", "claim_frame"]:
		check(not c.open_to_person(kind), kind + " is not open")
		check(not c.call(kind), kind + " is refused")
		check(c.refusal().contains("solo frame"), "saying why: " + c.refusal())
	check_eq(_logged("match.refused").size(), 3, "each logged")
	check(not c.choose("play"), "no choice to make")
	check(not c.next_frame(), "no next frame")
	check(c.is_active() and c.person_to_play(), "the frame goes on")
	_check_schema()
	c.free()


func test_each_stroke_is_saved_as_struck_and_as_left() -> void:
	var e := _fake()
	var c := _controller(e)
	check(c.start({"solo": true, "start": "open"}), "starts: " + c.refusal())
	var config: Dictionary = _call(e, "start")[1]
	check_eq(config.get("solo"), true, "solo")
	check_eq(config.get("layout"), "open 1", "the one open table")
	check(int(config["best_of"]) == 1 and int(config["first_breaker"]) == 0, "best of 1, the person to break")
	check_eq(e.called(), ["start", "save_frame"], "saved at the start")
	var started := e.frame()
	e.reader_busy = true
	c.shot_started("s-1", {"n": 1})
	check_eq(e.called().slice(-2), ["reader_cancel", "save_frame"], "a reader's job dropped, then the frame saved as struck")
	var after := _solo_turn({"strokes": 1, "scores": [1, 0], "break_points": 1})
	e.judgements.append({"ok": true, "error": "", "judgement": {"calls": [], "penalty": 0}, "event": "none",
			"frame": after})
	_events.clear()
	c.shot_finished(null)
	check_eq(e.called().slice(-2), ["judge", "save_frame"], "judged, then saved as it left the frame")
	check_eq(_names(), ["table_changed:shot", "frame_changed", "history_changed", "turn_started"], "signals")
	check_eq(c.retake(), {"n": 1}, "retake")
	check_eq(_call(e, "restore_frame")[1], 2, "puts back the save made as the stroke was struck")
	check_eq(c.frame(), started, "the frame before it")
	check_eq(c.redo(), {}, "redo")
	check_eq(_call(e, "restore_frame")[1], 3, "puts back the save made after it")
	check_eq(c.frame(), after, "the frame after it")
	for kind: String in ["standin_shot", "standin_choice", "opponent_think", "opponent_choice", "decide"]:
		check(not e.called().has(kind), "never " + kind)
	c.free()


func test_a_refused_save_or_restore_is_logged_and_play_goes_on() -> void:
	var e := _fake()
	var c := _controller(e)
	check(c.start({"solo": true, "start": "rack"}), "starts")
	_mark_log()
	e.save_refusal = "the referee is away"
	c.shot_started("s-1", {"n": 1})
	e.save_refusal = ""
	e.judgements.append({"ok": true, "error": "", "judgement": {"calls": [], "penalty": 0}, "event": "none",
			"frame": _solo_turn({"strokes": 1})})
	c.shot_finished(null)
	var errors := _errors_with("save_frame")
	check(errors.size() == 1 and String(errors[0]["message"]).contains("the referee is away"),
			"the refusal logged with why: %s" % [errors])
	check_eq(c.retake(), {"n": 1}, "a retake goes back to the save made at the start")
	check_eq(_call(e, "restore_frame")[1], 1, "save 1")
	e.saved.clear()
	_events.clear()
	check_eq(c.redo(), {}, "a restore the engine refuses")
	check_eq(_errors_with("restore_frame").size(), 1, "is logged")
	check_eq(_names(), [] as Array[String], "and changes nothing")
	check_eq(c.solo_state()["index"], 0, "the state kept")
	check(c.can_redo(), "redo still offered")
	c.free()


func test_a_solo_frame_never_asks_the_stand_in() -> void:
	var e := _fake()
	e.standin_shots.append({"ok": true, "error": "", "places_cue": false, "cue": [], "nominated": "",
			"strike": {"aim_rad": 0.0, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 1.0}})
	var c := _controller(e)
	c.autoplay = true
	check(c.start({"solo": true, "start": "rack"}), "starts with autoplay on")
	check_eq(_last("turn_started"), ["turn_started", 0, true], "the person plays all the same")
	check_eq(c.waiting(), "shot", "waiting for his stroke")
	await _frames(3)
	check(not e.called().has("standin_shot"), "the stand-in is not asked")
	c.autoplay = false
	c.shot_started("s-1")
	# An engine that gave the stroke away in a solo frame: there is nobody to wait for.
	e.judgements.append({"ok": true, "error": "", "judgement": {"calls": [], "penalty": 0}, "event": "none",
			"frame": _solo_turn({"strokes": 1, "striker": 1})})
	_mark_log()
	_events.clear()
	c.shot_finished(null)
	check(_names().has("stalled"), "it stalls")
	check_eq(c.waiting(), "stalled", "waiting stalled")
	check_eq(_errors_with("only the person plays").size(), 1, "and logs why")
	c.retry_standin()
	await _frames(3)
	for kind: String in ["standin_shot", "standin_choice", "opponent_think", "opponent_choice", "decide"]:
		check(not e.called().has(kind), "never " + kind)
	c.free()


## Starts open tables until one gives a red to pot and then, with a colour named, a stroke `search`
## finds (search(colour) -> _find's answer); the red is played. {colour, found}, or {} after a
## failed check.
func _red_then(c: MatchController, search: Callable) -> Dictionary:
	var names: PackedStringArray = c.engine.exhibitions() if c.ensure_engine() else PackedStringArray()
	for i in mini(TABLES_TRIED, names.size()):
		check(c.start({"solo": true, "start": "open", "layout": names[i], "seed": i}), "starts " + names[i])
		var pre := c.frame()
		var reds: Array[int] = []
		for place in c.balls.size():
			if c.balls[place]["ball"] == "red":
				reds.append(place)
		var red := _find(c, reds, "", func(post: Dictionary) -> bool:
			return _score(post) == 1 and _fouls(post) == _fouls(pre) and not post["cue_in_hand"])
		if red.is_empty():
			continue
		_play(c, red)
		for colour in c.nominations():
			var found: Dictionary = search.call(colour)
			if not found.is_empty():
				_events.clear()
				return {"colour": colour, "found": found}
	check(false, "none of %d open tables gave the strokes wanted" % TABLES_TRIED)
	return {}


## The cue ball at each ball listed, straight and into each pocket, at a few paces: the first
## simulated stroke whose frame after, as judge_preview gives it, `wanted` takes ({record, shot_id}).
func _find(c: MatchController, targets: Array[int], nominated: String, wanted: Callable) -> Dictionary:
	var cue: Dictionary = c.balls[c.cue_ball]
	var from := Vector2(float(cue["x"]), float(cue["y"]))
	var r := float(OfsTable.dimensions()["ball_radius"])
	var aims: Array[float] = []
	for place in targets:
		if place < 0:
			continue
		var at := Vector2(float(c.balls[place]["x"]), float(c.balls[place]["y"]))
		aims.append((at - from).angle())
		for pocket in _pockets():
			aims.append((at - (pocket - at).normalized() * 2.0 * r - from).angle())
	return _find_aims(c, aims, nominated, wanted)


func _find_aims(c: MatchController, aims: Array[float], nominated: String, wanted: Callable,
		speeds: Array[float] = SPEEDS) -> Dictionary:
	for aim in aims:
		for speed in speeds:
			_shots += 1
			var shot_id := "solo-test-%d" % _shots
			var record := Physics.sim.simulate(c.balls, c.cue_ball, _strike(aim, speed), _shots, _context(shot_id))
			if record == null:
				continue
			var preview: Dictionary = c.engine.judge_preview(record, {"nominated": nominated})
			if preview.get("ok") == true and wanted.call(preview["frame"]):
				return {"record": record, "shot_id": shot_id}
	return {}


## A touch of the cue ball that reaches no ball and no pocket: a foul.
func _miss_everything(c: MatchController) -> Dictionary:
	var pre := c.frame()
	var aims: Array[float] = []
	for i in 24:
		aims.append(TAU * i / 24.0)
	return _find_aims(c, aims, c.nominated(), func(post: Dictionary) -> bool:
		return _fouls(post) == _fouls(pre) + 1 and not post["cue_in_hand"], [0.12, 0.2])


func _play(c: MatchController, found: Dictionary, setup: Dictionary = {}) -> Dictionary:
	c.shot_started(found["shot_id"], setup)
	return c.shot_finished(found["record"])


## The stand-in chooses the person's stroke, as the harness's autoplay would, and the controller
## plays it: the match as the stroke was struck.
func _standin(c: MatchController, setup: Dictionary) -> Dictionary:
	var stroke := _standin_stroke(c)
	var struck := c.match_state()
	if not stroke.is_empty():
		_play(c, stroke, setup)
	return struck


## The stand-in's stroke for the person, its cue ball placed and its colour named, simulated but
## not struck: {record, shot_id}, or {} after a failed check.
func _standin_stroke(c: MatchController) -> Dictionary:
	_shots += 1
	var shot_id := "solo-test-%d" % _shots
	var shot: Dictionary = c.engine.standin_shot(_shots, {"shot_id": shot_id})
	check(bool(shot.get("ok", false)) and not shot.has("decision"), "the stand-in gives a stroke: %s" % [shot])
	if bool(shot.get("places_cue", false)):
		var at: Array = shot["cue"]
		check(c.place_cue(Vector2(float(at[0]), float(at[1]))), "its cue ball is placed")
		c.confirm_cue()
	var nominated := str(shot.get("nominated", ""))
	if not nominated.is_empty():
		check(c.nominate(nominated, "harness"), "its colour is named")
	var record := Physics.sim.simulate(c.balls, c.cue_ball, shot.get("strike", {}), _shots, _context(shot_id))
	check(record != null, "simulated: " + Physics.sim.last_error())
	if record == null:
		return {}
	return {"record": record, "shot_id": shot_id}


func _controller(engine: Object = null) -> MatchController:
	var c := MatchController.new()
	c.engine = engine
	c.pace = 0.0
	_events.clear()
	c.table_changed.connect(func(balls: Array[Dictionary], cue: int, reason: StringName) -> void:
		_events.append(["table_changed", reason, balls, cue]))
	c.frame_changed.connect(func(frame: Dictionary) -> void: _events.append(["frame_changed", frame]))
	c.calls_made.connect(func(calls: Array, shot_id: String) -> void: _events.append(["calls_made", calls, shot_id]))
	c.turn_started.connect(func(player: int, person: bool) -> void: _events.append(["turn_started", player, person]))
	c.choice_needed.connect(func(options: Array[String]) -> void: _events.append(["choice_needed", options]))
	c.opponent_ready.connect(func(shot: Dictionary) -> void: _events.append(["opponent_ready", shot]))
	c.frame_ended.connect(func(_s: Dictionary, _m: Dictionary) -> void: _events.append(["frame_ended"]))
	c.match_ended.connect(func(_m: Dictionary) -> void: _events.append(["match_ended"]))
	c.stalled.connect(func(why: String) -> void: _events.append(["stalled", why]))
	c.history_changed.connect(func(can_undo: bool, can_redo: bool, can_retake: bool) -> void:
		_events.append(["history_changed", can_undo, can_redo, can_retake]))
	c.solo_ended.connect(func(summary: Dictionary) -> void: _events.append(["solo_ended", summary]))
	tree.root.add_child(c)
	return c


func _fake() -> FakeMatchEngine:
	var e := FakeMatchEngine.new()
	e.frame_view = _solo_turn({})
	e.ball_list = (e.frame_view["balls"] as Array).duplicate(true)
	return e


## The example frame view as a solo frame with nothing pending and the person to strike.
func _solo_turn(changes: Dictionary) -> Dictionary:
	var frame := _fixture(FRAME_VIEW) as Dictionary
	frame.merge({"solo": true, "pending": "none", "striker": 0, "free_ball": false, "scores": [0, 0], "strokes": 0,
			"break_points": 0, "highest_break": 0}, true)
	frame["view"]["nominations"] = []
	frame["view"]["options"] = [[], []]
	frame.merge(changes, true)
	return frame


## The controller's balls are the open table's, as exhibitions.json lists it.
func _check_layout(c: MatchController, layout: Dictionary, where: String) -> void:
	var want: Array = layout["balls"]
	check_eq(c.balls.size(), want.size(), where + ": the table's balls")
	for i in mini(c.balls.size(), want.size()):
		var got: Dictionary = c.balls[i]
		var listed: Dictionary = want[i]
		check(got["ball"] == listed["ball"] and int(got["index"]) == int(listed["index"])
				and is_equal_approx(float(got["x"]), float(listed["x"]))
				and is_equal_approx(float(got["y"]), float(listed["y"])), "%s: ball %d is %s, got %s" % [where, i, listed, got])
	check_eq(c.cue_ball, int(layout["cue_ball"]), where + ": its cue ball")


## Every check of a solo test ends with: the opponent was never asked to think or act.
func _check_no_opponent(c: MatchController) -> void:
	var driver := c.get_node("OpponentDriver") as OpponentDriver
	check(driver.last_call.is_empty() and not driver.is_waiting(), "the opponent driver was never asked: " + driver.last_call)
	check_eq(_logged("opponent.think").size(), 0, "no opponent.think")


func _score(frame: Dictionary) -> int:
	return int((frame.get("scores", [0, 0]) as Array)[0])


func _fouls(frame: Dictionary) -> int:
	return int((frame["stats"][0] as Dictionary).get("fouls", 0))


## Where `ball` is in the controller's list; -1 when it is not on the table.
func _place(c: MatchController, ball: String) -> int:
	for place in c.balls.size():
		if c.balls[place]["ball"] == ball:
			return place
	return -1


func _pockets() -> Array[Vector2]:
	var out: Array[Vector2] = []
	for pocket: Dictionary in Physics.table_shape().get("pockets", []):
		var at: Array = pocket["drop_centre"]
		out.append(Vector2(float(at[0]), float(at[1])))
	return out


func _strike(aim: float, speed: float) -> Dictionary:
	return {"aim_rad": aim, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": speed}


func _context(shot_id: String) -> Dictionary:
	return {"shot_id": shot_id, "mode": "match", "strike_mode": "harness"}


## The signals so far by name, table_changed with its reason.
func _names() -> Array[String]:
	var out: Array[String] = []
	for event in _events:
		out.append("table_changed:%s" % event[1] if event[0] == "table_changed" else String(event[0]))
	return out


func _last(name: String) -> Array:
	for i in range(_events.size() - 1, -1, -1):
		if _events[i][0] == name:
			return _events[i]
	check(false, name + " was not sent")
	return [name, null, null, null]


func _call(e: FakeMatchEngine, method: String) -> Array:
	for i in range(e.calls.size() - 1, -1, -1):
		if e.calls[i][0] == method:
			return e.calls[i]
	check(false, "%s was never called" % method)
	return [method, null]


func _frames(count: int) -> void:
	for i in count:
		await tree.process_frame


func _fixture(path: String) -> Variant:
	return JSON.parse_string(FileAccess.get_file_as_string(path))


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
		else:
			check(false, "a log line that is not JSON: " + line.left(120))
	return out


## The data of each `event` line since _mark_log, numbers that are whole as ints.
func _logged(event: String) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for line in _lines():
		if line.get("event") == event:
			var data: Dictionary = line.get("data", {})
			for key: Variant in data:
				if data[key] is float and data[key] == floorf(data[key]):
					data[key] = int(data[key])
			found.append(data)
	return found


func _errors_with(text: String) -> Array[Dictionary]:
	return _logged("app.error").filter(func(data: Dictionary) -> bool: return String(data["message"]).contains(text))


## Every line since _mark_log against log_schema.json, as tools/check_logs.py reads it.
func _check_schema() -> void:
	var events: Dictionary = (_fixture(SCHEMA_PATH) as Dictionary)["events"]
	for line in _lines():
		var event := str(line.get("event"))
		if not events.has(event):
			check(false, "an event the schema does not have: " + event)
			continue
		var spec: Dictionary = events[event]
		check_eq(line.get("subsystem"), spec["subsystem"], event + ": subsystem")
		check((spec["levels"] as Array).has(line.get("level")), "%s: level %s" % [event, line.get("level")])
		var data: Dictionary = line.get("data", {})
		var fields: Dictionary = spec["fields"]
		for key: String in data:
			check(fields.has(key), "undeclared field %s on %s" % [key, event])
		for field: String in fields:
			if not data.has(field):
				check(not bool(fields[field].get("required", false)), "%s: missing %s" % [event, field])
				continue
			check(_fits(data[field], fields[field].get("type", "any")),
					"%s: %s is not %s: %s" % [event, field, fields[field].get("type"), str(data[field]).left(80)])


func _fits(value: Variant, type: String) -> bool:
	match type:
		"integer":
			return value is float and value == floorf(value)
		"number":
			return value is float
		"string":
			return value is String
		"boolean":
			return value is bool
		"object":
			return value is Dictionary
		"array":
			return value is Array
	return true
