extends TestCase
## PathDots (practice design 6.2, 6.3): the dots lie on the path, evenly spaced, as many as its
## length holds; the potted ball's are smaller and fainter; the ring's place; clear; and one draw
## node however long the path.

const R := 0.02625


func _dots() -> PathDots:
	var dots := PathDots.new()
	dots.ball_radius = R
	return dots


func _multimesh(dots: PathDots) -> MultiMesh:
	return (dots.get_node("Dots") as MultiMeshInstance3D).multimesh


# What the MultiMesh holds for instance i, read from its buffer: a headless run keeps the buffer
# but answers get_instance_transform with the identity.
func _instance(dots: PathDots, i: int) -> Dictionary:
	var buffer := _multimesh(dots).buffer
	var at := i * PathDots.FLOATS_PER_DOT
	if buffer.size() < at + PathDots.FLOATS_PER_DOT:
		failures.append("no instance %d in a buffer of %d floats" % [i, buffer.size()])
		return {"transform": Transform3D(), "colour": Color()}
	var basis := Basis(Vector3(buffer[at], buffer[at + 4], buffer[at + 8]), Vector3(buffer[at + 1], buffer[at + 5],
			buffer[at + 9]), Vector3(buffer[at + 2], buffer[at + 6], buffer[at + 10]))
	return {"transform": Transform3D(basis, Vector3(buffer[at + 3], buffer[at + 7], buffer[at + 11])),
			"colour": Color(buffer[at + 12], buffer[at + 13], buffer[at + 14], buffer[at + 15])}


# How far along the L of (0, 0) to (1, 0) to (1, 0.5) a point on it lies; -1 when it is off it.
func _along_l(p: Vector2) -> float:
	if absf(p.y) < 1e-5 and p.x >= -1e-5 and p.x <= 1.0 + 1e-5:
		return p.x
	if absf(p.x - 1.0) < 1e-5 and p.y >= -1e-5 and p.y <= 0.5 + 1e-5:
		return 1.0 + p.y
	return -1.0


func test_dots_lie_on_the_path_evenly_spaced() -> void:
	var dots := _dots()
	dots.show_path(PackedVector2Array([Vector2(0.0, 0.0), Vector2(1.0, 0.0), Vector2(1.0, 0.5)]), PackedVector2Array())
	var shown: PackedVector2Array = dots.shown()["dots"]
	# 1.5 m holds 37 dots 4 cm apart, the first 4 cm in, clear of the ball standing at the start.
	check_eq(shown.size(), 37, "dots on 1.5 m")
	for k in shown.size():
		var along := _along_l(shown[k])
		check(along >= 0.0, "dot %d at %s is on the path" % [k, shown[k]])
		check_near(along, PathDots.DOT_SPACING * (k + 1), 1e-5, "dot %d's distance along the path" % k)
	dots.free()


func test_drawn_instances_are_the_dots() -> void:
	var dots := _dots()
	dots.show_path(PackedVector2Array([Vector2(-0.5, 0.2), Vector2(0.5, -0.3)]), PackedVector2Array())
	var shown: PackedVector2Array = dots.shown()["dots"]
	var multimesh := _multimesh(dots)
	check_eq(multimesh.instance_count, shown.size(), "one instance a dot")
	check((dots.get_node("Dots") as Node3D).visible, "dots shown")
	for i in multimesh.instance_count:
		var instance := _instance(dots, i)
		var t: Transform3D = instance["transform"]
		var core := TableSpace.godot_to_core(t.origin)
		check(core.distance_to(shown[i]) < 1e-6, "instance %d at dot %s, got %s" % [i, shown[i], core])
		check_near(t.origin.y, PathDots.HEIGHT, 1e-7, "instance %d just above the cloth" % i)
		check_near(t.basis.x.length(), PathDots.DOT_SIZE, 1e-7, "instance %d across" % i)
		check_near(t.basis.z.length(), PathDots.DOT_SIZE, 1e-7, "instance %d round" % i)
		check_near(t.basis.y.length(), 1.0, 1e-7, "instance %d flat" % i)
		check_eq(instance["colour"], PathDots.DOT_COLOUR, "instance %d colour" % i)
	dots.free()


