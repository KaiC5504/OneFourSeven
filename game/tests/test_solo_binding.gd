extends TestCase
## OfsMatch's solo frame and frame save and restore on the real engine: a solo start from the rack
## or an open table and its refusals, a saved frame put back to the last bit, undo and redo, every
## refusal of save and restore, and what start and abandon forget.

const REFEREE_PATH := "res://data/referee_params.json"
const STANDIN_PATH := "res://data/standin_params.json"
const BEGINNER_PATH := "res://data/opponent_beginner.json"
const MAXIMUM_PATH := "res://data/opponent_maximum.json"
const EXHIBITIONS_PATH := "res://data/exhibitions.json"
const PERSON_PATH := "res://data/opponent_person.json"
const SCHEMA_PATH := "res://data/log_schema.json"
## Inside the D, clear of the baulk colours.
const IN_THE_D := Vector2(-1.2, 0.1)
const ANSWER_WAIT_MS := 15000

var _log_start := 0
var _matches := 0


func test_a_solo_frame_starts_from_the_rack_with_player_0_to_break() -> void:
	var m := _opponent()
	var pair := _opponent()
	var lots_to_1 := 0
	for first_breaker: int in [-1, 0, 1]:
		for seed in range(1, 7):
			var where := "first_breaker %d, seed %d" % [first_breaker, seed]
			var config := _solo(seed)
			config["first_breaker"] = first_breaker
			check_eq(m.start_refusal(config), "", where + ": start_refusal takes it")
			_mark_log()
			var id := _match_id()
			var started := m.start(config, id)
			check_eq(started.get("ok"), true, where + ": starts: " + str(started.get("error")))
			var frame := m.frame()
			check_eq(frame.get("striker"), 0, where + ": player 0 breaks")
			check_eq(int(m.match_state().get("breaker", -1)), 0, where + ": and is the frame's breaker")
			check_eq(frame.get("cue_in_hand"), true, where + ": the cue ball in hand")
			check_eq(frame.get("pending"), "none", where + ": nothing pending")
			check_eq(frame.get("scores"), [0, 0], where + ": no score")
			check_eq(frame.get("on"), {"kind": "red"}, where + ": red on")
			check_eq(pair.start(_config(1, first_breaker, seed), _match_id()).get("ok"), true, where + ": a match")
			check_eq(m.balls(), pair.balls(), where + ": the rack a match with the same seed lays")
			check_eq(m.cue_ball(), pair.cue_ball(), where + ": the same cue ball")
			if int(pair.frame()["striker"]) == 1:
				lots_to_1 += 1
			var lines := _logged("match.started")
			check_eq(lines.size(), 2, where + ": match.started for each")
			if lines.size() == 2:
				check_eq(lines[0].get("match_id"), id, where + ": the solo frame's")
				check_eq(int(lines[0].get("breaker", -1)), 0, where + ": breaker 0 logged")
				check(not lines[0].has("level") and not lines[0].has("exhibition"), where + ": no level, no exhibition")
			check_eq(_logged("exhibition.started").size(), 0, where + ": not an exhibition")
			_check_schema()
	check(lots_to_1 > 0, "some of these would have player 1 break in a match: %d" % lots_to_1)
	var plain := _config(1, 0, 3)
	plain["solo"] = false
	check_eq(m.start(plain, _match_id()).get("ok"), true, "solo false is a match")
	plain["layout"] = ""
	check_eq(m.start(plain, _match_id()).get("ok"), true, "and layout \"\" names no table")


