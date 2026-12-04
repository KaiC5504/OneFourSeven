extends TestCase
## The Practice build's screens (practice design, sections 5, 6.2, 6.4 and 8): the Practice menu,
## the pro shots list, the solo frame's start and summary, a real break's summary and the pause
## menu's solo form. Every row and button emits its signal with its argument, a row that is off
## emits nothing and says its note, the summaries say what they are given, and each card sits in
## the phone's safe area, readable, with nothing on top of anything else.

const HudKit := preload("res://scripts/match/hud/hud_kit.gd")
const PRACTICE_PATH := "res://data/practice.json"
const BREAK_PATH := "res://data/breaks/osullivan_1997.json"
## The phone's safe area as the HUD takes it, the canvas with the Dynamic Island's insets, and a
## narrow canvas.
const SAFE_RECTS: Array[Rect2] = [Rect2(124.0, 0.0, 1664.0, 838.0), Rect2(120.0, 0.0, 1672.0, 880.0),
		Rect2(0.0, 0.0, 1200.0, 880.0)]
## 28 units is 30 px in its capitals on the phone (1.5 px a unit).
const MIN_FONT_SIZE := 28
const MENU := {
	"pro_shots": ["Pro shots", "Shots measured from broadcasts. Try each."],
	"break": ["O'Sullivan's 147", "The 1997 maximum. Watch it, play it."],
	"watch_147": ["Watch a 147", "The computer clears the table."],
	"solo": ["Solo frame", "The rules, no opponent, rewind."],
}
const STARTS := {
	"rack": ["Full rack", "You break off."],
	"open": ["Open table", "The reds already open."],
}
const NOTE := "Not ready yet: still being measured."
const SUMMARY := {"points": 62, "highest_break": 34, "pots": 21, "pot_attempts": 30, "strokes": 45}
const BREAK_INFO := {"break_points": 147, "player": "Ronnie O'Sullivan", "event": "World Championship, first round",
		"year": 1997}
const BREAK_LINE := "Ronnie O'Sullivan · 1997 World Championship, first round"

var _log_start := 0


func test_every_new_screen_starts_hidden_and_covers_the_canvas() -> void:
	var screens: Array[Control] = [PracticeMenu.new(), ProShotsList.new(), SoloSetup.new(), SoloSummary.new()]
	for screen in screens:
		var screen_name: String = screen.get_script().get_global_name()
		check(not screen.visible, "%s is hidden until opened" % screen_name)
		check_eq([screen.anchor_left, screen.anchor_top, screen.anchor_right, screen.anchor_bottom], [0.0, 0.0, 1.0, 1.0],
				"%s covers the canvas" % screen_name)
		var backdrop := screen.get_node("Backdrop") as Control
		check_eq(backdrop.mouse_filter, Control.MOUSE_FILTER_STOP, "%s takes every touch" % screen_name)
		screen.free()
	var menu := PracticeMenu.new()
	menu.open()
	check(menu.visible, "open shows it")
	menu.close()
	check(not menu.visible, "close hides it")
	menu.free()


func test_practice_menu_rows_say_their_words_and_emit_their_ids() -> void:
	var menu := PracticeMenu.new()
	var got: Array = []
	menu.chosen.connect(func(row: String) -> void: got.append(row))
	menu.back.connect(func() -> void: got.append("<back>"))
	check_eq(PracticeMenu.ROWS, ["pro_shots", "break", "watch_147", "solo"] as Array[String], "the four rows, in order")
	for id: String in MENU:
		check_eq(menu.texts()[id], {"name": MENU[id][0], "line": MENU[id][1], "enabled": true}, id)
		check(_says(menu, MENU[id][0]) and _says(menu, MENU[id][1]), "%s shows: %s" % [id, _shown(menu)])
		menu.control(id).pressed.emit()
	menu.control("back").pressed.emit()
	check_eq(got, ["pro_shots", "break", "watch_147", "solo", "<back>"], "each row its id, then Back")
	check_eq(menu.control("back").text, "Back", "Back's word")
	check(_says(menu, "Practice"), "titled Practice")
	var ys: Array[float] = []
	menu.auto_place = false
	tree.root.add_child(menu)
	menu.open()
	await tree.process_frame
	menu.place_in(SAFE_RECTS[0])
	await tree.process_frame
	for id: String in MENU:
		ys.append(menu.control(id).get_global_rect().position.y)
	for i in ys.size() - 1:
		check(ys[i] < ys[i + 1], "top to bottom in the design's order: %s" % [ys])
	check(menu.control("back").get_global_rect().position.y > ys.back(), "Back under them")
	check(menu.control("nonsense") == null, "no other row")
	menu.queue_free()
	await tree.process_frame


