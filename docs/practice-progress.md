# Practice build: the menu, O'Sullivan's 147 and the solo frame

Design: `docs/superpowers/specs/2026-12-03-practice-design.md` ("the design"), approved by KaiC
on 2026-12-03. Run through `running-a-milestone`. This file is the plan and, once it runs, the
record.

## Done

**The gate** (`python scripts/gate.py`, full, on the committed tree), which gains:
- a calibration test over the 36 `os97_*` fixtures: every one pots the filmed ball in the filmed
  pocket and touches only the balls the film's white touched; every one not marked `loose`
  takes the same cushions in the same order and stops the white within 15 cm of the film;
- the break file: 36 shots, 147 points, red, colour, red, colour, then the six in order;
- solo unit tests for each difference in the design's section 8, with every existing rules
  suite and `ofs_sim_cli match` self-play unchanged;
- `ofs_sim_cli referee` judging a solo session log again, rewinds included;
- `python tools/play_practice.py`: through the harness it opens the menu and each row, watches
  all 36 shots to the summary, takes three as the player, steps through the nine pro shots,
  watches some of a computer 147, and plays a solo frame with a foul, an in-off, a nomination,
  retake, undo and redo to the final black, then checks the session log both ways;
- every screen in the design's section 12 screenshotted at 2868x1320 with safe areas.

**KaiC's play checklist**
1. Home shows Play, Practice, Free table, Settings. Practice shows four rows; Back from each
   thing returns to the menu.
2. O'Sullivan's 147: watch from shot 1 to the summary without touching. Does any shot look
   unlike the film?
3. Shot 4 (the black, screwed back towards the cushion): the strip says low, and the white
   comes back.
4. Shot 14 (the black, stunned into the reds): the reds open, and the cut to shot 15 is clean.
5. Shot 30 (the black with screw and right side, two cushions): the white finishes in baulk
   for the yellow.
6. Pause in the middle, step back two shots, forward one, resume.
7. Are the dots readable on the phone, and do they hide anything you need?
8. Your shot at shot 1 (the long red): play it. The line says potted or missed and how far
   your white is from his. Then Again, Show me, Next.
