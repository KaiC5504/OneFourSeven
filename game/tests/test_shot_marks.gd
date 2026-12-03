extends TestCase
## ShotMarks: the paths PathDots draws for a strike, read from its predicted record: the cue
## ball's, the potted ball's as far as its pocket's edge, and the first ball to drop when none is
## named.

const BROWN := "film_osullivan_baulk_cushion"


func test_a_polyline_is_cut_where_it_first_comes_inside_the_circle() -> void:
	var line := PackedVector2Array([Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(2.0, 0.0), Vector2(3.0, 0.0)])
	var cut := ShotMarks.outside(line, Vector2(2.0, 0.0), 0.25)
	check_eq(cut.size(), 3, "the points outside, and the crossing: %s" % [cut])
	if cut.size() == 3:
		check(cut[2].is_equal_approx(Vector2(1.75, 0.0)), "it ends on the circle: %s" % [cut[2]])
	check_eq(ShotMarks.outside(line, Vector2(10.0, 0.0), 0.25), line, "a line that stays outside is whole")
	check_eq(ShotMarks.outside(line, Vector2(0.0, 0.0), 0.25).size(), 0, "one that starts inside has nothing to show")
	check_eq(ShotMarks.outside(PackedVector2Array(), Vector2.ZERO, 1.0).size(), 0, "nor an empty one")


func test_a_filmed_pot_gives_the_whites_path_and_the_potted_balls_to_its_pocket() -> void:
	var shot := _shot(BROWN)
	var balls: Array[Dictionary] = shot["balls"]
	var cue_ball := int(shot["cue_ball"])
	var object := int(shot["object_ball"])
	var pockets: Array = Physics.table_shape()["pockets"]
	var record: OfsShotRecord = Physics.predict(balls, cue_ball, shot["strike"])
	check(record != null, "the filmed strike predicts")
	if record == null:
		return
	var marks := ShotMarks.of(record, cue_ball, object, pockets)
	check_eq([marks["index"], marks["ball"]], [object, "brown"], "the potted ball is the shot's")
	var white: PackedVector2Array = marks["cue"]
	var potted: PackedVector2Array = marks["potted"]
	check(white.size() > 2 and potted.size() > 1, "both have a path: %d and %d points" % [white.size(), potted.size()])
	check(white[0].distance_to(Vector2(float(balls[cue_ball]["x"]), float(balls[cue_ball]["y"]))) < 1e-9, "the white's starts at the white")
	var finals := record.final_balls()
	check(white[white.size() - 1].distance_to(Vector2(float(finals[cue_ball]["x"]), float(finals[cue_ball]["y"]))) < 1e-6,
			"and ends where it stops")
	check(potted[0].distance_to(Vector2(float(balls[object]["x"]), float(balls[object]["y"]))) < 1e-9, "the brown's starts at the brown")
	var pocket: Dictionary = pockets[int(finals[object]["pocket"])]
	var centre := Vector2(float(pocket["drop_centre"][0]), float(pocket["drop_centre"][1]))
	check_near(potted[potted.size() - 1].distance_to(centre), float(pocket["drop_radius"]) + ShotMarks.POCKET_CLEAR_M, 1e-6,
			"and ends just short of its pocket")
	var found := ShotMarks.of(record, cue_ball, -1, pockets)
	check_eq([found["index"], found["potted"]], [object, potted], "unnamed, the first object ball to drop is the one")


func test_a_strike_that_pots_nothing_has_only_the_whites_path() -> void:
	var shot := _shot(BROWN)
	var balls: Array[Dictionary] = shot["balls"]
	var cue_ball := int(shot["cue_ball"])
	var strike: Dictionary = (shot["strike"] as Dictionary).duplicate()
	strike["speed_m_s"] = 0.2
	strike["tip_x"] = 0.0
	strike["tip_y"] = 0.0
	var record: OfsShotRecord = Physics.predict(balls, cue_ball, strike)
	check(record != null, "a soft strike predicts")
	if record == null:
		return
	var marks := ShotMarks.of(record, cue_ball, -1, Physics.table_shape()["pockets"])
	check_eq([marks["index"], marks["ball"], (marks["potted"] as PackedVector2Array).size()], [-1, "", 0], "no potted ball")
	check((marks["cue"] as PackedVector2Array).size() > 1, "the white's path is there")


func _shot(position_name: String) -> Dictionary:
	for shot: Dictionary in FilmBreak.from_practice(Practice.load_all())["shots"]:
		if shot["position"] == position_name:
			return shot
	failures.append("no pro shot %s" % position_name)
	return {}
