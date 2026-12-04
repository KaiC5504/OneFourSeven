class_name FilmedShots
extends Node
## The filmed shots screen's sequence (design 6.2 to 6.4), with no table of its own: its signals
## say what to put on the table and when to play the filmed strike, and main reports each shot
## back through shot_finished. Watching steps through a break; Your shot hands a shot to the
## player and judges his attempt against the film. Sets come from FilmBreak.

signal set_up(shot: Dictionary, how: String)
signal play(shot: Dictionary)
signal strip_changed(info: Dictionary)
signal marks_changed(marks: Dictionary)
signal summary(info: Dictionary)
signal closed(why: String)

## Between a watched shot's balls stopping and the cut to the next.
const PAUSE_S := 0.8

var _set := {}
var _shots: Array[Dictionary] = []
var _name := ""
var _is_break := false
var _i := 0
## closed, watching, paused, yours, show_me.
var _mode := "closed"
## ready (on the table, not struck by the film), moving (the filmed strike is playing), done (it
## has finished), after (Your shot: the table is no longer the position).
var _phase := ""
var _closed_why := ""
var _wait_s := -1.0
var _revealed := false
var _counted := false
var _result := ""
var _last_strip := {}
var _last_marks := {}


func _ready() -> void:
	set_process(_wait_s >= 0.0)


func _process(delta: float) -> void:
	advance(delta)


## Opens a set at shot `at` (from 1). A break opens watching when asked; the pro shots always open
## as the player's. A set that failed to load, or one with a shot that lacks what it needs, closes
## at once with closed("error").
func open(film_set: Dictionary, at: int, watching: bool) -> void:
	_reset()
	_set = film_set
	_name = str(film_set.get("set", ""))
	_is_break = _name != FilmBreak.PRO_SHOTS
	if film_set.has("error"):
		_close("error", at)
		return
	var listed: Variant = film_set.get("shots")
	if not listed is Array or (listed as Array).is_empty():
		_log_error("the set has no shots", 0, "")
		_close("error", at)
		return
	for k: int in (listed as Array).size():
		var entry: Variant = (listed as Array)[k]
		var why := _problem(entry)
		if not why.is_empty():
			var position_name := str((entry as Dictionary).get("position", "")) if entry is Dictionary else ""
			_log_error("shot %d (%s) %s" % [k + 1, position_name, why], k + 1, position_name)
			_close("error", at)
			return
	_shots.assign(listed)
	if at < 1 or at > _shots.size():
		_log_error("opened at shot %d of %d" % [at, _shots.size()], 0, "")
		_shots.clear()
		_close("error", at)
		return
	Log.info("freetable", "film.opened", {"set": _name, "shots": _shots.size(), "at": at})
	if watching and _is_break:
		_watch(at - 1)
	else:
		_yours(at - 1)


## Takes a control of the strip. One not on offer now, or dimmed, is ignored (false).
func press(control: String) -> bool:
	if not control in _controls() or control in _dimmed():
		return false
	if control == "close":
		_close("back", _i + 1)
		return true
	Log.info("ui", "film.control", {"set": _name, "n": _i + 1, "control": control})
	match control:
		"back":
			_step(_i - 1)
		"forward":
			if _i == _shots.size() - 1:
				_finish()
			else:
				_step(_i + 1)
		"pause":
			_mode = "paused"
			_stop_wait()
			_emit_view()
		"resume":
			_mode = "watching"
			if _phase == "ready":
				_start()
			elif _phase == "done":
				_next()
			else:
				_emit_view()
		"your_shot":
			_yours(_i)
		"watch":
			_watch(_i)
		"again":
			_mode = "yours"
			_show("yours")
		"show_me":
			_mode = "show_me"
			_revealed = true
			_show("show_me")
			_start()
		"next":
			_yours(_i + 1)
	return true


