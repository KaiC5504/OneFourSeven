class_name ShotStrip
extends PanelContainer
## The strip at the top of the screen for a filmed or computer-played shot (practice design 6.1):
## a plain cue ball with a dot where the tip struck, the shot's number and ball, the tip in words
## (TipWords), the pace on the power bar's scale and the break so far, then the controls asked for.
## Hidden until show_shot; its owner places it with place_in and hides it. Only its buttons take
## touches, so the table under the rest of it still aims.

signal pressed(control: String)

const Kit := preload("res://scripts/match/hud/hud_kit.gd")
const CONTROLS: Array[String] = ["back", "pause", "resume", "forward", "your_shot", "watch", "again", "show_me",
		"next", "close"]
## The controls with words; the others are drawn (Glyph).
const WORDS := {"your_shot": "Your shot", "watch": "Watch", "again": "Again", "show_me": "Show me", "next": "Next",
		"close": "Back"}
const TOOLTIPS := {"back": "Back one shot", "pause": "Pause", "resume": "Resume", "forward": "Forward one shot"}
const TOUCH := SettingsPanel.TOUCH
const MARGIN := 8.0
## The strip's height with buttons whatever else it shows, so what sits under it never moves.
const HEIGHT := TOUCH + 2.0 * MARGIN
## With no buttons (Watch a 147), as tall as the scoreboard beside it.
const BARE_HEIGHT := Scoreboard.HEIGHT
const GROUP_GAP := 24
const BUTTON_GAP := 8
const BALL_SIZE := 80.0
const TITLE_FONT_SIZE := 30
## The line's sizes, largest first: it takes the first its words fit in, and is trimmed at the last.
const LINE_FONT_SIZES: Array[int] = [26, 24, 22]
const CAPTION_FONT_SIZE := 22
const VALUE_FONT_SIZE := 30
const BUTTON_FONT_SIZE := 26
## The words keep at least this much; past it they are trimmed with an ellipsis.
const MIN_TEXT_WIDTH := 240.0
const PACE_SIZE := Vector2(160.0, 16.0)
## Room on the close button's left for its chevron, and where the chevron's centre is.
const CLOSE_INDENT := 28.0
const CLOSE_CHEVRON_X := 28.0
const WHO := "ShotStrip: the shot"

var _ball := TipBall.new()
var _text := VBoxContainer.new()
var _title := Label.new()
var _line := Label.new()
var _pace_box := VBoxContainer.new()
var _pace_value := Label.new()
var _pace_bar := PaceBar.new()
var _break_box := VBoxContainer.new()
var _break_value := Label.new()
var _controls := HBoxContainer.new()
var _row := HBoxContainer.new()
var _style := Kit.panel_style()
var _bare_style: StyleBoxFlat
var _bare := false
var _buttons := {}
var _shown_controls := PackedStringArray()
var _line_muted := false
## The line as given (TipWords' words in their own lower case); drawn with a capital.
var _line_said := ""


## A plain white cue ball with one dot where the tip struck (KaiC: no red-dotted training ball).
class TipBall extends Control:
	const BALL := Color(0.95, 0.95, 0.93)
	const RIM := Color(0.0, 0.0, 0.0, 0.3)
	const DOT_RADIUS := 7.5

	## As a fraction of the miscue limit.
	var tip := Vector2.ZERO
	var dot := false

	func show_tip(at: Vector2, on: bool) -> void:
		if at == tip and on == dot:
			return
		tip = at
		dot = on
		queue_redraw()

	## Where the dot is drawn, in local coordinates: the spin ball's own scale, so the same strike
	## sits at the same place on both.
	func dot_at() -> Vector2:
		var radius := _radius()
		var offset := Vector2(tip.x, -tip.y) / SpinWidget.EDGE * radius
		return size / 2.0 + offset.limit_length(maxf(radius - DOT_RADIUS, 0.0))

	func _radius() -> float:
		return maxf(minf(size.x, size.y) / 2.0 - 1.0, 0.0)

	func _draw() -> void:
		var radius := _radius()
		if radius <= 0.0:
			return
		draw_circle(size / 2.0, radius, BALL, true, -1.0, true)
		draw_arc(size / 2.0, radius - 1.0, 0.0, TAU, 64, RIM, 2.0, true)
		if dot:
			draw_circle(dot_at(), DOT_RADIUS + 1.5, SpinWidget.CROSS_OUTLINE, true, -1.0, true)
			draw_circle(dot_at(), DOT_RADIUS, SpinWidget.CROSS_COLOUR, true, -1.0, true)