func test_a_solo_frame_starts_from_an_open_table() -> void:
	var m := _opponent()
	var layouts: Array = (_fixture(EXHIBITIONS_PATH) as Dictionary)["layouts"]
	check_eq(Array(m.exhibitions()), layouts.map(func(l: Dictionary) -> String: return l["name"]), "the open tables")
	for index: int in [0, layouts.size() - 1]:
		var layout: Dictionary = layouts[index]
		var name: String = layout["name"]
		for first_breaker: int in [-1, 1]:
			var where := "%s, first_breaker %d" % [name, first_breaker]
			var config := _solo(9)
			config["first_breaker"] = first_breaker
			config["layout"] = name
			check_eq(m.start_refusal(config), "", where + ": start_refusal takes it")
			_mark_log()
			check_eq(m.start(config, _match_id()).get("ok"), true, where + ": starts: " + m.last_error())
			var balls := m.balls()
			var want: Array = layout["balls"]
			check_eq(balls.size(), want.size(), where + ": the table's balls")
			for i in mini(balls.size(), want.size()):
				var got: Dictionary = balls[i]
				var listed: Dictionary = want[i]
				check(got["ball"] == listed["ball"] and int(got["index"]) == int(listed["index"]) and
						is_equal_approx(float(got["x"]), float(listed["x"])) and
						is_equal_approx(float(got["y"]), float(listed["y"])),
						"%s: ball %d is %s, got %s" % [where, i, str(listed), str(got)])
			check_eq(m.cue_ball(), int(layout["cue_ball"]), where + ": its cue ball")
			var frame := m.frame()
			check_eq(frame.get("striker"), 0, where + ": player 0 to strike")
			check_eq(frame.get("cue_in_hand"), false, where + ": the cue ball where it lies")
			check_eq(frame.get("on"), {"kind": "red"}, where + ": red on")
			check_eq(frame.get("pending"), "none", where + ": nothing pending")
			check_eq(frame.get("scores"), [0, 0], where + ": no score")
			check_eq(_logged("exhibition.started").size(), 0, where + ": not an exhibition")
			_check_schema()


func test_solo_configs_that_are_refused() -> void:
	var m := _opponent()
	check_eq(m.start(_solo(5), _match_id()).get("ok"), true, "a solo frame in progress")
	var before := m.match_state()
	var cases := {
		"best of 3": [{"best_of": 3}, "a solo frame is one frame, not best of 3"],
		"a level": [{"level": "beginner"}, "a solo frame has no opponent"],
		"an exhibition": [{"exhibition": 0}, "a solo frame is not an exhibition"],
		"an unknown layout": [{"layout": "nowhere"}, "\"layout\" nowhere is not one of the"],
		"a layout that is not a name": [{"layout": 3}, "\"layout\" is not an open table's name"],
		"solo not a bool": [{"solo": "yes"}, "\"solo\" is not a bool"],
		"a layout with solo false": [{"solo": false, "layout": m.exhibitions()[0]}, "is for a solo frame"],
		"a layout without solo": [{"solo": null, "layout": m.exhibitions()[0]}, "is for a solo frame"],
	}
	_mark_log()
	for name: String in cases:
		var c: Array = cases[name]
		var config := _solo(6)
		var changes: Dictionary = c[0]
		# null takes the key out.
		for key: String in changes:
			if changes[key] == null:
				config.erase(key)
			else:
				config[key] = changes[key]
		var refusal := m.start_refusal(config)
		check(refusal.contains(c[1]), "%s: start_refusal says why: %s" % [name, refusal])
		var started := m.start(config, "never")
		check_eq(started.get("ok"), false, name + " is refused")
		check_eq(started.get("error"), refusal, name + ": start gives start_refusal's reason")
		check_eq(m.last_error(), refusal, name + ": and so does last_error")
	check_eq(m.match_state(), before, "the solo frame in progress is as it was")
	check_eq(_logged("match.started").size(), 0, "nothing started")
	check_eq(_logged_what("OfsMatch.start").size(), cases.size(), "each refusal logged as rules.invalid")
	_check_schema()

	var no_level := _solo(7)
	no_level["level"] = ""
	check_eq(m.start(no_level, _match_id()).get("ok"), true, "level \"\" is no opponent")
	var bare := _engine()
	var on_bare := _solo(8)
	on_bare["layout"] = "open 1"
	check(bare.start_refusal(on_bare).contains("not one of the 0 open tables"),
			"no open tables before configure_opponent: " + bare.start_refusal(on_bare))