func test_count_for_a_known_length() -> void:
	var dots := _dots()
	var points := PackedVector2Array()
	# 1.02 m in 2,000 points: 25 dots, the last at 1.00 m.
	for i in 2000:
		points.append(Vector2(-0.51 + 1.02 * i / 1999.0, 0.1))
	dots.show_path(points, PackedVector2Array())
	var shown: PackedVector2Array = dots.shown()["dots"]
	check_eq(shown.size(), 25, "dots on 1.02 m")
	if shown.size() == 25:
		check_near(shown[24].x, -0.51 + 1.0, 1e-5, "the last dot 1 m in")
	for k in range(1, shown.size()):
		check_near(shown[k].distance_to(shown[k - 1]), PathDots.DOT_SPACING, 1e-5, "gap before dot %d" % k)
	dots.free()


func test_one_draw_node_however_long_the_path() -> void:
	var dots := _dots()
	var children := dots.get_child_count()
	var points := PackedVector2Array()
	# A long wandering path of 2,000 points, round and round the table.
	for i in 2000:
		var a := TAU * 3.0 * i / 2000.0
		points.append(Vector2(1.2 * cos(a), 0.6 * sin(a)))
	dots.show_path(points, points.slice(0, 400))
	check_eq(dots.get_child_count(), children, "no node added for the dots")
	var drawn := 0
	for child in dots.get_children():
		if child is GeometryInstance3D:
			drawn += 1
	check_eq(drawn, 2, "the dots and the ring")
	var shown := dots.shown()
	check_eq(_multimesh(dots).instance_count, (shown["dots"] as PackedVector2Array).size()
			+ (shown["potted"] as PackedVector2Array).size(), "every dot an instance of one MultiMesh")
	check((shown["dots"] as PackedVector2Array).size() > 300, "a long path's dots")
	dots.free()


func test_potted_line_is_smaller_and_fainter() -> void:
	var dots := _dots()
	var cue := PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.4, 0.0)])
	var potted := PackedVector2Array([Vector2(0.5, 0.2), Vector2(0.5, 0.6)])
	dots.show_path(cue, potted)
	var shown := dots.shown()
	check_eq((shown["dots"] as PackedVector2Array).size(), 10, "the cue ball's dots")
	check_eq((shown["potted"] as PackedVector2Array).size(), 10, "the potted ball's dots")
	var multimesh := _multimesh(dots)
	check_eq(multimesh.instance_count, 20, "both drawn")
	for i in multimesh.instance_count:
		var instance := _instance(dots, i)
		var t: Transform3D = instance["transform"]
		var potted_dot := i >= 10
		check_near(t.basis.x.length(), PathDots.POTTED_DOT_SIZE if potted_dot else PathDots.DOT_SIZE, 1e-7,
				"instance %d across" % i)
		check_eq(instance["colour"], PathDots.POTTED_COLOUR if potted_dot else PathDots.DOT_COLOUR,
				"instance %d colour" % i)
		if potted_dot:
			var core := TableSpace.godot_to_core(t.origin)
			check(absf(core.x - 0.5) < 1e-5 and core.y > 0.2 and core.y <= 0.6 + 1e-5, "potted dot %d on its line" % i)
	check(PathDots.POTTED_DOT_SIZE < PathDots.DOT_SIZE, "smaller")
	check(PathDots.POTTED_COLOUR.a < PathDots.DOT_COLOUR.a, "fainter")
	dots.free()


func test_either_path_may_be_empty() -> void:
	var dots := _dots()
	var line := PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.2, 0.0)])
	dots.show_path(PackedVector2Array(), line)
	check_eq((dots.shown()["dots"] as PackedVector2Array).size(), 0, "no cue ball dots")
	check_eq((dots.shown()["potted"] as PackedVector2Array).size(), 5, "the potted line alone")
	dots.show_path(line, PackedVector2Array())
	check_eq((dots.shown()["dots"] as PackedVector2Array).size(), 5, "the cue ball's path alone")
	check_eq((dots.shown()["potted"] as PackedVector2Array).size(), 0, "no potted dots")
	dots.show_path(PackedVector2Array(), PackedVector2Array())
	check_eq(_multimesh(dots).instance_count, 0, "nothing")
	check(not (dots.get_node("Dots") as Node3D).visible, "hidden when empty")
	dots.free()


