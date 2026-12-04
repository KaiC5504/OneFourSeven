class_name PracticeMenu
extends Control
## The Practice menu (practice design, section 5): Pro shots, O'Sullivan's 147, Watch a 147 and
## Solo frame, each a name with one line under it, and Back. A modal card in the middle of the safe
## area, in the settings panel's look.

## "pro_shots", "break", "watch_147" or "solo".
signal chosen(row: String)
signal back

const Kit := preload("res://scripts/ui/screens/screen_kit.gd")
const HudKit := preload("res://scripts/match/hud/hud_kit.gd")
const TITLE := "Practice"
const ROWS: Array[String] = ["pro_shots", "break", "watch_147", "solo"]
const NAMES := {
	"pro_shots": "Pro shots",
	"break": "O'Sullivan's 147",
	"watch_147": "Watch a 147",
	"solo": "Solo frame",
}
const LINES := {
	"pro_shots": "Shots measured from broadcasts. Try each.",
	"break": "The 1997 maximum. Watch it, play it.",
	"watch_147": "The computer clears the table.",
	"solo": "The rules, no opponent, rewind.",
}
const CARD_WIDTH := 640.0
const BACK_WIDTH := 190.0
const ROW_GAP := 10

var auto_place := true

var _rows := {}
var _back: Button
var _card: PanelContainer


## A row of a menu: one button as wide as the card, its name with a line under it. The words take
## no touches, so a press anywhere on the row is the button's.
class Row extends PanelContainer:
	const NAME_FONT_SIZE := 30
	const LINE_FONT_SIZE := 28
	const PAD_X := 28
	const PAD_Y := 14
	## The name of a row that can't be chosen: still there, plainly out of reach.
	const DIMMED := Color(SettingsPanel.TEXT, 0.38)
	## Its note, dimmed as much, so it stays quieter than the name.
	const DIMMED_LINE := Color(SettingsPanel.MUTED, 0.38)

	var button: Button
	var _name: Label
	var _line: Label
	var _own_line := ""

	func _init(title: String, line: String) -> void:
		mouse_filter = MOUSE_FILTER_IGNORE
		add_theme_stylebox_override("panel", StyleBoxEmpty.new())
		button = Button.new()
		button.name = "Button"
		button.focus_mode = FOCUS_NONE
		add_child(button)
		var margin := MarginContainer.new()
		margin.mouse_filter = MOUSE_FILTER_IGNORE
		margin.add_theme_constant_override("margin_left", PAD_X)
		margin.add_theme_constant_override("margin_right", PAD_X)
		margin.add_theme_constant_override("margin_top", PAD_Y)
		margin.add_theme_constant_override("margin_bottom", PAD_Y)
		add_child(margin)
		var words := VBoxContainer.new()
		words.mouse_filter = MOUSE_FILTER_IGNORE
		words.add_theme_constant_override("separation", 0)
		words.alignment = BoxContainer.ALIGNMENT_CENTER
		margin.add_child(words)
		_name = _words(title, NAME_FONT_SIZE, SettingsPanel.TEXT)
		_name.name = "Name"
		words.add_child(_name)
		_own_line = line
		_line = _words(line, LINE_FONT_SIZE, SettingsPanel.MUTED)
		_line.name = "Line"
		words.add_child(_line)

	## Off, the row is greyed and `note` stands where its line was; on, its own line is back.
	func set_enabled(enabled: bool, note: String = "") -> void:
		button.disabled = not enabled
		_line.text = _own_line if enabled else note
		_name.add_theme_color_override("font_color", SettingsPanel.TEXT if enabled else DIMMED)
		_line.add_theme_color_override("font_color", SettingsPanel.MUTED if enabled else DIMMED_LINE)

	func title() -> String:
		return _name.text

	## The line under the name: its own, or the note while it is off.
	func line() -> String:
		return _line.text

	static func _words(text: String, font_size: int, colour: Color) -> Label:
		var label := Kit.label(text, font_size, colour)
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
		label.mouse_filter = MOUSE_FILTER_IGNORE
		return label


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


## A row that can't be chosen now (a break with no shots yet) is greyed, says `note` in place of
## its line, and emits nothing; enabled again, it says its own line.
func set_row_enabled(row: String, enabled: bool, note: String) -> void:
	var found: Row = _rows.get(row)
	if found == null:
		HudKit.problem("PracticeMenu: no row \"%s\"; rows are %s" % [row, ", ".join(ROWS)])
		return
	found.set_enabled(enabled, note)
	_auto_place()


func is_row_enabled(row: String) -> bool:
	var found: Row = _rows.get(row)
	return found != null and not found.button.disabled


## A row's button by its id, or "back".
func control(id: String) -> Button:
	if id == "back":
		return _back
	var found: Row = _rows.get(id)
	return found.button if found != null else null


## What each row says, for tests and the harness: {row: {name, line, enabled}} in ROWS' order.
func texts() -> Dictionary:
	var said := {}
	for id in ROWS:
		var found: Row = _rows[id]
		said[id] = {"name": found.title(), "line": found.line(), "enabled": not found.button.disabled}
	return said


func place_in(safe_rect: Rect2) -> void:
	Kit.centre(_card, safe_rect)


func _build() -> void:
	theme = SettingsPanel.make_theme()
	Kit.backdrop(self)
	var body := Kit.card(self)
	_card = body.get_parent()
	body.custom_minimum_size.x = CARD_WIDTH
	var title := Kit.label(TITLE, Kit.TITLE_FONT_SIZE)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	body.add_child(title)
	var rows := VBoxContainer.new()
	rows.name = "Rows"
	rows.add_theme_constant_override("separation", ROW_GAP)
	body.add_child(rows)
	for id in ROWS:
		var row := Row.new(NAMES[id], LINES[id])
		row.name = id
		row.button.pressed.connect(_on_row.bind(id))
		_rows[id] = row
		rows.add_child(row)
	_back = Kit.button("Back", Vector2(BACK_WIDTH, Kit.TOUCH))
	_back.size_flags_horizontal = SIZE_SHRINK_BEGIN
	_back.pressed.connect(back.emit)
	body.add_child(_back)


func _on_row(id: String) -> void:
	# A disabled button takes no tap, but the harness and tests press it directly.
	if (_rows[id] as Row).button.disabled:
		return
	chosen.emit(id)


func _auto_place() -> void:
	if auto_place and is_inside_tree() and visible:
		place_in(SettingsPanel.canvas_safe_rect(self))
