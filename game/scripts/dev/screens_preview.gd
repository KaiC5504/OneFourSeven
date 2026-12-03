extends Control
## Dev preview of one of the match screens over a plain dark green background, laid out in the
## iPhone 17 Pro Max's landscape safe area whatever the window is:
##   godot --path game --resolution 1912x880 res://scenes/dev/screens_preview.tscn -- --mute --screen=pause
## --screen is home (the default), setup, pause, pause_confirm, frame_summary or match_summary.
## The summaries are filled from the example match; --frames=<n> makes the match summary's match
## n frames long and --person=1 shows either summary from the other chair. --state= says more:
## for pause, claim (Claim frame offered), no_concede_frame or no_concession; for pause_confirm,
## the question (quit, the default, concede_frame, concede_match or claim_frame); for
## frame_summary, the frame's end reason; for match_summary, conceded (the person conceded it).
## The practice screens: practice (--state=no_break greys O'Sullivan's 147 out), pro_shots (the
## practice list's titles), solo_setup, solo_summary, exhibition_summary, break_summary,
## pause_solo, and pause_solo_confirm (--state= restart, the default, or quit).

const MATCH_PATH := "res://data/rules/example_match.json"
const PRACTICE_PATH := "res://data/practice.json"
const BREAK_PATH := "res://data/breaks/osullivan_1997.json"
const SCREENS: Array[String] = ["home", "setup", "pause", "pause_confirm", "frame_summary", "match_summary",
		"practice", "pro_shots", "solo_setup", "solo_summary", "exhibition_summary", "break_summary", "pause_solo",
		"pause_solo_confirm"]
const NO_BREAK_NOTE := "Not ready yet: still being measured."
## The phone in landscape: 440 pt tall, safe insets 62 pt left and right (Dynamic Island) and
## 21 pt at the bottom (home indicator).
const PHONE_HEIGHT_PT := 440.0
const INSET_SIDE_PT := 62.0
const INSET_BOTTOM_PT := 21.0

var _screen: Control


func _ready() -> void:
	var background := ColorRect.new()
	background.color = Color(0.05, 0.27, 0.15)
	background.set_anchors_preset(PRESET_FULL_RECT)
	add_child(background)
	var name_ := _argument("--screen", "home")
	if not SCREENS.has(name_):
		Log.warn("app", "app.error", {"kind": "message",
				"message": "screens_preview: no screen '%s'; known: %s" % [name_, ", ".join(SCREENS)]})
		name_ = "home"
	var match_state := _example_match()
	var person := clampi(_argument("--person", "0").to_int(), 0, 1)
	var state := _argument("--state", "")
	match name_:
		"home":
			_screen = HomeScreen.new()
		"setup":
			_screen = MatchSetupScreen.new()
		"pause", "pause_confirm", "pause_solo", "pause_solo_confirm":
			_screen = PauseMenu.new()
		"frame_summary":
			_screen = FrameSummary.new()
		"match_summary":
			_screen = MatchSummary.new()
		"practice":
			_screen = PracticeMenu.new()
		"pro_shots":
			_screen = ProShotsList.new()
		"solo_setup":
			_screen = SoloSetup.new()
		"solo_summary":
			_screen = SoloSummary.new()
		"exhibition_summary", "break_summary":
			_screen = ExhibitionSummary.new()
	_screen.set("auto_place", false)
	add_child(_screen)
	match name_:
		"home", "setup":
			_screen.call("open")
		"pause":
			(_screen as PauseMenu).open(state != "no_concede_frame" and state != "no_concession",
					state != "no_concession", state == "claim")
		"pause_confirm":
			var question := state if not state.is_empty() else "quit"
			(_screen as PauseMenu).open(true, true, question == "claim_frame")
			var asking := (_screen as PauseMenu).button(question)
			if asking == null:
				push_error("screens_preview: no question '%s'" % question)
			else:
				asking.pressed.emit()
		"frame_summary":
			var history: Array = match_state.get("history", [])
			var summary: Dictionary = (history[0] as Dictionary).duplicate(true) if not history.is_empty() else {}
			if not state.is_empty():
				summary["reason"] = state
			(_screen as FrameSummary).show_summary(summary, match_state, person)
		"match_summary":
			(_screen as MatchSummary).show_summary(
					_finished(match_state, maxi(_argument("--frames", "3").to_int(), 1), state == "conceded"), person)
		"practice":
			var menu := _screen as PracticeMenu
			if state == "no_break":
				menu.set_row_enabled("break", false, NO_BREAK_NOTE)
			menu.open()
		"pro_shots":
			var titles := PackedStringArray()
			for shot: Variant in _json(PRACTICE_PATH).get("shots", []):
				if shot is Dictionary:
					titles.append(String((shot as Dictionary).get("title", "")))
			(_screen as ProShotsList).set_shots(titles)
			(_screen as ProShotsList).open()
		"solo_setup":
			(_screen as SoloSetup).open()
		"solo_summary":
			(_screen as SoloSummary).show_summary({"points": 62, "highest_break": 34, "pots": 21, "pot_attempts": 30,
					"strokes": 45})
		"exhibition_summary":
			(_screen as ExhibitionSummary).open({"break_points": 147, "maximum": true, "why": "maximum"})
		"break_summary":
			var info := _json(BREAK_PATH)
			info["break_points"] = 147
			(_screen as ExhibitionSummary).open_break(info)
		"pause_solo":
			(_screen as PauseMenu).open(false, false, false, false, true)
		"pause_solo_confirm":
			(_screen as PauseMenu).open(false, false, false, false, true)
			var asking := (_screen as PauseMenu).button(state if not state.is_empty() else "restart")
			if asking == null:
				push_error("screens_preview: no question '%s'" % state)
			else:
				asking.pressed.emit()
	get_viewport().size_changed.connect(_place)
	_place()