func test_save_judge_restore_gives_back_the_frame_to_the_last_bit() -> void:
	var m := _opponent()
	check_eq(m.start(_solo(147), _match_id()).get("ok"), true, "starts")
	check_eq(m.place_cue(IN_THE_D.x, IN_THE_D.y).get("ok"), true, "the cue ball is placed")
	_mark_log()
	var id := m.save_frame()
	check_eq(id, 1, "the first save is 1: " + m.last_error())
	check_eq(m.last_error(), "", "no error")
	var frame := m.frame()
	var balls := m.balls()
	var cue_ball := m.cue_ball()
	var state := m.match_state()
	var record := Physics.sim.simulate(balls, cue_ball, _strike(_aim_at_the_pack(balls, cue_ball), 3.0), 11,
			_context("break-off"))
	check(record != null, "the break-off is simulated: " + Physics.sim.last_error())
	if record == null:
		return
	var first := m.judge(record, {"nominated": ""}, {"shot_id": "break-off"})
	check_eq(first.get("ok"), true, "and judged: " + str(first.get("error")))
	check_eq(int(m.frame()["strokes"]), 1, "one stroke played")
	check(m.frame() != frame and m.balls() != balls, "the frame and balls moved on")

	var restored := m.restore_frame(id)
	check_eq(restored.get("ok"), true, "restored: " + str(restored.get("error")))
	check_eq(restored.get("error"), "", "no error")
	check_eq(restored.get("frame"), m.frame(), "the frame handed back is frame()")
	check_eq(m.frame(), frame, "frame() as it was at the save")
	check_eq(m.balls(), balls, "balls() as they were")
	check_eq(m.cue_ball(), cue_ball, "cue_ball() as it was")
	check_eq(m.match_state(), state, "the whole match as it was")
	check(var_to_bytes(m.frame()) == var_to_bytes(frame), "frame() the same to the last bit")
	check(var_to_bytes(m.balls()) == var_to_bytes(balls), "balls() the same to the last bit")
	check(var_to_bytes(m.match_state()) == var_to_bytes(state), "match_state() the same to the last bit")

	var second := m.judge(record, {"nominated": ""}, {"shot_id": "break-off-again"})
	check_eq(second.get("ok"), true, "the same stroke is judged again: " + str(second.get("error")))
	check_eq(second.get("judgement"), first.get("judgement"), "the same judgement")
	check_eq(second.get("event"), first.get("event"), "the same event")
	check_eq(second.get("frame"), first.get("frame"), "and the same frame after it")
	var decisions := _logged("rules.decision")
	check_eq(decisions.size(), 2, "rules.decision for each")
	if decisions.size() == 2:
		check_eq(decisions[1]["pre"], decisions[0]["pre"], "judged from the same frame")
		check_eq(decisions[1]["post_hash"], decisions[0]["post_hash"], "to the same frame")
	check_eq(_logged("rules.invalid").size(), 0, "nothing refused")
	check_eq(_logged("app.error").size(), 0, "nothing threw")
	_check_schema()


func test_undo_then_redo() -> void:
	var m := _opponent()
	var config := _solo(21)
	config["layout"] = m.exhibitions()[0]
	check_eq(m.start(config, _match_id()).get("ok"), true, "starts from an open table")
	var first := m.save_frame()
	var states: Array[Dictionary] = [m.match_state()]
	check_eq(first, 1, "saved before the first stroke")
	var played := _clean_stroke(m, "one")
	check(played.get("ok") == true, "the first stroke is judged: %s" % [played])
	var second := m.save_frame()
	states.append(m.match_state())
	check_eq(second, 2, "saved before the second: " + m.last_error())
	played = _clean_stroke(m, "two")
	check(played.get("ok") == true, "the second stroke is judged: %s" % [played])
	var latest := m.match_state()
	check(latest != states[1] and states[1] != states[0], "each stroke moved the match on")

	check_eq(m.restore_frame(first).get("ok"), true, "undo to the first: " + m.last_error())
	check_eq(m.match_state(), states[0], "the first save's match")
	check_eq(m.restore_frame(second).get("ok"), true, "redo to the second: " + m.last_error())
	check_eq(m.match_state(), states[1], "the second save's match")
	check(var_to_bytes(m.match_state()) == var_to_bytes(states[1]), "to the last bit")
	check_eq(m.restore_frame(first).get("ok"), true, "undo again")
	check_eq(m.match_state(), states[0], "back to the first")
	check_eq(m.save_frame(), 3, "a save after undoing counts on from the last id")
	check_eq(m.restore_frame(second).get("ok"), true, "and the saves after the restored one are kept")
	check_eq(m.match_state(), states[1], "the second's match again")
	check_eq(m.restore_frame(3).get("ok"), true, "the third, made after the undo")
	check_eq(m.match_state(), states[0], "is the first's match")