## The shot set up last has finished: {"demo", "shot_id", "potted" (indices into the shot's balls),
## "cue_potted", "cue_stop"}. {"error": why} instead says the filmed strike could not be played.
## Main must not report a shot it abandoned for the next set_up.
func shot_finished(result: Dictionary) -> void:
	var filmed := _phase == "moving" and _mode in ["watching", "paused", "show_me"]
	var players := _phase == "ready" and _mode == "yours"
	if result.has("error") and (filmed or players):
		_log_error(str(result["error"]), _i + 1, str(_shots[_i]["position"]))
		if players:
			return
	elif not (filmed and result.get("demo") == true) and not (players and result.get("demo") == false):
		# A stroke from where his attempt left the balls is not an attempt at the filmed shot.
		if not (_mode == "yours" and _phase == "after" and result.get("demo") == false):
			_warn("a %s result at shot %d while %s (%s) was ignored" % [
					"filmed" if result.get("demo") == true else "player's", _i + 1, _mode, _phase])
		return
	if players:
		_judge(result)
		return
	_phase = "done"
	_counted = not result.has("error")
	if _mode == "watching":
		_wait(PAUSE_S)
	elif _mode == "show_me":
		_mode = "yours"
		_phase = "after"
	_emit_view()


## A ball dropped while a filmed strike plays (`index` into the shot's balls): the shot's own ball
## counts in the break at once, as its value floats up out of the pocket.
func ball_potted(index: int) -> void:
	if _phase != "moving" or _mode not in ["watching", "paused", "show_me"] or _counted \
			or index != int(_shots[_i]["object_ball"]):
		return
	_counted = true
	_emit_view()


## Runs the pause between watched shots; _process calls it while one is pending.
func advance(delta: float) -> void:
	if _wait_s < 0.0:
		return
	_wait_s -= delta
	if _wait_s > 0.0:
		return
	_stop_wait()
	if _mode == "watching" and _phase == "done":
		_next()


## closed, watching, paused, yours or show_me.
func mode() -> String:
	return _mode


## Whether the view button shows: while a filmed strike is watched (design 6.1).
func view_shown() -> bool:
	return _mode in ["watching", "paused", "show_me"]


func state() -> Dictionary:
	var in_hand := _mode != "closed" and _i >= 0 and _i < _shots.size()
	return {"open": _mode != "closed", "set": _name, "mode": _mode, "why": _closed_why,
			"n": _i + 1 if in_hand else 0, "of": _shots.size(),
			"position": str(_shots[_i]["position"]) if in_hand else "", "phase": _phase,
			"controls": _controls(), "dimmed": _dimmed(), "break_points": _break_points() if in_hand else -1,
			"result": _result,
			"reveal": in_hand and _reveal(), "wait_s": maxf(_wait_s, 0.0)}


func _watch(i: int) -> void:
	_i = i
	_mode = "watching"
	_show("watch")
	_start()


func _yours(i: int) -> void:
	_i = i
	_mode = "yours"
	_revealed = false
	_show("yours")


func _step(i: int) -> void:
	match _mode:
		"watching":
			_watch(i)
		"paused":
			_i = i
			_show("watch")
		_:
			_yours(i)


func _next() -> void:
	if _i + 1 < _shots.size():
		_watch(_i + 1)
	else:
		_finish()


func _show(how: String) -> void:
	_stop_wait()
	_phase = "ready"
	_counted = false
	_result = ""
	var shot := _shots[_i]
	Log.info("freetable", "film.shot", {"set": _name, "n": _i + 1, "position": shot["position"], "how": how})
	set_up.emit(shot, how)
	_emit_view(true)


func _start() -> void:
	_phase = "moving"
	_emit_view()
	play.emit(_shots[_i])