func _place() -> void:
	var canvas := get_viewport_rect().size
	var unit := canvas.y / PHONE_HEIGHT_PT
	_screen.call("place_in", Rect2(INSET_SIDE_PT * unit, 0.0, canvas.x - 2.0 * INSET_SIDE_PT * unit,
			canvas.y - INSET_BOTTOM_PT * unit))


func _argument(flag: String, fallback: String) -> String:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with(flag + "="):
			return arg.substr(flag.length() + 1)
	return fallback


func _example_match() -> Dictionary:
	return _json(MATCH_PATH)


func _json(path: String) -> Dictionary:
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if parsed is Dictionary:
		return parsed
	Log.warn("app", "app.error", {"kind": "message", "file": path,
			"message": "screens_preview: %s isn't a JSON object (run scripts/sync_data.py)" % path})
	return {}


## The example match played out to `frames` frames: its finished frame and the one in play, over
## and over, two to the first player and then two as they stand. `conceded`: player 0 conceded the
## match in the last frame.
func _finished(match_state: Dictionary, frames: int, conceded: bool = false) -> Dictionary:
	var out := match_state.duplicate(true)
	var in_play: Dictionary = out.get("frame", {})
	var sources: Array = out.get("history", [])
	sources.append({"scores": in_play.get("scores", [0, 0]), "stats": in_play.get("stats", [{}, {}])})
	var history: Array = []
	var won := [0, 0]
	for i in frames:
		var frame: Dictionary = (sources[i % sources.size()] as Dictionary).duplicate(true)
		var scores: Array = frame.get("scores", [0, 0])
		var stats: Array = frame.get("stats", [{}, {}])
		if i % 4 < 2:
			scores.reverse()
			stats.reverse()
		frame["number"] = i + 1
		frame["winner"] = 0 if int(scores[0]) > int(scores[1]) else 1
		frame["reason"] = "black"
		if conceded and i == frames - 1:
			frame["winner"] = 1
			frame["reason"] = "match_conceded"
		won[int(frame["winner"])] += 1
		history.append(frame)
	out["history"] = history
	out["frames"] = won
	out["over"] = true
	out["winner"] = 1 if conceded else (0 if won[0] > won[1] else 1)
	return out