func test_save_and_restore_refusals() -> void:
	var unready := OfsMatch.new()
	check_eq(unready.save_frame(), -1, "no save before configure")
	check(unready.last_error().contains("not configured"), "last_error says so: " + unready.last_error())
	check_eq(unready.restore_frame(1).get("ok"), false, "nor a restore")

	var m := _reader()
	_mark_log()
	check_eq(m.save_frame(), -1, "no save before a match")
	check(m.last_error().contains("no match"), "last_error says so: " + m.last_error())
	var none := m.restore_frame(1)
	check(none.get("ok") == false and str(none.get("error")).contains("no match"), "nor a restore: %s" % [none])

	check_eq(m.start(_solo(31), _match_id()).get("ok"), true, "a solo frame starts")
	for id: int in [1, 0, -1]:
		var unknown := m.restore_frame(id)
		check(unknown.get("ok") == false and str(unknown.get("error")).contains("was not saved"),
				"id %d with nothing saved: %s" % [id, unknown])
	check_eq(m.save_frame(), 1, "a save: " + m.last_error())
	var past := m.restore_frame(2)
	check(past.get("ok") == false and str(past.get("error")).contains("frame 2 was not saved"), "an id past the last: %s" % [past])
	var saved := m.match_state()

	check(m.opponent_think("beginner", 1, {"shot_id": "thinking"}, {"max_ms": 0}), "a level thinks: " + m.last_error())
	check_eq(m.save_frame(), -1, "no save while a level thinks")
	check(m.last_error().contains("opponent_take or opponent_cancel"), "last_error says so: " + m.last_error())
	var thinking := m.restore_frame(1)
	check(thinking.get("ok") == false and str(thinking.get("error")).contains("opponent_take"), "nor a restore: %s"
			% [thinking])
	var answer := await _answer(m)
	check_eq(answer.get("ok"), true, "its answer is taken")
	check_eq(m.save_frame(), 2, "then a save is made")
	check(m.opponent_think("beginner", 2, {"shot_id": "cancelled"}, {"max_ms": 0}), "thinks again")
	m.opponent_cancel("the test")
	check_eq(m.restore_frame(1).get("ok"), true, "and a restore once it is cancelled: " + m.last_error())

	check(m.reader_think(m.balls(), m.cue_ball(), {"kind": "red"}, 3), "the reader thinks: " + m.last_error())
	check_eq(m.save_frame(), -1, "no save while the reader thinks")
	check(m.last_error().contains("reader_take or reader_cancel"), "last_error says so: " + m.last_error())
	var reading := m.restore_frame(1)
	check(reading.get("ok") == false and str(reading.get("error")).contains("reader_take"), "nor a restore: %s"
			% [reading])
	m.reader_cancel()
	check_eq(m.save_frame(), 3, "a save once it is cancelled: " + m.last_error())
	check_eq(m.match_state(), saved, "no refusal changed the match")

	var pair := _opponent()
	check_eq(pair.start(_config(3, 0, 32), _match_id()).get("ok"), true, "a match starts")
	check_eq(pair.place_cue(IN_THE_D.x, IN_THE_D.y).get("ok"), true, "the cue ball is placed")
	var before_foul := pair.save_frame()
	var before := pair.match_state()
	check_eq(_play(pair, _strike(PI, 0.2), "foul").get("ok"), true, "a stroke that hits nothing is judged")
	check_eq(pair.frame().get("pending"), "after_foul", "and leaves a choice")
	check_eq(pair.save_frame(), -1, "no save while a decision is pending")
	check(pair.last_error().contains("decision to make"), "last_error says so: " + pair.last_error())
	check_eq(pair.restore_frame(before_foul).get("ok"), true, "a restore takes the foul back: " + pair.last_error())
	check_eq(pair.match_state(), before, "and its choice with it")

	check_eq(pair.decide("concede_frame", 0).get("ok"), true, "player 0 concedes the frame: " + pair.last_error())
	check(bool(pair.frame()["over"]) and pair.in_progress(), "the frame is over, the match goes on")
	check_eq(pair.save_frame(), -1, "no save with the frame over")
	check(pair.last_error().contains("is over"), "last_error says so: " + pair.last_error())
	check_eq(pair.restore_frame(before_foul).get("ok"), true, "a restore puts the frame back in play")
	check_eq(pair.match_state(), before, "frames, history and all")

	check_eq(pair.decide("concede_match", 0).get("ok"), true, "player 0 concedes the match: " + pair.last_error())
	check_eq(pair.save_frame(), -1, "no save once the match is over")
	check(pair.last_error().contains("match is over"), "last_error says so: " + pair.last_error())
	var over := pair.restore_frame(before_foul)
	check(over.get("ok") == false and str(over.get("error")).contains("match is over"), "nor a restore: %s" % [over])

	m.abandon()
	check_eq(m.save_frame(), -1, "no save once abandoned")
	var abandoned := m.restore_frame(1)
	check(abandoned.get("ok") == false and str(abandoned.get("error")).contains("abandoned"), "nor a restore: %s"
			% [abandoned])
	var saves := _logged_what("OfsMatch.save_frame")
	var restores := _logged_what("OfsMatch.restore_frame")
	check_eq(saves.size(), 7, "each refused save logged as rules.invalid")
	check_eq(restores.size(), 9, "and each refused restore")
	for line in restores:
		check(str(line.get("detail")).contains("\"id\""), "with the id asked for: %s" % [line])
	_check_schema()


