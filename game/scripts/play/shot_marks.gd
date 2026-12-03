class_name ShotMarks
extends RefCounted
## What PathDots draws for a strike about to be played (practice design 6.2, 6.5), read from the
## strike's predicted record: the cue ball's path, and the line of the ball it pots to its pocket.

## Path points are at most this many seconds apart, or a four-hundredth of a longer shot.
const STEP_MIN_S := 0.005
const STEPS := 400.0
## A potted ball's line stops this far outside its pocket's drop circle, so no dot sits over the
## hole.
const POCKET_CLEAR_M := 0.012


## {"cue": the cue ball's path, "potted": the potted ball's, each core metres and cut short of the
## pocket it ends in, "index": that ball's place in the record, -1 with none, "ball": its name}.
## object_ball is the ball the shot is played to pot; below 0, the first object ball to drop.
## pockets as OfsPhysics.table_shape() gives them.
static func of(record: OfsShotRecord, cue_ball: int, object_ball: int, pockets: Array) -> Dictionary:
	var finals: Array = record.final_balls()
	var index := object_ball
	if index < 0:
		for event: Dictionary in record.events():
			if String(event.get("kind", "")) == "pocket" and int(event.get("a", -1)) != cue_ball:
				index = int(event.get("a", -1))
				break
	var step := maxf(STEP_MIN_S, float(record.t_end()) / STEPS)
	var out := {"cue": _short_of_pocket(record.path(cue_ball, step), finals, cue_ball, pockets),
			"potted": PackedVector2Array(), "index": -1, "ball": ""}
	if index >= 0 and index < finals.size() and index != cue_ball:
		out["index"] = index
		out["ball"] = String((finals[index] as Dictionary).get("ball", ""))
		out["potted"] = _short_of_pocket(record.path(index, step), finals, index, pockets)
	return out


## The polyline as far as it stays outside the circle: cut where it first comes inside.
static func outside(points: PackedVector2Array, centre: Vector2, radius: float) -> PackedVector2Array:
	var out := PackedVector2Array()
	for i in points.size():
		var point := points[i]
		if point.distance_to(centre) > radius:
			out.append(point)
			continue
		if i > 0:
			var crossed := Geometry2D.segment_intersects_circle(points[i - 1], point, centre, radius)
			if crossed >= 0.0:
				out.append(points[i - 1].lerp(point, crossed))
		break
	return out


static func _short_of_pocket(points: PackedVector2Array, finals: Array, ball: int, pockets: Array) -> PackedVector2Array:
	var pocket := int((finals[ball] as Dictionary).get("pocket", -1)) if ball >= 0 and ball < finals.size() else -1
	if pocket < 0 or pocket >= pockets.size() or not pockets[pocket] is Dictionary:
		return points
	var centre: Variant = (pockets[pocket] as Dictionary).get("drop_centre")
	if not centre is Array or (centre as Array).size() < 2:
		return points
	return outside(points, Vector2(float(centre[0]), float(centre[1])),
			float((pockets[pocket] as Dictionary).get("drop_radius", 0.0)) + POCKET_CLEAR_M)
