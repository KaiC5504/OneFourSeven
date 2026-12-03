class_name FilmBreak
extends RefCounted
## A set of filmed shots for FilmedShots: a real break (core/data/breaks/<name>.json, design 7.3)
## or the nine pro shots of data/practice.json. Each shot's position and strike come through
## Practice's loader; what the film measured (the potted ball, where the white stopped, the
## pocket) is read from the same fixture's `measured`.

const DIR := "res://data/breaks"
const PRO_SHOTS := "pro_shots"
const POINTS := {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}


## {"set", "title", "player", "opponent", "event", "year", "shots": [{"n", "position", "ball",
## "hint", "balls", "cue_ball", "strike", "object_ball", "stop" (when filmed), "pocket"}]}, or
## {"error", "set"} after logging film.error. The break is whole or not at all.
static func load_break(path: String, positions_dir: String = Practice.POSITIONS_DIR) -> Dictionary:
	var set_name := path.get_file().get_basename()
	var parsed: Variant = Practice.read_json(path)
	if not parsed is Dictionary:
		return _fail(set_name, "%s is missing or not a JSON object" % path)
	var file: Dictionary = parsed
	for key: String in ["title", "player", "event"]:
		if not file.get(key) is String or (file[key] as String).is_empty():
			return _fail(set_name, "%s has no %s" % [path, key])
	var year: Variant = file.get("year")
	if not (year is float or year is int) or float(year) != floorf(float(year)):
		return _fail(set_name, "%s has no year" % path)
	var listed: Variant = file.get("shots")
	if not listed is Array or (listed as Array).is_empty():
		return _fail(set_name, "%s has no shots" % path)
	var shots: Array[Dictionary] = []
	for i: int in (listed as Array).size():
		var n := i + 1
		var entry: Variant = (listed as Array)[i]
		if not entry is Dictionary:
			return _fail(set_name, "%s shot %d is not an object" % [path, n], n)
		var e: Dictionary = entry
		var position_name := str(e.get("position", ""))
		var ball: Variant = e.get("ball")
		if not ball is String or points(ball) == 0:
			return _fail(set_name, "%s shot %d (%s): ball %s is not a snooker ball" % [path, n, position_name,
					JSON.stringify(ball)], n, position_name)
		var loaded := Practice.load_one({"position": e.get("position"), "title": ball, "hint": e.get("hint")},
				positions_dir)
		if loaded.has("error"):
			return _fail(set_name, "%s shot %d (%s): %s" % [path, n, position_name, loaded["error"]], n, position_name)
		var shot := _shot(n, loaded, positions_dir)
		if shot.has("error"):
			return _fail(set_name, "%s shot %d (%s): %s" % [path, n, position_name, shot["error"]], n, position_name)
		if shot["ball"] != ball:
			return _fail(set_name, "%s shot %d (%s): the break says %s, the fixture's object ball is the %s" % [path,
					n, position_name, ball, shot["ball"]], n, position_name)
		shots.append(shot)
	return {"set": set_name, "title": file["title"], "player": file["player"],
			"opponent": str(file.get("opponent", "")), "event": file["event"], "year": int(year), "shots": shots}


## The practice shots (as Practice.load_all gives them) as the set `pro_shots`, each also keeping
## its `title`. A shot whose fixture has no usable `measured.object_ball` is left out, logged.
static func from_practice(practice: Array[Dictionary], positions_dir: String = Practice.POSITIONS_DIR) -> Dictionary:
	var shots: Array[Dictionary] = []
	for loaded in practice:
		var shot := _shot(shots.size() + 1, loaded, positions_dir)
		if shot.has("error"):
			_log_error(PRO_SHOTS, "pro shot %s left out: %s" % [loaded.get("position"), shot["error"]],
					shots.size() + 1, str(loaded.get("position", "")))
			continue
		shot["title"] = str(loaded.get("title", ""))
		shots.append(shot)
	if shots.is_empty():
		return _fail(PRO_SHOTS, "no pro shots to open (%d listed)" % practice.size())
	return {"set": PRO_SHOTS, "title": "Pro shots", "player": "", "opponent": "", "event": "", "year": 0,
			"shots": shots}


## A potted ball's value; 0 for anything that is not a snooker ball.
static func points(ball: String) -> int:
	return int(POINTS.get(ball, 0))


static func _shot(n: int, loaded: Dictionary, positions_dir: String) -> Dictionary:
	var position_name := str(loaded.get("position", ""))
	var path := positions_dir.path_join(position_name + ".json")
	var fixture: Variant = Practice.read_json(path)
	var measured: Variant = (fixture as Dictionary).get("measured") if fixture is Dictionary else null
	if not measured is Dictionary:
		return {"error": "%s has no measured object" % path}
	var m: Dictionary = measured
	var balls: Array = loaded.get("balls", [])
	var object: Variant = m.get("object_ball")
	if not (object is float or object is int) or float(object) != floorf(float(object)) \
			or int(object) < 0 or int(object) >= balls.size():
		return {"error": "%s: measured.object_ball %s is not one of its %d balls" % [path, JSON.stringify(object),
				balls.size()]}
	var shot := {"n": n, "position": position_name, "ball": str(balls[int(object)]["ball"]),
			"hint": str(loaded.get("hint", "")), "balls": balls, "cue_ball": int(loaded.get("cue_ball", 0)),
			"strike": loaded.get("strike", {}), "object_ball": int(object), "pocket": str(m.get("pocket", ""))}
	if m.has("stop"):
		var stop: Variant = _point((m["stop"] as Dictionary).get("r") if m["stop"] is Dictionary else null)
		if stop == null:
			return {"error": "%s: measured.stop.r is not [x, y]" % path}
		shot["stop"] = stop
	return shot


static func _point(value: Variant) -> Variant:
	if not value is Array or (value as Array).size() != 2:
		return null
	var xy: Array = value
	for v: Variant in xy:
		if not (v is float or v is int) or not is_finite(float(v)):
			return null
	return Vector2(float(xy[0]), float(xy[1]))


static func _fail(set_name: String, why: String, n: int = 0, position_name: String = "") -> Dictionary:
	_log_error(set_name, why, n, position_name)
	return {"error": why, "set": set_name}


static func _log_error(set_name: String, why: String, n: int, position_name: String) -> void:
	var data := {"set": set_name, "why": why}
	if n > 0:
		data["n"] = n
	if not position_name.is_empty():
		data["position"] = position_name
	Log.error("freetable", "film.error", data)