func test_a_row_that_is_off_emits_nothing_and_says_its_note() -> void:
	HudKit.forget_reported()
	var menu := PracticeMenu.new()
	var got: Array = []
	menu.chosen.connect(func(row: String) -> void: got.append(row))
	menu.set_row_enabled("break", false, NOTE)
	check(not menu.is_row_enabled("break") and menu.control("break").disabled, "the row is off")
	check_eq(menu.texts()["break"], {"name": "O'Sullivan's 147", "line": NOTE, "enabled": false}, "its note in place of its line")
	check(_says(menu, NOTE) and not _says(menu, MENU["break"][1]), "the card says the note: %s" % [_shown(menu)])
	var name_label := menu.find_child("break", true, false).find_child("Name", true, false) as Label
	check(name_label.get_theme_color("font_color").a < 0.6, "its name greyed: %s" % name_label.get_theme_color("font_color"))
	var line_label := menu.find_child("break", true, false).find_child("Line", true, false) as Label
	var on_card := func(label: Label) -> float:
		return SettingsPanel.CARD.blend(label.get_theme_color("font_color")).get_luminance()
	check(on_card.call(line_label) <= on_card.call(name_label), "its note no brighter than its greyed name: %.3f against %.3f"
			% [on_card.call(line_label), on_card.call(name_label)])
	menu.control("break").pressed.emit()
	check_eq(got, [], "pressing it chooses nothing")
	menu.control("solo").pressed.emit()
	check_eq(got, ["solo"], "the others still choose")
	menu.set_row_enabled("break", true, "")
	check_eq(menu.texts()["break"], {"name": "O'Sullivan's 147", "line": MENU["break"][1], "enabled": true},
			"back on, its own line again")
	check_near(name_label.get_theme_color("font_color").a, 1.0, 1.0e-6, "and its name bright")
	check_eq(line_label.get_theme_color("font_color"), SettingsPanel.MUTED, "its line as quiet as the others'")
	menu.control("break").pressed.emit()
	check_eq(got, ["solo", "break"], "and it chooses")
	_mark_log()
	menu.set_row_enabled("rewind", false, NOTE)
	menu.set_row_enabled("rewind", false, NOTE)
	var logged := _logged("app.error")
	check(logged.size() == 1 and String(logged[0].get("message", "")).contains("rewind"), "an unknown row is logged once: %s"
			% [logged])
	menu.free()


func test_pro_shots_list_lists_the_titles_two_to_a_row() -> void:
	var titles := _practice_titles()
	check_eq(titles.size(), 9, "the nine filmed shots")
	var list := ProShotsList.new()
	var got: Array = []
	list.chosen.connect(func(index: int) -> void: got.append(index))
	list.back.connect(func() -> void: got.append("<back>"))
	list.set_shots(titles)
	check_eq(list.titles(), titles, "the titles, in order")
	for i in titles.size():
		check_eq(list.control("shot_%d" % i).text, titles[i], "shot %d's button" % i)
		list.control("shot_%d" % i).pressed.emit()
	list.control("back").pressed.emit()
	var expected: Array = range(titles.size())
	expected.append("<back>")
	check_eq(got, expected, "each title its index, then Back")
	check(list.control("shot_9") == null and list.control("shot_x") == null, "no tenth shot")
	check(_says(list, "Pro shots"), "titled Pro shots")

	list.auto_place = false
	tree.root.add_child(list)
	list.open()
	await tree.process_frame
	list.place_in(SAFE_RECTS[0])
	await tree.process_frame
	var first := list.control("shot_0").get_global_rect()
	var second := list.control("shot_1").get_global_rect()
	var third := list.control("shot_2").get_global_rect()
	check_near(first.position.y, second.position.y, 0.5, "the first two side by side")
	check(second.position.x > first.end.x, "the second right of the first")
	check(third.position.y > first.end.y, "the third on the next row")
	check_near(third.position.x, first.position.x, 0.5, "under the first")
	for i in titles.size():
		var b := list.control("shot_%d" % i)
		check_near(b.size.x, first.size.x, 0.5, "every button one width: %d" % i)
		var words := b.get_theme_font("font").get_string_size(b.text, HORIZONTAL_ALIGNMENT_LEFT, -1.0,
				b.get_theme_font_size("font_size")).x
		check(b.size.x >= words + 16.0, "%s fits its button: %f for %f" % [b.text, b.size.x, words])

	var two := PackedStringArray(["One", "Two"])
	list.set_shots(two)
	await tree.process_frame
	check_eq(list.titles(), two, "a new list replaces the old")
	check(list.control("shot_2") == null, "the old buttons go")
	got.clear()
	list.control("shot_1").pressed.emit()
	check_eq(got, [1], "and the new ones count from 0")
	list.queue_free()
	await tree.process_frame


