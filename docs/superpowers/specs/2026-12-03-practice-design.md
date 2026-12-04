# Practice: the menu, O'Sullivan's 147 and the solo frame

Design, 2026-12-03. Adds to the main design (`2026-11-01-one-four-seven-design.md`, "the spec");
section numbers without a file name are the spec's. Sections 11.1 and 12.1 of the spec are
brought into line with this in the build's first commit.

## 1. What this is and why

Three pieces that land together.

**O'Sullivan's 147.** KaiC sent a video edit of Ronnie O'Sullivan's maximum at the 1997 World
Championship (first round, against Mick Price). It cuts between the broadcast and a 3D replay
of each shot, with a strip at the top naming the shot, where the tip struck and the pace, and a
dotted line showing where the white will go. He wants the same in One Four Seven: the real
break, shot by shot, on our table, and the chance to play each shot himself. Every shot in it
is real, so a replay cannot look wrong, each is a position worth practising, and the physics
gains 36 more filmed shots to be held against.

**The Practice menu.** His idea while this was being designed: Home's Watch a 147 becomes
Practice, which opens the things to practise with. Home stays at four entries however much is
added later.

**The solo frame.** His third item for that menu: snooker under the normal rules with no
opponent, and the free table's rewind.

His words: "make our games to be the same/similar like theirs"; "the spin is also stated at
the top so can know what kind of spin is being done"; watch and play, not watch only; the cue
ball stays ours, not their red-dotted one; "Practice after press would show few options such
as Watch 147, Pros Excellent shot, Snooker Practice (would follow the normal snooker rules
with the rewind like free table)", the names his to be shortened.

## 2. Goals, non-goals, anti-goals

### Goals
1. Home is Play, Practice, Free table, Settings. Practice opens Pro shots, O'Sullivan's 147,
   Watch a 147 and Solo frame.
2. **Watch the break:** all 36 shots in order on our table with our balls, each from its filmed
   position with the strike fitted to the film.
3. **The strip:** for every filmed or computer-played shot, at the top of the screen: its number
   and ball, a cue ball with a dot where the tip struck, the same in words, and a pace bar.
4. **The dotted path:** where the white will go, drawn on the cloth before the strike.
5. **Play a filmed shot:** the position is handed to the player; afterwards he sees whether he
   potted it and how far his white finished from the film's. This serves the 36 and the nine.
6. **Solo frame:** a frame alone under the rules, with retake, undo and redo.
7. The 36 shots join the calibration suite as fixtures held to the film.