func test_start_and_abandon_forget_the_saves() -> void:
	var m := _opponent()
	check_eq(m.start(_solo(41), _match_id()).get("ok"), true, "starts")
	check_eq(m.save_frame(), 1, "a save")
	check_eq(m.save_frame(), 2, "another")
	check_eq(m.start(_solo(42), _match_id()).get("ok"), true, "a new solo frame")
	check(str(m.restore_frame(1).get("error")).contains("was not saved"), "start forgets them")
	check_eq(m.save_frame(), 1, "and ids start again from 1")
	var kept := m.match_state()
	check_eq(m.save_frame(), 2, "another save")
	var refused := _solo(43)
	refused["best_of"] = 5
	check_eq(m.start(refused, "never").get("ok"), false, "a refused start")
	check_eq(m.restore_frame(1).get("ok"), true, "keeps the saves: " + m.last_error())
	check_eq(m.match_state(), kept, "and the frame they were saved from")
	m.abandon()
	check_eq(m.restore_frame(1).get("ok"), false, "abandon ends the frame")
	check_eq(m.start(_solo(44), _match_id()).get("ok"), true, "a new solo frame")
	check(str(m.restore_frame(1).get("error")).contains("was not saved"), "with nothing saved")
	check_eq(m.save_frame(), 1, "ids from 1")


func test_a_restore_puts_back_the_147s_watch_on_its_maximum() -> void:
	var m := _opponent()
	var config := _config(1, 0, 52)
	config["level"] = "maximum"
	config["exhibition"] = 0
	config["person"] = 0
	check_eq(m.start(config, _match_id()).get("ok"), true, "an exhibition starts: " + m.last_error())
	_mark_log()
	check(m.opponent_think("maximum", 70, {"shot_id": "lost"}, {"max_sims": 300, "max_ms": 0}),
			"the 147 thinks: " + m.last_error())
	check_eq((await _answer(m)).get("ok"), true, "and answers")
	check_eq(m.save_frame(), 1, "its stroke in hand, the match is saved: " + m.last_error())
	# Its stroke is not played: a touch that reaches no ball is, and the break ends on it.
	check_eq(_nudge(m, "lost").get("ok"), true, "the touch is judged")
	check_eq(m.restore_frame(1).get("ok"), true, "restored: " + m.last_error())
	check_eq(_nudge(m, "lost").get("ok"), true, "the same touch is judged again")
	var states: Array = _logged("opponent.maximum").map(func(l: Dictionary) -> String: return l["state"])
	check_eq(states, ["on", "gone", "gone"], "the maximum was on again after the restore, and lost again")
	_check_schema()


