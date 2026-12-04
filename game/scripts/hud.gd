extends RefCounted
## The table's layout, for the free table and a match (spec 8.9, KaiC's M2 phone session: the table
## is the screen), and the safe-area helpers it uses.

## Canvas units: from the safe edge, and between neighbours.
const EDGE := 16.0
const GAP := 12.0
## Its track is about 218 units, fine enough for small elevations.
const ELEVATION_HEIGHT := 300.0
const ELEVATION_WIDTH := 180.0
const CUE_WIDTH := 120.0
## From the screen's right edge to the power cue's centre line where no sensor housing is in the
## way: as far right as the phone's rounded corners let the whole cue show.
const CUE_FROM_EDGE := 60.0
const WHEEL_SIZE := Vector2(88.0, 340.0)
const BREAK_HEIGHT := 52.0
## In a match (spec 11.1): between the scoreboard and the referee's line under it, and the height
## kept for that line, so the notice below it never moves.
const LINE_GAP := 8.0
const LINE_HEIGHT := 56.0


## The safe area's top-left corner in canvas units. The safe area is in screen pixels and
## covers the whole screen on desktop, so it is clipped to the window first.
static func safe_origin(safe_area: Rect2, window_rect: Rect2, canvas_size: Vector2) -> Vector2:
	return safe_rect(safe_area, window_rect, canvas_size).position


## The safe area in canvas units, clipped to the window as safe_origin does.
static func safe_rect(safe_area: Rect2, window_rect: Rect2, canvas_size: Vector2) -> Rect2:
	var inside := safe_area.intersection(window_rect)
	if not inside.has_area():
		inside = window_rect
	var scale := canvas_size / window_rect.size.max(Vector2.ONE)
	return Rect2((inside.position - window_rect.position) * scale, inside.size * scale)


## Where the free table's controls go inside `safe` (canvas units), every one at an edge and the
## table clear in the middle:
## - "bar": FreeTableBar's row (`bar_size`) at the top-left;
## - "spin": the spin ball at the bottom-left, and "elevation" right above it, at its left: the left
##   thumb sets where the tip meets the ball and how steep the cue is, the bridge hand's work;
## - "cue": the power cue, the full usable height of the right edge, for the right thumb, which
##   pushes or pulls straight down the strip without curling. It stands CUE_FROM_EDGE from the
##   screen's edge, out in the safe area's margin, unless the Dynamic Island or notch is on that
##   side (housing "right", or "" when unknown): then its centre line is on the safe edge, which
##   keeps the drawn cue clear of the island;
## - "wheel": the fine-tune wheel beside the cue, low, where the right thumb rests, so a last
##   nudge of the aim runs straight into the stroke; with_wheel false (Settings "fine_tune_wheel"
##   off) leaves it empty at the cue's edge, and the break's band runs up to the cue;
## - "bottom": edit mode's row, along the bottom (the shot controls are hidden then);
## - "break": the band the running break's pill (spec 8.5) is centred in, at the bottom of the safe
##   area between the spin ball and the wheel: above the home indicator, and between the full-table view's
##   near pockets;
## - "centre": the room the spin ball and the power cue leave, even about the safe area's middle so
##   what stands in it stands under the scoreboard: a match's choice strip and cue placer, along its
##   bottom.
## canvas, when given, lets the bottom controls use the margin the phone's home indicator leaves
## below the safe area, which keeps the spin ball below the green at the opening view.
static func layout(safe: Rect2, bar_size: Vector2, canvas := Vector2.ZERO, housing := "", with_wheel := true) -> Dictionary:
	var top := safe.position.y + EDGE
	var below_safe := maxf(canvas.y - safe.end.y, 0.0)
	var bottom := safe.end.y - maxf(EDGE - below_safe, 0.0)
	var bar := Rect2((safe.position + Vector2(EDGE, EDGE)).round(), bar_size)
	var side := SpinWidget.SIZE
	# EDGE from the screen's bottom, down into the home indicator's margin: the bottom-left corner
	# is clear of it, and the bigger ball then stays below the green on its spot.
	var spin_bottom := maxf(bottom, canvas.y - EDGE)
	var spin := Rect2(Vector2(safe.position.x + EDGE, spin_bottom - side).round(), Vector2(side, side))
	var elevation_top := maxf(bar.end.y + GAP, spin.position.y - GAP - ELEVATION_HEIGHT)
	var elevation := Rect2(Vector2(spin.position.x, elevation_top).round(),
			Vector2(ELEVATION_WIDTH, spin.position.y - GAP - elevation_top).round())
	var screen_right := maxf(canvas.x, safe.end.x)
	var cue_line := screen_right - CUE_FROM_EDGE
	if housing != "left":
		cue_line = minf(cue_line, safe.end.x)
	var cue := Rect2(Vector2(cue_line - CUE_WIDTH / 2.0, top).round(), Vector2(CUE_WIDTH, bottom - top).round())
	var wheel := Rect2(Vector2(cue.position.x - GAP - WHEEL_SIZE.x, bottom - WHEEL_SIZE.y).round(), WHEEL_SIZE)
	if not with_wheel:
		wheel = Rect2(Vector2(cue.position.x, bottom), Vector2.ZERO)
	var edit_row := Rect2(Vector2(safe.position.x + EDGE, top), Vector2(safe.size.x - 2.0 * EDGE, bottom - top))
	var break_band := Rect2(Vector2(spin.end.x + GAP, bottom - BREAK_HEIGHT).round(),
			Vector2(maxf(wheel.position.x - GAP - spin.end.x - GAP, 0.0), BREAK_HEIGHT).round())
	var middle := safe.get_center().x
	# The spin ball reaches further in than the power cue.
	var reach := maxf(minf(middle - spin.end.x, cue.position.x - middle) - GAP, 0.0)
	var centre := Rect2(Vector2(middle - reach, top).round(), Vector2(2.0 * reach, bottom - top).round())
	return {"bar": bar, "spin": spin, "elevation": elevation, "cue": cue, "wheel": wheel, "bottom": edit_row,
			"break": break_band, "centre": centre}


## The filmed shots' strip (practice design 6.1): along the top of `safe` up to the power cue
## (`cue`, as layout gives it), less room for the view button at its right end while that shows.
## Height 0: the strip takes its own.
static func film_strip_area(safe: Rect2, cue: Rect2, view_shown: bool) -> Rect2:
	var top_left := safe.position + Vector2(EDGE, EDGE)
	var room := cue.position.x - GAP - top_left.x
	if view_shown:
		room -= WatchButton.SIZE.x + GAP
	return Rect2(top_left, Vector2(room, 0.0))
