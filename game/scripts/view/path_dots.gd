class_name PathDots
extends Node3D
## Where the white will go (practice design 6.2, 6.3): its path as a row of white dots on the
## cloth, the potted ball's line to its pocket in smaller, fainter dots, and a thin ring where a
## ball should stop. Places are core (x, y) in metres relative to this node, as the guides take
## them. Every dot is an instance of one MultiMesh, written only when the path changes: a long
## path is still one node and one draw, and nothing is redrawn while it stands.
##
## Children: Dots (MultiMeshInstance3D), Ring (MeshInstance3D).

const DOT_SPACING := 0.04
const DOT_SIZE := 0.009
const POTTED_SPACING := 0.04
const POTTED_DOT_SIZE := 0.006
const DOT_COLOUR := Color(1.0, 1.0, 1.0, 0.92)
const POTTED_COLOUR := Color(1.0, 1.0, 1.0, 0.5)
## Metres above the cloth, as the guides' lines.
const HEIGHT := 0.0012
const DISC_SEGMENTS := 16
## The ring's radius in ball radii: a ball and a half across.
const RING_RADIUS := 1.5
## A tube rather than a flat band, as the guides' ghost ring: a flat band thins to broken dashes
## seen edge-on at the far end of the table.
const RING_TUBE := 0.0018
const RING_COLOUR := Color(1.0, 1.0, 1.0, 0.85)
## Far more than any shot's path needs; a path longer than this is malformed, and is cut short and
## logged rather than stalling the frame.
const MAX_DOTS := 2000
## The table and past its pockets: the dots are never culled and their bounds are never worked out.
const BOUNDS := AABB(Vector3(-1.2, -0.05, -2.1), Vector3(2.4, 0.1, 4.2))
## Metres: a path's single-precision points sum to its length only to about this.
const EPS := 1.0e-6
## A dot in the MultiMesh's buffer: a 3D transform (12) and a colour (4).
const FLOATS_PER_DOT := 16

## Metres; while 0, read from OfsTable.dimensions().
var ball_radius := 0.0

var _dots := MultiMeshInstance3D.new()
var _ring := MeshInstance3D.new()
var _path := PackedVector2Array()
var _potted := PackedVector2Array()
var _cue_dots := PackedVector2Array()
var _potted_dots := PackedVector2Array()
var _ring_radius := 0.0


func _init() -> void:
	var multimesh := MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	# Only while instance_count is 0.
	multimesh.use_colors = true
	multimesh.mesh = _disc()
	var material := StandardMaterial3D.new()
	material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = true
	material.cull_mode = BaseMaterial3D.CULL_DISABLED
	_dots.name = "Dots"
	_dots.multimesh = multimesh
	_dots.material_override = material
	_dots.custom_aabb = BOUNDS
	var ring_material := StandardMaterial3D.new()
	ring_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	ring_material.albedo_color = RING_COLOUR
	_ring.name = "Ring"
	_ring.mesh = TorusMesh.new()
	_ring.material_override = ring_material
	for node: GeometryInstance3D in [_dots, _ring]:
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		node.layers = Stage.MOVING_LAYER
		node.visible = false
		add_child(node)


## The cue ball's path and the potted ball's, each a polyline in core metres; either may be empty.
func show_path(points: PackedVector2Array, potted: PackedVector2Array) -> void:
	if points == _path and potted == _potted:
		return
	_path = points.duplicate()
	_potted = potted.duplicate()
	_cue_dots = spaced(points, DOT_SPACING)
	_potted_dots = spaced(potted, POTTED_SPACING, MAX_DOTS - _cue_dots.size())
	# One write of the whole buffer: each instance is its transform's three rows, then its colour.
	var count := _cue_dots.size() + _potted_dots.size()
	var buffer := PackedFloat32Array()
	buffer.resize(count * FLOATS_PER_DOT)
	var at := 0
	for pair: Array in [[_cue_dots, DOT_SIZE, DOT_COLOUR], [_potted_dots, POTTED_DOT_SIZE, POTTED_COLOUR]]:
		var across: float = pair[1]
		var colour: Color = pair[2]
		for p: Vector2 in pair[0]:
			var o := TableSpace.core_to_godot(p.x, p.y, HEIGHT)
			for value: float in [across, 0.0, 0.0, o.x, 0.0, 1.0, 0.0, o.y, 0.0, 0.0, across, o.z,
					colour.r, colour.g, colour.b, colour.a]:
				buffer[at] = value
				at += 1
	var multimesh := _dots.multimesh
	multimesh.instance_count = count
	if count > 0:
		multimesh.buffer = buffer
	_dots.visible = count > 0