## Waits for the core's solo rules (docs/practice-progress.md, "The solo frame, exactly"): until
## they are merged a solo frame is judged as a match and frame() has no "solo", so this says so
## and stops.
func test_solo_judging_a_miss_leaves_player_0_at_the_table() -> void:
	var m := _opponent()
	_mark_log()
	check_eq(m.start(_solo(61), _match_id()).get("ok"), true, "starts")
	if not m.frame().has("solo"):
		print("    SKIPPED until the core's solo rules are merged: frame() has no \"solo\"")
		return
	check_eq(m.frame().get("solo"), true, "frame() says solo")
	check(m.frame().has("highest_break"), "and carries the highest break")
	check_eq((m.match_state()["config"] as Dictionary).get("solo"), true, "the config says solo")
	var started := _logged("match.started")
	check(started.size() == 1 and (started[0]["config"] as Dictionary).get("solo") == true,
			"match.started's config says solo: %s" % [started])
	check_eq(m.place_cue(IN_THE_D.x, IN_THE_D.y).get("ok"), true, "the cue ball is placed")
	var judged := _play(m, _strike(PI, 0.2), "miss")
	check_eq(judged.get("ok"), true, "a stroke that hits nothing is judged: " + str(judged.get("error")))
	check(not (judged.get("judgement", {}).get("fouls", []) as Array).is_empty(), "a foul")
	var frame := m.frame()
	check_eq(frame.get("striker"), 0, "player 0 still at the table")
	check_eq(frame.get("pending"), "none", "nothing pending")
	check_eq(frame.get("scores"), [0, 0], "the penalty goes to nobody")
	check_eq(frame.get("break_points"), 0, "no break")
	check_eq(frame["view"]["options"][1], [], "no choice for a player who isn't there")
	check_eq(m.save_frame(), 1, "the next stroke can be saved: " + m.last_error())
	_check_schema()


## Strikes at the balls on, nearest first, until a stroke leaves the frame in play with nothing
## pending, and has it judged: judge's answer, or {} when none does.
func _clean_stroke(m: OfsMatch, shot_id: String) -> Dictionary:
	var balls := m.balls()
	var cue: Dictionary = balls[m.cue_ball()]
	var from := Vector2(cue["x"], cue["y"])
	var targets: Array[Vector2] = []
	for place: Variant in m.frame()["view"]["on_places"]:
		var b: Dictionary = balls[int(place)]
		targets.append(Vector2(b["x"], b["y"]))
	targets.sort_custom(func(a: Vector2, b: Vector2) -> bool: return from.distance_to(a) < from.distance_to(b))
	for at: Vector2 in targets.slice(0, 6):
		for speed: float in [1.2, 2.0]:
			var record := Physics.sim.simulate(balls, m.cue_ball(), _strike((at - from).angle(), speed), 5,
					_context(shot_id))
			if record == null:
				continue
			var preview := m.judge_preview(record, {"nominated": ""})
			var after: Dictionary = preview.get("frame", {})
			if preview.get("ok") == true and after.get("pending") == "none" and not bool(after.get("over", true)):
				return m.judge(record, {"nominated": ""}, {"shot_id": shot_id})
	check(false, shot_id + ": no stroke at the nearest balls on leaves nothing pending")
	return {}