func _judge(result: Dictionary) -> void:
	var shot := _shots[_i]
	var lacking: PackedStringArray = []
	var potted_list: Variant = result.get("potted")
	if not potted_list is Array:
		lacking.append("potted")
		potted_list = []
	if not result.get("cue_potted") is bool:
		lacking.append("cue_potted")
	var cue_potted: bool = result.get("cue_potted") == true
	var cue_stop: Variant = _vector(result.get("cue_stop"))
	if cue_stop == null and not cue_potted:
		lacking.append("cue_stop")
	var shot_id: Variant = result.get("shot_id")
	if not shot_id is String or (shot_id as String).is_empty():
		lacking.append("shot_id")
		shot_id = ""
	if not lacking.is_empty():
		_warn("the player's result at shot %d (%s) has no usable %s: %s" % [_i + 1, shot["position"],
				", ".join(lacking), result])
	var potted := false
	for p: Variant in potted_list:
		if (p is int or p is float) and int(p) == int(shot["object_ball"]):
			potted = true
	potted = potted and not cue_potted
	var data := {"set": _name, "n": _i + 1, "position": shot["position"], "shot_id": shot_id, "potted": potted,
			"in_off": cue_potted}
	var off: Variant = null
	if shot.has("stop") and not cue_potted and cue_stop != null:
		off = (cue_stop as Vector2).distance_to(shot["stop"])
		data["stop_m"] = off
	_result = result_line(potted, cue_potted, off)
	Log.info("freetable", "film.attempt", data)
	_phase = "after"
	_emit_view()


## The line after the player's attempt (design 6.3): "In-off" whenever the white went in, else
## "Missed" unless the filmed ball went in, else "Potted" with how far the white stopped from the
## film's (off_m in metres; null when there is no filmed stop to measure from), "on his white"
## within half a centimetre.
static func result_line(potted: bool, cue_potted: bool, off_m: Variant) -> String:
	if cue_potted:
		return "In-off"
	if not potted:
		return "Missed"
	if not (off_m is float or off_m is int):
		return "Potted"
	var off_cm := roundi(float(off_m) * 100.0)
	if off_cm == 0:
		return "Potted · on his white"
	return "Potted · %d cm from his white" % off_cm


func _finish() -> void:
	var total := 0
	for shot in _shots:
		total += FilmBreak.points(shot["ball"])
	_close("summary", _i + 1, {"points": total, "title": _set.get("title", ""), "player": _set.get("player", ""),
			"opponent": _set.get("opponent", ""), "event": _set.get("event", ""), "year": _set.get("year", 0)})


func _close(why: String, at: int, info: Dictionary = {}) -> void:
	_stop_wait()
	Log.info("freetable", "film.closed", {"set": _name, "at": at, "why": why})
	_mode = "closed"
	_phase = ""
	_closed_why = why
	if why == "summary":
		summary.emit(info)
	closed.emit(why)


func _controls() -> PackedStringArray:
	var names := PackedStringArray()
	match _mode:
		"watching", "paused":
			names.append_array(["back", "pause" if _mode == "watching" else "resume", "forward", "your_shot"])
		"yours":
			if _phase == "after":
				names.append_array(["again", "show_me", "next"])
			else:
				names.append_array(["back", "forward", "show_me"])
			if _is_break:
				names.append("watch")
		"show_me":
			names.append_array(["again", "next"])
			if _is_break:
				names.append("watch")
		_:
			return names
	names.append("close")
	return names


## The steps with no shot to go to, shown dimmed rather than left out so nothing on the strip
## moves from shot to shot. Forward from the last watched shot goes to the summary.
func _dimmed() -> PackedStringArray:
	var names := PackedStringArray()
	var first := _i == 0
	var last := _i == _shots.size() - 1
	for control in _controls():
		if (control == "back" and first) or (control == "next" and last) \
				or (control == "forward" and last and _mode == "yours"):
			names.append(control)
	return names