## A ring on the cloth round `at` (core metres), where a ball should stop.
func show_ring(at: Vector2) -> void:
	var radius := _ball_radius() * RING_RADIUS
	if radius != _ring_radius:
		_ring_radius = radius
		var torus := _ring.mesh as TorusMesh
		torus.inner_radius = radius - RING_TUBE
		torus.outer_radius = radius + RING_TUBE
		torus.rings = 64
		torus.ring_segments = 8
	var place := TableSpace.core_to_godot(at.x, at.y, RING_TUBE)
	if _ring.position != place:
		_ring.position = place
	_ring.visible = true


func clear() -> void:
	if not _path.is_empty() or not _potted.is_empty():
		show_path(PackedVector2Array(), PackedVector2Array())
	_ring.visible = false


## What is drawn: dots (the cue ball's, core metres, in order along its path), potted (the potted
## ball's) and ring (its centre, or null while hidden).
func shown() -> Dictionary:
	return {"dots": _cue_dots.duplicate(), "potted": _potted_dots.duplicate(),
			"ring": TableSpace.godot_to_core(_ring.position) if _ring.visible else null}


## The points every `spacing` metres along the polyline, from `spacing` past its start (which is
## under the ball) to its end, at most `most` of them.
static func spaced(points: PackedVector2Array, spacing: float, most: int = MAX_DOTS) -> PackedVector2Array:
	var out := PackedVector2Array()
	if points.size() < 2 or not spacing > 0.0:
		return out
	var k := 1
	var walked := 0.0
	for i in range(1, points.size()):
		var a := points[i - 1]
		var b := points[i]
		var length := a.distance_to(b)
		if not is_finite(length):
			Log.warn("app", "app.error", {"kind": "message", "message":
					"PathDots: point %d of %d is no place (%s); the dots stop there" % [i, points.size(), b]})
			return out
		if length <= 0.0:
			continue
		while k * spacing <= walked + length + EPS:
			if out.size() >= most:
				Log.warn("app", "app.error", {"kind": "message", "message":
						"PathDots: a path of %d points runs past %d dots (%.1f m so far); cut short" % [points.size(),
						most, walked]})
				return out
			out.append(a.lerp(b, clampf((k * spacing - walked) / length, 0.0, 1.0)))
			k += 1
		walked += length
	return out


func _ball_radius() -> float:
	if ball_radius <= 0.0:
		ball_radius = float(OfsTable.dimensions().get("ball_radius", BallsView.RADIUS_FALLBACK))
	return ball_radius


# A disc one unit across, flat on the cloth's plane, facing up.
static func _disc() -> ArrayMesh:
	var vertices := PackedVector3Array()
	var normals := PackedVector3Array()
	var colours := PackedColorArray()
	for i in DISC_SEGMENTS:
		var a := TAU * i / DISC_SEGMENTS
		var b := TAU * (i + 1) / DISC_SEGMENTS
		for v: Vector3 in [Vector3.ZERO, Vector3(cos(b), 0.0, sin(b)) * 0.5, Vector3(cos(a), 0.0, sin(a)) * 0.5]:
			vertices.append(v)
			normals.append(Vector3.UP)
			colours.append(Color.WHITE)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_COLOR] = colours
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
