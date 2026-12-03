class_name SoloSummary
extends Control
## After a solo frame (practice design, section 8): the points large, then the highest break, the
## pots of the attempts and the strokes; Again or Back. Nothing is saved. Built like the
## exhibition's summary; a key that is missing shows a dash and is named in one app.error.

signal again
signal back

const Kit := preload("res://scripts/ui/screens/screen_kit.gd")
const HEADLINE_FONT_SIZE := 72
const VALUE_FONT_SIZE := 30
const CARD_WIDTH := 480.0
const BACK_WIDTH := 190.0
const POINTS := "Points"

var auto_place := true

var _texts := {}
var _points: Label
var _highest: Label
var _pots: Label
var _strokes: Label
var _controls := {}
var _card: PanelContainer


func _init() -> void:
	visible = false
	set_anchors_preset(PRESET_FULL_RECT)
	_build()


func _ready() -> void:
	Kit.follow_safe_area(self, _auto_place)


## info: {points, highest_break, pots, pot_attempts, strokes}, all whole numbers.
func show_summary(info: Dictionary) -> void:
	var missing: Array[String] = []
	var pots := Kit.number(info, "info", ["pots"], missing)
	var attempts := Kit.number(info, "info", ["pot_attempts"], missing)
	_texts = {
		"points": Kit.number(info, "info", ["points"], missing),
		"highest_break": Kit.number(info, "info", ["highest_break"], missing),
		"pots": "%s of %s" % [Kit.number_text(pots), Kit.number_text(attempts)],
		"strokes": Kit.number(info, "info", ["strokes"], missing),
	}
	Kit.report_missing("SoloSummary", missing)
	_points.text = Kit.number_text(_texts["points"])
	_highest.text = Kit.number_text(_texts["highest_break"])
	_pots.text = _texts["pots"]
	_strokes.text = Kit.number_text(_texts["strokes"])
	visible = true
	_auto_place()


func close() -> void:
	visible = false


## "again" or "back".
func control(id: String) -> Button:
	return _controls.get(id)


## What the card says, for tests and the harness: {points, highest_break, pots ("21 of 30"),
## strokes}; the numbers are ints, -1 where the Dictionary had none (the card shows a dash).
func texts() -> Dictionary:
	return _texts.duplicate()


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
	_points = Kit.label("", HEADLINE_FONT_SIZE)
	heading.add_child(_points)
	heading.add_child(Kit.label(POINTS, Kit.SMALL_FONT_SIZE, SettingsPanel.MUTED))

	var figures := GridContainer.new()
	figures.name = "Figures"
	figures.columns = 2
	figures.add_theme_constant_override("h_separation", 24)
	figures.add_theme_constant_override("v_separation", 10)
	body.add_child(figures)
	_highest = _figure(figures, "Highest break")
	_pots = _figure(figures, "Pot success")
	_strokes = _figure(figures, "Strokes")

	var footer := HBoxContainer.new()
	footer.add_theme_constant_override("separation", 12)
	body.add_child(footer)
	var leave := Kit.button("Back", Vector2(BACK_WIDTH, Kit.TOUCH))
	leave.pressed.connect(back.emit)
	_controls["back"] = leave
	footer.add_child(leave)
	var play := Kit.button("Again", Vector2(0.0, Kit.TOUCH), true)
	play.size_flags_horizontal = SIZE_EXPAND_FILL
	play.pressed.connect(again.emit)
	_controls["again"] = play
	footer.add_child(play)


## A row of the figures: what it is on the left, muted, and its value on the right.
func _figure(grid: GridContainer, caption: String) -> Label:
	var words := Kit.label(caption, Kit.SMALL_FONT_SIZE, SettingsPanel.MUTED)
	words.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	words.size_flags_horizontal = SIZE_EXPAND_FILL
	grid.add_child(words)
	var value := Kit.label("", VALUE_FONT_SIZE)
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	grid.add_child(value)
	return value


func _auto_place() -> void:
	if auto_place and is_inside_tree() and visible:
		place_in(SettingsPanel.canvas_safe_rect(self))
