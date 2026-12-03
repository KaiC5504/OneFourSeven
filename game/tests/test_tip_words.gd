extends TestCase
## TipWords (practice design 6.6): the tip's height and side in words, every band edge on both
## sides of centre, and the words put together.


func test_height_bands_above_centre() -> void:
	check_eq(TipWords.height(0.0, 1.0), "centre", "centre ball")
	check_eq(TipWords.height(0.0999, 1.0), "centre", "just under 0.10")
	check_eq(TipWords.height(0.10, 1.0), "mid-high", "at 0.10")
	check_eq(TipWords.height(0.45, 1.0), "mid-high", "at 0.45")
	check_eq(TipWords.height(0.4501, 1.0), "high", "just over 0.45")
	check_eq(TipWords.height(1.0, 1.0), "high", "at the limit")
	check_eq(TipWords.height(1.4, 1.0), "high", "past the limit")


func test_height_bands_below_centre() -> void:
	check_eq(TipWords.height(-0.0999, 1.0), "centre", "just under 0.10")
	check_eq(TipWords.height(-0.10, 1.0), "mid-low", "at 0.10")
	check_eq(TipWords.height(-0.45, 1.0), "mid-low", "at 0.45")
	check_eq(TipWords.height(-0.4501, 1.0), "low", "just over 0.45")
	check_eq(TipWords.height(-1.0, 1.0), "low", "at the limit")


func test_side_bands_right() -> void:
	check_eq(TipWords.side(0.0, 1.0), "centre", "no side")
	check_eq(TipWords.side(0.0799, 1.0), "centre", "just under 0.08")
	check_eq(TipWords.side(0.08, 1.0), "a touch of right", "at 0.08")
	check_eq(TipWords.side(0.35, 1.0), "a touch of right", "at 0.35")
	check_eq(TipWords.side(0.3501, 1.0), "right", "just over 0.35")
	check_eq(TipWords.side(1.0, 1.0), "right", "at the limit")


func test_side_bands_left() -> void:
	check_eq(TipWords.side(-0.0799, 1.0), "centre", "just under 0.08")
	check_eq(TipWords.side(-0.08, 1.0), "a touch of left", "at 0.08")
	check_eq(TipWords.side(-0.35, 1.0), "a touch of left", "at 0.35")
	check_eq(TipWords.side(-0.3501, 1.0), "left", "just over 0.35")
	check_eq(TipWords.side(-1.0, 1.0), "left", "at the limit")


func test_bands_are_fractions_of_the_miscue_limit() -> void:
	# Halving the limit doubles the fraction: 0.05 of 0.5 is the 0.10 edge itself.
	check_eq(TipWords.height(0.05, 0.5), "mid-high", "0.05 of 0.5")
	check_eq(TipWords.height(0.0499, 0.5), "centre", "0.0499 of 0.5")
	check_eq(TipWords.side(-0.04, 0.5), "a touch of left", "-0.04 of 0.5")
	# The table's own limit: a tip 0.3 ball radii low is 0.55 of it.
	check_eq(TipWords.height(-0.3, 0.55), "low", "0.3 low of 0.55")
	check_eq(TipWords.height(-0.2, 0.55), "mid-low", "0.2 low of 0.55")


func test_describe_puts_height_before_side() -> void:
	check_eq(TipWords.describe(Vector2(-0.3, -0.5), 1.0), "low · a touch of left", "low, a touch of left")
	check_eq(TipWords.describe(Vector2(0.6, 0.2), 1.0), "mid-high · right", "mid-high, right")
	check_eq(TipWords.describe(Vector2(0.0, -0.7), 1.0), "low", "the side left out at centre")
	check_eq(TipWords.describe(Vector2(-0.5, 0.05), 1.0), "left", "the height left out at centre")
	check_eq(TipWords.describe(Vector2(0.02, -0.05), 1.0), "centre", "both centre")
	check_eq(TipWords.describe(Vector2.ZERO, 0.55), "centre", "centre ball")


func test_same_strike_reads_the_same() -> void:
	var tip := Vector2(0.17, -0.31)
	var first := TipWords.describe(tip, 0.55)
	for i in 5:
		check_eq(TipWords.describe(tip, 0.55), first, "read again")
	check_eq(first, "low · a touch of right", "0.17 right and 0.31 low of 0.55")


func test_no_limit_or_no_number_reads_centre() -> void:
	check_eq(TipWords.height(0.3, 0.0), "centre", "a zero limit")
	check_eq(TipWords.side(0.3, -1.0), "centre", "a negative limit")
	check_eq(TipWords.height(NAN, 0.55), "centre", "no number")
	check_eq(TipWords.side(INF, 0.55), "centre", "infinite")