9. Pro shots, Trump's black with screw and left side: the ring, your attempt, Show me.
   (Selby's blue has no ring: the film cuts away before his white stops.)
10. Watch a 147: the strip and the dots on each stroke, no dimmed spin ball or power bar.
11. Solo frame, Open table: pot a red, name a colour, pot it. It is re-spotted and the break
    counts.
12. Miss on purpose: the break goes to 0 and a red is on again.
13. Go in-off: the foul is called and the white is yours to place in the D.
14. Retake after that foul: score, break and ball on are as they were. Undo twice, redo once.
15. Finish a frame (rewind as much as you like): the summary shows points and highest break.
16. Solo frame, Full rack: break off.

## Contracts (one commit on `dev`, before any agent)

- The Godot path fix lying uncommitted (`D:\Tools` to `D:\Apps\Dev` in CLAUDE.md,
  `game/textures/README.md`, `scripts/godot_tools.py`): worktrees need it to find Godot.
- Spec 11.1 and 12.1 brought into line with the design; CLAUDE.md's layout rows for the new
  folders.
- **Core:** the solo setting on `MatchConfig` and `FrameState`, serialised, off by default,
  doing nothing yet.
- **Binding:** `OfsMatch` solo in `start`'s config, `save_frame()` and `restore_frame(id)`
  declared and bound, refusing for now.
- **Data shapes:** `core/data/breaks/<name>.json` (title, player, event, year, shots of
  `position`, `ball`, `hint`); `measured.stop`, `measured.pocket` and `measured.loose` in a
  position fixture; `docs/calibration/films/osullivan_1997/` with the shot file's shape,
  `index.json` (strike times, framings, cutaways) and `named.json` (the edit's labels);
  `scripts/sync_data.py` copying `breaks/`; a sample break made of three of the nine filmed
  shots for the game's tests.
- **Game skeletons** with fixed names, signals and node paths in `main.tscn`: `ShotStrip`,
  `TipWords`, `PathDots` (dots and the stop ring), `FilmBreak` (loader), `FilmedShots` (the
  watch and play sequence), `PracticeMenu`, the solo start choice and summary, the scoreboard's
  solo form.
- **Log events** in `core/data/log_schema.json` and `docs/log-schema.md` (below), and the
  harness command names in `docs/harness.md`.

## Names the pieces agree on

**Core and binding**
- `ofs::rules::MatchConfig::solo` and `FrameState::solo` (bool, false by default). JSON key `solo`,
  written only when true, as `miss_streak` is written only above 0.
- `OfsMatch.start(config, match_id)` reads `config.solo` (bool). A solo match is one frame, player 0
  only; `config.layout` (a name from `exhibitions()`) starts it from that open table, absent from
  the rack. `frame()` in solo carries `solo: true`, the points in `scores[0]`, `break_points`, and
  `highest_break`.
- `OfsMatch.save_frame() -> int` (an id from 1, -1 refused) and `restore_frame(id) -> Dictionary`
  (`{"ok": true, "frame": ...}` or a refusal as every other call gives).

**Data**
- A break: `core/data/breaks/<name>.json`, synced to `res://data/breaks/`: `title`, `player`,
  `opponent`, `event`, `year`, `shots` of `{"position", "ball", "hint"}`.
- A filmed position fixture's `measured` may hold `stop` (`{"r": [x, y], "t_s": seconds from the
  first ball contact}`: where the film's cue ball came to rest), `pocket` (the pocket's name) and
  `loose` (`{"why": "...", "stop_off_m": 0.21}`: off the standard of the design's 7.2, kept).
- A break's fixture may also hold `measured.first_ball` (an index into `start.balls`: the ball the white meets first where that is not the potted
  one, shot 11's kiss) and `measured.stop_unseen: true` in place of `stop` (the film never shows
  the white stop: shot 36; no ring, no distance).
- `measured.cushions` lists a cushion only where the cue ball's heading turns by 5 degrees or more;
  a glancing touch, or running along a cushion, is not one. `measured.pocket` is one of `top_left`,
  `top_right`, `middle_left`, `middle_right`, `baulk_left`, `baulk_right` (top is the black end,
  left is +y).
- The film's own files: `docs/calibration/films/osullivan_1997/README.md`.

**Game** (GDScript classes; each is built by one agent and wired by `main.gd`'s owner)
- `TipWords` (static): `height(tip_y, miscue_limit) -> String`, `side(tip_x, miscue_limit) ->
  String`, `describe(tip: Vector2, miscue_limit) -> String` ("low · a touch of left"; "centre"
  when both are centre).
- `ShotStrip` (Control): `show_shot(info: Dictionary)` with keys `number`, `of`, `ball`, `hint`,
  `tip` (Vector2, as a fraction of the miscue limit), `pace` (0 to 1), `reveal` (false hides the
  tip dot, the words and the pace and shows the hint), `break_points` (-1 hides it), `result`
  (the line after an attempt, "" for none); `set_controls(names: PackedStringArray)` choosing
  which buttons show, from `back`, `pause`, `resume`, `forward`, `your_shot`, `watch`, `again`,
  `show_me`, `next`, `close`; signal `pressed(control: String)`.
- `PathDots` (Node3D): `show_path(points: PackedVector2Array, potted: PackedVector2Array)` in
  core coordinates (the cue ball's path and the potted ball's), `show_ring(at: Vector2)`,
  `clear()`.
- `FilmBreak` (RefCounted): `static load_break(path) -> Dictionary` (`{"set", "title", "player",
  "event", "year", "shots": [...]}` or `{"error"}`), `static from_practice(shots) -> Dictionary`
  (the nine as a set named `pro_shots`), `static points(ball) -> int`.
- `FilmedShots` (Node): the sequence, with no table of its own. `open(set, at, watching)`,
  `press(control)`, `shot_finished(result: Dictionary)`, `state() -> Dictionary`; signals
  `set_up(shot, how)` (put this position on the table), `play(shot)` (the cue show, then the
  filmed strike), `strip_changed(info)`, `marks_changed(marks)`, `summary(info)`, `closed(why)`.
- Screens: `PracticeMenu` (`chosen(row)`, `back`), `ProShotsList` (`chosen(index)`, `back`),
  `SoloSetup` (`chosen(start)`, `back`), `SoloSummary` (`again`, `back`); `ExhibitionSummary`
  serves a break's summary too.

**As built in wave 1** (what `main.gd`'s owner wires to)
- `FilmBreak.load_break(path, positions_dir)` and `from_practice(shots, positions_dir)` log
  `film.error` themselves; a shot holds `n`, `position`, `ball`, `hint`, `balls`, `cue_ball`,
  `strike`, `object_ball`, `pocket` ("" unmeasured) and `stop` (only when filmed). They read
  fixtures through `Practice.load_one` and `Practice.read_json`.
- `FilmedShots` runs its own `_process` while a pause is pending: nothing else calls `advance`.
  At each step it emits `set_up`, `strip_changed`, `marks_changed`, then `play`. Modes: watching,
  paused, yours, show_me, closed. A result carries no shot id, so a shot abandoned for the next
  `set_up` is never reported; a refused filmed strike is reported as `shot_finished({"error":
  why})`. At the end it emits `summary(info)` then `closed("summary")`; Again on the card is
  `open(set, 1, true)`. After Show me the film's leave stays on the table until Again.
- `ExhibitionSummary.open_break(info)` (`break_points`, `player`, `event`, `year`) shows a real
  break and its second button emits `back_pressed`; Again still emits `again_pressed`, so the
  wiring must know which form it opened. `PauseMenu.open(..., watching, solo)`: solo shows
  Resume, Restart (`restart_pressed`), Settings, Quit. `Scoreboard.show_frame` takes its solo form
  from `frame.solo`. Each new screen has `open()`, `close()`, `place_in(rect)`, `control(id)`;
  `PracticeMenu.set_row_enabled(row, enabled, note)`, rows `pro_shots`, `break`, `watch_147`,
  `solo`.

**The solo frame in `MatchController`, as built** (what wave 3's wiring uses)
- `start({"solo": true, "start": "rack" | "open", "layout", "seed"})`; `is_solo()`,
  `solo_state()`; `restart()` (the pause menu's Restart and the summary's Again: same start and
  table; going through `main._start_match` would log a quit); `abandon()` logs the quit.
- `retake()`, `undo()`, `redo()` return the `ShotSetup` snapshot of the stroke to play next, `{}`
  when refused (`can_retake()`, `can_undo()`, `can_redo()`); `shot_started(shot_id, setup)` takes
  `setup.snapshot()` as the free table's does. Signals `history_changed(can_undo, can_redo,
  can_retake)` and `solo_ended(summary)` (`points`, `highest_break`, `pots`, `pot_attempts`,
  `strokes`); `table_changed` gains the reasons `retake`, `undo`, `redo`. After a rewind a colour
  is named again and a ball in hand is placed again.

**Harness commands** (`docs/harness.md`): `open_practice`, `practice_row`, `film_state`,
`film_press`, `film_shot` (the player's strike at the shot in hand), `start_solo`, `solo_shot`,
`solo_rewind`, `solo_state`.

## The solo frame, exactly

What the engine does with `solo` true (the design's section 8). The builder and the tests' writer
both work from this list; anything it does not name is as in a match.

1. `valid_config`: solo needs `best_of` 1. `start_match` racks frame 1 with player 0 to break and
   `frame.solo` true. The striker is 0 for the whole frame; `scores[1]` and `stats[1]` stay zero.
2. A stroke that scores: as in a match (`scores[0]`, `break_points`, `stats[0]`, the ball on).
3. A stroke that neither scores nor fouls: `break_points` 0, `stats[0].highest_break` kept, the
   striker still 0, and the ball on what an incoming player's would be (a red while reds remain,
   else the lowest colour).
4. A foul: called and logged as in a match, with its penalty value in `last_penalty`, but no score
   changes. `break_points` 0. Nothing is pending afterwards: no choice, no free ball, no FOUL AND A
   MISS (`last_miss` false; `miss_run`, `miss_streak`, `miss_warned` stay 0), no `original`.
   Colours are re-spotted and reds stay down as the rules say. After an in-off or the cue ball
   leaving the bed it is in hand in the D, as in a match.
5. The frame ends only when the black is potted legally with no other ball left: `over`, `winner`
   0, `end_reason` `black`. A foul or a miss on the final black does not end it (the black is
   re-spotted if it went down).
6. Never: the re-spotted black, the stalemate offer (`quiet_strokes` is not counted), the three
   miss warning or award.
7. `decide`: every kind is refused in a solo frame (there is nothing pending, and a frame alone
   is neither claimed nor conceded).
8. JSON: `solo` is written only when true, in the config and the frame, and read when present, so
   every existing fixture, hash and logged line is unchanged. `frame_view_json` in solo also
   carries `highest_break` (`stats[0].highest_break`, counting the break in progress).
9. Logs: `match.started`'s config carries `solo`; `rules.decision` lines are as in a match, so
   `ofs_sim_cli referee` judges a solo session again. A session with rewinds repeats stroke
   numbers; the referee tool takes each decision from the frame logged with it.

## Stage builds for KaiC's phone

Each through `python scripts/mac.py phone`, once the Mac has what the project needs:
1. after wave 2: the Practice menu, Pro shots on the new screen, Watch a 147 with the strip and
   dots (O'Sullivan's 147 and Solo frame not yet there);
2. after wave 3: O'Sullivan's 147 and the solo frame;
3. after the fix round: the build the checklist is for.

## Waves

No file appears in two rows of a wave. `main.gd` and `harness.gd` have one owner per wave.

### Wave 1
| Agent | Builds | Owns | Tests (source) |
| --- | --- | --- | --- |
| tracker | `tools/film/track.py`: camera fit per framing, ball finder, cue-ball track, overlay pictures; the break's `index.json`; shots 1 to 3 measured as the proof | `tools/film/track.py`, `tools/test_track.py`, `films/osullivan_1997/index.json`, `shot_01..03.json` | synthetic frames with known ball places; the three shots' cushion touches a radius off the nose |
| labels | the edit's 36 strips read into `named.json` | `films/osullivan_1997/named.json` | 36 entries, balls in break order |
| fit tools | `fitshot.py`: required pot, the stop scored, start-and-finish fits, the named labels, least spin; `write_break.py`; `stop` added to the nine fixtures with their strikes unchanged | `tools/film/fitshot.py`, `fit_tables.py`, `write_fixtures.py`, `write_break.py`, `tools/test_film_fit.py`, the nine `film_*` and `selby_blue` fixtures | the nine refit to the same strikes; a start-and-finish fit of Selby's blue lands within 15 cm |
| break test | calibration test over `os97_*` and the break file's checks | `core/tests/calibration/test_c15_filmed_break.cpp`, `core/tests/test_break_file.cpp` | design 7.2, 7.3; written without sight of the fit tools |
| solo rules | the solo setting in the engine, serialisation, rules log lines, `ofs_sim_cli referee`, and `ofs_sim_cli match --solo` (the stand-in alone, every stroke checked) | `core/include/ofs/rules/*`, `core/src/rules/*`, `tools/sim_cli/referee.cpp`, `tools/sim_cli/match.cpp`, `tools/test_sim_cli_match.py`, `docs/rules/README.md` | existing suites unchanged; 50 solo frames clean |
| solo tests | unit tests of each solo difference | `core/tests/rules_unit/test_solo_*.cpp` | design section 8; written without sight of the engine change |
| binding | solo through `OfsMatch`, frame save and restore | `gdext/src/ofs_match.*`, `game/tests/test_solo_binding.gd` | save, play, restore gives the same frame and balls |
| strip and marks | `ShotStrip`, `TipWords`, `PathDots` with the ring, a preview scene | their new scripts, `game/scenes/dev/strip_preview.tscn`, `game/tests/test_shot_strip.gd`, `test_path_dots.gd` | words for known strikes; dots lie on the predicted path |
| screens | `PracticeMenu`, the pro shots list, the solo start choice and summary, the break's summary, the pause menu and scoreboard in solo form (all added beside what is there, so `main.gd` still runs) | `exhibition_summary.gd`, `pause_menu.gd`, `scoreboard.gd`, the new screen scripts, `screens_preview.gd`, `test_practice_screens.gd`, `test_match_hud.gd` | each screen's buttons and signals |
| filmed shots | `FilmBreak` and `FilmedShots`: load, watch sequence, pause and step, your shot, the result | their scripts, `game/tests/test_film_break.gd`, `test_filmed_shots.gd` | the sample break stepped through with a fake table |

### Wave 2
| Agent | Builds | Owns | Tests |
| --- | --- | --- | --- |
| measure 4-12, 13-20, 21-28, 29-36 (four agents) | each shot measured with the tracker and checked against overlay pictures | their `shot_<nn>.json` | cushion-touch check per shot; every overlay looked at |
| solo flow | `MatchController` in solo: no opponent, a frame saved before each stroke, rewind, the end | `match_controller.gd`, `tests/support/fake_match_engine.gd`, `test_match_controller_solo.gd` | a frame with foul, in-off and rewinds on the real binding |
| main, part 1 | Home's four entries, the menu, filmed shots (the cue show outside a match, strip, dots, ring, cameras), pro shots, Watch a 147's strip and dots, the free table's bar without Practice, their harness commands | `main.gd`, `main.tscn`, `harness.gd`, `home_screen.gd`, `free_table_bar.gd`, `shot_cycle.gd`, `docs/harness.md`, `tools/harness_client.py`, `test_screens.gd`, `test_free_table_bar.gd`, `test_practice.gd`, `test_practice_main.gd`, `practice_strip.gd` (removed) | the whole flows through the harness |

### Wave 3
| Agent | Builds | Owns | Tests |
| --- | --- | --- | --- |
| fit | all 36 fitted; the `os97_*` fixtures; the break file with our hints; the 1997 cloth and loose shots written up | `core/tests/fixtures/positions/os97_*.json`, `core/data/breaks/osullivan_1997.json`, `docs/calibration/targets.md` | the break test green |
| main, part 2 | the solo frame on screen: start choice, play, rewind with the free table's history, summary, its harness commands; `tools/play_practice.py` | `main.gd`, `harness.gd`, `free_table.gd`, `docs/harness.md`, `tools/play_practice.py`, `test_solo_main.gd` | the gate's `play_practice.py` run |

## Logging

| Event | Fields | When |
| --- | --- | --- |
| `practice.opened` | `row` | a row of the Practice menu is chosen |
| `film.opened` | `set`, `shots`, `at` | a break or the pro shots open |
| `film.closed` | `set`, `at`, `why` | left by Back, the summary, or an error |
| `film.shot` | `set`, `n`, `position`, `how` (watch, show_me, yours) | a shot is set up |
| `film.attempt` | `set`, `n`, `position`, `shot_id`, `potted`, `in_off`, `stop_m` | the player's shot has finished |
| `film.control` | `set`, `n`, `control` | back, forward, pause, resume, your_shot, watch, again |
| `film.error` | `set`, `n`, `position`, `why` | a shot cannot be loaded, or the simulator refuses its strike |
| `solo.started` | `match_id`, `start`, `table` | a solo frame begins |
| `solo.rewind` | `match_id`, `kind`, `from_stroke`, `to_stroke` | retake, undo or redo |
| `solo.ended` | `match_id`, `points`, `highest_break`, `strokes`, `why` | the black is potted, Restart or Quit |

`match.started` gains `solo`. Filmed strikes log as strokes do, with
`strike_mode` `demo`.

## Rounds that differ

- **Two places it may stop for KaiC.** After wave 1, if the tracker cannot place balls to
  about 1 cm on its three proof shots. After wave 3, only if a shot cannot pot its ball or
  must hit a ball the film's did not.
- **Film checks in the check round:** an agent measures six shots by hand, without the
  tracker, and compares; another watches all 36 replays beside the broadcast.
- **Rules review** is of the solo frame against the design's section 8, and of two-player
  judging being untouched (the rule suites, `ofs_sim_cli match`, the opponent lane).
- No TestFlight build.

## Only the phone can prove

The dots and the strip at the phone's size and under its safe areas; the menu rows and the
strip's buttons under a thumb; the tempo of watching; any hitch when a break loads or a shot
is set up; rewind in a solo frame feeling instant.

## Ship

The Windows build, and the phone through the Mac (`python scripts/mac.py phone`; the phone
on its Wi-Fi). The link server running so his session's logs reach the PC.

## Log

- 2026-12-03: design approved; this plan written.
- 2026-12-03: contracts (8598fad). `scripts/mac.py` ported to the Mac's shared `mac-run` and
  `mac-sign`; it no longer reads the Mac's volume (KaiC: the silence is our runs').
- 2026-12-03, wave 1 merged so far: the break test, the edit's labels, the binding, the screens,
  the filmed shots. Settled on the way: a cushion in `measured.cushions` needs a 5 degree turn
  (the trump screw's third, glancing touch stays out); Selby's blue has no filmed stop, so it
  shows no ring; a player's own pot does not add to the break count, only the filmed strike does.
- 2026-12-03, wave 1 but the tracker: the solo rules with their independent tests, the strip and
  dots, the fitting tools. Two of the 52 solo tests disagreed with the engine: a foul now clears
  a carried `last_miss` (the engine's), and a placed cue ball stays in hand until the stroke, as
  in a match (the test's). The gate plays solo frames with rewinds (5 quick, 100 a seed full) and
  has the referee judge their log. Eight of the nine pro shots carry `measured.stop`. For the
  fit: the tools count a cushion once while the white stays within 2 cm of it; the C15 test asks
  for a 5 degree turn. Where they differ on a shot, the test's reading stands.
- 2026-12-03, wave 2: the solo frame in `MatchController`; Home, the Practice menu, Pro shots and
  Watch a 147 on the new screen (mode `film`); the tracker (cushion touches within 3 mm and
  spots within 1 cm on shots 1 to 3; 26 shots seen whole, 7 with the strike in a cutaway, 33
  stopping in one, 36 never seen to stop). The pro shots' hints no longer name spin or pace.
- For the fit, from the measuring of shots 29 to 36:
  - 36's `stop` event is the last sight of a ball still rolling at 0.24 m/s, 4.6 cm short of
    the top cushion: score neither it nor any cushion after it. Its pot time is wrong (the
    black drops about 0.76 s after the strike); the pocket is right.
  - The black from its spot to a top corner drops on our table only when it leaves at about
    69.6 to 71.7 degrees (30: 70.5; rattles at 68.1 and 73.1). The fit aims at the drop centre,
    68.6 degrees from the spot, and rattles out. Shot 30's filmed black left at 70.6: aim at
    the filmed `heading_out_deg` where the ball was tracked over many frames, or at the middle
    of the window that drops. The other blacks off the spot may need the same.
  - Pot times are rough (31 and 33 early, 32 missing); 33's white is last seen 7 cm short of
    its stop, which is taken from 34's start. The pink lies 9 cm short of its spot from here on.
- For the fit, from shots 21 to 28: every black from its spot fails the trial fit the same way
  (22, 24, 26, 28, and 2 and 30 run for comparison), every red passes: the aim, as above.
  Shot 24's `moved` (and `cannon.moved`) pairs the two split reds the wrong way round: the red
  the white struck, (0.9656, -0.0269), moves 5 cm to (0.9717, -0.0734); the other,
  (0.9114, -0.0389), runs 0.41 m to (0.522, -0.1726). Shots 23 and 27 are struck inside
  cutaways about 0.7 s and 1.56 s after their `strike_s`. The index calls 27's cutaway a low
  camera at the baulk end; it is behind the top cushion by the top right corner.
- For the fit, from shots 4 to 12: the blacks off the spot (4, 6, 8, 10, 12) drop on our table
  when they leave at 69.7 to 72.4 degrees; the film's ran at 70.6 (4, by hand), 71.3, 70.9,
  70.5 and 71.4 (12, by hand): aim at the measured run. In 4 and 12 the file's own
  `heading_out` is wrong (line of centres 6 degrees off; the white followed as the black) and
  the hand values are in `confidence`. Shot 11: the white kisses the red at the pack's corner,
  (1.0883, 0.0263), and is turned into the foot red, (1.1724, -0.0074), which is the one
  potted; the file names the wrong red until the tracker honours `hand.object_ball.near` in a
  shot seen whole. Shots 5 and 9 are struck about 0.94 s and 0.74 s after their `strike_s`.
- The tracker's second round (8c4ebe3): no event after the stop, `hand.not_met`, `hand.hidden`,
  `hand.object_ball` in a shot seen whole, a black's own run followed, thin streaks taken. C15
  takes `measured.first_ball` and `stop_unseen` (d49aa9b).
- For the fit, from shots 13 to 20: a ball near a cushion aimed at the drop centre meets the
  cushion before the mouth (13's red drops at -83 to -80.5 degrees, the drop-centre line is
  -77.2; the black from its spot at 69.5 to 72.5). Shot 14: the black's own run measured 70.0,
  the white then meets the reds at (1.088, 0.027) at 0.375 s and (1.002, 0.075) at 0.56 s
  (`fitshot` maps both to one red by the white's place at contact); only the first is sure, and
  the `moved` pairs inside the pack are nearest-place guesses. Shot 16's black was not followed:
  its contact was set by hand on the 70 degree line the other blacks ran, so its cut is assumed,
  not measured. Shot 18's top cushion is seen only from the side camera (no event in the file).
  Shot 20's black: -70.1 by hand is better than the tracker's -68.7. Streak points before the
  first ball sat 2 to 6 mm to one side in 16, 19 and 20 and were moved onto the straight line
  by hand. Strikes read from the cutaways: 13 at 109.44 s, 15 at 129.44, 18 at 157.20.
- 2026-12-04, the first phone build of this work: `python scripts/mac.py phone` on dev 9adac84
  put build 2612040055 on KaiC's iPhone (the first run of the ported `mac.py` there: macOS
  extension 292 s, iOS extension 543 s, export 17 s, the rest 28 s; 880 s in all, cold). It has
  the Practice menu, Pro shots, Watch a 147 and the solo frame; O'Sullivan's 147 is a dimmed row
  until the fit lands. Tracker worktree and branch removed.
- 2026-12-04, wave 3's fit merged (7ac7481): all 36 `os97_*` fixtures, the break file with our
  own hints, `fit_report.md`. Every shot pots its ball in the film's pocket and meets exactly
  the film's balls; 35 meet the cushions and stop within 4 cm (median 1.0 cm); shot 24 is
  `loose` (15.8 cm: the film's white leaves a red 36 to 38 degrees off its line, ours at most
  33). No ball moved, the table not refitted; the nine pro shots refitted byte-identical. The
  fit takes the top cushion in shot 13 against the shot file's note (the check round decides).
  Recorded, not applied: the 1997 cloth reads 0.0086 rolling resistance on 18 last legs
  (ours 0.009); our white reaches the first ball at 0.99 of the film's speed at the median,
  shot 4's screw back the exception at 1.49. Quick gate green after one missing numpy skip
  (87cb955); `tools/play_practice.py` watched shots 1 to 36 to the 147 summary in the real
  game, took 1, 18 and 36 as the player, and the referee agreed on 739 decisions.
- Check round started on 87cb955: six shots by hand (2, 13, 14, 24, 32, 35), all 36 replays
  beside the broadcast, the solo frame's rules and two-player judging against c636616, the
  screens. For the fix round already: the film folder's README and the positions README do not
  describe `fit.json`, `fit_hand.json` or the os97 fixtures; `targets.md` still titles C1-C14.
- Check round, the screens (opus): no fault in Home, the menu, the lists, the solo screens or
  the safe areas. Found: ten of the 36 hints cut off with an ellipsis in Your shot when the
  island is on the right (`main._layout` kept the hidden view button's 202 units; the strip
  preview did not, so its pictures had room the phone has not); the step-back chevron beside
  "Back"; an in-off reading "Missed"; Watch a 147's top row of three heights; tip words in lower
  case; "0 cm from his white". All in the fix round. Left as they are: gaps of 4 to 5 points
  between buttons (older screens have 3 to 6), the PACE and BREAK captions, "FOUL 4" in a solo
  frame (design 8: the match's call). For KaiC's eye on the phone: lines that step down to
  11 point type.
- Check round, the rules (opus): no fault in the solo frame's judging, clause by clause against
  design 8. Two-player judging untouched: `match --frames 300 --seed 1` logs 81,165 lines
  identical between bfe243c (the commit before this build) and HEAD, same frames digest, and
  each build's referee agrees with the other's log. (main is c636616, M4 stage 1: older than
  this build's base.) Loose ends, in the fix round: `rules.configured` never carried `solo`
  (schema and docs corrected); `ofs_sim_cli match --solo` wrote `why` `cleared` where the game
  writes `black`; tests for a rewind asked for mid-stroke, restart and quit mid-stroke, and the
  touching ball in a solo frame. For KaiC: once the final black drops there is no rewind (the
  summary offers Again and Back), as design 8's End says. The referee judges each decision
  from its own frame and only counts the rewinds; that a rewind restores the right frame is
  held by the Godot tests and `match --solo`'s own checks.
- Rules fixes merged (c62a731): `solo` off `rules.configured`, `match --solo` ends `black`, the
  tests for a rewind mid-stroke, restart and quit mid-stroke, the touching ball alone. Known and
  left: after `restart()` with a stroke in flight a late `shot_finished` would be judged against
  the new frame; `main.gd` ends the shot first.
- Check round, the 36 replays beside the broadcast: every shot pots in the film's pocket,
  nothing else drops, the film's white lies within 3.3 cm of our path except in 14 (5.2 cm) and
  24. Same shot to a viewer in 29; small differences in 11, 20, 25, 26 (a black off both jaws,
  pots 0.2 to 0.5 s early or late); a viewer would notice 1, 14 and 24, each for the other
  balls: shot 1's black runs 36 cm where the film's runs 65 (it jumps 29 cm when shot 2 is set
  up), shot 14's pack opens differently (eight balls jump at shot 15, up to 41 cm; the white
  spins on the spot 2.2 s after the last red stops), shot 24's split red runs 23 cm for the
  film's 41 to 47. The fit never scored where the other balls finish. Strip, dotted path and
  flow: no fault; the break reads 0, 1, 8 ... 147. Hints: all true; fourteen rewritten to say
  where our white goes (3e7f9a0). Untouched a shot takes about 6.7 s, the break about 4
  minutes; 26 shots cut to the pocket camera, 10 keep the full table. Unproven: every shot
  logged dropped frames (median 86 fps) with the PC at 65% from other agents; the phone's
  session log will say.
- Check round, six shots by hand (2, 13, 14, 24, 32, 35; its own camera from landmarks, no
  tracker): pockets, cushion order, balls touched and every place agree within its error (a
  white to about 1.5 cm along the table, 3 mm across; its whites sit 8 to 13 mm towards baulk
  of the tracker's, its own centring). Shot 13: the white does meet the top cushion, at y -0.21,
  109.78 s (the motion reverses from 0.5 m/s in to 0.25 out within a frame); the shot file's
  note was wrong, the fixture right. Shot 14: the white meets ball 14, then 10 at 117.88 s (the
  file's "ball" event at 117.78 is no contact), then 11 at 118.14 (missing from the file); where
  each red went was followed frame by frame. Shot 24: the film is as the fit says, the turn off
  the first red 35.7 degrees (a free rolling ball turns about 32 at that cut); a lead: the pair
  measures 53.4 mm apart, so the reds may touch. Shot 2's top cushion place is 1.2 cm off (the
  leg out curves). All to the fix round, with the other balls' rest as a new weak term of the
  fit (shots 1, 14, 24, 22, 11).
- Screen fixes merged (2220dfe): hints whole on the phone (`HudScript.film_strip_area`), step
  buttons always there and dimmed at the ends, the break counted as the ball drops, "In-off" and
  "Potted · on his white" result lines, the strip 88 units tall without buttons. Godot suite
  1044 of 1044.
- Second phone build 2612040119 (87cb955, before the fix round): the Practice menu, Pro shots,
  Watch a 147, Solo frame and O'Sullivan's 147, confirmed on the iPhone.
- Quick gate on 2220dfe: every lane passes but physics, and there only the bench
  (`break_off_worst` 2,035 us median against 2,000) while the film fixer's refits loaded the PC;
  alone it was 1,372 us. Run it again with the PC quiet before shipping.
- Stopped for the day (2026-12-04, KaiC). Left for the next session: the film fixes (shot 13's
  note, shot 14's events, shot 24's touching pair, the other balls' rest as a weak term of the
  fit for shots 1, 14, 24, 22, 11) on branch `worktree-agent-adbaf91b6fc6b29b8`, not merged;
  then the quick gate alone, `tools/play_practice.py`, the third phone build, the full gate and
  the ship steps. Worktrees still to remove: `agent-a12613f7b51c7ca95`, `agent-ae888d6d0e662d771`
  and the film fixer's once merged.
- The film fixer stopped clean at 4bc8225 on `worktree-agent-adbaf91b6fc6b29b8` (local, not
  merged; the last two commits are WIP). Refitted with the other balls' rests weighed: shot 1
  (black 29.1 to 22.8 cm off the film's, white's stop 4.9), 11, 14 (worst ball 40.8 to 10.3,
  the film's order 14, 10, 11, no spin on the spot, eight reds moved 2.2 to 3.0 mm), 22, and 24
  (stop 15.8 to 13.9 cm, so inside the standard by the letter; it still meets the last red
  nearly full where the film brushes it; the touching pair gained nothing, no ball moved).
  Left there: C15 and the film and tracker tests on the refits, the nine earlier films refitted
  byte-identical, shot 24's hint against its new strike, the numbers in `targets.md`'s filmed
  break section, the before and after table, the WIP marks.
- Film fixes merged (fcd1f58, 2026-12-04): 36 of 36 meet the standard, none loose; the stop
  0.9 cm off at the median, 13.9 at the worst (shot 24); the furthest other ball 22.8 cm (shot
  1's black), was 40.8. C15 0 failures, film fit tests 78, tracker tests 26, the nine earlier
  films byte-identical, no hint changed. `fit_report.md` has "Fitted again" (from
  `fit_before.json`, written by `write_break.py --keep-before`).
- Quick gate on fcd1f58 with the PC quiet: every lane passes (Godot 1044 of 1044;
  `break_off_worst` 1,933 us median with the gate's own lanes running beside it).
- `tools/play_practice.py` on fcd1f58: every row driven, the 36 watched to "147", shots 1, 18
  and 36 taken as the player, a solo frame to the final black (739 decisions judged again, 0
  differences, 695 rewinds), the log clean. 14 pictures in `build/gate/practice`.
- Third phone build 2612041235 (fcd1f58), confirmed on the iPhone. Worktrees all removed.
- Shipped (2026-12-04): the full gate on 0921a47 passes every lane (build, workflows, tools,
  core, physics, opponent 80 minutes, godot, logs, practice, windows-export). The Windows build
  is `dist/windows/OneFourSeven.exe`; the phone has 2612041235; the link server was restarted
  with the new schema. No TestFlight build. What is left is KaiC's play checklist above and
  the open items in CLAUDE.md's status entry.