func test_solo_setup_sends_each_start() -> void:
	var setup := SoloSetup.new()
	var got: Array = []
	setup.chosen.connect(func(start: String) -> void: got.append(start))
	setup.back.connect(func() -> void: got.append("<back>"))
	for id: String in STARTS:
		check_eq(setup.texts()[id], {"name": STARTS[id][0], "line": STARTS[id][1]}, id)
		check(_says(setup, STARTS[id][0]) and _says(setup, STARTS[id][1]), "%s shows: %s" % [id, _shown(setup)])
		setup.control(id).pressed.emit()
	setup.control("back").pressed.emit()
	check_eq(got, ["rack", "open", "<back>"], "each start its id, then Back")
	check(_says(setup, "Solo frame"), "titled Solo frame")
	check(setup.control("empty") == null, "no other start")
	setup.free()


func test_solo_summary_shows_what_it_is_given() -> void:
	var card := SoloSummary.new()
	_mark_log()
	card.show_summary(SUMMARY)
	check(card.visible, "showing opens it")
	check_eq(card.texts(), {"points": 62, "highest_break": 34, "pots": "21 of 30", "strokes": 45}, "what it says")
	for words: String in ["62", "Points", "Highest break", "34", "Pot success", "21 of 30", "Strokes", "45"]:
		check(_says(card, words), "the card says %s: %s" % [words, _shown(card)])
	var big := _label(card, "62")
	var small := _label(card, "34")
	check(big != null and small != null and big.get_theme_font_size("font_size") > small.get_theme_font_size("font_size"),
			"the points are the big number")
	check_eq(_logged("app.error"), [], "nothing missing")
	card.show_summary({"points": 0, "highest_break": 0, "pots": 0, "pot_attempts": 0, "strokes": 1})
	check_eq(card.texts(), {"points": 0, "highest_break": 0, "pots": "0 of 0", "strokes": 1}, "a frame with nothing potted")
	card.close()
	check(not card.visible, "close hides it")

	_mark_log()
	card.show_summary({"points": 40.0, "pots": "many"})
	check_eq(card.texts(), {"points": 40, "highest_break": -1, "pots": "– of –", "strokes": -1}, "what is there shows")
	check(_says(card, "40") and _says(card, "–"), "a dash where a number is missing: %s" % [_shown(card)])
	var logged := _logged("app.error")
	check_eq(logged.size(), 1, "one app.error for the lot")
	if logged.size() == 1:
		var message := String(logged[0].get("message", ""))
		check(message.begins_with("SoloSummary"), "naming the screen: %s" % message)
		for key: String in ["info.highest_break", "info.pots", "info.pot_attempts", "info.strokes"]:
			check(message.contains(key), "it names %s: %s" % [key, message])
		check(not message.contains("info.points"), "and only what is missing")
	card.free()


func test_solo_summary_buttons_emit_their_signals() -> void:
	var card := SoloSummary.new()
	var got: Array = []
	card.again.connect(func() -> void: got.append("again"))
	card.back.connect(func() -> void: got.append("back"))
	card.control("again").pressed.emit()
	card.control("back").pressed.emit()
	check_eq(got, ["again", "back"], "signals")
	check_eq([card.control("again").text, card.control("back").text], ["Again", "Back"], "words")
	check_eq((card.control("again").get_theme_stylebox("normal") as StyleBoxFlat).bg_color, SettingsPanel.TEXT,
			"Again is the primary button")
	check(card.control("home") == null, "no other buttons")
	card.free()


