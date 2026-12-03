#!/usr/bin/env python3
"""Drives the whole Practice menu in the debug game and checks its session log both ways.

    python tools/play_practice.py [--seed S] [--slow] [--resolution WxH] [--out DIR] [--timeout SECONDS]
                                  [--sim-cli EXE] [--keep-log] [--godot EXE] [--show]

Starts the game through tools/harness_client.py with its user folder moved under --out (default
build/play-practice), so the run's settings and logs are its own, and through the harness
(docs/harness.md):

- opens the Practice menu and each of its rows;
- Pro shots: steps through the nine, plays one as the player with the film's own strike, and has
  it shown (Show me);
- O'Sullivan's 147: watches every shot to the summary and takes three as the player. While the
  break's file has no shots the row is off: the tool says so and carries on;
- Watch a 147: watches the computer's first strokes;
- Solo frame: from an open table (--seed draws it) a red, a named colour, a foul that is retaken,
  undone and redone, an in-off with the cue ball placed after it, the pause menu, and on to the
  final black and the summary. It has no simulator of its own: a stroke is tried in the game and
  retaken when it did not do what was wanted, so the log holds many more rewinds than a player's.

A picture of each screen is saved on the way. Then the session log is read: it must fit the schema
(tools/check_logs.py) with no app.error or rules.invalid, and `ofs_sim_cli referee` (--sim-cli,
else $OFS_SIM_CLI, else the build's) must judge every rules.decision in it again with no
difference, the solo frame's and its rewinds included. --keep-log copies the log to --out.

A filmed shot's playback and the 147's are skipped as a tap on the table skips them; --slow lets
them play out. The solo frame's strokes are never watched: there are hundreds.

Prints what it did. Exit code 0 only when every part passed; 1 when any failed; 2 for bad
arguments, or when the game or ofs_sim_cli could not be run.

On Windows it runs itself on the hidden desktop (scripts/background.py), so the game's window
never shows on the screen; --show keeps it there. The Debug extension must be built first
(python scripts/run_debug.py builds it).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Iterator, Sequence, TextIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

import check_logs  # noqa: E402
import play_match  # noqa: E402
from harness_client import Harness, HarnessError  # noqa: E402

DEFAULT_OUT = ROOT / "build" / "play-practice"
# Set for the copy of this script that runs on the hidden desktop.
HIDDEN = "OFS_PLAY_PRACTICE_HIDDEN"
EXIT_OK, EXIT_FAILED, EXIT_UNUSABLE = 0, 1, 2
ROWS = ("pro_shots", "break", "watch_147", "solo")
POSITIONS = ROOT / "core" / "tests" / "fixtures" / "positions"
PRO_SHOTS = ROOT / "core" / "data" / "practice.json"
# The break as the game reads it (scripts/sync_data.py copies core/data there).
BREAK = ROOT / "game" / "data" / "breaks" / "osullivan_1997.json"
TABLE_SHAPE = ROOT / "core" / "data" / "table_shape.json"
STRIKE_KEYS = ("aim_rad", "tip_x", "tip_y", "elevation_rad", "speed_m_s")
# The pro shot played as the player: one whose fixture has the film's stopping place, so the result
# line says how near the white stopped.
PLAYED_PRO_SHOT = "film_trump_screw_left"
WATCHED_STROKES = 3
# Canvas units, on the cloth clear of every control: where a tap skips a stroke's playback.
TAP_AT = (760.0, 470.0)
BALL_RADIUS = 0.02625
# Inside the D and clear of the baulk colours' spots: where the in-hand cue ball is tried.
D_PLACES = ((-1.2, 0.1), (-1.2, -0.1), (-1.15, 0.2), (-1.15, -0.2), (-1.3, 0.0))
VALUES = {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}
POT_SPEEDS = (2.0, 1.2, 3.2)
# A cut throws the object ball off the pocket's line: each pot is also tried this far (radians) to
# either side of its aim.
POT_OFFSETS = (0.0, 0.004, -0.004, 0.009, -0.009)
# Strokes tried at one position before the cue ball is simply moved on.
TRIES_A_POSITION = 120
# Reds tried for the one a colour can be potted after.
REDS_TRIED = 8
# Judged strokes, tries included, before the frame is given up.
MOST_STROKES = 4000
SESSION_LOG = "session.jsonl"


class Stopped(Exception):
    """A part cannot go on; what it found is the message."""


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="play_practice.py", description=__doc__.split("\n\n")[0])
    parser.add_argument("--seed", type=int, default=147, help="the solo frame's seed, which draws its open table (default 147)")
    parser.add_argument("--slow", action="store_true", help="let the filmed shots and the 147's strokes play out")
    parser.add_argument("--resolution", default="1912x880", help="window size, WxH")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="where the run's user folder, pictures and log go")
    parser.add_argument("--timeout", type=float, default=1800.0, help="seconds the whole run may take")
    parser.add_argument("--sim-cli", type=Path, help="ofs_sim_cli (default: $OFS_SIM_CLI, else the build's)")
    parser.add_argument("--keep-log", action="store_true", help=f"copy the session log to --out as {SESSION_LOG}")
    parser.add_argument("--godot", help="the Godot editor executable (default: $OFS_GODOT or the pinned one)")
    parser.add_argument("--show", action="store_true", help="leave the game's window on the screen")
    args = parser.parse_args(argv)
    if args.seed < 0:
        parser.error(f"--seed {args.seed}: want 0 or more")
    if not re.fullmatch(r"\d+x\d+", args.resolution):
        parser.error(f"--resolution {args.resolution}: want WxH, e.g. 1912x880")
    if not args.timeout > 0:
        parser.error(f"--timeout {args.timeout}: want more than 0 seconds")
    return args


def find_sim_cli(given: Path | None, environ: dict[str, str] | None = None, root: Path = ROOT) -> Path | None:
    """--sim-cli, else $OFS_SIM_CLI, else the build's ofs_sim_cli (Debug, then Release); None when
    there is none."""
    if given is not None:
        return given if given.is_file() else None
    found = play_match.find_sim_cli(environ, root)
    if found is not None or (os.environ if environ is None else environ).get("OFS_SIM_CLI"):
        return found
    name = "ofs_sim_cli.exe" if sys.platform == "win32" else "ofs_sim_cli"
    release = root / "build" / "windows" / "tools" / "sim_cli" / "Release" / name
    return release if release.is_file() else None


def fixture_strike(position: str, positions: Path = POSITIONS) -> dict:
    """The strike a position's fixture carries: the film's, as fitted."""
    try:
        fixture = json.loads((positions / f"{position}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Stopped(f"the fixture of {position} can't be read: {error}") from error
    strike = fixture.get("strike") if isinstance(fixture, dict) else None
    if not isinstance(strike, dict) or any(not isinstance(strike.get(key), (int, float)) for key in STRIKE_KEYS):
        raise Stopped(f"the fixture of {position} has no whole strike")
    return {key: float(strike[key]) for key in STRIKE_KEYS}


def listed_shots(path: Path) -> list[dict]:
    """The shots a break's or the pro shots' file lists; [] when it can't be read."""
    try:
        shots = json.loads(path.read_text(encoding="utf-8")).get("shots")
    except (OSError, ValueError, AttributeError):
        return []
    return [shot for shot in shots if isinstance(shot, dict)] if isinstance(shots, list) else []