func test_short_or_broken_paths() -> void:
	check_eq(PathDots.spaced(PackedVector2Array([Vector2(0.3, 0.3)]), 0.04).size(), 0, "one point")
	check_eq(PathDots.spaced(PackedVector2Array([Vector2(0.3, 0.3), Vector2(0.3, 0.3)]), 0.04).size(), 0, "no length")
	check_eq(PathDots.spaced(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.03, 0.0)]), 0.04).size(), 0,
			"shorter than a gap")
	var repeated := PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.1, 0.0), Vector2(0.1, 0.0), Vector2(0.2, 0.0)])
	check_eq(PathDots.spaced(repeated, 0.04).size(), 5, "a repeated point skipped")
	var broken := PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.1, 0.0), Vector2(NAN, 0.0), Vector2(0.3, 0.0)])
	check_eq(PathDots.spaced(broken, 0.04).size(), 2, "stops at a point that is no place")
	check_eq(PathDots.spaced(PackedVector2Array([Vector2(0.0, 0.0), Vector2(1.0, 0.0)]), 0.04, 7).size(), 7,
			"cut short at the most asked for")


func test_ring_place_and_size() -> void:
	var dots := _dots()
	check(dots.shown()["ring"] == null, "no ring at first")
	dots.show_ring(Vector2(0.5, -0.3))
	var ring := dots.get_node("Ring") as MeshInstance3D
	check(ring.visible, "ring shown")
	var at: Variant = dots.shown()["ring"]
	check(at is Vector2 and (at as Vector2).distance_to(Vector2(0.5, -0.3)) < 1e-6, "ring centre, got %s" % [at])
	check_eq(ring.position, TableSpace.core_to_godot(0.5, -0.3, PathDots.RING_TUBE), "resting on the cloth")
	var torus := ring.mesh as TorusMesh
	var across := torus.inner_radius + torus.outer_radius
	# A ball and a half across: three ball radii.
	check_near(across, 3.0 * R, 1e-6, "ring across")
	check_near(torus.outer_radius - torus.inner_radius, 2.0 * PathDots.RING_TUBE, 1e-6, "a thin line")
	dots.show_ring(Vector2(-1.0, 0.2))
	check_eq(ring.position, TableSpace.core_to_godot(-1.0, 0.2, PathDots.RING_TUBE), "moved")
	dots.free()


func test_clear_removes_everything() -> void:
	var dots := _dots()
	dots.show_path(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.5, 0.0)]),
			PackedVector2Array([Vector2(0.6, 0.0), Vector2(0.9, 0.0)]))
	dots.show_ring(Vector2(0.5, 0.0))
	dots.clear()
	check_eq(_multimesh(dots).instance_count, 0, "no dot instances")
	check(not (dots.get_node("Dots") as Node3D).visible, "dots hidden")
	check(not (dots.get_node("Ring") as Node3D).visible, "ring hidden")
	var shown := dots.shown()
	check_eq((shown["dots"] as PackedVector2Array).size(), 0, "no dots shown")
	check_eq((shown["potted"] as PackedVector2Array).size(), 0, "no potted dots shown")
	check(shown["ring"] == null, "no ring shown")
	dots.show_path(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.5, 0.0)]), PackedVector2Array())
	check_eq(_multimesh(dots).instance_count, 12, "the same path again after a clear")
	dots.free()


func test_the_same_path_is_not_written_again() -> void:
	var dots := _dots()
	var path := PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.5, 0.0)])
	dots.show_path(path, PackedVector2Array())
	var multimesh := _multimesh(dots)
	var marked := multimesh.buffer
	marked[12] = 0.25
	multimesh.buffer = marked
	dots.show_path(path.duplicate(), PackedVector2Array())
	check_near((_instance(dots, 0)["colour"] as Color).r, 0.25, 1e-6, "untouched by the same path")
	dots.show_path(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.6, 0.0)]), PackedVector2Array())
	check_eq(_instance(dots, 0)["colour"], PathDots.DOT_COLOUR, "rewritten for a new one")
	dots.free()


func test_nothing_processes() -> void:
	var dots := _dots()
	tree.root.add_child(dots)
	dots.show_path(PackedVector2Array([Vector2(0.0, 0.0), Vector2(0.5, 0.0)]), PackedVector2Array())
	dots.show_ring(Vector2(0.5, 0.0))
	check(not dots.is_processing() and not dots.is_physics_processing(), "no work each frame")
	dots.queue_free()
	await tree.process_frame