func test_a_real_breaks_summary_says_who_and_where_and_goes_back() -> void:
	var card := ExhibitionSummary.new()
	var got: Array = []
	card.again_pressed.connect(func() -> void: got.append("again"))
	card.home_pressed.connect(func() -> void: got.append("home"))
	card.back_pressed.connect(func() -> void: got.append("back"))
	_mark_log()
	card.open_break(BREAK_INFO)
	check(card.visible and card.is_real_break(), "open_break shows the real break's form")
	check_eq(card.texts(), PackedStringArray(["147", BREAK_LINE]), "the points and who made them where")
	check(_says(card, "147") and _says(card, BREAK_LINE), "the card says so: %s" % [_shown(card)])
	check(not _says(card, ExhibitionSummary.MAXIMUM), "no computer's caption")
	check(card.control("home") == null, "no Home")
	check_eq((card.control("back") as Button).text, "Back", "Back where Home was")
	(card.control("back") as Button).pressed.emit()
	(card.control("again") as Button).pressed.emit()
	check_eq(got, ["back", "again"], "Back and Again, never Home")
	check_eq(_logged("app.error"), [], "nothing missing")

	var file: Variant = JSON.parse_string(FileAccess.get_file_as_string(BREAK_PATH))
	check(file is Dictionary, "the break file is there (scripts/sync_data.py)")
	if file is Dictionary:
		var info := (file as Dictionary).duplicate()
		info["break_points"] = 147
		card.open_break(info)
		check_eq(card.texts(), PackedStringArray(["147", BREAK_LINE]), "the break file's own fields serve")

	card.open({"break_points": 147, "maximum": true, "why": "maximum"})
	check(not card.is_real_break(), "the computer's form again")
	check_eq(card.texts(), PackedStringArray(["147", ExhibitionSummary.MAXIMUM]), "its words, the line gone")
	check(card.control("back") == null and (card.control("home") as Button).text == "Home", "Home is back")
	got.clear()
	(card.control("home") as Button).pressed.emit()
	check_eq(got, ["home"], "and emits home_pressed")

	_mark_log()
	card.open_break({"break_points": 147, "player": "Ronnie O'Sullivan"})
	check_eq(card.texts(), PackedStringArray(["147", "Ronnie O'Sullivan"]), "what is there shows")
	var logged := _logged("app.error")
	check(logged.size() == 1 and String(logged[0].get("message", "")).contains("info.event")
			and String(logged[0].get("message", "")).contains("info.year"), "the rest named once in the log: %s" % [logged])
	card.free()


func test_the_pause_menus_solo_form() -> void:
	var pause := PauseMenu.new()
	var got := _pause_signals(pause)
	pause.open(true, true, true, false, true)
	check(pause.is_solo(), "the solo form")
	for id: String in ["resume", "restart", "settings", "quit"]:
		check(_shows(pause, pause.button(id)), "%s is on the menu" % id)
	for id: String in ["concede_frame", "concede_match", "claim_frame"]:
		check(not _shows(pause, pause.button(id)), "no %s in a frame alone" % id)
	check_eq(pause.button("restart").text, "Restart", "Restart's word")
	pause.set_available(true, true, true)
	check(not _shows(pause, pause.button("claim_frame")), "nothing the engine offers brings a claim back")
	pause.button("resume").pressed.emit()
	pause.button("settings").pressed.emit()
	check_eq(got, ["resume", "settings"], "Resume and Settings at once")
	got.clear()

	var asks := {"restart": ["restart_pressed", "The frame will start again"], "quit": ["quit_confirmed", "The frame will be discarded"]}
	for action: String in asks:
		pause.button(action).pressed.emit()
		check_eq(got, [], "%s: nothing before Confirm" % action)
		check_eq(pause.confirming(), action, "%s asks first" % action)
		check(_says(pause, asks[action][1]), "%s says what will happen: %s" % [action, _shown(pause)])
		pause.button("cancel").pressed.emit()
		check_eq(got, [], "%s: Cancel emits nothing" % action)
		check(_shows(pause, pause.button("resume")), "%s: back to the menu" % action)
		pause.button(action).pressed.emit()
		var confirm := pause.button("confirm")
		confirm.pressed.emit()
		confirm.pressed.emit()
		check_eq(got, [asks[action][0]], "%s: Confirm emits it once" % action)
		check_eq(pause.confirming(), "", "%s: nothing waits after" % action)
		got.clear()

	pause.open(true)
	check(not pause.is_solo(), "the match form again")
	check(not _shows(pause, pause.button("restart")), "no Restart in a match")
	check(_shows(pause, pause.button("concede_frame")) and _shows(pause, pause.button("concede_match")), "the concessions are back")
	pause.button("quit").pressed.emit()
	check(_says(pause, "The match will be discarded"), "a match's Quit says the match: %s" % [_shown(pause)])
	pause.open(false, false, false, true, true)
	check(not pause.is_solo() and not _shows(pause, pause.button("restart")), "watching outranks solo")
	pause.free()