## The pace on the power bar's scale, filled in the power bar's colour.
class PaceBar extends Control:
	const TRACK := Color(1.0, 1.0, 1.0, 0.16)
	const BAR_HEIGHT := 10.0

	var pace := 0.0
	var _track := StyleBoxFlat.new()
	var _fill := StyleBoxFlat.new()

	func _init() -> void:
		_track.bg_color = TRACK
		_fill.bg_color = PullControl.FILL_COLOUR
		for box: StyleBoxFlat in [_track, _fill]:
			box.set_corner_radius_all(int(BAR_HEIGHT / 2.0))
			box.anti_aliasing = true

	func set_pace(value: float) -> void:
		if value == pace:
			return
		pace = value
		queue_redraw()

	func _draw() -> void:
		var bar := Rect2(Vector2(0.0, (size.y - BAR_HEIGHT) / 2.0), Vector2(size.x, BAR_HEIGHT))
		draw_style_box(_track, bar)
		if pace > 0.0:
			draw_style_box(_fill, Rect2(bar.position, Vector2(maxf(bar.size.x * pace, BAR_HEIGHT), BAR_HEIGHT)))


## A button's drawn sign, in the button's text colour: Back's chevron, the skip signs that step a
## shot (a triangle run into a bar, as on a media player), the pause bars or the play triangle.
## Back is the only chevron, so a step is never read as leaving.
class Glyph extends Control:
	const SIGNS := {"back": "previous", "forward": "next", "close": "chevron", "pause": "pause", "resume": "play"}
	const ARM := 13.0
	const STROKE := 5.0
	const BAR := Vector2(8.0, 30.0)
	const BAR_GAP := 8.0
	const TRIANGLE := 15.0
	const SKIP_GAP := 2.0

	var kind := ""
	var centre_x := -1.0

	## at_x: the sign's centre from the button's left edge; -1 centres it.
	func _init(what: String, at_x: float = -1.0) -> void:
		kind = what
		centre_x = at_x
		mouse_filter = MOUSE_FILTER_IGNORE
		set_anchors_preset(PRESET_FULL_RECT)

	## What a control's button draws: one of SIGNS' values, "" for a button of words.
	static func sign_for(control: String) -> String:
		return String(SIGNS.get(control, ""))

	func _draw() -> void:
		var button := get_parent() as Button
		var colour := SettingsPanel.TEXT
		if button != null:
			var state := "font_color"
			if button.disabled:
				state = "font_disabled_color"
			elif button.get_draw_mode() in [BaseButton.DRAW_PRESSED, BaseButton.DRAW_HOVER_PRESSED]:
				state = "font_pressed_color"
			colour = button.get_theme_color(state)
		var c := Vector2(centre_x if centre_x >= 0.0 else size.x / 2.0, size.y / 2.0)
		match sign_for(kind):
			"chevron":
				_chevron(c, -1.0, colour)
			"previous":
				_skip(c, -1.0, colour)
			"next":
				_skip(c, 1.0, colour)
			"pause":
				for side: float in [-1.0, 1.0]:
					var left := c.x + side * (BAR_GAP / 2.0 + BAR.x / 2.0) - BAR.x / 2.0
					draw_rect(Rect2(Vector2(left, c.y - BAR.y / 2.0), BAR), colour)
			"play":
				draw_colored_polygon(PackedVector2Array([c + Vector2(-TRIANGLE * 0.6, -TRIANGLE),
						c + Vector2(TRIANGLE, 0.0), c + Vector2(-TRIANGLE * 0.6, TRIANGLE)]), colour)

	# Previous for -1, next for 1: the play triangle run into a pause bar, the pair centred.
	func _skip(c: Vector2, pointing: float, colour: Color) -> void:
		var length := TRIANGLE * 1.6
		var half := (length + SKIP_GAP + BAR.x) / 2.0
		var base := c.x - pointing * half
		draw_colored_polygon(PackedVector2Array([Vector2(base, c.y - TRIANGLE), Vector2(base + pointing * length, c.y),
				Vector2(base, c.y + TRIANGLE)]), colour)
		var bar_left := c.x + half - BAR.x if pointing > 0.0 else c.x - half
		draw_rect(Rect2(Vector2(bar_left, c.y - BAR.y / 2.0), BAR), colour)

	# Pointing left for -1, right for 1, its tip a little past the centre so it looks centred.
	func _chevron(c: Vector2, pointing: float, colour: Color) -> void:
		var tip := c + Vector2(pointing * ARM * 0.4, 0.0)
		var back := tip - Vector2(pointing * ARM, 0.0)
		draw_polyline(PackedVector2Array([back + Vector2(0.0, -ARM), tip, back + Vector2(0.0, ARM)]), colour, STROKE,
				true)


