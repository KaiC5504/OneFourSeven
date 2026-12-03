import contextlib
import io
import json
import math
import os
import pathlib
import tempfile
import unittest
from unittest import mock

import play_practice
from harness_client import HarnessError


def line(event, data, level="info"):
    return json.dumps({"ts": 1.0, "session": "s", "build": "dev", "platform": "windows", "subsystem": "x",
                       "level": level, "event": event, "data": data})


def practice_log(solo_id="s-m2", strokes=4, rewinds=2, why="black", errors=()):
    """A session log of the menu driven: a 147's strokes, then a solo frame's with its rewinds."""
    lines = [line("practice.opened", {}), line("film.opened", {}), line("film.attempt", {})]
    lines += [line("rules.decision", {"match_id": "s-m1"})] * 3
    lines.append(line("solo.started", {"match_id": solo_id}))
    lines += [line("rules.decision", {"match_id": solo_id})] * strokes
    lines += [line("solo.rewind", {"match_id": solo_id, "kind": "retake"})] * rewinds
    if why:
        lines.append(line("solo.ended", {"match_id": solo_id, "why": why}))
    for message in errors:
        lines.append(line("app.error", {"kind": "message", "message": message}, "warn"))
    return "\n".join(lines) + "\n"


def frame(balls, on, cue_in_hand=False, nominations=()):
    """A frame view of `balls` ((name, x, y), the cue ball first)."""
    places = [i for i, ball in enumerate(balls) if on.get("kind") != "any_colour" and ball[0] == on.get("ball", "red")]
    return {"balls": [{"ball": name, "index": 0, "x": x, "y": y} for name, x, y in balls], "cue_ball": 0,
            "cue_in_hand": cue_in_hand, "on": on, "view": {"on_places": places, "nominations": list(nominations)}}


class ArgumentTests(unittest.TestCase):
    def test_defaults(self):
        args = play_practice.parse_args([])
        self.assertEqual((args.seed, args.slow, args.keep_log, args.show, args.sim_cli), (147, False, False, False, None))
        self.assertEqual((args.resolution, args.out), ("1912x880", play_practice.DEFAULT_OUT))

    def test_everything_can_be_set(self):
        args = play_practice.parse_args(["--seed", "9", "--slow", "--resolution", "956x440", "--out", "x", "--timeout", "30",
                                         "--sim-cli", "cli.exe", "--keep-log", "--godot", "g.exe", "--show"])
        self.assertEqual((args.seed, args.slow, args.keep_log, args.show), (9, True, True, True))
        self.assertEqual((args.resolution, args.out, args.timeout, args.sim_cli, args.godot),
                         ("956x440", pathlib.Path("x"), 30.0, pathlib.Path("cli.exe"), "g.exe"))

    def test_bad_arguments_exit_2(self):
        for bad in (["--seed", "-1"], ["--resolution", "big"], ["--timeout", "0"], ["--frobnicate"]):
            with self.subTest(bad=bad), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    play_practice.parse_args(bad)
                self.assertEqual(raised.exception.code, 2)

    def test_main_hides_itself_on_windows_unless_shown(self):
        with mock.patch.object(play_practice, "hidden", return_value=7) as hidden, \
                mock.patch.object(play_practice, "run", return_value=3) as run, \
                mock.patch.object(play_practice.sys, "platform", "win32"), \
                mock.patch.dict(os.environ, clear=False):
            os.environ.pop(play_practice.HIDDEN, None)
            self.assertEqual(play_practice.main(["--seed", "5"]), 7)
            hidden.assert_called_once_with(["--seed", "5"])
            run.assert_not_called()
            self.assertEqual(play_practice.main(["--show"]), 3)
            os.environ[play_practice.HIDDEN] = "1"
            self.assertEqual(play_practice.main([]), 3)


class FileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name)

    def test_the_simulator_given_comes_before_the_environments_and_the_builds(self):
        given = self.dir / "given_cli"
        named = self.dir / "named_cli"
        given.write_text("")
        named.write_text("")
        environ = {"OFS_SIM_CLI": str(named)}
        self.assertEqual(play_practice.find_sim_cli(given, environ, self.dir), given)
        self.assertIsNone(play_practice.find_sim_cli(self.dir / "gone", environ, self.dir), "one given and missing is not replaced")
        self.assertEqual(play_practice.find_sim_cli(None, environ, self.dir), named)
        self.assertIsNone(play_practice.find_sim_cli(None, {"OFS_SIM_CLI": str(named) + ".gone"}, self.dir))
        self.assertIsNone(play_practice.find_sim_cli(None, {}, self.dir))
        name = "ofs_sim_cli.exe" if os.name == "nt" else "ofs_sim_cli"
        release = self.dir / "build" / "windows" / "tools" / "sim_cli" / "Release" / name
        release.parent.mkdir(parents=True)
        release.write_text("")
        self.assertEqual(play_practice.find_sim_cli(None, {}, self.dir), release)

    def test_a_fixtures_strike_is_read_whole_or_not_at_all(self):
        strike = {"aim_rad": 0.5, "tip_x": 0.1, "tip_y": -0.2, "elevation_rad": 0.0, "speed_m_s": 3}
        (self.dir / "a.json").write_text(json.dumps({"strike": dict(strike, note="x")}), encoding="utf-8")
        (self.dir / "b.json").write_text(json.dumps({"strike": {"aim_rad": 0.5}}), encoding="utf-8")
        self.assertEqual(play_practice.fixture_strike("a", self.dir), {key: float(value) for key, value in strike.items()})
        for missing in ("b", "c"):
            with self.assertRaises(play_practice.Stopped):
                play_practice.fixture_strike(missing, self.dir)

    def test_the_shots_a_file_lists(self):
        (self.dir / "full.json").write_text(json.dumps({"shots": [{"position": "a"}, "odd", {"position": "b"}]}), encoding="utf-8")
        (self.dir / "empty.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
        (self.dir / "broken.json").write_text("[", encoding="utf-8")
        self.assertEqual(play_practice.listed_shots(self.dir / "full.json"), [{"position": "a"}, {"position": "b"}])
        for name in ("empty.json", "broken.json", "gone.json"):
            self.assertEqual(play_practice.listed_shots(self.dir / name), [])

    def test_the_real_files_are_where_the_tool_looks(self):
        self.assertEqual(len(play_practice.pockets()), 6)
        shots = play_practice.listed_shots(play_practice.PRO_SHOTS)
        self.assertIn(play_practice.PLAYED_PRO_SHOT, [shot["position"] for shot in shots])
        for shot in shots:
            play_practice.fixture_strike(shot["position"])


class StrokeTests(unittest.TestCase):
    HOLES = [("far", 1.8, 0.0)]

    def test_a_straight_pot_is_aimed_through_the_ball(self):
        found = play_practice.pot_candidates(frame([("cue", 0.0, 0.0), ("red", 1.0, 0.0)], {"kind": "red"}), self.HOLES)
        self.assertEqual(len(found), 1)
        self.assertAlmostEqual(found[0]["aim_rad"], 0.0)
        self.assertAlmostEqual(found[0]["cut_deg"], 0.0)
        self.assertEqual((found[0]["ball"], found[0]["pocket"], found[0]["nominated"]), ("red", "far", ""))

    def test_a_cut_is_aimed_a_balls_width_behind_the_ball(self):
        found = play_practice.pot_candidates(frame([("cue", 0.0, 0.3), ("red", 1.0, 0.0)], {"kind": "red"}), self.HOLES)
        ghost_x = 1.0 - 2.0 * play_practice.BALL_RADIUS
        self.assertAlmostEqual(found[0]["aim_rad"], math.atan2(-0.3, ghost_x))
        self.assertGreater(found[0]["cut_deg"], 10.0)

    def test_a_ball_from_behind_is_no_pot(self):
        self.assertEqual(play_practice.pot_candidates(frame([("cue", 1.5, 0.0), ("red", 1.0, 0.0)], {"kind": "red"}), self.HOLES), [])

    def test_a_free_choice_names_its_colour_and_an_open_pot_comes_first(self):
        balls = [("cue", 0.0, 0.0), ("blue", 1.0, 0.0), ("pink", 0.5, 0.5), ("red", 1.4, 0.0), ("black", 1.0, -0.6)]
        found = play_practice.pot_candidates(frame(balls, {"kind": "any_colour"}, nominations=("blue", "pink")), self.HOLES)
        self.assertEqual([entry["nominated"] for entry in found], ["pink", "blue"], "the red stands in the blue's way")

    def test_in_hand_it_is_aimed_from_the_place_given(self):
        view = frame([("cue", 0.0, 0.0), ("red", 1.0, 0.0)], {"kind": "red"}, cue_in_hand=True)
        found = play_practice.pot_candidates(view, self.HOLES, (-1.2, 0.0))
        self.assertAlmostEqual(found[0]["aim_rad"], 0.0)
        self.assertGreater(found[0]["hard"], play_practice.pot_candidates(view, self.HOLES)[0]["hard"])

    def test_two_frames_are_told_apart_by_what_a_rewind_puts_back(self):
        a = {"scores": [3, 0], "break_points": 3, "on": {"kind": "red"}, "strokes": 2, "cue_in_hand": False, "cue_ball": 0,
             "balls": [{"ball": "cue", "x": 0.0, "y": 0.0}], "stats": [{"pots": 2}]}
        self.assertEqual(play_practice.same_frame(a, dict(a, stats=[{"pots": 9}])), [])
        differences = play_practice.same_frame(a, dict(a, scores=[4, 0], balls=[]))
        self.assertEqual([said.split(":")[0] for said in differences], ["scores", "balls"])


class LogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log = pathlib.Path(self.tmp.name) / "session.jsonl"
        self.cli = pathlib.Path(self.tmp.name) / "ofs_sim_cli"
        self.said = io.StringIO()
        self.run = play_practice.Run(play_practice.parse_args([]), self.said)
        self.run.solo = {"match_id": "s-m2", "rewinds": 2, "strokes": 4, "ended": True}

    def check(self, text, verdict=(0, "re-judged 7 decisions: 0 differences\n"), off_schema=()):
        self.log.write_text(text, encoding="utf-8")
        # The logs written here are a session's bones, not whole schema lines.
        with mock.patch.object(play_practice.check_logs, "check_file", return_value=(0, list(off_schema))):
            return play_practice.check_log(self.log, self.run, self.cli, lambda cli, log: verdict)

    def test_a_log_is_read_by_event_and_by_match(self):
        self.log.write_text(practice_log(errors=("it broke",)) + "not json\n", encoding="utf-8")
        seen = play_practice.read_log(self.log)
        self.assertEqual(seen["decisions"], {"s-m1": 3, "s-m2": 4})
        self.assertEqual((len(seen["solo_rewinds"]), seen["solo_ended"][0]["why"], seen["not_json"]), (2, "black", 1))
        self.assertEqual(seen["errors"], ["warn message: it broke"])

    def test_a_clean_log_the_referee_agrees_with_passes(self):
        self.assertTrue(self.check(practice_log()))
        self.assertEqual(self.run.failures, [], self.said.getvalue())
        self.assertIn("7 strokes judged, 2 rewinds", self.said.getvalue())
        self.assertIn("0 differences", self.said.getvalue())

    def test_what_the_log_must_hold(self):
        for text, verdict, off_schema, words in (
                (practice_log(errors=("it broke",)), (0, ""), (), "1 app.error or rules.invalid lines"),
                (practice_log(rewinds=1), (0, ""), (), "1 solo.rewind lines for 2 rewinds made"),
                (practice_log(strokes=5), (0, ""), (), "5 rules.decision lines for the 4 strokes played"),
                (practice_log(why="quit"), (0, ""), (), "solo.ended for the frame"),
                (practice_log(why=""), (0, ""), (), "no solo.ended line"),
                (practice_log(), (1, "line 9: points 4, the log says 7\n"), (), "does not agree"),
                (practice_log(), (0, ""), [(12, "unknown event 'solo.frobnicated'")], "line 12: unknown event")):
            with self.subTest(words=words):
                self.run.failures.clear()
                self.assertTrue(self.check(text, verdict, off_schema))
                self.assertTrue(any(words in failure for failure in self.run.failures), self.run.failures)

    def test_a_referee_that_cannot_be_run_is_not_a_verdict(self):
        def referee(cli, log):
            raise OSError("no such file")
        self.log.write_text(practice_log(), encoding="utf-8")
        with mock.patch.object(play_practice.check_logs, "check_file", return_value=(0, [])):
            self.assertFalse(play_practice.check_log(self.log, self.run, self.cli, referee))


class RowOffGame:
    """A game whose break row is off and whose every other command fails."""

    def __init__(self, enabled=False):
        self.enabled = enabled
        self.calls = []

    def call(self, cmd, **args):
        self.calls.append(cmd)
        if cmd == "open_practice":
            return {"screen": "practice", "rows": {"break": {"name": "O'Sullivan's 147", "line": "Coming soon.", "enabled": self.enabled}}}
        raise HarnessError(f"{cmd}: the game has gone")


class PartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name)
        self.said = io.StringIO()
        self.run = play_practice.Run(play_practice.parse_args([]), self.said)

    def test_a_break_with_no_shots_is_said_and_passed_over(self):
        empty = self.dir / "break.json"
        empty.write_text(json.dumps({"shots": []}), encoding="utf-8")
        game = RowOffGame()
        with mock.patch.object(play_practice, "BREAK", empty), mock.patch.object(play_practice, "ROOT", self.dir):
            play_practice.filmed_break(game, self.run)
        self.assertEqual((self.run.failures, game.calls), ([], ["open_practice"]))
        self.assertIn("has 0 shots, so there is no break to watch yet", self.said.getvalue())

    def test_a_row_off_over_a_break_with_shots_fails(self):
        full = self.dir / "break.json"
        full.write_text(json.dumps({"shots": [{"position": "a"}]}), encoding="utf-8")
        with mock.patch.object(play_practice, "BREAK", full), mock.patch.object(play_practice, "ROOT", self.dir):
            play_practice.filmed_break(RowOffGame(), self.run)
        self.assertIn("the row is off though the break's file lists 1 shots", self.run.failures[0])

    def test_a_part_that_cannot_go_on_fails_and_the_next_is_still_played(self):
        played = []

        def broken(game, run):
            run.part = "first"
            raise HarnessError("the row did not open")

        def fine(game, run):
            played.append("second")

        with mock.patch.object(play_practice, "PARTS", (broken, fine)):
            play_practice.play(RowOffGame(), self.run)
        self.assertEqual((self.run.failures, played), (["first: the row did not open"], ["second"]))

    def test_without_the_simulator_nothing_is_started(self):
        made = []
        args = play_practice.parse_args(["--sim-cli", str(self.dir / "gone"), "--out", str(self.dir / "out")])
        code = play_practice.run(args, make_game=lambda **kwargs: made.append(kwargs), out=self.said)
        self.assertEqual((code, made), (play_practice.EXIT_UNUSABLE, []))
        self.assertIn("--sim-cli", self.said.getvalue())


if __name__ == "__main__":
    unittest.main()