### Non-goals
- The broadcast picture, its sound or commentary inside the game.
- The edit's arena, branding, shot names or quiz wording. We write our own words.
- Their gliding cameras. The shot cycle's cameras stay as KaiC set them (8.5).
- Scores, best results or saved progress (M5's ground). Nothing here is saved.
- The routines of 12.2. They will live in this menu; none is built now.
- Other real breaks. The data is shaped so another is a new file.
- A red-dotted training cue ball.

### Anti-goals
- A replayed shot that misses its pot or hits a ball the film's did not. A wrong replay of a
  famous break is worse than none.
- Changing the table's physics values to make this break fit. The nine filmed shots and
  C1-C14 hold the table; this break is fitted on it as it is.
- Any copyrighted footage, or a frame of it, in the repo, a build, a log or CI.
- The solo frame changing how a match is judged. The 284 rulebook scenarios and every
  two-player test pass untouched.

## 3. Constraints

- **Footage.** `local/reference/films/osullivan_1997/broadcast.mp4` (World Snooker Tour's
  upload: 1920x1080, 25 frames a second, 6 min 4 s; an upscale of the 1997 broadcast) and
  `reference_edit.mp4` (the edit KaiC sent). `local/` is gitignored. Only numbers measured from
  them are committed.
- **What the broadcast shows.** One overhead camera above the black end for nearly the whole
  break, reframed slightly now and then, with about a dozen cutaways of 2 to 4 s. A ball is 27
  to 38 pixels wide, so a centre is good to about 1 cm. A shot whose travel falls in a cutaway
  has its start, its finish and whatever is seen between.
- **1997 cloth.** It was slower than the modern cloths our table is fitted to. The fit absorbs
  that in pace, so a shot's pace bar may read a little softer than it was struck, and cushion
  times will sit further from the film than the nine modern shots do. Places matter here, not
  times.
- **Scattered balls.** When the white goes into the reds, no simulator puts every red where it
  lay in 1997. So each shot starts from its own filmed position, with a cut between shots, as
  in the edit.
- **The rules engine is two-player** (`ofs/rules/`: `MatchConfig`, `FrameState` with `striker`,
  two scores, `pending` choices after a foul). `OfsMatch` can report a frame but not put one
  back.
- **The project's rules** (CLAUDE.md): `core/` stays plain C++; GDScript typed; every new event
  in `core/data/log_schema.json`; no test or agent run shows a window; build files change only
  in the contracts commit.

## 4. Approaches

**How much of the break** (KaiC chose):
1. *Watch and play (chosen).* The break plays through and each shot can be played. The play
   part costs little once the 36 fixtures exist.
2. *Watch only.* Loses the reason to come back to it.
3. *Labels only.* The strip and dots on what we have, no real break. Not what he asked for.

**How a replay moves** (Claude's call): each shot is *simulated from a fitted strike*, as the
nine are, not animated from the measured track. One physics for watching and playing, exact
and repeatable, and the fixtures test the table. Animating the track would follow the film
more closely where the table cannot, at the cost of a second way for balls to move.

**Where it lives** (KaiC's idea, Claude's arrangement): a Practice menu, rather than a fifth
Home button (the row is built for four) or the break hidden inside Watch a 147 or Pro shots
(it is the main new thing).

**How the solo frame is judged** (Claude's call): a *solo setting in the rules engine*, off by
default, under which the stroke always stays with the one player. The alternatives were to
fake it in the game by treating both seats as the person (two scores, a re-spotted black
against yourself, choices after your own foul) or to judge nothing in the engine and count
points in GDScript (a second referee to keep right). One referee, told there is one player, is
the smallest honest version.

## 5. Home and the Practice menu

```
 HOME        Play     Practice     Free table     Settings

 PRACTICE    Pro shots          Shots measured from broadcasts. Try each.
             O'Sullivan's 147   The 1997 maximum. Watch it, play it.
             Watch a 147        The computer clears the table.
             Solo frame         The rules, no opponent, rewind.
                                                              ‹ Back
```

- Watch a 147 leaves Home; Practice takes its place.
- Practice is its own screen: four rows, each a name and one line, and Back.
- The free table's menu loses its Practice entry (Rack, Empty table, Edit balls, Settings,
  Home remain). The nine shots are reached from Pro shots.
- Leaving any of the four returns to the Practice menu, not Home.

## 6. Filmed shots: one screen for the break and for Pro shots

### 6.1 The screen

```
 (o)  12 · Black                      PACE ▬▬▬▬▭▭▭        Break 49
  •   Low · a touch of left           ❙◀   ❚❚   ▶❙   Your shot    ‹ Back
 ───────────────────────────────────────────────────────────────────
          our table, our balls, the white's path in dots
```

- **The strip** (top): the shot's number and ball; a cue ball with a dot at the tip's place;
  the tip in words; a pace bar. In the break, the break so far.
- **Controls:** back one shot, pause or resume, forward one shot, Your shot, Back. The steps
  carry skip signs, so Back's is the only chevron. A step with no shot to go to (back at the
  first; at the last, Next and Your shot's forward) stays in place, dimmed, so nothing moves from
  shot to shot. Forward from the last watched shot goes to the summary.
- The view button of Watch a 147 (cue, from above, walk round) is here too.

### 6.2 Watching (O'Sullivan's 147)
It opens watching, at shot 1. For each shot: the balls stand in the filmed position, the
camera is behind the white, the strip shows the shot, the dots show the white's path and the
potted ball's line to its pocket. The cue stands, feathers and strikes as the opponent's does
now, and the shot plays under the shot cycle's usual cameras. A moment after the balls stop it
cuts to the next shot. After the last black, a summary: 147, the player and the event, Back
and Again.

While watching, the spin ball and power bar at the bottom are hidden: the strip says it.
Paused, the shot in hand finishes and the next does not start.

### 6.3 Your shot
Tapping **Your shot** (at any time; a shot in motion is abandoned) sets that shot up for the
player:
- the aim is on the pot's line (the aim the side allowance turns into the filmed one, as
  Practice gives it now); spin and power are the player's own;
- the dots are gone; a thin ring on the cloth marks where the film's white stopped;
- the strip shows the shot and a one-line hint of what the white should do; the tip dot, the
  tip words and the pace are hidden until Show me;
- the full controls are live, with his guide setting.

After his shot a result line: **Potted · 34 cm from his white** (**Potted · on his white**
under half a centimetre), **Missed**, or **In-off**
whenever the white goes in (a pot counts only if the filmed ball goes in and the white stays on
the table). Then:
- **Again:** the position back, his cue as he left it;
- **Show me:** the filmed strike plays with the strip and the dots, as when watching;
- **Next:** the next shot, still his to play;
- **Watch** (the break only): back to watching from this shot.

### 6.4 Pro shots
The nine filmed shots in a list (their titles as now). Choosing one opens the same screen in
Your shot, with back and forward stepping through the nine. There is no watching and no break
count. Their fixtures gain the film's stopping place for the white, which the measurements
already hold, so the ring and the distance work for them too.

### 6.5 Watch a 147
Unchanged but for where it starts and what it shows: each of the computer's strokes gets the
strip (stroke number, ball, tip, pace) and the dotted path before the strike. The strip
replaces the dimmed spin ball and power bar there.

### 6.6 Words on the strip
The tip is read from the strike's tip offset as a fraction of the miscue limit:
- height: high, mid-high, centre, mid-low, low;
- side: left, a touch of left, centre, a touch of right, right.

The strip starts the line with a capital, as it does every line ("Low · a touch of left").

Pace is the power bar's own scale (`PullControl.power_for_speed`), so the bar on the strip is
where the player's power bar would stand. The band edges are the builder's; the same strike
must always read the same.

## 7. The break's data

### 7.1 Measuring (new work in `tools/film/`)
Each shot is measured from the broadcast as the nine were (`docs/calibration/targets.md`, "The
filmed shots"): the picture mapped to the table per framing, checked where the white touches a
cushion; the layout before the strike; the white's track frame by frame, with its speed before
the first ball and its speed and heading just after; each cushion's place and time; the pot
and its pocket; any later ball met; where the white stops; where disturbed balls end. With 36
shots from one camera a tracking script is worth writing; every shot it measures is checked by
an agent looking at the measured points drawn over the frames.

The edit names each shot's tip height, side and pace. Those are read from
`reference_edit.mp4` and recorded with the measurement as `named`: a hint, as the reel's
captions were for the nine, never a measurement.

The measurements are committed as `docs/calibration/films/osullivan_1997/shot_<nn>.json`, in
the existing films' shape, with the broadcast times each came from and a `confidence` note.
Rolling legs give the 1997 cloth's pace, and the measured cue-ball speeds against the fitted
ones give how much softer our table plays the break; both are recorded as findings, neither
is applied.

A ball measured where the shot could not be played (a path blocked by 1 cm) may be moved
within its stated measuring error; the fixture's note says which and by how much.

### 7.2 Fitting
`tools/film/fitshot.py` grows what a break needs: the pot is required, the white's stopping
place is scored, and a shot can be fitted from start and finish alone when the camera cut
away. Table values are never fitted here.

What decides the strike, in order: the film (the white's line after contact fixes the tip's
height; a cushion's rebound fixes side; the stopping place fixes pace); then, where the film
does not decide (side on a shot with no cushion, pace against screw), the edit's `named`
values; with neither, the least side and least spin that fits. Where the film contradicts the
edit the film wins, and the fixture's note says so.

Each fitted shot, on the committed table:
1. pots the filmed ball in the filmed pocket;
2. touches no ball the film's white did not, and every ball it did (balls lying against a
   struck ball count as that ball, as now);
3. takes the white to the same cushions in the same order;
4. stops the white within 15 cm of the film's.

Points 1 and 2 are required of every shot. Points 3 and 4 are the standard, with the nine
shots' 10 cm as the target; a shot that cannot meet them is still in the break, marked `loose`
in its fixture with what is off and by how much. No shot is cut: the break is always 36 shots
and 147 points. The ship report lists the loose shots for KaiC. Only if a shot cannot meet
point 1 or 2 is he asked before shipping. Times are recorded and may steer the fit, but are
not held (1997 cloth).

### 7.3 Files
- `core/tests/fixtures/positions/os97_<nn>.json`: one per shot, in the existing fixture shape
  (`name`, `note`, `cue_ball`, `start`, `strike`, `measured`), `measured` gaining the white's
  stopping place, the pocket and `loose` where it applies. The nine existing film fixtures
  gain the stopping place too.
- `core/data/breaks/osullivan_1997.json`: the break. Title, player, event and year, and the 36
  shots in order: `position`, `ball`, `hint`. `scripts/sync_data.py` copies it to the game.
- A calibration test holds every `os97_*` fixture: points 1 and 2 always, 3 and 4 unless
  `loose`, and a loose shot to its own recorded stop so it cannot drift unseen.
- `core/data/practice.json` stays the list of the nine.

Hints are our own sentences, written from what the film shows the white doing ("Screw back off
the side cushion for the next red"). No wording is taken from the edit.

## 8. Solo frame

A frame played alone. The referee is the match's; only what an opponent would have done is
left out.

- **Start:** a choice of **Full rack** (he breaks off) or **Open table** (one of the fifty
  tables of `core/data/exhibitions.json`, at random, the white where it lies).
- **Judged as in a match:** the ball on and the colour sequence, nomination, every foul the
  game can see with its call on the referee line, colours re-spotted, ball in hand in the D
  after an in-off, the touching ball, the push stroke. The guides go red on a ball that may
  not be played, and the next-ball pick works, as in a match.
- **A miss or a foul** (KaiC: play on, not the frame ending there): the referee calls it, the
  break goes back to 0, and he plays on from where the balls lie as a new visit. Penalty
  points go to nobody.
- **Left out:** the opponent's choices after a foul (play again, put back, free ball), foul
  and a miss with replace and its warnings, the re-spotted black, the stalemate re-rack,
  claims and concessions.
- **Rewind:** retake, undo and redo as on the free table, across the whole frame. They put
  back the balls and the referee's state together: score, break, ball on.
- **On screen:** the scoreboard in a one-player form (points, break, highest break, ball on,
  points remaining), the referee line, the pause menu with Restart and Quit.
- **End:** the final black potted. A summary: points, highest break, pots of attempts,
  strokes; Again and Back. Nothing is saved.

In the engine this is a solo setting, off by default, under which the striker never changes
and nothing is left pending after a foul. `OfsMatch` gains a way to save the frame before each
stroke and put a saved one back. How the solo frame differs from the rulebook is written in
`docs/rules/README.md`; its tests are the project's own, since no rulebook clause covers it.

## 9. Building blocks already there

- **Practice** (`game/scripts/free_table/practice.gd`, `practice_strip.gd`, `main.gd`
  `start_practice`, `show_practice`): loads a fixture, sets the aim, plays the filmed strike
  with `strike_mode` `demo`. The list is built in `FreeTableBar`.
- **The opponent's cue show** (`opponent_show.gd`): stand, two feathers, backswing, strike,
  1.29 s. It needs only a strike, but `main._on_opponent_ready` and `_play_opponent` refuse
  outside a match.
- **Watch a 147** (`main._watch_147`, `MatchController` exhibition, `exhibition_summary.gd`,
  `watch_button.gd`): the summary card and the three views.
- **Prediction** (`Physics.predict` returning an `OfsShotRecord`: `path(ball, max_step_s)`,
  `events()`, `final_balls`): the dotted path is the cue ball's `path` for the exact strike.
- **Guides** (`guides.gd`): solid ribbons 2.5 mm wide just above the cloth. Nothing dotted yet.
- **Shot cycle** (`shot_cycle.gd`): a practice shot forces the full-table view (reason
  `practice`). Filmed shots use the cycle's ordinary choice instead, watched or played.
- **Home** (`home_screen.gd`): four buttons made by `_add`; `test_screens.gd` checks them.
- **The free table's history** (`free_table.gd`): retake, undo and redo of ball positions.
- **The match** (`MatchController`, `OfsMatch`, the scoreboard's exhibition form, the referee
  line, the nomination ring, the cue-ball placer): what the solo frame reuses.

## 10. Decisions

### KaiC's
- Watch and play.
- Our cue ball as it is.
- Both videos live in the repo folder, ignored by git.
- Practice replaces Watch a 147 on Home and holds the practice things.
- A rules mode with the free table's rewind; after a miss or foul in it, play on.
- The design approved, 2026-12-03.

### Claude's calls (his to overturn when he reads this or plays it)
- The four rows and their names: Pro shots, O'Sullivan's 147, Watch a 147, Solo frame.
- Free table stays on Home.
- Watching and playing the break share one screen, which Pro shots uses too.
- The ring at the film's stopping place, and the distance in the result line.
- Our cameras, not gliding ones.
- The strip replaces the dimmed spin ball and power bar while watching, here and in Watch a
  147.
- The potted ball's line is dotted too.
- Replays are simulated from fitted strikes, not animated from the track.
- The edit's spin and pace labels steer the fit where the film leaves it open.
- No shot is ever cut from the break; a shot off the standard is kept, marked and reported.
- Our own hints; no quiz question before a shot.
- The break is fitted to the table, never the table to the break; times are not held.
- Solo frame: the two starts, what is left out, the ending at the final black.

## 11. Logging

New events, each in `core/data/log_schema.json` with the fields a single occurrence needs:
- the Practice menu opened and which row was chosen;
- a set of filmed shots opened and left (which set, at which shot, why);
- each filmed shot shown (number, position name, watched or shown on request);
- each attempt by the player (number, potted, the distance from the film's stop, the stroke's
  `shot_id` so it replays);
- each control used (back, forward, pause, your shot, watch);
- a shot that could not be loaded or whose strike the simulator refused (which, and why);
- a solo frame started (rack or which open table), each rewind (kind, from which stroke to
  which) and its end.

Strokes log as every stroke does, with `strike_mode` `demo` for a filmed strike. A solo
frame's session log carries what `ofs_sim_cli referee` needs to judge it again: the solo
setting, and each rewind in order.

## 12. Testing

- **Core:** the calibration test over all `os97_*` fixtures (7.3); the break file's shape; its
  points add to 147 and its balls go red, colour, red, colour, then the six in order. Solo:
  unit tests of each difference in section 8, and the whole rulebook suite unchanged with the
  setting off.
- **Game (headless):** Home's four entries and the Practice menu's four rows, each opening its
  thing and returning to the menu; the break loads 36 shots; the watch sequence steps, pauses
  and ends at the summary; Your shot, Again, Show me, Next and Watch each do what 6.3 says;
  the result line for a pot, a miss and an in-off; the strip's words for known strikes; the
  dotted path's points lie on the predicted path; Pro shots steps through the nine; Watch a
  147 keeps working with the strip; a solo frame from each start, a foul, an in-off, a
  nomination, retake, undo and redo restoring score and ball on, and the end at the black.
- **Harness** (`docs/harness.md`): commands to open the menu and each row, step the break,
  take a shot as the player, play and rewind a solo frame, and dump state, so an agent can
  drive all of it and screenshot each state. `ofs_sim_cli referee` passes on a solo session's
  log.
- **Screens:** Home, the Practice menu, watching, paused, Your shot, the result line, the
  break's summary, Pro shots, the solo frame's start choice, play and summary, at the phone's
  resolution with safe areas, on Windows (Mobile renderer).
- **The replay itself:** an agent watches all 36 through the harness beside the broadcast and
  reports any shot that looks different from the film.

## 13. Left to the builder

The mode and class structure in `main.gd`; the layout and type of the menu and the strip, and
the band edges for the words; dot size and spacing; the ring's size; the pause between shots;
the names of the new log events and harness commands; how the tracker finds balls and how the
fit weighs its terms; the shape of the solo setting and of the frame save and restore; how
many agents measure in parallel. All of it is planned and run through the project's
`running-a-milestone` skill: one plan KaiC approves, then agents build, check, fix and ship to
his phone through the Mac.

## 14. For KaiC's play, once built

1. Watch the whole break once. Does any shot look unlike the film?
2. Do the strip's words match what you see the white do?
3. Are the dots readable on the phone, and do they get in the way?
4. Take ten of his shots yourself. Is the ring and the distance the right feedback?
5. Is the Practice menu where you expect each thing, and are the four names right?
6. Play a solo frame from an open table: a foul, an in-off, a few rewinds. Does the referee
   say what you expect, and does rewinding put the score back?