func _init() -> void:
	theme = SettingsPanel.make_theme()
	mouse_filter = MOUSE_FILTER_IGNORE
	visible = false
	_style.set_content_margin_all(MARGIN)
	_style.content_margin_left = MARGIN + 4.0
	_bare_style = _style.duplicate()
	_bare_style.content_margin_top = (BARE_HEIGHT - BALL_SIZE) / 2.0
	_bare_style.content_margin_bottom = _bare_style.content_margin_top
	add_theme_stylebox_override("panel", _style)
	_row.name = "Row"
	_row.add_theme_constant_override("separation", GROUP_GAP)
	_row.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_row)

	_ball.name = "Ball"
	_ball.custom_minimum_size = Vector2(BALL_SIZE, BALL_SIZE)
	_ball.size_flags_vertical = SIZE_SHRINK_CENTER
	_ball.mouse_filter = MOUSE_FILTER_IGNORE
	_row.add_child(_ball)

	_text.name = "Text"
	_text.custom_minimum_size.x = MIN_TEXT_WIDTH
	_text.size_flags_horizontal = SIZE_EXPAND_FILL
	_text.alignment = BoxContainer.ALIGNMENT_CENTER
	_text.add_theme_constant_override("separation", 0)
	_text.mouse_filter = MOUSE_FILTER_IGNORE
	_row.add_child(_text)
	_text.add_child(_label(_title, "Title", TITLE_FONT_SIZE, SettingsPanel.TEXT))
	_text.add_child(_label(_line, "Line", LINE_FONT_SIZES[0], SettingsPanel.TEXT))
	# Trimmed, a label has no width of its own: the column's minimum is MIN_TEXT_WIDTH.
	for label: Label in [_title, _line]:
		label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_line.resized.connect(_fit_line)

	_pace_box.name = "Pace"
	_column(_row, _pace_box)
	var pace_top := HBoxContainer.new()
	pace_top.mouse_filter = MOUSE_FILTER_IGNORE
	_pace_box.add_child(pace_top)
	pace_top.add_child(_label(Label.new(), "Caption", CAPTION_FONT_SIZE, SettingsPanel.MUTED, "PACE"))
	var spacer := Control.new()
	spacer.size_flags_horizontal = SIZE_EXPAND_FILL
	spacer.mouse_filter = MOUSE_FILTER_IGNORE
	pace_top.add_child(spacer)
	pace_top.add_child(_label(_pace_value, "Value", CAPTION_FONT_SIZE, SettingsPanel.TEXT))
	_pace_bar.name = "Bar"
	_pace_bar.custom_minimum_size = PACE_SIZE
	_pace_bar.mouse_filter = MOUSE_FILTER_IGNORE
	_pace_box.add_child(_pace_bar)

	_break_box.name = "Break"
	_column(_row, _break_box)
	_break_box.add_child(_label(Label.new(), "Caption", CAPTION_FONT_SIZE, SettingsPanel.MUTED, "BREAK"))
	_break_box.add_child(_label(_break_value, "Value", VALUE_FONT_SIZE, SettingsPanel.TEXT))
	for label: Label in _break_box.get_children():
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER

	_controls.name = "Controls"
	_controls.add_theme_constant_override("separation", BUTTON_GAP)
	_controls.mouse_filter = MOUSE_FILTER_IGNORE
	_row.add_child(_controls)
	for control in CONTROLS:
		_controls.add_child(_button(control))
	_show(_pace_box, false)
	_show(_break_box, false)
	_set_bare(true)