func _strip_info() -> Dictionary:
	var shot := _shots[_i]
	var strike: Dictionary = shot["strike"]
	var limit := Physics.param("miscue_limit", 0.55)
	var tip := Vector2(float(strike["tip_x"]), float(strike["tip_y"]))
	return {"number": _i + 1, "of": _shots.size(), "ball": shot["ball"], "hint": shot["hint"],
			"tip": tip / limit if limit > 0.0 else tip,
			"pace": PullControl.power_for_speed(float(strike["speed_m_s"]), Physics.param("max_cue_speed_m_s", 10.0)),
			"reveal": _reveal(), "break_points": _break_points(), "result": _result, "controls": _controls(),
			"dimmed": _dimmed()}


func _marks() -> Dictionary:
	var ring: Variant = _shots[_i].get("stop") if _mode in ["yours", "show_me"] else null
	return {"path": _mode != "yours", "ring": ring}


func _emit_view(force: bool = false) -> void:
	var info := _strip_info()
	if force or info != _last_strip:
		_last_strip = info
		strip_changed.emit(info.duplicate())
	var marks := _marks()
	if force or marks != _last_marks:
		_last_marks = marks
		marks_changed.emit(marks.duplicate())


func _reveal() -> bool:
	return _mode != "yours" or _revealed


## Points of the shots before the one in hand, and its own once the film's strike has finished.
func _break_points() -> int:
	if not _is_break:
		return -1
	var total := 0
	for k in _i:
		total += FilmBreak.points(_shots[k]["ball"])
	if _counted:
		total += FilmBreak.points(_shots[_i]["ball"])
	return total


func _problem(entry: Variant) -> String:
	if not entry is Dictionary:
		return "is not an object"
	var shot: Dictionary = entry
	for key: String in ["position", "ball", "hint"]:
		if not shot.get(key) is String:
			return "has no %s" % key
	if (shot["position"] as String).is_empty():
		return "has no position"
	if _is_break and FilmBreak.points(shot["ball"]) == 0:
		return "pots %s, not a snooker ball" % JSON.stringify(shot["ball"])
	var balls: Variant = shot.get("balls")
	if not balls is Array or (balls as Array).is_empty():
		return "has no balls"
	var count := (balls as Array).size()
	for key: String in ["cue_ball", "object_ball"]:
		var index: Variant = shot.get(key)
		if not (index is int or index is float) or float(index) != floorf(float(index)) \
				or int(index) < 0 or int(index) >= count:
			return "has %s %s, not one of its %d balls" % [key, JSON.stringify(index), count]
	var strike: Variant = shot.get("strike")
	if not strike is Dictionary:
		return "has no strike"
	for key: String in Practice.STRIKE_KEYS:
		var number: Variant = (strike as Dictionary).get(key)
		if not (number is float or number is int) or not is_finite(float(number)):
			return "has no finite strike %s" % key
	if shot.has("stop") and not shot["stop"] is Vector2:
		return "has a stop that is not a Vector2"
	return ""


func _wait(seconds: float) -> void:
	_wait_s = seconds
	set_process(true)


func _stop_wait() -> void:
	_wait_s = -1.0
	set_process(false)


func _reset() -> void:
	_stop_wait()
	_set = {}
	_shots.clear()
	_name = ""
	_i = 0
	_mode = "closed"
	_phase = ""
	_closed_why = ""
	_revealed = false
	_counted = false
	_result = ""
	_last_strip = {}
	_last_marks = {}


func _log_error(why: String, n: int, position_name: String) -> void:
	var data := {"set": _name, "why": why}
	if n > 0:
		data["n"] = n
	if not position_name.is_empty():
		data["position"] = position_name
	Log.error("freetable", "film.error", data)


func _warn(message: String) -> void:
	Log.warn("app", "app.error", {"kind": "message", "message": "FilmedShots: " + message})


static func _vector(value: Variant) -> Variant:
	if value is Vector2:
		return value
	if value is Array and (value as Array).size() == 2 and ((value as Array)[0] is float or (value as Array)[0] is int) \
			and ((value as Array)[1] is float or (value as Array)[1] is int):
		return Vector2(float((value as Array)[0]), float((value as Array)[1]))
	return null
