# Debug harness

How agents drive and inspect the real game (spec 16.5). Godot draws its own UI, which desktop
automation can't read, so the debug build takes launch arguments and, on Windows, a command
channel on 127.0.0.1. Release builds (TestFlight included) ignore all of it. Every flag and
command logs `harness.command`; the channel logs `harness.channel` (`docs/log-schema.md`).

## Quick start

```
python scripts/run_debug.py -- --quit-after=0      # builds the Debug extension once; the game quits at once
python scripts/background.py python tools/harness_client.py run --resolution 1912x880 -- --no-link < commands.jsonl
```

`scripts/background.py` keeps the game's window off the screen; every agent run goes through it.

with `commands.jsonl` holding one request per line:

```
{"cmd": "ping"}
{"cmd": "open_screen", "args": {"name": "table"}}
{"cmd": "load_position", "args": {"name": "straight_1m"}}
{"cmd": "play_shot", "args": {"aim_rad": 0.0, "tip_x": 0.0, "tip_y": -0.3, "elevation_rad": 0.0, "speed_m_s": 2.0}}
{"cmd": "wait_idle", "args": {"timeout_s": 30}}
{"cmd": "screenshot", "args": {"path": "C:/tmp/after.png"}}
{"cmd": "dump_state", "args": {"path": "C:/tmp/after.json"}}
```

`run` prints one response per line and quits the game at the end of stdin. Pass `--no-link`
(after `--`) unless the run should upload its session log to `devlink.py`. To keep a run's logs
out of your own user folder, set `APPDATA` to a scratch folder first, as `scripts/gate.py` does.

## Launch arguments

User arguments, after `--` on Godot's command line. Relative paths land under `user://`. A
flag given twice keeps its last value and logs a warning; an unknown or malformed one logs a
warning and is ignored.

| Flag | What it does |
| --- | --- |
| `--mute` | Mutes the master audio bus before anything plays. `run_debug.py` and `harness_client.py` always pass it (`run_debug.py --sound` leaves it out): agent runs make no sound. |
| `--harness-port=<port>` | Opens the command channel on 127.0.0.1 (Windows only). `0` picks a free port; the game prints `harness listening on 127.0.0.1:<port>` to stdout. |
| `--demo-position=<name>` | Loads `res://data/positions/<name>.json` one frame after the scene is ready. |
| `--demo-screen=<name>` | Opens a screen one frame after the scene is ready: `home` (where the app opens anyway), `match_setup` or `table` as `open_screen` does; `match` starts a best of 3 with seed 147 and the person to break; `pause`, `frame_summary`, `match_summary` and `exhibition_summary` show that screen for a picture with no match behind it, the frame's and the match's summaries filled from `res://data/rules/example_match.json` (the match summary with its frame in play counted as the last), the exhibition's with a maximum. |
| `--screenshot=<path>` | Saves a PNG after one second, and once the camera has landed where it is going. Not headless: that renders nothing. |
| `--dump-state=<path>` | Writes the state (as `dump_state` below) at the same moment. |
| `--quit-after=<seconds>` | Quits, after any capture above has finished. |
| `--no-link` | Read by the phone link: starts it switched off. |

iOS passes launch arguments as `-Name value` pairs, which the CI simulator run uses:
`-DemoScreen table -DemoPosition straight_1m`.

The dev preview scenes' own arguments (`--screen=`, `--state=`, `--frames=`, `--person=`) are
passed over without a warning.

Named positions are the physics fixtures (`core/tests/fixtures/positions/`, listed in their
README), copied into `game/data/positions/` by `scripts/sync_data.py`.

## The channel

Newline-delimited JSON over TCP on 127.0.0.1, debug builds on Windows only. Each request is
one line, `{"id": <any>, "cmd": "<name>", "args": {...}}`; `args` may be left out. Each answer
is one line, `{"id": <the request's>, "ok": true, "result": ...}` or `{"id", "ok": false,
"error": "<why>"}`. A client's requests run one at a time, in order, each answered before the
next starts (`wait_idle` and `input` take frames); several clients may connect at once. A line
that is not a JSON object is answered with `"id": null`. A line over 1 MiB closes the client.

`tools/harness_client.py send --port N '{"cmd": "ping"}'` sends one request to a game already
listening; from Python, `Harness` starts the game and `Connection` talks to a port:

```python
from harness_client import Harness

with Harness(resolution="1912x880", extra_args=["--no-link"]) as game:
    game.call("load_position", name="cut_half_ball")
    shot_id = game.call("play_shot", aim_rad=0.0, tip_x=0.0, tip_y=0.0, elevation_rad=0.0, speed_m_s=1.5)["shot_id"]
    game.call("wait_idle", timeout_s=30)
    state = game.call("dump_state")
```

`call` raises `HarnessError` with the game's error; `request` returns the raw answer.

### Commands

| Command | Args | Result |
| --- | --- | --- |
| `ping` | | `"pong"` |
| `open_screen` | `name`: `home`, `match_setup` or `table` | `{"screen"}`, once the camera has landed there. A match on the table is left (abandoned) for it |
| `load_position` | `{"name"}`, or `{"balls", "cue_ball"}` | `{"balls": n, "cue_ball"}`; an error when the scene refuses the position. The free table's: from Home it enters the free table, and during a match it is refused, saying so |
| `play_shot` | `aim_rad`, `tip_x`, `tip_y`, `elevation_rad`, `speed_m_s` (all required, finite) | `{"shot_id"}`; an error when the scene refuses the shot. The strike plays exactly as given: the aim is not turned for side as a player's shot is. The free table's, as `load_position` |
| `wait_idle` | `timeout_s` (default 30) | `{"waited_s"}` once no shot is playing; an error at the timeout |
| `set_setting` | `key`, `value` | `{"key", "value"}` as stored; an error when Settings refuses it (`settings.changed` says why) |
| `dump_state` | `path` (optional) | the state, also written to `path` when given (the result then has `path`) |
| `screenshot` | `path` | the PNG's absolute path, taken once the camera has landed (5 s at most); `harness.command` logs the path as given |
| `overlay` | `visible` (true or false) | `{"visible"}`: the debug overlay, as F3 or a three-finger tap toggles it |
| `input` | `events`, `frames_between` (default 1) | `{"sent": n}` after the last event has reached the scene |
| `start_match` | `best_of` (1, 3, 5, 7, 9 or 11; default 3), `first_breaker` (`random`, `you`, `computer`; default `random`), `level` (a level id of `OfsMatch.levels()`: `beginner`, `club`, `amateur`, `pro`, `world` or `maximum`; absent or `""` is the stand-in), `seed` (optional), `autoplay`, `fast` (default false) | `{"match_id"}`; an error saying why when the config is refused (an unknown level, breaker or exhibition, a `best_of` the engine would not take: `MatchController.refusal()`, also in `app.error`). A refused start changes nothing: a match on goes on, on its screen. Autoplay plays the person's side with the stand-in whatever the level |
| `start_exhibition` | `layout` (an index into `core/data/exhibitions.json`'s tables; default 0), `seed` (optional), `fast` (default false) | `{"match_id", "layout"}` (`layout`: the table's name): Watch a 147 as the Practice menu starts it, the 147 at that table and the person only watching. It ends at the summary (`match_wait`'s `exhibition_summary`), which is left for the Practice menu |
| `watch` | `view`: `cue`, `above` or `round` | `{"view"}`: the view of the opponent's turn, as the view button steps through them (`camera.watch` logs `how` `harness`). `above` and `round` only while the button shows: the opponent at the table in a match, an exhibition, or a filmed strike being watched |
| `match_state` | | `MatchController.harness_state()`: `active`, `match_id`, `frame` (the frame view), `match`, `nominated`, `placing`, `blocked`, `autoplay`, `waiting` (as `match_wait`'s: what the screen shows), `level` (the opponent's level id, `""` for the stand-in), `exhibition` (Watch a 147 is on), `thinking` (a level is choosing its stroke), `watch` (the view of the opponent's turn: `cue`, `above` or `round`) |
| `match_shot` | a strike as `play_shot`'s, `nominated` (a colour, optional), `cue` `[x, y]` (optional, when the cue ball is in hand) | `{"shot_id"}`: the person's stroke exactly as given. The in-hand cue ball is put at `cue`, or left where it is, and confirmed; without `nominated` the aim line declares as it does for a player. A place the engine refuses is an error with its `last_error()` |
| `match_choose` | `kind` (a decision name offered: `play`, `play_again`, `replace`, ...) | `{"kind"}`; an error with what is offered and why it was refused: not offered, closed (`match.refused`'s why, such as a stroke in play), or the engine's refusal with its `last_error()` |
| `match_wait` | `timeout_s` (default 30) | `{"waiting", "waited_s"}` once the match waits for the person: `shot`, `choice`, `frame_summary`, `match_summary`, `exhibition_summary` or, at the end of a solo frame, `solo_summary`, as the screen shows it, or `stalled` when the stand-in could not play (the pause menu is up; resuming asks it once more) (after the last frame, `frame_summary` until `match_continue` brings the match's; a conceded match goes straight to `match_summary`); an error at the timeout or with no match on the table |
| `match_autoplay` | `on`, `fast` (default false) | `{"on", "fast"}`: the stand-in plays the person's strokes and choices too; `fast` skips each stroke's playback and every wait |
| `match_pause` | `on` | `{"on", "can_concede", "can_concede_match", "can_claim"}`: opens the pause menu as the scoreboard's button does, or resumes from it. While it is up the opponent waits; `match_choose` with `concede_frame`, `concede_match` or `claim_frame` takes it from there when the engine offers it. In an exhibition all three are false and a concession or claim is refused. An error unless the match's own screen (to open) or the menu (to resume) is showing |
| `match_continue` | | `{"screen"}`: from a frame summary to the next frame (after the last, to the match summary), from the match summary to Home, from the exhibition summary, a break's or a solo frame's (its Back) to the Practice menu. When the engine refuses the next frame the match is left and the answer is `{"error": "next frame refused: <last_error()>"}` |
| `open_practice` | | `{"screen", "rows"}`: the Practice menu, as Home's Practice opens it, once the camera has landed; `rows` is `{row: {name, line, enabled}}` for `pro_shots`, `break`, `watch_147` and `solo` (`line` is the note of a row that can't be chosen). A match on the table is left for it |
| `practice_row` | `row` (`pro_shots`, `break`, `watch_147` or `solo`), `shot` (with `pro_shots`: a pro shot's index, from 0), `start` (with `solo`: `rack` or `open`) | `{"screen", "film", "solo"}` (`film` as `film_state`, `solo` as `solo_state`): the row chosen as a tap chooses it, the menu opened first when it is not up. `pro_shots` opens the list, and with `shot` that shot as the player's; `break` opens the break, watched from its first shot; `watch_147` starts Watch a 147; `solo` opens the solo frame's start choice (`screen` `solo_setup`), and with `start` begins the frame from it. An error for a row that is off (with its note) or that did not open |
| `film_state` | | the filmed shots' screen: `FilmedShots.state()` (`open`, `set`, `mode` (`closed`, `watching`, `paused`, `yours`, `show_me`), `phase` (`ready`, `moving`, `done`, `after`), `n`, `of`, `position`, `controls`, `dimmed` (the controls shown dimmed: a step with no shot to go to), `break_points`, `result`, `reveal`, `wait_s`, `why`) and what shows: `strip` (`title`, `line` (the tip's words as `TipWords` gives them, drawn with a capital; the hint or the result), `tip_dot`, `tip` `[x, y]`, `pace`, `break`, `controls`, `dimmed`; `{}` while hidden), `dots` and `potted_dots` (how many dots mark the white's path and the potted ball's), `ring` (`[x, y]` in core metres, or null), `view` (the view button shows), `controls_shown` (the player's spin ball and power bar show), `cued`, `playing`, `summary` (a break's summary's lines, `[]` while none shows) |
| `film_press` | `control`: one of the strip's (`back`, `pause`, `resume`, `forward`, `your_shot`, `watch`, `again`, `show_me`, `next`, `close`), or under a break's summary `again` or `back` | the state after it, as `film_state`; an error for a control not on offer now or dimmed |
| `film_shot` | a strike as `play_shot`'s | `{"shot_id"}`: the player's own shot on the filmed shots' screen, exactly as given; an error unless the shot is his to play (`mode` `yours`, nothing playing) |
| `start_solo` | `start` (`rack`, the default, or `open`), `layout` (with `open`: a table's name from `core/data/exhibitions.json`; without it the seed draws one), `seed` (optional), `fast` (default false) | the frame as `solo_state` has it: a solo frame as its start choice begins one, from any screen, left for the Practice menu. `fast` skips every stroke's playback, so a stroke is judged before `solo_shot` answers. An error saying why when the frame did not start |
| `solo_shot` | as `match_shot`: a strike, `nominated` (optional), `cue` `[x, y]` (optional, when the cue ball is in hand) | `{"shot_id"}`: the player's stroke in a solo frame exactly as given, the in-hand cue ball placed and confirmed first. An error with no solo frame on the table or with the frame under the pause menu or its summary |
| `solo_rewind` | `kind`: `retake`, `undo`, `redo` or `restart` | the frame after it, as `solo_state`: the rewind button pressed as a tap presses it, so an error unless the button shows and is enabled (none is while a stroke plays or after the last black), or when it changed nothing. `restart` is the pause menu's Restart, confirmed, when the menu is up (`match_pause`), and the summary's Again; an error from the frame's own screen |
| `solo_state` | | `MatchController.solo_state()` and `screen`: `{"solo": false, "screen"}` with no solo frame on, else `solo`, `start`, `table` (the open table's name, `""` from the rack), `index` and `size` (where the frame stands in its rewind history), `can_retake`, `can_undo`, `can_redo`, `ended` (`""` while it is played, then `solo.ended`'s `why`), `summary` (the frame's figures once it has ended), and `match_id`, `frame` (the frame view), `waiting` (as `match_wait`'s), `blocked`, `placing`, `nominated`, `nominations`, `playing`, and what shows: `scoreboard` (`name`, `points`, `break`, `on`, `highest_break`, `remaining`; `{}` while hidden), `referee` (the line's words), `buttons` (`retake`, `undo`, `redo`: whether each can be pressed), `placer` (the cue-ball placer is up), `ring` (the nomination ring), `controls_shown` and `shown_summary` (the summary's figures as shown, `{}` while none shows) |
| `quit` | | `"quitting"`, then the game exits |

`load_position` with `balls` takes the game's ball list, `[{"ball": "red", "index": 3, "x":
0.1, "y": 0.2}, ...]` in core metres (`x` towards the black, `y` to the left seen from baulk),
or the fixtures' form with `"r": [x, y]`; `cue_ball` is the cue ball's position in that list.

`dump_state` holds `screen`, `session`, `link_status`, `params_hash`, `params_pending_hash`,
`perf` (the last second's fps, frame times, dropped frames, thermal state, memory footprint and
idle) and `balls` (`name`, `ball`, `index`, `position` [x, y, height] in core metres), overlaid
by the game's own state (`harness_state()` in `main.gd`: screen, mode, ball list, shot setup,
settings, last shot, camera, break, `film`, which is `FilmedShots.state()` as `film_state` has
it, `match`, what `match_state` answers, and `solo`, which is `MatchController.solo_state()`).

| Field | What |
| --- | --- |
| `last_shot` | the last shot struck: `shot_id`, `sim_us`, `events`, `potted` (`[{ball, index, pocket}]`) and `camera` (`{sequence, reason}` as `shot.camera` logged them, `reason` `""` for the pocket camera on a pot) from the strike; once it has settled, what `shot.result` said of the next ball: `next_ball`, `next_by` (`reader` or `geometry`; absent with "aim next ball" off), `next_by_why` (why not the reader's pick, `""` when it is; the words are `shot.result`'s, docs/log-schema.md) and `position` (what the position left is worth to the person, when he plays next and the reader read it). With `next_by_why` `late`, `next_late` follows within about 0.6 s, as `shot.next_late` logs it: `{applied, why}` and, when applied, `next_ball`, `next_pocket`, `next_aim_rad`, `next_chance` |
| `camera.pitch_deg`, `camera.zoom_scale` | the aiming camera's tilt and zoom (spec 8.5) |
| `camera.view` | `aim` (behind the cue ball, including the swoop back to it), `shot` (a shot holds the camera: still behind the cue ball for the stroke, then cut to the full-table view), `pocket` (the shot cycle's camera behind the pocket of the first object ball to drop) or `overview` |
| `break` | the running break as the counter shows it: the shot's pots count up as they drop, and it is 0 after a shot that pots nothing or the cue ball, a retake, undo, redo, setup, edit mode or `load_position`. In a match, the frame's break as the scoreboard shows it |
| `screen` | `home`, `practice` (the Practice menu), `pro_shots` (their list), `film` (the filmed shots), `break_summary`, `solo_setup` (the solo frame's start choice), `match_setup`, `table`, `match`, `pause`, `frame_summary`, `match_summary`, `exhibition_summary` or `solo_summary`, as `screen.changed` logged it |
| `mode` | `home`, `free_table`, `match` or `film`: whose balls are on the table (`balls`, `cue_ball`). The Practice menu and the pro shots' list stand over Home's table |

`wait_idle` returns once the shot has settled, as the camera starts swooping back behind the cue
ball; the swoop takes about 1.1 s more (`CameraRig.RETURN_S`). On the filmed shots' screen it
also waits while a filmed strike's cue is on its line and through the pause before the next
watched shot, so it returns when a watched break is paused, at its summary, or handed to the
player.

### Practice and the filmed shots

Home's Practice opens a menu of four rows; the pro shots and a real break play on the filmed
shots' screen, which `film_state` reads and `film_press` and `film_shot` drive. A pro shot
taken, shown and left:

```
{"cmd": "practice_row", "args": {"row": "pro_shots", "shot": 1}}
{"cmd": "film_shot", "args": {"aim_rad": 0.4, "tip_x": 0.0, "tip_y": -0.2, "elevation_rad": 0.0, "speed_m_s": 3.0}}
{"cmd": "wait_idle"}
{"cmd": "film_state"}
{"cmd": "film_press", "args": {"control": "show_me"}}
{"cmd": "wait_idle"}
{"cmd": "film_press", "args": {"control": "next"}}
{"cmd": "film_press", "args": {"control": "close"}}
```

After `film_shot`, `film_state`'s `result` is the line the strip shows (`Potted · 12 cm from his
white`, `Potted · on his white`, `Potted`, `Missed`, `In-off`). `close` is the strip's Back: to the
list from a pro shot, to the menu from a break. `open_screen` leaves the filmed shots for Home, the
free table or the match setup. Watch a 147 started by `practice_row` or `start_exhibition` is
watched with `match_wait` as before; each of its strokes is on the strip, which `film_state`'s
`strip` and `dots` read there too.

### A solo frame

The menu's fourth row is a frame alone at the table, played on the match's screen with the free
table's Retake, Undo and Redo. A red, a named colour, the stroke taken back, the frame left:

```
{"cmd": "start_solo", "args": {"start": "open", "seed": 147, "fast": true}}
{"cmd": "solo_shot", "args": {"aim_rad": 0.4, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 2.0}}
{"cmd": "solo_shot", "args": {"nominated": "blue", "aim_rad": 1.2, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 2.0}}
{"cmd": "solo_rewind", "args": {"kind": "retake"}}
{"cmd": "solo_state"}
{"cmd": "open_practice"}
```

A solo frame is a match as the channel sees it, so the match's commands work in it: `match_shot`
is `solo_shot` without the check that the frame is a solo one, and either places the in-hand cue
ball with `cue` (a place outside the D is refused, as in a match) and names the colour with
`nominated`; `match_state` and `match_wait` read it (`match_wait` answers `shot`, then
`solo_summary` after the last black); `match_pause` opens its pause menu, where `solo_rewind`
with `restart` is Restart; `match_continue` is the summary's Back, and `open_practice` or
`open_screen` leaves the frame as Quit does. There is nobody to choose against: `match_choose`,
`match_autoplay` and `watch` have nothing to do in it. After a rewind the frame stands where the
stroke was played from, so a ball in hand is to be placed again (`placing` true) and the colour
is the one the aim put back names.

`python tools/play_practice.py` drives the whole menu this way (`--seed`, `--slow`,
`--resolution`, `--out`, `--timeout`, `--sim-cli`, `--keep-log`): it opens each row, steps
through the pro shots, plays one with the film's strike and has it shown, watches a real break
to its summary and takes three of its shots (while the break's file has no shots the row is off,
and it says so), watches the 147's first strokes, and plays a solo frame from an open table: a
red, a named colour, a foul that is retaken, undone and redone, an in-off with the cue ball placed
after it, and on to the final black. It has no simulator of its own: it tries a stroke in the
game and retakes the one that did not do what it wanted, so its log holds hundreds of rewinds.
It saves a picture of each screen to `--out` (default `build/play-practice`, the run's own user
folder under it), then checks the session log as `play_match.py` does: the schema, no
`app.error` or `rules.invalid`, and `ofs_sim_cli referee` (`--sim-cli`, `$OFS_SIM_CLI` or the
build's) judging every `rules.decision` again, the rewinds followed. Exit 0 only when every part
passed; `--keep-log` copies the log to `--out`. It hides its own window and takes about a
minute while the break has no shots to watch.

### A match

The app opens at Home. `start_match` starts a match from any screen; with `autoplay` the stand-in
plays both sides, and with `fast` no stroke is watched. A match played by hand through the
channel:

```
{"cmd": "start_match", "args": {"best_of": 1, "first_breaker": "you", "seed": 147}}
{"cmd": "match_shot", "args": {"cue": [-1.2, 0.05], "aim_rad": 0.02, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 3.0}}
{"cmd": "match_wait", "args": {"timeout_s": 60}}
{"cmd": "match_state"}
```

`match_wait` answers when the person must act: `shot` (their stroke; `match_state`'s `placing`
and `blocked` say what it still needs), `choice` (`frame.view.options[0]` lists what
`match_choose` takes), or a summary for `match_continue`. The in-hand cue ball is placed and
confirmed by `match_shot`'s `cue`; `match_pause` opens the pause menu, and `open_screen` with
`home` leaves the match as Quit does. A place outside the D is refused, with `rules.invalid` and
an `app.error` in the log.

`python tools/play_match.py` plays a whole match this way with the stand-in on both sides
(`--best-of`, `--seed`, `--first-breaker`, `--slow`, `--out`), or with `--level ID` against
that level (the person's side still the stand-in's; the log is then also checked with
`ofs_sim_cli opponent`, which makes every `opponent.decision` again), or with `--exhibition`
one Watch a 147 (`start_exhibition`), reporting the break, in a user folder of its own under
`build/play-match`, saves the state and a picture at the match summary (asked for by relative
paths, so no folder of the user's reaches the log, and then moved to `--out`), and then has
`ofs_sim_cli referee` (the Debug build's, or `$OFS_SIM_CLI`) re-judge every `rules.decision` of
the session log. It prints the strokes, each frame and the result, and exits 0 only when the
match finished, the log fits the schema with no `app.error` or `rules.invalid`, and the referee
agrees. It hides its own window. A best of 3 takes under ten seconds. The seed is the match's
(the rack, who breaks): the stand-in's choices are fresh each run, so one seed gives different
matches.

### Input events

`input` sends synthesized events through `Input.parse_input_event`, one per frame
(`frames_between` frames apart; 0 sends them all in one frame). `x`, `y`, `rx`, `ry` are canvas
units, the coordinates the game's controls use (the canvas is 1912 x 880 at the default
window size, wider on wider screens); the harness maps them to window pixels through the
viewport's final transform, so a touch at a control's canvas position reaches that control at
any window size. A bad event fails the whole command, naming its index, before anything is
sent.

| `type` | Fields |
| --- | --- |
| `touch` | `index` (default 0), `pressed`, `x`, `y` |
| `drag` | `index` (default 0), `x`, `y`, `rx`, `ry` (the movement since the last event) |
| `mouse_button` | `button` (1 left, 2 right, 3 middle, 4/5 wheel up/down; default 1), `pressed`, `x`, `y` |
| `mouse_motion` | `x`, `y`, `rx`, `ry`, `button_mask` (1 left, 2 right, 4 middle; default 0) |
| `key` | `pressed`, and `action` (an input action such as `shoot` or `overlay_toggle`) or `keycode` (a name such as `"F3"`, `"Space"`, or a number); with `keycode`, `ctrl`, `shift`, `alt`, `meta` (default false) hold modifiers down |

A one-finger aim drag, then the overlay:

```
{"cmd": "input", "args": {"events": [
  {"type": "touch", "pressed": true, "x": 900, "y": 500},
  {"type": "drag", "x": 940, "y": 505, "rx": 40, "ry": 5},
  {"type": "touch", "pressed": false, "x": 940, "y": 505},
  {"type": "key", "keycode": "F3", "pressed": true},
  {"type": "key", "keycode": "F3", "pressed": false}]}}
```

Undo then redo in the free table, as Ctrl+Z and Ctrl+Y (the `undo` and `redo` actions):

```
{"cmd": "input", "args": {"events": [
  {"type": "key", "keycode": "Z", "ctrl": true, "pressed": true},
  {"type": "key", "keycode": "Z", "ctrl": true, "pressed": false},
  {"type": "key", "keycode": "Y", "ctrl": true, "pressed": true},
  {"type": "key", "keycode": "Y", "ctrl": true, "pressed": false}]}}
```

A first touch also arrives as a left mouse button (Godot's mouse-from-touch emulation).

## The debug overlay

Hidden by default, in every build: F3, a three-finger tap or the `overlay` command shows it
top-right inside the safe area. It shows the build, fps, frame time average, p95 and max,
dropped frames, the last shot's simulation time and the last guide prediction's time, the
opponent's last decision (`think`: level, milliseconds, simulations, steps and how the search
stopped, from `opponent.decision`'s `think`), thermal
state, memory footprint, the parameter hash in use and any waiting for the next shot, and the
link status. It refreshes at most twice a second and only while shown, so it never keeps an
idle game drawing. Its numbers start once the first second is logged (`perf.second`).