## info: number and of (the shot's place in its set; of 0 or missing leaves "of" out), ball (its
## name), hint (what the white should do), tip (Vector2, as a fraction of the miscue limit), pace
## (0 to 1, the power bar's scale), reveal (true shows the tip dot, the words and the pace; false
## hides them and shows the hint in the words' place), break_points (-1 hides the break), result
## (the line after an attempt; when set it takes the words' or the hint's place). A missing key
## leaves its part empty; one of the wrong type does too and is logged once.
func show_shot(info: Dictionary) -> void:
	var reveal := _flag(info, "reveal")
	var tip: Variant = _vector(info, "tip")
	var pace := _number(info, "pace", -1.0)
	var break_points := _integer(info, "break_points", -1)
	var result := _string(info, "result")
	var words := TipWords.describe(tip, 1.0) if reveal and tip is Vector2 else ""
	_set_text(_title, title_for(_integer(info, "number", 0), _integer(info, "of", 0), _string(info, "ball")))
	var line := result
	if line.is_empty():
		line = words if not words.is_empty() else _string(info, "hint")
	_line_said = line
	_set_text(_line, _capital(line))
	_fit_line()
	_mute_line(result.is_empty() and words.is_empty())
	_ball.show_tip(tip if tip is Vector2 else Vector2.ZERO, reveal and tip is Vector2)
	var pace_shown := reveal and pace >= 0.0
	if pace_shown:
		_pace_bar.set_pace(clampf(pace, 0.0, 1.0))
		_set_text(_pace_value, "%d%%" % roundi(clampf(pace, 0.0, 1.0) * 100.0))
	_show(_pace_box, pace_shown)
	if break_points >= 0:
		_set_text(_break_value, str(break_points))
	_show(_break_box, break_points >= 0)
	_show(self, true)


## Shows the buttons named, in that order, and hides the rest; those also in `dimmed` show dimmed
## and take no touch. Names are from CONTROLS; any other is left out and logged once.
func set_controls(names: PackedStringArray, dimmed: PackedStringArray = PackedStringArray()) -> void:
	var wanted := PackedStringArray()
	for control in names:
		if not _buttons.has(control):
			Kit.problem("ShotStrip: no control \"%s\" (the controls are %s)" % [control, ", ".join(CONTROLS)])
		elif not wanted.has(control):
			wanted.append(control)
	for i in wanted.size():
		var b: Button = _buttons[wanted[i]]
		if b.get_index() != i:
			_controls.move_child(b, i)
	for control: String in _buttons:
		var b: Button = _buttons[control]
		_show(b, wanted.has(control))
		var off := wanted.has(control) and dimmed.has(control)
		if b.disabled != off:
			b.disabled = off
	_shown_controls = wanted
	_set_bare(wanted.is_empty())


## The buttons showing, in order.
func shown_controls() -> PackedStringArray:
	return _shown_controls.duplicate()


## The buttons showing dimmed, in order.
func dimmed_controls() -> PackedStringArray:
	var out := PackedStringArray()
	for control in _shown_controls:
		if (_buttons[control] as Button).disabled:
			out.append(control)
	return out


## One of CONTROLS' buttons, shown or not; null for any other name.
func button(control: String) -> Button:
	return _buttons.get(control)


## What the strip shows now: title, line (the words as TipWords gives them, drawn with a capital;
## the hint or the result), tip_dot (whether the dot is on the ball), tip, pace (-1 while hidden),
## break ("" while hidden), controls and dimmed.
func shown() -> Dictionary:
	return {"title": _title.text, "line": _line_said, "tip_dot": _ball.dot, "tip": _ball.tip,
			"pace": _pace_bar.pace if _pace_box.visible else -1.0,
			"break": _break_value.text if _break_box.visible else "", "controls": shown_controls(),
			"dimmed": dimmed_controls()}


## "12 of 36 · Black", "12 · Black" with no `of`, "Black" with no number.
static func title_for(number: int, of: int, ball: String) -> String:
	var parts := PackedStringArray()
	if number > 0:
		parts.append("%d of %d" % [number, of] if of > 0 else str(number))
	if not ball.is_empty():
		parts.append(_capital(ball))
	return TipWords.SEPARATOR.join(parts)


## Puts the strip along the top of `area` (canvas units), as wide as the area and HEIGHT tall, or
## wider if its controls and the words' least width need it. Writes only what changed, so a
## steady poll never makes low-processor mode redraw.
func place_in(area: Rect2) -> void:
	var least := get_combined_minimum_size()
	Kit.put(self, area.position.round(), Vector2(maxf(area.size.x, least.x), least.y).round())


