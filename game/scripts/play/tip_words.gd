class_name TipWords
extends RefCounted
## Where the tip struck, in words (practice design 6.6): the strike's tip offset as a fraction of
## the miscue limit, read in fixed bands so the same strike always reads the same.

const SEPARATOR := " · "
const CENTRE := "centre"
## Fractions of the miscue limit: below the first is centre, up to the second (inclusive) is the
## milder word, above it the plain one.
const HEIGHT_CENTRE := 0.10
const HEIGHT_MID := 0.45
const SIDE_CENTRE := 0.08
const SIDE_TOUCH := 0.35


## high, mid-high, centre, mid-low or low for a tip tip_y above centre (below when negative), in
## the same units as miscue_limit.
static func height(tip_y: float, miscue_limit: float) -> String:
	var f := _fraction(tip_y, miscue_limit)
	if absf(f) < HEIGHT_CENTRE:
		return CENTRE
	if absf(f) <= HEIGHT_MID:
		return "mid-high" if f > 0.0 else "mid-low"
	return "high" if f > 0.0 else "low"


## right, a touch of right, centre, a touch of left or left for a tip tip_x right of centre (left
## when negative).
static func side(tip_x: float, miscue_limit: float) -> String:
	var f := _fraction(tip_x, miscue_limit)
	if absf(f) < SIDE_CENTRE:
		return CENTRE
	if absf(f) <= SIDE_TOUCH:
		return "a touch of right" if f > 0.0 else "a touch of left"
	return "right" if f > 0.0 else "left"


## "low · a touch of left": the height, then the side, each left out while it is centre.
static func describe(tip: Vector2, miscue_limit: float) -> String:
	var up := height(tip.y, miscue_limit)
	var across := side(tip.x, miscue_limit)
	if across == CENTRE:
		return up
	if up == CENTRE:
		return across
	return up + SEPARATOR + across


# A limit that is no length, or an offset that is no number, reads as centre.
static func _fraction(offset: float, miscue_limit: float) -> float:
	if not is_finite(offset) or not is_finite(miscue_limit) or miscue_limit <= 0.0:
		return 0.0
	return offset / miscue_limit
