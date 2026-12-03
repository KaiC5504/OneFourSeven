class_name SoloSetup
extends Control
## The solo frame's start (practice design, section 8): Full rack, which he breaks off, or Open
## table, one of the exhibition tables with the reds already spread; and Back. Its rows are the
## Practice menu's.

## "rack" or "open".
signal chosen(start: String)
signal back

const Kit := preload("res://scripts/ui/screens/screen_kit.gd")
const TITLE := "Solo frame"
const STARTS: Array[String] = ["rack", "open"]
const NAMES := {"rack": "Full rack", "open": "Open table"}
const LINES := {"rack": "You break off.", "open": "The reds already open."}

var auto_place := true

var _rows := {}
var _back: Button
var _card: PanelContainer


func _init() -> void:
	visible = false
	set_anchors_preset(PRESET_FULL_RECT)
	_build()


func _ready() -> void:
	Kit.follow_safe_area(self, _auto_place)


func open() -> void:
	visible = true
	_auto_place()


func close() -> void:
	visible = false


## "rack", "open" or "back".
func control(id: String) -> Button:
	if id == "back":
		return _back
	var found: PracticeMenu.Row = _rows.get(id)
	return found.button if found != null else null


## What each start says: {start: {name, line}}.
func texts() -> Dictionary:
	var said := {}
	for id in STARTS:
		var found: PracticeMenu.Row = _rows[id]
		said[id] = {"name": found.title(), "line": found.line()}
	return said


func place_in(safe_rect: Rect2) -> void:
	Kit.centre(_card, safe_rect)


func _build() -> void:
	theme = SettingsPanel.make_theme()
	Kit.backdrop(self)
	var body := Kit.card(self)
	_card = body.get_parent()
	body.custom_minimum_size.x = PracticeMenu.CARD_WIDTH
	var title := Kit.label(TITLE, Kit.TITLE_FONT_SIZE)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	body.add_child(title)
	var rows := VBoxContainer.new()
	rows.name = "Rows"
	rows.add_theme_constant_override("separation", PracticeMenu.ROW_GAP)
	body.add_child(rows)
	for id in STARTS:
		var row := PracticeMenu.Row.new(NAMES[id], LINES[id])
		row.name = id
		row.button.pressed.connect(chosen.emit.bind(id))
		_rows[id] = row
		rows.add_child(row)
	_back = Kit.button("Back", Vector2(PracticeMenu.BACK_WIDTH, Kit.TOUCH))
	_back.size_flags_horizontal = SIZE_SHRINK_BEGIN
	_back.pressed.connect(back.emit)
	body.add_child(_back)


func _auto_place() -> void:
	if auto_place and is_inside_tree() and visible:
		place_in(SettingsPanel.canvas_safe_rect(self))