## Where the strip is, in canvas units.
func covered_rect() -> Rect2:
	return Rect2(position, size)


func _button(control: String) -> Button:
	var b := Kit.button(String(WORDS.get(control, "")), Vector2(TOUCH, TOUCH), BUTTON_FONT_SIZE)
	b.name = control
	b.visible = false
	b.tooltip_text = String(TOOLTIPS.get(control, ""))
	if control == "close":
		for state: String in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
			var box := theme.get_stylebox(state, "Button").duplicate() as StyleBox
			box.content_margin_left += CLOSE_INDENT
			b.add_theme_stylebox_override(state, box)
	if not WORDS.has(control) or control == "close":
		var glyph := Glyph.new(control, CLOSE_CHEVRON_X if control == "close" else -1.0)
		b.add_child(glyph)
		# The sign follows the button's state, which redraws the button.
		b.draw.connect(glyph.queue_redraw)
	b.pressed.connect(pressed.emit.bind(control))
	_buttons[control] = b
	return b


func _column(row: HBoxContainer, box: VBoxContainer) -> void:
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 2)
	box.mouse_filter = MOUSE_FILTER_IGNORE
	row.add_child(box)


func _label(label: Label, label_name: String, font_size: int, colour: Color, words: String = "") -> Label:
	label.name = label_name
	label.text = words
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_color", colour)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.mouse_filter = MOUSE_FILTER_IGNORE
	return label


## The line's font size now.
func line_font_size() -> int:
	return _line.get_theme_font_size("font_size")


# With no buttons the row need hold only the ball, so the strip is as tall as the scoreboard.
func _set_bare(bare: bool) -> void:
	if bare == _bare:
		return
	_bare = bare
	_row.custom_minimum_size.y = BALL_SIZE if bare else TOUCH
	add_theme_stylebox_override("panel", _bare_style if bare else _style)


# A long hint steps down a size or two rather than lose its end.
func _fit_line() -> void:
	var width := _line.size.x
	if width <= 0.0:
		return
	var font := _line.get_theme_font("font")
	var chosen: int = LINE_FONT_SIZES[-1]
	for font_size in LINE_FONT_SIZES:
		if font.get_string_size(_line.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0, font_size).x <= width:
			chosen = font_size
			break
	if line_font_size() != chosen:
		_line.add_theme_font_size_override("font_size", chosen)


# The hint reads quieter than the words and the result.
func _mute_line(muted: bool) -> void:
	if muted == _line_muted:
		return
	_line_muted = muted
	_line.add_theme_color_override("font_color", SettingsPanel.MUTED if muted else SettingsPanel.TEXT)


static func _capital(words: String) -> String:
	return words.left(1).to_upper() + words.substr(1)


static func _set_text(label: Label, words: String) -> void:
	if label.text != words:
		label.text = words


static func _show(item: CanvasItem, on: bool) -> void:
	if item.visible != on:
		item.visible = on


static func _string(info: Dictionary, key: String) -> String:
	var value: Variant = info.get(key)
	if value == null:
		return ""
	if value is String or value is StringName:
		return str(value)
	Kit.missing(WHO, key)
	return ""


static func _flag(info: Dictionary, key: String) -> bool:
	var value: Variant = info.get(key)
	if value == null:
		return false
	if value is bool:
		return value
	Kit.missing(WHO, key)
	return false


static func _number(info: Dictionary, key: String, fallback: float) -> float:
	var value: Variant = info.get(key)
	if value == null:
		return fallback
	if (value is float or value is int) and is_finite(value):
		return float(value)
	Kit.missing(WHO, key)
	return fallback


# JSON gives every number as a float.
static func _integer(info: Dictionary, key: String, fallback: int) -> int:
	var value := _number(info, key, NAN)
	return int(value) if is_finite(value) else fallback


# A Vector2, or [x, y] as JSON gives it; null when missing or unusable.
static func _vector(info: Dictionary, key: String) -> Variant:
	var value: Variant = info.get(key)
	if value == null:
		return null
	if value is Vector2 and (value as Vector2).is_finite():
		return value
	if value is Array and (value as Array).size() == 2:
		var pair := value as Array
		if (pair[0] is float or pair[0] is int) and (pair[1] is float or pair[1] is int) \
				and is_finite(pair[0]) and is_finite(pair[1]):
			return Vector2(float(pair[0]), float(pair[1]))
	Kit.missing(WHO, key)
	return null