def pockets(path: Path = TABLE_SHAPE) -> list[tuple[str, float, float]]:
    shape = json.loads(path.read_text(encoding="utf-8"))
    return [(str(p["name"]), float(p["drop_centre"][0]), float(p["drop_centre"][1])) for p in shape["pockets"]]


def strike(aim: float, speed: float) -> dict:
    return {"aim_rad": aim, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": speed}


def _clear(a: tuple[float, float], b: tuple[float, float], others: list[tuple[float, float]], gap: float) -> bool:
    """Whether no ball of `others` lies within `gap` of the way from a to b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    for x, y in others:
        t = 0.0 if length2 == 0.0 else max(0.0, min(1.0, ((x - a[0]) * dx + (y - a[1]) * dy) / length2))
        if math.hypot(x - (a[0] + t * dx), y - (a[1] + t * dy)) < gap:
            return False
    return True


def pot_candidates(frame: dict, holes: list[tuple[str, float, float]], cue: tuple[float, float] | None = None) -> list[dict]:
    """Pots to try at the balls on, the plainest first: {aim_rad, nominated, ball, pocket, cut_deg}.
    Each is the cue ball sent at the place a ball's width behind the ball on the pocket's line.
    `cue` is where the in-hand cue ball would stand; otherwise it is where the frame has it."""
    balls = frame["balls"]
    cue_place = int(frame["cue_ball"])
    if cue is None:
        cue = (float(balls[cue_place]["x"]), float(balls[cue_place]["y"]))
    on = frame.get("on", {})
    targets: list[tuple[int, str]] = []
    if on.get("kind") == "any_colour":
        named = frame.get("view", {}).get("nominations", [])
        targets = [(place, ball["ball"]) for place, ball in enumerate(balls) if ball["ball"] in named]
    else:
        targets = [(int(place), "") for place in frame.get("view", {}).get("on_places", [])]
    found = []
    for place, nominated in targets:
        at = (float(balls[place]["x"]), float(balls[place]["y"]))
        others = [(float(b["x"]), float(b["y"])) for i, b in enumerate(balls) if i not in (place, cue_place)]
        for name, px, py in holes:
            to_pocket = math.hypot(px - at[0], py - at[1])
            if to_pocket < 1e-6:
                continue
            ghost = (at[0] - (px - at[0]) / to_pocket * 2.0 * BALL_RADIUS, at[1] - (py - at[1]) / to_pocket * 2.0 * BALL_RADIUS)
            to_ghost = math.hypot(ghost[0] - cue[0], ghost[1] - cue[1])
            if to_ghost < 1e-6:
                continue
            aim = math.atan2(ghost[1] - cue[1], ghost[0] - cue[0])
            cut = abs(math.degrees(math.atan2(math.sin(aim - math.atan2(py - at[1], px - at[0])),
                                              math.cos(aim - math.atan2(py - at[1], px - at[0])))))
            if cut > 80.0:
                continue
            blocked = not _clear(cue, ghost, others, 2.0 * BALL_RADIUS) or not _clear(at, (px, py), others, 1.8 * BALL_RADIUS)
            found.append({"aim_rad": aim, "nominated": nominated, "ball": balls[place]["ball"], "pocket": name,
                          "cut_deg": cut, "hard": cut + 12.0 * to_ghost + 25.0 * to_pocket + (200.0 if blocked else 0.0)})
    return sorted(found, key=lambda entry: entry["hard"])


def score(frame: dict) -> int:
    return int(frame["scores"][0])


def fouls(frame: dict) -> int:
    return int(frame["stats"][0]["fouls"])


def same_frame(a: dict, b: dict) -> list[str]:
    """What differs between two frame views of what a rewind must put back; [] when nothing does."""
    differences = []
    for key in ("scores", "break_points", "on", "strokes", "cue_in_hand", "cue_ball", "balls"):
        if a.get(key) != b.get(key):
            differences.append(f"{key}: {json.dumps(a.get(key))[:120]} against {json.dumps(b.get(key))[:120]}")
    return differences


def read_log(path: Path) -> dict:
    """What a session log says of the run: each event's count, the solo.started, solo.rewind and
    solo.ended lines, the rules.decision count of each match, every app.error and rules.invalid,
    and the lines that are not JSON."""
    seen = {"lines": 0, "events": {}, "solo_started": [], "solo_rewinds": [], "solo_ended": [], "decisions": {},
            "errors": [], "not_json": 0}
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if not line.strip():
                continue
            seen["lines"] += 1
            try:
                event = json.loads(line)
            except ValueError:
                event = None
            if not isinstance(event, dict):
                seen["not_json"] += 1
                continue
            name = event.get("event")
            data = event.get("data") if isinstance(event.get("data"), dict) else {}
            seen["events"][name] = seen["events"].get(name, 0) + 1
            if name == "app.error":
                seen["errors"].append(f"{event.get('level', '?')} {data.get('kind', '?')}: {data.get('message', '')}")
            elif name == "rules.invalid":
                seen["errors"].append(f"{event.get('level', '?')} rules.invalid {data.get('what', '?')}: {data.get('detail', '')}")
            elif name == "solo.started":
                seen["solo_started"].append(data)
            elif name == "solo.rewind":
                seen["solo_rewinds"].append(data)
            elif name == "solo.ended":
                seen["solo_ended"].append(data)
            elif name == "rules.decision":
                match_id = str(data.get("match_id", ""))
                seen["decisions"][match_id] = seen["decisions"].get(match_id, 0) + 1
    return seen


class Run:
    """One run's report: what was done, what failed, the pictures taken and the clock."""

    def __init__(self, args: argparse.Namespace, out: TextIO, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.args = args
        self.out = out
        self.clock = clock
        self.sleep = sleep
        self.deadline = clock() + args.timeout
        self.failures: list[str] = []
        self.pictures: list[str] = []
        self.part = ""
        # The solo frame as the tool played it, for the log's check.
        self.solo = {"match_id": "", "rewinds": 0, "strokes": 0, "ended": False}

    def say(self, text: str) -> None:
        print(text, file=self.out, flush=True)

    def fail(self, text: str) -> None:
        self.failures.append(f"{self.part}: {text}" if self.part else text)
        self.say(f"  FAILED: {text}")

    def check(self, condition: bool, text: str) -> bool:
        if not condition:
            self.fail(text)
        return bool(condition)

    def left(self) -> float:
        left = self.deadline - self.clock()
        if left <= 0:
            raise Stopped(f"the run's {self.args.timeout:.0f} s are up")
        return left

    def picture(self, game, name: str) -> None:
        """Saved in the game's user folder by a relative path, so no folder of the user's reaches the
        log; run() moves it to --out."""
        game.call("screenshot", path=f"{name}.png")
        self.pictures.append(f"{name}.png")


def tap(game) -> None:
    """A tap on the table, which skips the playback of a shot in motion."""
    game.call("input", events=[{"type": "touch", "pressed": True, "x": TAP_AT[0], "y": TAP_AT[1]},
                                {"type": "touch", "pressed": False, "x": TAP_AT[0], "y": TAP_AT[1]}])


def settle(game, run: Run) -> None:
    """Waits for the shot in motion, skipped as a tap skips it unless --slow."""
    if not run.args.slow:
        tap(game)
    game.call("wait_idle", timeout_s=min(run.left(), 120.0))


def until(game, run: Run, read: Callable[[], dict], done: Callable[[dict], bool], what: str, seconds: float = 60.0,
          skip: bool = False) -> dict:
    """Polls read() until done(state); with skip, a shot in motion is tapped on. Stopped at the timeout."""
    deadline = run.clock() + min(seconds, run.left())
    while True:
        state = read()
        if done(state):
            return state
        if run.clock() > deadline:
            raise Stopped(f"still waiting for {what} after {seconds:.0f} s")
        if skip and not run.args.slow and state.get("playing"):
            tap(game)
        run.sleep(0.05)


def open_menu(game, run: Run) -> None:
    run.part = "the menu"
    opened = game.call("open_practice")
    rows = opened.get("rows", {})
    run.check(opened.get("screen") == "practice", f"open_practice shows \"{opened.get('screen')}\", not the menu")
    run.check(sorted(rows) == sorted(ROWS), f"the menu's rows are {sorted(rows)}, not {sorted(ROWS)}")
    for row in ROWS:
        said = rows.get(row, {})
        run.say(f"  {said.get('name')}: {said.get('line')}" + ("" if said.get("enabled") else " (off)"))
    for row in ("pro_shots", "watch_147", "solo"):
        run.check(bool(rows.get(row, {}).get("enabled")), f"the row {row} can't be chosen: {rows.get(row)}")
    run.picture(game, "practice_menu")


def pro_shots(game, run: Run) -> None:
    run.part = "Pro shots"
    listed = listed_shots(PRO_SHOTS)
    opened = game.call("practice_row", row="pro_shots")
    run.check(opened["screen"] == "pro_shots", f"the row opens \"{opened['screen']}\", not the list")
    run.picture(game, "pro_shots_list")
    state = game.call("practice_row", row="pro_shots", shot=0)["film"]
    stepped = []
    for number, shot in enumerate(listed, 1):
        if number > 1:
            state = game.call("film_press", control="forward")
        stepped.append(state["position"])
        run.check(state["n"] == number and state["of"] == len(listed) and state["position"] == shot["position"]
                  and state["mode"] == "yours", f"shot {number} is {state['n']} of {state['of']}, {state['position']} "
                  f"({state['mode']}), not {shot['position']} as the player's")
    run.say(f"  stepped through {len(stepped)} shots: {', '.join(stepped)}")
    run.check(len(listed) == 9, f"core/data/practice.json lists {len(listed)} shots, not nine")

    at = next((i for i, shot in enumerate(listed) if shot["position"] == PLAYED_PRO_SHOT), 0)
    state = game.call("practice_row", row="pro_shots", shot=at)["film"]
    position = state["position"]
    game.call("film_shot", **fixture_strike(position))
    settle(game, run)
    state = game.call("film_state")
    run.say(f"  played {position} with the film's strike: {state['result']}")
    run.check(str(state["result"]).startswith("Potted"), f"the film's own strike at {position} gave \"{state['result']}\"")
    run.check(state["strip"].get("line") == state["result"], "the strip does not show the result line")
    run.picture(game, "pro_shot_result")
    shown = game.call("film_press", control="show_me")
    run.check(shown["mode"] == "show_me", f"Show me left the mode \"{shown['mode']}\"")
    until(game, run, lambda: game.call("film_state"), lambda s: s["playing"], "the filmed strike", 20.0)
    shown = game.call("film_state")
    run.check(shown["strip"].get("tip_dot") is True and shown["dots"] > 0,
              f"Show me shows no tip ({shown['strip'].get('tip_dot')}) or no dots ({shown['dots']})")
    settle(game, run)
    run.say(f"  Show me: \"{shown['strip'].get('line')}\", {shown['dots']} dots")
    closed = game.call("film_press", control="close")
    run.check(closed["open"] is False, "the strip's Back left the filmed shots open")


def filmed_break(game, run: Run) -> None:
    run.part = "O'Sullivan's 147"
    listed = listed_shots(BREAK)
    row = game.call("open_practice")["rows"]["break"]
    if not row["enabled"]:
        run.say(f"  the row is off (\"{row['line']}\"): {BREAK.relative_to(ROOT).as_posix()} has {len(listed)} shots, "
                "so there is no break to watch yet")
        run.check(not listed, f"the row is off though the break's file lists {len(listed)} shots")
        return
    state = game.call("practice_row", row="break")["film"]
    shots = int(state["of"])
    run.check(state["mode"] == "watching" and state["n"] == 1, f"the break opens {state['mode']} at shot {state['n']}")
    run.check(shots == len(listed), f"the game has {shots} shots and the break's file {len(listed)}")
    run.picture(game, "break_watching")
    seen: list[int] = []

    def watched(now: dict) -> bool:
        if now["n"] and now["n"] not in seen and not now["summary"]:
            seen.append(now["n"])
            run.check(now["mode"] == "watching", f"shot {now['n']} is {now['mode']}, not watched")
        return bool(now["summary"])

    state = until(game, run, lambda: game.call("film_state"), watched, "the break's summary", run.left(), skip=True)
    run.say(f"  watched shots {seen[0] if seen else '?'} to {seen[-1] if seen else '?'} of {shots} to the summary: "
            f"{' · '.join(state['summary'])}")
    run.check(seen == list(range(1, shots + 1)), f"watched {seen}, not every shot from 1 to {shots} in order")
    run.picture(game, "break_summary")

    state = game.call("film_press", control="again")
    state = game.call("film_press", control="your_shot")
    taken = []
    for number in sorted({1, (shots + 1) // 2, shots}):
        while state["n"] < number:
            state = game.call("film_press", control="forward" if "forward" in state["controls"] else "next")
        run.check(state["mode"] == "yours" and state["phase"] == "ready", f"shot {number} is {state['mode']} {state['phase']}")
        game.call("film_shot", **fixture_strike(state["position"]))
        settle(game, run)
        state = game.call("film_state")
        taken.append(f"{number} ({state['position']}): {state['result']}")
        run.check(str(state["result"]).startswith("Potted"), f"the film's own strike at shot {number} gave \"{state['result']}\"")
    run.say("  took as the player: " + "; ".join(taken))
    run.picture(game, "break_your_shot")
    state = game.call("film_press", control="watch")
    run.check(state["mode"] == "watching", f"Watch left the mode \"{state['mode']}\"")
    game.call("film_press", control="close")


def watch_147(game, run: Run) -> None:
    run.part = "Watch a 147"
    opened = game.call("practice_row", row="watch_147")
    run.check(opened["screen"] == "match", f"the row opens \"{opened['screen']}\"")
    strips = []
    for stroke in range(1, WATCHED_STROKES + 1):
        lined = until(game, run, lambda: game.call("film_state"), lambda s: s["dots"] > 0 and not s["playing"],
                      f"the 147's stroke {stroke}", 60.0)
        strips.append(f"{lined['strip'].get('title')} ({lined['strip'].get('line')})")
        if stroke == 1:
            run.picture(game, "watch_147")
        until(game, run, lambda: game.call("film_state"), lambda s: s["playing"], "its strike", 30.0)
        until(game, run, lambda: game.call("film_state"), lambda s: not s["playing"], "the balls to stop", 120.0, skip=True)
    state = game.call("match_state")
    run.say(f"  watched {len(strips)} strokes: {'; '.join(strips)}; break {state['frame'].get('break_points')}")
    run.check(state["exhibition"] is True and int(state["frame"].get("strokes", 0)) >= WATCHED_STROKES,
              f"after {WATCHED_STROKES} strokes the frame has {state['frame'].get('strokes')}")
    left = game.call("open_practice")
    run.check(left["screen"] == "practice", f"leaving it shows \"{left['screen']}\", not the menu")


class Solo:
    """The solo frame's player: tries strokes in the game and retakes the ones it does not want."""

    def __init__(self, game, run: Run):
        self.game = game
        self.run = run
        self.holes = pockets()
        self.moved_on = 0

    def state(self) -> dict:
        return self.game.call("solo_state")

    def play(self, shot: dict, nominated: str = "", cue: tuple[float, float] | None = None) -> dict:
        """One stroke, judged; the state after it."""
        args = dict(shot)
        if nominated:
            args["nominated"] = nominated
        if cue is not None:
            args["cue"] = list(cue)
        self.game.call("solo_shot", **args)
        self.run.solo["strokes"] += 1
        if self.run.solo["strokes"] > MOST_STROKES:
            raise Stopped(f"{MOST_STROKES} strokes were judged and the frame is not over")
        return self.state()

    def rewind(self, kind: str) -> dict:
        state = self.game.call("solo_rewind", kind=kind)
        self.run.solo["rewinds"] += 1
        return state

    def each(self, state: dict, shots: list[tuple[dict, str, tuple[float, float] | None]],
             wanted: Callable[[dict, dict], bool]) -> Iterator[dict]:
        """Plays each of `shots` (strike, nominated, cue place) from `state`, retaking those
        `wanted(before, after)` turns down, and gives the state after each it takes; asked for the
        next, it retakes that one too. Run out, the table is as it was. A stroke that ends the frame
        can't be retaken: its state is given and is the last."""
        before = state["frame"]
        for shot, nominated, cue in shots:
            self.run.left()
            try:
                after = self.play(shot, nominated, cue)
            except HarnessError as error:
                # A place or a stroke the game refuses is one more that did not serve.
                if "refused" not in str(error):
                    raise
                continue
            if wanted(before, after["frame"]) or after["ended"]:
                yield after
                if after["ended"]:
                    return
            self.rewind("retake")

    def find(self, state: dict, shots: list[tuple[dict, str, tuple[float, float] | None]],
             wanted: Callable[[dict, dict], bool]) -> dict | None:
        """The state after the first of `shots` that each() takes; None, the table as it was, when
        none is."""
        return next(self.each(state, shots, wanted), None)

    def places(self, frame: dict) -> list[tuple[float, float] | None]:
        """Where the cue ball is played from: where it lies, or in hand the places of the D that no
        ball is near (one the engine refused would be an error in the log)."""
        if not frame["cue_in_hand"]:
            return [None]
        others = [(float(b["x"]), float(b["y"])) for i, b in enumerate(frame["balls"]) if i != int(frame["cue_ball"])]
        return [place for place in D_PLACES
                if all(math.hypot(place[0] - x, place[1] - y) > 2.5 * BALL_RADIUS for x, y in others)]

    def pots(self, state: dict) -> Iterator[dict]:
        """The strokes that score, from where the balls lie or, in hand, from a place in the D: the
        plainest pots first, each at its own aim before any is tried to either side of it."""
        frame = state["frame"]
        shots = []
        for cue in self.places(frame):
            for entry in pot_candidates(frame, self.holes, cue):
                shots.append((entry["hard"], entry, cue))
        shots.sort(key=lambda item: item[0])
        tries = []
        for offset in POT_OFFSETS:
            for speed in POT_SPEEDS:
                for _hard, entry, cue in shots[:12]:
                    tries.append((strike(entry["aim_rad"] + offset, speed), entry["nominated"], cue))
        return self.each(state, tries[:TRIES_A_POSITION],
                         lambda before, after: score(after) > score(before) and fouls(after) == fouls(before))

    def pot(self, state: dict) -> dict | None:
        return next(self.pots(state), None)

    def move_on(self, state: dict) -> dict:
        """No pot was found: the cue ball is sent at a ball on, a different way each time, and the
        frame goes on from wherever that leaves it."""
        frame = state["frame"]
        self.moved_on += 1
        places = self.places(frame)
        if not places:
            raise Stopped("no place in the D is clear of the balls")
        cue = places[self.moved_on % len(places)]
        entries = pot_candidates(frame, self.holes, cue)
        nominated = ""
        if entries:
            entry = entries[self.moved_on % len(entries)]
            aim, nominated = entry["aim_rad"], entry["nominated"]
        else:
            aim = math.tau * (self.moved_on % 16) / 16.0 - math.pi
            named = frame.get("view", {}).get("nominations", [])
            nominated = named[0] if named and frame["on"].get("kind") == "any_colour" else ""
        speed = (1.0, 1.8, 2.6, 3.4)[self.moved_on % 4]
        try:
            return self.play(strike(aim, speed), nominated, cue)
        except HarnessError as error:
            raise Stopped(f"no stroke could be played to move on: {error}") from error


def solo_frame(game, run: Run) -> None:
    run.part = "Solo frame"
    opened = game.call("practice_row", row="solo")
    run.check(opened["screen"] == "solo_setup", f"the row opens \"{opened['screen']}\", not the start choice")
    run.picture(game, "solo_start_choice")
    state = game.call("start_solo", start="open", seed=run.args.seed, fast=True)
    run.solo["match_id"] = state["match_id"]
    run.say(f"  frame {state['match_id']} from the open table \"{state['table']}\" (seed {run.args.seed})")
    run.check(state["screen"] == "match" and state["waiting"] == "shot" and state["scoreboard"].get("name") == "Solo",
              f"the frame starts on \"{state['screen']}\" waiting \"{state['waiting']}\", scoreboard {state['scoreboard']}")
    run.check(state["buttons"] == {"retake": False, "undo": False, "redo": False}, f"rewind buttons at the start: {state['buttons']}")
    player = Solo(game, run)

    # A red, and one a colour can be potted after.
    red = colour = None
    reds = 0
    for red in player.pots(state):
        reds += 1
        colour = player.pot(red)
        if colour is not None or reds == REDS_TRIED:
            break
    if red is None:
        raise Stopped("no red could be potted from the open table")
    if colour is None:
        raise Stopped(f"{reds} reds were potted and no colour could be potted after any")
    run.check(score(red["frame"]) == 1 and red["frame"]["break_points"] == 1 and red["frame"]["on"].get("kind") == "any_colour",
              f"after a red: {red['scoreboard']}")
    run.say(f"  a red: {red['scoreboard']}")
    points = score(colour["frame"])
    potted = {v: k for k, v in VALUES.items()}.get(points - 1, "?")
    run.check(colour["frame"]["break_points"] == points and colour["frame"]["on"].get("kind") == "red"
              and any(ball["ball"] == potted for ball in colour["frame"]["balls"]),
              f"after the {potted}: break {colour['frame']['break_points']}, on {colour['frame']['on']}, re-spotted or not")
    run.say(f"  the {potted}, named and re-spotted: {colour['scoreboard']}")
    run.picture(game, "solo_in_play")

    # A foul: the cue ball touched and nothing reached.
    soft = [(strike(math.tau * i / 24.0 - math.pi, 0.15), "", None) for i in range(24)]
    foul = player.find(colour, soft, lambda before, after: fouls(after) == fouls(before) + 1 and not after["cue_in_hand"])
    if foul is None:
        raise Stopped("no stroke that reaches nothing was found for the foul")
    run.check(str(foul["referee"]).startswith("FOUL") and score(foul["frame"]) == points and foul["frame"]["break_points"] == 0,
              f"after the foul the referee says \"{foul['referee']}\", scoreboard {foul['scoreboard']}")
    run.say(f"  a foul: \"{foul['referee']}\", {foul['scoreboard']}")
    run.picture(game, "solo_foul")

    back = player.rewind("retake")
    run.check(not same_frame(back["frame"], colour["frame"]), "retake did not put the frame back: "
              + "; ".join(same_frame(back["frame"], colour["frame"])))
    run.check(back["referee"] == "" and back["buttons"] == {"retake": True, "undo": True, "redo": True},
              f"after the retake: referee \"{back['referee']}\", buttons {back['buttons']}")
    back = player.rewind("undo")
    run.check(not same_frame(back["frame"], red["frame"]), "undo did not put back the frame before the colour: "
              + "; ".join(same_frame(back["frame"], red["frame"])))
    run.picture(game, "solo_rewound")
    again = player.rewind("redo")
    run.check(not same_frame(again["frame"], colour["frame"]), "redo did not bring the colour back: "
              + "; ".join(same_frame(again["frame"], colour["frame"])))
    again = player.rewind("redo")
    run.check(not same_frame(again["frame"], foul["frame"]) and again["buttons"]["redo"] is False,
              "the second redo did not bring the foul back: " + "; ".join(same_frame(again["frame"], foul["frame"])))
    run.say("  retake, undo, redo and redo: score, break, ball on and balls came back each time")

    # An in-off: the cue ball straight into a pocket.
    cue = again["frame"]["balls"][again["frame"]["cue_ball"]]
    direct = []
    for _name, px, py in player.holes:
        for offset in (0.0, 0.01, -0.01, 0.02, -0.02):
            direct.append((strike(math.atan2(py - cue["y"], px - cue["x"]) + offset, 3.0), "", None))
    in_off = player.find(again, direct, lambda before, after: after["cue_in_hand"] and fouls(after) == fouls(before) + 1)
    if in_off is None:
        raise Stopped("no in-off was found")
    run.check(str(in_off["referee"]).startswith("FOUL") and in_off["placing"] is True and in_off["placer"] is True
              and score(in_off["frame"]) == points, f"after the in-off: \"{in_off['referee']}\", placing {in_off['placing']}, "
              f"placer {in_off['placer']}, scoreboard {in_off['scoreboard']}")
    run.say(f"  an in-off: \"{in_off['referee']}\", the cue ball in hand")
    run.picture(game, "solo_cue_in_hand")

    paused = game.call("match_pause", on=True)
    run.check(paused["on"] is True, "the pause menu did not open")
    run.picture(game, "solo_pause")
    game.call("match_pause", on=False)

    # On to the final black, the cue ball placed in the D for the first stroke.
    state = in_off
    placed = False
    pots = 0
    while not state["ended"]:
        was_in_hand = state["frame"]["cue_in_hand"]
        after = player.pot(state)
        if after is None:
            after = player.move_on(state)
        else:
            pots += 1
        if was_in_hand and not placed:
            placed = True
            run.check(not after["placing"], "the cue ball is still to be placed after the stroke from the D")
            run.say("  the cue ball placed in the D and played from there")
        state = after
    run.solo["ended"] = True
    frame = state["frame"]
    run.check(state["ended"] == "black" and frame.get("end_reason") == "black", f"the frame ended \"{state['ended']}\"")
    left_on = [ball["ball"] for ball in frame["balls"] if ball["ball"] != "cue"]
    run.check(state["screen"] == "solo_summary" and state["shown_summary"].get("points") == state["summary"].get("points"),
              f"the summary shows {state['shown_summary']} for {state['summary']} on \"{state['screen']}\"")
    waiting = game.call("match_wait", timeout_s=10)["waiting"]
    run.check(waiting == "solo_summary", f"match_wait at the end says \"{waiting}\"")
    run.say(("  the final black potted: " if not left_on else f"  the frame ended at the final black, {left_on} still on the table: ")
            + f"{state['summary']}; {pots} more pots found, the cue ball moved on {player.moved_on} times, "
            f"{run.solo['strokes']} strokes judged and {run.solo['rewinds']} rewinds in all")
    run.picture(game, "solo_summary")
    left = game.call("match_continue")
    run.check(left["screen"] == "practice", f"the summary's Back shows \"{left['screen']}\", not the menu")


PARTS: tuple[Callable, ...] = (open_menu, pro_shots, filmed_break, watch_147, solo_frame)


def play(game, run: Run) -> None:
    """Every part in turn; a part that can't go on is a failure and the next starts from the menu."""
    for part in PARTS:
        try:
            part(game, run)
        except (HarnessError, Stopped) as error:
            run.fail(str(error))
        if run.deadline - run.clock() <= 0:
            run.part = ""
            run.fail(f"the run's {run.args.timeout:.0f} s are up")
            break
    run.part = ""


def check_log(log: Path, run: Run, sim_cli: Path, referee: Callable[[Path, Path], tuple[int, str]]) -> bool:
    """The session log both ways; False when the referee could not be run."""
    run.part = "the log"
    seen = read_log(log)
    run.say(f"log {log}: {seen['lines']} lines, {sum(seen['decisions'].values())} strokes judged, "
            f"{len(seen['solo_rewinds'])} rewinds")
    if seen["errors"]:
        run.fail(f"{len(seen['errors'])} app.error or rules.invalid lines:\n    " + "\n    ".join(seen["errors"][:20]))
    run.check(seen["not_json"] == 0, f"{seen['not_json']} lines are not JSON")
    _, off_schema = check_logs.check_file(log, check_logs.load_schema())
    if off_schema:
        run.fail(f"{len(off_schema)} lines do not fit the schema (tools/check_logs.py):\n    "
                 + "\n    ".join(f"line {number}: {reason}" for number, reason in off_schema[:10]))
    for event in ("practice.opened", "film.opened", "film.attempt", "solo.started", "solo.rewind", "solo.ended"):
        run.check(seen["events"].get(event, 0) > 0, f"no {event} line")
    solo_id = run.solo["match_id"]
    if solo_id:
        rewinds = [line for line in seen["solo_rewinds"] if line.get("match_id") == solo_id]
        run.check(len(rewinds) == run.solo["rewinds"], f"{len(rewinds)} solo.rewind lines for {run.solo['rewinds']} rewinds made")
        run.check(seen["decisions"].get(solo_id, 0) == run.solo["strokes"],
                  f"{seen['decisions'].get(solo_id, 0)} rules.decision lines for the {run.solo['strokes']} strokes played")
        ended = [line for line in seen["solo_ended"] if line.get("match_id") == solo_id]
        if run.solo["ended"]:
            run.check(len(ended) == 1 and ended[0].get("why") == "black", f"solo.ended for the frame: {ended}")
    try:
        verdict, output = referee(sim_cli, log)
    except (OSError, subprocess.TimeoutExpired) as error:
        run.say(f"{sim_cli} referee could not be run: {error}")
        return False
    run.say(f"referee ({sim_cli.name} referee): exit {verdict}")
    for line in output.strip().splitlines()[-15:]:
        run.say("  " + line)
    run.check(verdict == 0, f"the referee does not agree with the game's decisions (exit {verdict})")
    run.part = ""
    return True


def run(args: argparse.Namespace, make_game: Callable[..., object] = Harness,
        referee: Callable[[Path, Path], tuple[int, str]] = play_match.run_referee,
        user_dir_for: Callable[[Path], tuple[dict[str, str], Path]] = play_match.isolated_user_dir,
        out: TextIO = sys.stdout) -> int:
    report = Run(args, out)
    sim_cli = find_sim_cli(args.sim_cli)
    if sim_cli is None:
        report.say("no ofs_sim_cli to judge the log again: build it (python scripts/run_debug.py), set OFS_SIM_CLI or "
                   "give --sim-cli")
        return EXIT_UNUSABLE
    folder = args.out.resolve()
    env, user_dir = user_dir_for(folder / "user")
    # Each run reads only its own session.
    shutil.rmtree(user_dir / "logs", ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    os.environ.update(env)

    game = make_game(resolution=args.resolution, extra_args=["--no-link"], godot=args.godot)
    try:
        game.start()
    except HarnessError as error:
        report.say(f"the game did not start: {error}")
        return EXIT_UNUSABLE
    try:
        play(game, report)
    finally:
        code = game.stop()
    for name in report.pictures:
        if (user_dir / name).is_file():
            shutil.move(str(user_dir / name), str(folder / name))
    if code not in (0, None):
        report.fail(f"the game exited with code {code}; its last output:\n{game.tail()}")

    log = play_match.newest_session_log(user_dir / "logs")
    if log is None:
        report.say(f"the game wrote no session log under {user_dir / 'logs'}")
        for failure in report.failures:
            report.say("FAILED: " + failure)
        return EXIT_FAILED
    if args.keep_log:
        shutil.copyfile(log, folder / SESSION_LOG)
        report.say(f"session log kept as {folder / SESSION_LOG}")
    if not check_log(log, report, sim_cli, referee):
        return EXIT_UNUSABLE
    for failure in report.failures:
        report.say("FAILED: " + failure)
    if not report.failures:
        report.say(f"ok: every row of the Practice menu was driven, the log is clean and the referee agrees; "
                   f"{len(report.pictures)} pictures in {folder}")
    return EXIT_FAILED if report.failures else EXIT_OK


def hidden(argv: Sequence[str]) -> int:
    """This script again, on the hidden desktop, where the game's window never shows."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import background
    os.environ[HIDDEN] = "1"
    return background.run([sys.executable, str(Path(__file__).resolve()), *argv], str(ROOT))


def main(argv: Sequence[str]) -> int:
    args = parse_args(argv)
    if sys.platform == "win32" and not args.show and os.environ.get(HIDDEN) != "1":
        return hidden(list(argv))
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