func test_each_practice_screen_sits_inside_the_safe_area() -> void:
	var menu := PracticeMenu.new()
	menu.set_row_enabled("break", false, NOTE)
	var list := ProShotsList.new()
	list.set_shots(_practice_titles())
	var setup := SoloSetup.new()
	var summary := SoloSummary.new()
	var real := ExhibitionSummary.new()
	var pause := PauseMenu.new()
	var question := PauseMenu.new()
	var screens := {"practice menu": menu, "pro shots": list, "solo setup": setup, "solo summary": summary,
			"break summary": real, "solo pause": pause, "solo pause question": question}
	for screen_name: String in screens:
		(screens[screen_name] as Control).set("auto_place", false)
		tree.root.add_child(screens[screen_name])
	menu.open()
	list.open()
	setup.open()
	summary.show_summary(SUMMARY)
	real.open_break(BREAK_INFO)
	pause.open(false, false, false, false, true)
	question.open(false, false, false, false, true)
	question.button("restart").pressed.emit()
	await tree.process_frame
	for safe in SAFE_RECTS:
		for screen_name: String in screens:
			(screens[screen_name] as Control).call("place_in", safe)
		await tree.process_frame
		for screen_name: String in screens:
			var screen: Control = screens[screen_name]
			var where := "%s in %s" % [screen_name, safe]
			var card := (screen.get_node("Card") as Control).get_global_rect()
			check(safe.grow(-16.0).encloses(card), "%s: the card is inside, clear of the edges: %s" % [where, card])
			check_near(card.get_center().x, safe.get_center().x, 1.0, "%s: centred across" % where)
			check_near(card.get_center().y, safe.get_center().y, 1.0, "%s: centred down" % where)
			var shown := _visible_controls(screen)
			check(shown.size() >= 3, "%s shows its controls: %d" % [where, shown.size()])
			for control in shown:
				var rect := control.get_global_rect()
				var words := String(control.get("text"))
				check(card.encloses(rect), "%s: '%s' is on the card: %s" % [where, words, rect])
				check(control.get_theme_font_size("font_size") >= MIN_FONT_SIZE, "%s: '%s' is readable" % [where, words])
				if control is Button:
					check(rect.size.y >= 88.0, "%s: '%s' is at least 88 units tall" % [where, words])
					check_eq(control.focus_mode, Control.FOCUS_NONE, "%s: '%s' takes no focus" % [where, words])
				if control is Label:
					var font := control.get_theme_font("font")
					var needs := font.get_string_size(words, HORIZONTAL_ALIGNMENT_LEFT, -1.0, control.get_theme_font_size("font_size")).x
					check(rect.size.x >= needs - 0.5, "%s: '%s' is not cut: %f for %f" % [where, words, rect.size.x, needs])
				for other in shown:
					if other == control or _same_row(control, other):
						continue
					check(not rect.grow(-1.0).intersects(other.get_global_rect().grow(-1.0)),
							"%s: '%s' and '%s' overlap" % [where, words, other.get("text")])
			# A row's words lie on its own button.
			for row: Node in screen.find_children("*", "PanelContainer", true, false):
				if row is PracticeMenu.Row:
					var button := (row as PracticeMenu.Row).button.get_global_rect()
					for label: Node in row.find_children("*", "Label", true, false):
						check(button.encloses((label as Label).get_global_rect()), "%s: '%s' is on its row" % [where, (label as Label).text])
		check_eq((question.get_node("Card") as Control).size, (pause.get_node("Card") as Control).size,
				"%s: the solo card is one size, asking or not" % safe)
		var confirm := question.button("confirm").get_global_rect()
		for id: String in ["restart", "quit"]:
			check(not confirm.intersects(pause.button(id).get_global_rect()), "%s: Confirm is clear of %s" % [safe, id])
	for screen_name: String in screens:
		(screens[screen_name] as Control).queue_free()
	await tree.process_frame


