class_name ProShotsList
extends Control
## Pro shots (practice design, 6.4): the filmed shots' titles two to a row, as the free table's
## practice list had them, and Back. A modal card in the middle of the safe area.

## The shot's place in the titles given to set_shots.
signal chosen(index: int)
signal back

const Kit := preload("res://scripts/ui/screens/screen_kit.gd")
const TITLE := "Pro shots"
const COLUMNS := 2
const GAP := 10
const SHOT_FONT_SIZE := 28
const MIN_SHOT_WIDTH := 420.0
## Room past the longest title, so it doesn't run to its button's edge.
const SHOT_SLACK := 24.0
const BACK_WIDTH := 190.0

var auto_place := true

var _shots: Array[Button] = []
var _grid: GridContainer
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


## The titles in the order chosen counts them; every button is as wide as the longest title needs,
## so the two columns line up.
func set_shots(titles: PackedStringArray) -> void:
	for b in _shots:
		_grid.remove_child(b)
		b.queue_free()
	_shots.clear()
	var width := _width_for(titles)
	for i in titles.size():
		var b := Kit.button(titles[i], Vector2(width, Kit.TOUCH))
		b.name = "shot_%d" % i
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.add_theme_font_size_override("font_size", SHOT_FONT_SIZE)
		b.pressed.connect(chosen.emit.bind(i))
		_shots.append(b)
		_grid.add_child(b)
	_auto_place()


## The titles as shown, in order.
func titles() -> PackedStringArray:
	var shown := PackedStringArray()
	for b in _shots:
		shown.append(b.text)
	return shown


## "shot_<index>" or "back".
func control(id: String) -> Button:
	if id == "back":
		return _back
	if id.begins_with("shot_") and id.trim_prefix("shot_").is_valid_int():
		var i := id.trim_prefix("shot_").to_int()
		if i >= 0 and i < _shots.size():
			return _shots[i]
	return null


func place_in(safe_rect: Rect2) -> void:
	Kit.centre(_card, safe_rect)


func _build() -> void:
	theme = SettingsPanel.make_theme()
	Kit.backdrop(self)
	var body := Kit.card(self)
	_card = body.get_parent()
	var title := Kit.label(TITLE, Kit.TITLE_FONT_SIZE)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_LEFT
	body.add_child(title)
	_grid = GridContainer.new()
	_grid.name = "Shots"
	_grid.columns = COLUMNS
	_grid.add_theme_constant_override("h_separation", GAP)
	_grid.add_theme_constant_override("v_separation", GAP)
	body.add_child(_grid)
	_back = Kit.button("Back", Vector2(BACK_WIDTH, Kit.TOUCH))
	_back.size_flags_horizontal = SIZE_SHRINK_BEGIN
	_back.pressed.connect(back.emit)
	body.add_child(_back)


func _width_for(titles: PackedStringArray) -> float:
	var font := get_theme_font(&"font", &"Button")
	var padding := get_theme_stylebox(&"normal", &"Button").get_minimum_size().x + SHOT_SLACK
	var widest := MIN_SHOT_WIDTH
	for words in titles:
		widest = maxf(widest, ceilf(font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1.0, SHOT_FONT_SIZE).x + padding))
	return widest


func _auto_place() -> void:
	if auto_place and is_inside_tree() and visible:
		place_in(SettingsPanel.canvas_safe_rect(self))
