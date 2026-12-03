class_name ExhibitionSummary
extends Control
## After Watch a 147 (spec 10.1): the break the 147 made, and Again or Home. Built like the frame
## summary (ScreenKit). It also ends a real break watched through (practice design, 6.2): its
## points, who made it and where, and Again or Back.

signal again_pressed
signal home_pressed
## A real break's summary has Back where the computer's has Home; so has the computer's when it
## was opened to go back (Watch a 147 from the Practice menu).
signal back_pressed

const Kit := preload("res://scripts/ui/screens/screen_kit.gd")
const HEADLINE_FONT_SIZE := 72
const CARD_WIDTH := 480.0
const HOME_WIDTH := 190.0
const MAXIMUM := "Maximum break"
const SEPARATOR := " · "

var auto_place := true

var _headline: Label
var _maximum: Label
var _maker: Label
var _leave: Button
var _real_break := false
var _goes_back := false
var _controls := {}
var _card: PanelContainer


func _init() -> void:
	visible = false
	set_anchors_preset(PRESET_FULL_RECT)
	_build()


func _ready() -> void:
	Kit.follow_safe_area(self, _auto_place)


## result: {break_points: int, maximum: bool, why: "maximum" | "missed" | "fouled" | "left"}.
## goes_back: its second button is Back (back_pressed) rather than Home.
func open(result: Dictionary, goes_back: bool = false) -> void:
	var missing: Array[String] = []
	var points := Kit.number(result, "result", ["break_points"], missing)
	var maximum: bool = result.get("maximum") == true
	if result.get("maximum") is not bool:
		missing.append("result.maximum")
	Kit.report_missing("ExhibitionSummary", missing)
	_headline.text = Kit.number_text(points) if maximum else "Break %s" % Kit.number_text(points)
	_maximum.visible = maximum
	_set_form(false, goes_back)
	visible = true
	_auto_place()


## A real break's summary. info: {break_points: int, player: String, event: String, year: int},
## the break file's own fields; the line under the points reads "Ronnie O'Sullivan · 1997 World
## Championship, first round".
func open_break(info: Dictionary) -> void:
	var missing: Array[String] = []
	var points := Kit.number(info, "info", ["break_points"], missing)
	var parts := PackedStringArray()
	var player: Variant = info.get("player")
	if player is String and not (player as String).is_empty():
		parts.append(player)
	else:
		missing.append("info.player")
	var year := Kit.number(info, "info", ["year"], missing)
	var event: Variant = info.get("event")
	if event is not String or (event as String).is_empty():
		missing.append("info.event")
		event = ""
	var where := ("%d %s" % [year, event]).strip_edges() if year >= 0 else String(event)
	if not where.is_empty():
		parts.append(where)
	Kit.report_missing("ExhibitionSummary", missing)
	_headline.text = Kit.number_text(points)
	_maximum.visible = false
	_maker.text = SEPARATOR.join(parts)
	_set_form(true, true)
	visible = true
	_auto_place()


func close() -> void:
	visible = false


## "again", and "home" or, for a real break or one opened to go back, "back".
func control(id: String) -> Control:
	return _controls.get(id)


## Whether it shows a real break's summary rather than the computer's.
func is_real_break() -> bool:
	return _real_break


## Every line it shows, top to bottom, for tests and the harness.
func texts() -> PackedStringArray:
	var lines := PackedStringArray([_headline.text])
	if _maximum.visible:
		lines.append(_maximum.text)
	if _maker.visible:
		lines.append(_maker.text)
	return lines


func place_in(safe_rect: Rect2) -> void:
	Kit.centre(_card, safe_rect)


func _build() -> void:
	theme = SettingsPanel.make_theme()
	Kit.backdrop(self)
	var body := Kit.card(self)
	_card = body.get_parent()
	body.custom_minimum_size.x = CARD_WIDTH
	var heading := VBoxContainer.new()
	heading.add_theme_constant_override("separation", 0)
	body.add_child(heading)
	_headline = Kit.label("", HEADLINE_FONT_SIZE)
	heading.add_child(_headline)
	_maximum = Kit.label(MAXIMUM, Kit.SMALL_FONT_SIZE, SettingsPanel.MUTED)
	_maximum.visible = false
	heading.add_child(_maximum)
	_maker = Kit.label("", Kit.SMALL_FONT_SIZE, SettingsPanel.MUTED)
	_maker.visible = false
	heading.add_child(_maker)

	var footer := HBoxContainer.new()
	footer.add_theme_constant_override("separation", 12)
	body.add_child(footer)
	var home := Kit.button("Home", Vector2(HOME_WIDTH, Kit.TOUCH))
	home.pressed.connect(_on_leave)
	_controls["home"] = home
	_leave = home
	footer.add_child(home)
	var again := Kit.button("Again", Vector2(0.0, Kit.TOUCH), true)
	again.size_flags_horizontal = SIZE_EXPAND_FILL
	again.pressed.connect(again_pressed.emit)
	_controls["again"] = again
	footer.add_child(again)


func _set_form(real: bool, goes_back: bool) -> void:
	_real_break = real
	_goes_back = goes_back
	_maker.visible = real and not _maker.text.is_empty()
	_leave.text = "Back" if goes_back else "Home"
	_controls.erase("home")
	_controls.erase("back")
	_controls["back" if goes_back else "home"] = _leave


func _on_leave() -> void:
	if _goes_back:
		back_pressed.emit()
	else:
		home_pressed.emit()


func _auto_place() -> void:
	if auto_place and is_inside_tree() and visible:
		place_in(SettingsPanel.canvas_safe_rect(self))