## The striker's cue ball touched away from the nearest ball, too softly to reach any: judged.
func _nudge(m: OfsMatch, shot_id: String) -> Dictionary:
	var balls := m.balls()
	var cue: Dictionary = balls[m.cue_ball()]
	var from := Vector2(cue["x"], cue["y"])
	var nearest := Vector2.ZERO
	var best := INF
	for i in balls.size():
		var at := Vector2(balls[i]["x"], balls[i]["y"])
		if i != m.cue_ball() and from.distance_to(at) < best:
			best = from.distance_to(at)
			nearest = at
	return _play(m, _strike((from - nearest).angle(), 0.03), shot_id)


## Simulates `strike` from the match's balls and has it judged: judge's answer.
func _play(m: OfsMatch, strike: Dictionary, shot_id: String) -> Dictionary:
	var record := Physics.sim.simulate(m.balls(), m.cue_ball(), strike, 9, _context(shot_id))
	check(record != null, shot_id + ": simulated: " + Physics.sim.last_error())
	if record == null:
		return {}
	return m.judge(record, {"nominated": ""}, {"shot_id": shot_id})


## The aim from the cue ball at the red furthest up the table on its side.
func _aim_at_the_pack(balls: Array, cue_ball: int) -> float:
	var cue: Dictionary = balls[cue_ball]
	var target := {}
	for b: Dictionary in balls:
		if b["ball"] != "red" or signf(b["y"]) != signf(cue["y"]):
			continue
		if target.is_empty() or float(b["x"]) > float(target["x"]) + 1e-3 or (
				absf(float(b["x"]) - float(target["x"])) <= 1e-3 and absf(b["y"]) > absf(target["y"])):
			target = b
	check(not target.is_empty(), "a red to aim at")
	if target.is_empty():
		return 0.0
	return atan2(float(target["y"]) - float(cue["y"]), float(target["x"]) - float(cue["x"]))


## Polls opponent_take each frame until the answer is there.
func _answer(m: OfsMatch) -> Dictionary:
	var deadline := Time.get_ticks_msec() + ANSWER_WAIT_MS
	while Time.get_ticks_msec() < deadline:
		var got := m.opponent_take()
		if not got.is_empty():
			return got
		await tree.process_frame
	check(false, "no answer within %d ms" % ANSWER_WAIT_MS)
	return {}


## A configured engine without the opponent's files.
func _engine() -> OfsMatch:
	var m := OfsMatch.new()
	check(m.configure(Physics.sim, _text(REFEREE_PATH), _text(STANDIN_PATH)), "configure: " + m.last_error())
	return m


## A configured engine with both levels and the open tables.
func _opponent() -> OfsMatch:
	var m := _engine()
	check(m.configure_opponent({"beginner": _text(BEGINNER_PATH), "maximum": _text(MAXIMUM_PATH)},
			_text(EXHIBITIONS_PATH)), "configure_opponent: " + m.last_error())
	return m


## An engine with the levels and the reader.
func _reader() -> OfsMatch:
	var m := _opponent()
	check(m.configure_reader(_text(PERSON_PATH)), "configure_reader: " + m.last_error())
	return m


func _solo(seed: int) -> Dictionary:
	var config := _config(1, 0, seed)
	config["solo"] = true
	return config


func _match_id() -> String:
	_matches += 1
	return "solo-binding-m%d" % _matches


func _config(best_of: int, first_breaker: int, seed: int) -> Dictionary:
	return {"best_of": best_of, "first_breaker": first_breaker, "seed": seed, "concede_any_time": [true, false]}


func _strike(aim: float, speed: float) -> Dictionary:
	return {"aim_rad": aim, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": speed}


func _context(shot_id: String) -> Dictionary:
	return {"shot_id": shot_id, "mode": "match", "strike_mode": "harness"}


func _text(path: String) -> String:
	return FileAccess.get_file_as_string(path)


func _fixture(path: String) -> Variant:
	return JSON.parse_string(_text(path))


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


func _logged(event: String) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for line in _lines():
		if line.get("event") == event:
			found.append(line.get("data", {}))
	return found


func _logged_what(what: String) -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for data in _logged("rules.invalid"):
		if data.get("what") == what:
			found.append(data)
	return found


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