func test_rows_take_the_touch_their_words_do_not() -> void:
	var menu := PracticeMenu.new()
	var setup := SoloSetup.new()
	var rows := 0
	for screen: Control in [menu, setup]:
		for node: Node in screen.find_children("*", "PanelContainer", true, false):
			var row := node as PracticeMenu.Row
			if row == null:
				continue
			rows += 1
			check_eq(row.button.mouse_filter, Control.MOUSE_FILTER_STOP, "%s: its button takes the touch" % row.name)
			check_eq(row.get_child(0), row.button, "%s: the button lies under the words" % row.name)
			var inside := row.find_children("*", "Control", true, false)
			inside.append(row)
			for part: Node in inside:
				if part != row.button:
					check_eq((part as Control).mouse_filter, Control.MOUSE_FILTER_IGNORE, "%s: %s lets it through" % [row.name, part.name])
		screen.free()
	check_eq(rows, 6, "four rows on the menu, two on the solo start")


func _practice_titles() -> PackedStringArray:
	var titles := PackedStringArray()
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(PRACTICE_PATH))
	if parsed is Dictionary:
		for shot: Variant in (parsed as Dictionary).get("shots", []):
			titles.append(String((shot as Dictionary).get("title", "")))
	return titles


func _pause_signals(pause: PauseMenu) -> Array:
	var got: Array = []
	pause.resume_pressed.connect(func() -> void: got.append("resume"))
	pause.settings_pressed.connect(func() -> void: got.append("settings"))
	pause.concede_frame_confirmed.connect(func() -> void: got.append("concede_frame_confirmed"))
	pause.concede_match_confirmed.connect(func() -> void: got.append("concede_match_confirmed"))
	pause.claim_frame_confirmed.connect(func() -> void: got.append("claim_frame_confirmed"))
	pause.quit_confirmed.connect(func() -> void: got.append("quit_confirmed"))
	pause.restart_pressed.connect(func() -> void: got.append("restart_pressed"))
	return got


## Two controls of one menu row: its button and its words, which lie on it by design.
func _same_row(a: Control, b: Control) -> bool:
	var row := _row_of(a)
	return row != null and row == _row_of(b)


func _row_of(control: Node) -> PracticeMenu.Row:
	var node := control
	while node != null:
		if node is PracticeMenu.Row:
			return node
		node = node.get_parent()
	return null


## Whether a control would show with its screen open: every node from it up to the screen is
## set visible.
func _shows(screen: Control, control: Control) -> bool:
	var node: Node = control
	while node != null and node != screen:
		if node is CanvasItem and not (node as CanvasItem).visible:
			return false
		node = node.get_parent()
	return node == screen


## The buttons and the labels with words that show on a screen.
func _visible_controls(screen: Control, node: Node = null) -> Array[Control]:
	var found: Array[Control] = []
	for child in (screen if node == null else node).get_children():
		if child is CanvasItem and not (child as CanvasItem).visible:
			continue
		if child is Button or (child is Label and not (child as Label).text.is_empty()):
			found.append(child)
		else:
			found.append_array(_visible_controls(screen, child))
	return found


func _shown(screen: Control) -> Array[String]:
	var words: Array[String] = []
	for control in _visible_controls(screen):
		words.append(String(control.get("text")))
	return words


func _says(screen: Control, words: String) -> bool:
	return _shown(screen).has(words)


func _label(screen: Control, words: String) -> Label:
	for control in _visible_controls(screen):
		if control is Label and (control as Label).text == words:
			return control
	return null


func _mark_log() -> void:
	OfsLog.flush()
	_log_start = FileAccess.get_file_as_bytes(OfsLog.file_path()).size()


## The data of each `event` logged since _mark_log, read from the session file.
func _logged(event: String) -> Array[Dictionary]:
	OfsLog.flush()
	var text := FileAccess.get_file_as_bytes(OfsLog.file_path()).slice(_log_start).get_string_from_utf8()
	var found: Array[Dictionary] = []
	for line in text.split("\n", false):
		var parsed: Variant = JSON.parse_string(line)
		if parsed is Dictionary and (parsed as Dictionary).get("event") == event:
			found.append((parsed as Dictionary).get("data", {}))
	return found
