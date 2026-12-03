"""tools/film's break fitting: a break shot's scoring on made-up simulator records, the edit's bands,
the ball-moving search, the fixture writer's shape and the nine filmed fixtures' stops. The film tools
need numpy and scipy, which the gate's Python lacks:

    uv run --with numpy --with scipy python -m unittest discover -s tools -p test_film_fit.py

The one test that simulates finds ofs_sim_cli as test_sim_cli.py does and skips without it."""
import copy
import importlib.util
import json
import math
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILMS = ROOT / "docs" / "calibration" / "films"
FIXTURES = ROOT / "core" / "tests" / "fixtures" / "positions"
HAVE_NUMPY = all(importlib.util.find_spec(m) is not None for m in ("numpy", "scipy"))
if HAVE_NUMPY:
    sys.path.insert(0, str(ROOT / "tools" / "film"))
    import fitshot
    import write_break
    import write_fixtures


def find_cli():
    """OFS_SIM_CLI, else the Debug build's ofs_sim_cli, else the Release physics build's."""
    named = os.environ.get("OFS_SIM_CLI")
    if named:
        return pathlib.Path(named)
    name = "ofs_sim_cli.exe" if sys.platform == "win32" else "ofs_sim_cli"
    for path in (ROOT / "build" / "windows" / "tools" / "sim_cli" / "Debug" / name,
                 ROOT / "build" / "windows-physics" / "tools" / "sim_cli" / "Release" / name):
        if path.is_file():
            return path
    return None


CLI = find_cli()

# A made-up break shot: the cue ball pots the red at (0, 0.5) in the left middle pocket, leaves it at
# 30 degrees, takes the top cushion, cannons the red at (1.2, -0.3) and stops at (0.9, -0.1). The red
# at (0.05, 0.12) lies across its way to the first red.
CONTACT = [0.0, 0.5 - 2 * 0.02625]
SHOT = {
    "n": 7, "seen": "all",
    "named": {"n": 7, "ball": "red", "height": "centre", "side": "centre", "pace": 0.5},
    "balls": [{"ball": "cue", "r": [0.0, -0.3]}, {"ball": "red", "r": [0.0, 0.5]}, {"ball": "red", "r": [1.2, -0.3]},
              {"ball": "red", "r": [0.05, 0.12]}],
    "object_ball": {"ball": "red", "r": [0.0, 0.5], "potted": True, "pocket": [0.0, 0.93], "pocket_name": "left middle"},
    "events": [{"kind": "ball", "t": 0.4, "r": CONTACT, "with": "red"},
               {"kind": "cushion", "t": 2.4, "r": [1.758, 0.3], "with": "top"},
               {"kind": "ball", "t": 3.4, "r": [1.2, -0.2475], "with": "red"},
               {"kind": "stop", "t": 5.0, "r": [0.9, -0.1]}],
    "cue_speed_before": {"speed": 2.0, "err": 0.2},
    "after_contact": {"speed": 1.0, "heading_deg": 30.0},
    "moved": [{"ball": "red", "from": [1.2, -0.3], "to": [1.1, -0.35]}],
}


ROLL = 0.009 * 9.81  # roll_friction times gravity, as core/data/table_params.json has them


def seg(t0, r, v=(0.0, 0.0), motion="rolling"):
    return {"t0": t0, "start": {"ball": "cue", "index": 0, "motion": motion if any(v) else "stationary", "pocket": -1,
                                "r": list(r), "v": list(v), "w": [0.0, 0.0, 0.0]}}


def record(cue=None, events=None, end=(0.9, -0.1), cue_pocket=-1, object_pocket=2, object_end=(0.0, 0.94),
           layout=None):
    """A simulator record of the shot above as ofs_sim_cli writes one, with whatever is changed."""
    heading = math.radians(30.0)
    # struck so as to reach the first red, rolling, at the film's 2.0 m/s
    cue = cue or [seg(0.0, (0.0, -0.3), (0.0, 2.0 + ROLL * 0.4)), seg(0.4, CONTACT, (math.cos(heading), math.sin(heading))),
                  seg(2.4, (1.758, 0.3), (-0.3, -0.5)), seg(3.4, (1.2, -0.2475), (-0.2, 0.1)), seg(4.5, end)]
    events = events if events is not None else [
        {"kind": "strike", "a": 0, "b": -1, "t": 0.0}, {"kind": "ball_ball", "a": 0, "b": 1, "t": 0.4},
        {"kind": "pocket", "a": 1, "b": -1, "t": 0.9}, {"kind": "ball_line", "a": 0, "b": -1, "t": 2.4},
        {"kind": "ball_ball", "a": 0, "b": 2, "t": 3.4}]
    layout = layout or SHOT["balls"]
    balls = [{"r": list(end), "pocket": cue_pocket}, {"r": list(object_end), "pocket": object_pocket},
             {"r": [1.1, -0.35], "pocket": -1}] + [{"r": b["r"], "pocket": -1} for b in layout[3:]]
    still = [[seg(0.0, b["r"])] for b in layout[1:]]
    return {"t_end": 6.0, "aim": 1.5, "events": events, "segments": [cue] + still, "final": {"balls": balls}}


def in_order(events):
    return sorted(events, key=lambda e: e["t"])


def made_shot(**changes):
    d = copy.deepcopy(SHOT)
    d.update(changes)
    return fitshot.Shot(None, tag="test", data=d)


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy (run with uv, see the module's docstring)")
class BreakScoring(unittest.TestCase):
    def setUp(self):
        self.shot = made_shot()
        self.speed = 6.5 * 0.5 ** 1.5

    def score(self, rec, x=None, shot=None):
        return (shot or self.shot).score_break(rec, x or (self.speed, 0.0, 0.0))

    def test_reading(self):
        s = self.shot
        self.assertTrue(s.break_shot)
        self.assertEqual((s.object, s.cannon_i, s.pack, s.pocket_name), (1, 2, {2}, "middle_left"))
        self.assertEqual(s.stop, ([0.9, -0.1], 5.0))
        self.assertEqual((s.cue_speed_before, s.after_heading, s.error_m), (2.0, 30.0, 0.015))
        self.assertEqual([c[0] for c in s.film_cushions], ["top"])
        self.assertEqual(s.touchable, {1, 2})
        self.assertFalse(fitshot.Shot(FILMS / "shot_5.json").break_shot)

    def test_refuses_a_break_shot_without_what_the_fit_needs(self):
        for changes in ({"seen": "most of it"}, {"object_ball": dict(SHOT["object_ball"], potted=False)},
                        {"events": SHOT["events"][:3]}):
            with self.assertRaises(ValueError, msg=str(changes)):
                made_shot(**changes)

    def test_the_film_reproduced_meets_everything(self):
        loss, info = self.score(record())
        self.assertTrue(info["ok"], info["required"])
        self.assertAlmostEqual(loss, 0.0, places=9)
        judged = self.shot.judge(info)
        self.assertTrue(judged["cushions_ok"])
        self.assertIsNone(judged["loose"])

    def test_each_required_point(self):
        stray = record(events=record()["events"][:1] + [{"kind": "ball_ball", "a": 0, "b": 3, "t": 0.2}]
                       + record()["events"][1:])
        no_cannon = record(events=record()["events"][:4])
        first_wrong = record(events=[{"kind": "ball_ball", "a": 0, "b": 2, "t": 0.4}] + record()["events"][2:])
        cases = {"stays on the table": record(object_pocket=-1, object_end=(0.0, 0.8)),
                 "goes in middle_right": record(object_pocket=3, object_end=(0.0, -0.94)),
                 "the cue ball goes in": record(cue_pocket=4),
                 "touches red (ball 3)": stray,
                 "passes": no_cannon,
                 "first ball is red (ball 2)": first_wrong}
        for words, rec in cases.items():
            loss, info = self.score(rec)
            self.assertFalse(info["ok"], words)
            self.assertGreaterEqual(loss, fitshot.REQUIRED_COST, words)
            self.assertTrue(any(words in r for r in info["required"]), (words, info["required"]))
        self.assertIn("1000", str(self.score(None)[0] / 5))

    def test_a_ball_that_moved_may_be_touched_only_when_the_run_was_not_seen(self):
        stray_moved = copy.deepcopy(SHOT["moved"]) + [{"ball": "red", "from": [0.05, 0.12], "to": [0.2, 0.2]}]
        rec = record(events=record()["events"] + [{"kind": "ball_ball", "a": 0, "b": 3, "t": 4.0}])
        self.assertFalse(self.score(rec, shot=made_shot(moved=stray_moved))[1]["ok"])
        for seen in ("start and finish", "start, finish and part of the run"):
            self.assertTrue(self.score(rec, shot=made_shot(moved=stray_moved, seen=seen))[1]["ok"], seen)

    def test_the_stop(self):
        near, far = self.score(record(end=(0.95, -0.1)))[0], self.score(record(end=(1.0, -0.1)))[0]
        self.assertAlmostEqual(near, 1.0, places=6)
        self.assertAlmostEqual(far, 4.0, places=6)
        self.assertAlmostEqual(self.score(record(end=(1.0, -0.1)))[1]["stop_off"], 0.1)

    def test_a_cushion_place(self):
        cue = record()["segments"][0]
        cue[2] = seg(2.4, (1.758, 0.4), (-0.3, -0.5))
        self.assertAlmostEqual(self.score(record(cue=cue))[1]["terms"]["places"], 4.0, places=6)

    def test_the_cushion_order(self):
        cue = record()["segments"][0]
        cue[2] = seg(2.4, (1.0, 0.86275), (0.3, -0.5))
        loss, info = self.score(record(cue=cue))
        self.assertTrue(info["ok"])
        self.assertGreaterEqual(info["terms"]["order"], fitshot.ORDER_COST)
        self.assertIn("left where the film's takes top", self.shot.judge(info)["loose"]["why"])

    def test_an_extra_cushion_counts_only_when_the_whole_run_was_seen(self):
        cue = record()["segments"][0]
        cue.insert(4, seg(4.0, (0.95, -0.86275), (-0.05, 0.3)))
        events = record()["events"] + [{"kind": "ball_line", "a": 0, "b": -1, "t": 4.0}]
        rec = record(cue=cue, events=events)
        self.assertEqual(self.score(rec)[1]["terms"]["order"], fitshot.ORDER_COST)
        part = made_shot(seen="start, finish and part of the run")
        self.assertEqual(self.score(rec, shot=part)[1]["terms"]["order"], 0.0)
        # after the cannon it is scored but not held, as C15 holds none there
        self.assertIsNone(self.shot.judge(self.score(rec)[1])["loose"])
        # before the cannon it is held: a fault when the run was seen whole, unprovable when not
        cue = record()["segments"][0]
        cue.insert(2, seg(1.4, (0.866, 0.86275), (0.9, -0.4)))
        early = record(cue=cue, events=in_order(record()["events"] + [{"kind": "ball_line", "a": 0, "b": -1, "t": 1.4}]))
        self.assertIn("left, top where the film's takes top", self.shot.judge(self.score(early)[1])["loose"]["why"])
        self.assertIn("not seen whole", part.judge(self.score(early, shot=part)[1])["loose"]["why"])

    def test_a_cushion_is_a_turn_of_five_degrees(self):
        # the cue ball brushes the left cushion on its way to the top one and runs on 3 degrees off its line
        heading = math.radians(27.0)
        cue = record()["segments"][0]
        cue.insert(2, seg(1.4, (0.866, 0.86275), (0.8 * math.cos(heading), 0.8 * math.sin(heading))))
        rec = record(cue=cue, events=in_order(record()["events"] + [{"kind": "ball_line", "a": 0, "b": -1, "t": 1.4}]))
        loss, info = self.score(rec)
        self.assertEqual([c["cushion"] for c in info["m"]["cushions"]], ["top"])
        self.assertEqual([(c["cushion"], round(c["turn"])) for c in info["m"]["glancing"]], [("left", 3)])
        self.assertEqual(info["terms"]["order"], 0.0)
        self.assertIsNone(self.shot.judge(info)["loose"])
        # the film's own glancing touch is left out the same way
        events = SHOT["events"][:1] + [{"kind": "cushion", "t": 1.4, "r": [0.866, 0.86275], "with": "left",
                                        "heading_in_deg": 30.0, "heading_out_deg": 27.0}] + SHOT["events"][1:]
        self.assertEqual([c[0] for c in made_shot(events=events).film_held], ["top"])

    def test_a_jaw_is_its_cushions(self):
        lines, arcs = fitshot.SHAPE["lines"], fitshot.SHAPE["arcs"]
        self.assertEqual({fitshot.nose_of_line(l)[0] for l in lines if l.get("kind") == "nose"},
                         {"top", "baulk", "left", "right"})
        top = next(l for l in lines if l["name"] == "top")
        self.assertEqual(fitshot.nose_of_line(top), ("top", False))
        named = {a["name"]: fitshot.nose_of_arc(a) for a in arcs}
        self.assertEqual(named["top_left_jaw_left"], "left")
        self.assertEqual(sorted(set(named.values())), ["baulk", "left", "right", "top"])
        # a pocket's facing runs on from a jaw and is that jaw's cushion
        for l in lines:
            if l.get("kind") != "nose":
                cushion, jaw = fitshot.nose_of_line(l)
                self.assertTrue(jaw)
                self.assertIn(cushion, ("top", "baulk", "left", "right"), l["name"])
        # a record that says which part of the outline was met is named from it, not from the place
        rec = record(events=[dict(e, body=arcs.index(next(a for a in arcs if a["name"] == "top_left_jaw_left")),
                                  kind="ball_arc") if e["kind"] == "ball_line" else e for e in record()["events"]])
        touch = self.score(rec)[1]["m"]["cushions"][0]
        self.assertEqual((touch["cushion"], touch["jaw"]), ("left", True))

    def test_every_ball_the_films_cue_ball_met(self):
        # the film's cue ball brushes ball 3 after the cannon: ours must reach both
        events = SHOT["events"][:3] + [{"kind": "ball", "t": 3.9, "r": [0.1, 0.1], "with": "red", "ball_at": [0.05, 0.12]}] \
            + SHOT["events"][3:]
        shot = made_shot(events=events)
        self.assertEqual((shot.cannon_i, shot.touchable), (3, {1, 2, 3}))
        loss, info = self.score(record(), shot=shot)
        self.assertFalse(info["ok"])
        self.assertTrue(any("from red (ball 3)" in r for r in info["required"]), info["required"])
        both = record(events=record()["events"] + [{"kind": "ball_ball", "a": 0, "b": 3, "t": 3.9}])
        self.assertTrue(self.score(both, shot=shot)[1]["ok"])

    def test_a_kiss_before_the_pot(self):
        # the film's cue ball touches ball 3 first and is turned into the red it pots
        events = [{"kind": "ball", "t": 0.3, "r": [0.03, 0.07], "with": "red", "ball_at": [0.05, 0.12]}] + SHOT["events"]
        shot = made_shot(events=events)
        self.assertEqual((shot.first_i, shot.object, shot.cannon_i), (3, 1, 2))
        self.assertIn(3, shot.touchable)
        straight = self.score(record(), shot=shot)[1]
        self.assertTrue(any("first ball is red (ball 1)" in r for r in straight["required"]), straight["required"])
        kissed = record(events=record()["events"][:1] + [{"kind": "ball_ball", "a": 0, "b": 3, "t": 0.3}] + record()["events"][1:])
        self.assertTrue(self.score(kissed, shot=shot)[1]["ok"])

    def test_a_strike_in_a_cutaway_has_no_times(self):
        shot = made_shot(events=SHOT["events"][1:], seen="start, finish and part of the run")
        self.assertFalse(shot.first_seen)
        # the red met on film is the cannon, not the first ball
        self.assertEqual((shot.first_i, shot.cannon_i, shot.t_first), (1, 2, 0.0))
        cue = record()["segments"][0]
        cue[2] = seg(2.9, (1.758, 0.3), (-0.3, -0.5))
        events = [dict(e, t=2.9) if e["kind"] == "ball_line" else e for e in record()["events"]]
        self.assertEqual(self.score(record(cue=cue, events=events), shot=shot)[1]["terms"]["times"], 0.0)

    def test_the_track_between_the_events(self):
        # the film's points lie on the made-up record's line off the first red, then 5 cm to one side of it
        on = [[CONTACT[0] + 0.1 * k * math.cos(math.radians(30.0)), CONTACT[1] + 0.1 * k * math.sin(math.radians(30.0))]
              for k in range(1, 8)]
        path = lambda pts: [{"t": 0.0, "r": [0.0, -0.3]}] + [{"t": 0.5 + 0.1 * k, "r": p} for k, p in enumerate(pts)]
        self.assertAlmostEqual(self.score(record(), shot=made_shot(cue_path=path(on)))[1]["terms"]["path"], 0.0, delta=0.02)
        off = [[p[0] + 0.05 * math.sin(math.radians(30.0)), p[1] - 0.05 * math.cos(math.radians(30.0))] for p in on]
        self.assertAlmostEqual(self.score(record(), shot=made_shot(cue_path=path(off)))[1]["terms"]["path"],
                               fitshot.PATH_WEIGHT, delta=0.15)

    def test_the_speed_into_the_first_ball(self):
        values = fitshot.table_values()
        self.assertAlmostEqual(values["roll_friction"] * values["gravity_m_s2"], ROLL, places=12)
        self.assertAlmostEqual(self.score(record())[1]["terms"]["speed"], 0.0, places=12)
        # 15 per cent slower than the film's 2.0 m/s costs one place
        cue = record()["segments"][0]
        cue[0] = seg(0.0, (0.0, -0.3), (0.0, 1.7 + ROLL * 0.4))
        self.assertAlmostEqual(self.score(record(cue=cue))[1]["terms"]["speed"], 1.0, places=6)
        # a run to the first ball that was not measured says nothing
        self.assertNotIn("speed", self.score(record(cue=cue), shot=made_shot(cue_speed_before=None))[1]["terms"])
        free = made_shot()
        free.speed_held = False
        self.assertNotIn("speed", self.score(record(cue=cue), shot=free)[1]["terms"])

    def test_the_heading_off_the_first_ball(self):
        cue = record()["segments"][0]
        cue[1] = seg(0.4, CONTACT, (math.cos(math.radians(40.0)), math.sin(math.radians(40.0))))
        self.assertAlmostEqual(self.score(record(cue=cue))[1]["terms"]["heading"], 4.0, places=4)

    def test_a_heading_read_over_a_short_run_is_weak(self):
        # the film's cue ball crept 1.2 cm in the 0.12 s after the red: its heading is good to 30 degrees, not 5
        slow = made_shot(after_contact={"speed": 0.1, "heading_deg": 30.0, "over_s": 0.12})
        self.assertAlmostEqual(slow.after_heading_err, math.degrees(math.atan2(fitshot.HEADING_PLACE_M, 0.012)), places=9)
        self.assertEqual(self.shot.after_heading_err, fitshot.HEADING_DEG)
        cue = record()["segments"][0]
        cue[1] = seg(0.4, CONTACT, (math.cos(math.radians(40.0)), math.sin(math.radians(40.0))))
        self.assertAlmostEqual(self.score(record(cue=cue), shot=slow)[1]["terms"]["heading"],
                               (10.0 / slow.after_heading_err) ** 2, places=4)

    def test_times_are_weak_against_places(self):
        cue = record()["segments"][0]
        cue[2] = seg(2.7, (1.758, 0.3), (-0.3, -0.5))
        events = [dict(e, t=2.7) if e["kind"] == "ball_line" else e for e in record()["events"]]
        late = self.score(record(cue=cue, events=events))[1]["terms"]["times"]
        self.assertAlmostEqual(late, 1.0, places=6)
        cue[2] = seg(2.4, (1.758, 0.35), (-0.3, -0.5))
        self.assertGreater(self.score(record(cue=cue))[1]["terms"]["places"], 0.99)

    def test_start_and_finish_scores_the_stop_alone(self):
        shot = made_shot(seen="start and finish")
        cue = record()["segments"][0]
        cue[2] = seg(2.4, (1.0, 0.86275), (0.3, -0.5))
        cue[1] = seg(0.4, CONTACT, (0.0, 1.0))
        loss, info = self.score(record(cue=cue), shot=shot)
        self.assertTrue(info["ok"])
        self.assertEqual(set(info["terms"]), {"stop", "named", "spin"})
        self.assertAlmostEqual(loss, 0.0, places=9)
        self.assertAlmostEqual(self.score(record(cue=cue, end=(1.0, -0.1)), shot=shot)[0], 4.0, places=6)

    def test_the_named_prior_and_the_least_spin(self):
        lim = 0.55
        terms = lambda x: self.score(record(), x)[1]["terms"]
        self.assertEqual(terms((self.speed, 0.0, 0.0))["named"], 0.0)
        touch = terms((self.speed, 0.2 * lim, 0.0))
        self.assertGreater(touch["named"], 0.0)
        self.assertGreater(terms((self.speed, 0.4 * lim, 0.0))["named"], touch["named"])
        self.assertGreater(touch["spin"], 0.0)
        self.assertLess(touch["spin"], touch["named"])
        self.assertGreater(terms((6.5 * 0.8 ** 1.5, 0.0, 0.0))["named"], 0.0)
        self.assertEqual(terms((6.5 * 0.58 ** 1.5, 0.0, 0.0))["named"], 0.0)
        low = made_shot(named={"height": "mid-low", "side": "touch left"})
        self.assertEqual(self.score(record(), (self.speed, -0.2 * lim, -0.25 * lim), low)[1]["terms"]["named"], 0.0)
        # inside the band but on its edge: the margin pulls the fit off it
        self.assertGreater(self.score(record(), (self.speed, -0.2 * lim, -0.11 * lim), low)[1]["terms"]["named"], 0.0)

    def test_a_tip_is_kept_clear_of_the_strips_band_edges(self):
        lim, shot = 0.55, self.shot
        for f, want in ((0.347, 0.32), (0.36, 0.38), (-0.09, -0.11), (-0.07, -0.05), (0.2, 0.2), (0.0, 0.0)):
            self.assertAlmostEqual(shot.clear_of_edges(f * lim, (0.08, 0.35)) / lim, want, places=9, msg=f)
        self.assertAlmostEqual(shot.clear_of_edges(0.44 * lim, (0.10, 0.45)) / lim, 0.42, places=9)
        self.assertEqual(fitshot.side_of(shot.clear_of_edges(0.347 * lim, (0.08, 0.35)) / lim), fitshot.side_of(0.347))


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class TheAim(unittest.TestCase):
    """The object ball is sent into the range of directions that drop on our table, wherever the drop
    centre lies in it: here the made-up red drops only from 1.2 to 3.9 degrees left of that line."""

    def drops(self, shot, lo, hi, least=0.0):
        calls = []

        def alone(heading, speed, params=None):
            calls.append(heading)
            return speed >= least and lo(speed) <= heading <= hi(speed)
        shot.object_alone = alone
        return calls

    def test_the_range_that_drops(self):
        shot = made_shot()
        centre = shot.centre_heading
        self.assertAlmostEqual(centre, 90.0, places=6)
        calls = self.drops(shot, lambda s: centre + 1.2, lambda s: centre + 3.9)
        lo, hi = shot.window_at(5)
        self.assertAlmostEqual(lo, centre + 1.2, delta=0.03)
        self.assertAlmostEqual(hi, centre + 3.9, delta=0.03)
        self.assertGreater(lo, centre)
        tried = len(calls)
        shot.window_at(5)
        self.assertEqual(len(calls), tried)

    def test_a_narrow_range_and_none(self):
        shot = made_shot()
        centre = shot.centre_heading
        self.drops(shot, lambda s: centre + 0.2, lambda s: centre + 0.7)
        lo, hi = shot.window_at(5)
        self.assertAlmostEqual(lo, centre + 0.2, delta=0.03)
        self.assertAlmostEqual(hi, centre + 0.7, delta=0.03)
        self.drops(shot, lambda s: 1000.0, lambda s: 1001.0)
        self.assertIsNone(shot.window_at(6))

    def test_of_two_ranges_the_one_the_film_ran_in(self):
        shot = made_shot(object_ball=dict(SHOT["object_ball"], heading_out_deg=84.0))
        calls = []

        def alone(heading, speed, params=None):
            return 83.0 <= heading <= 85.0 or 90.0 <= heading <= 96.0
        shot.object_alone = alone
        lo, hi = shot.window_at(5)
        self.assertAlmostEqual(lo, 83.0, delta=0.03)
        self.assertAlmostEqual(hi, 85.0, delta=0.03)

    def test_between_the_speeds_tried(self):
        shot = made_shot()
        centre = shot.centre_heading
        self.drops(shot, lambda s: centre + s, lambda s: centre + s + 2.0, least=0.5)
        a, b = fitshot.WINDOW_SPEEDS[5], fitshot.WINDOW_SPEEDS[6]
        lo, hi = shot.pot_window(math.sqrt(a * b))
        self.assertAlmostEqual(lo, centre + (a + b) / 2.0, delta=0.03)
        self.assertAlmostEqual(hi - lo, 2.0, delta=0.05)
        # too slow to get there at the speed below: the range of the speed above is aimed for
        self.assertIsNone(shot.window_at(3))
        self.assertAlmostEqual(shot.pot_window(0.45)[0], centre + fitshot.WINDOW_SPEEDS[4], delta=0.03)
        self.assertIsNone(shot.pot_window(0.25))

    def test_the_target(self):
        shot = made_shot()
        window = (88.0, 92.0)
        # not tracked: the middle of the range, its edge (kept 0.3 degrees inside) costing one place
        self.assertEqual(shot.target(window, 0.5), (90.0, 0.0))
        for q, want in ((1.0, 91.7), (0.0, 88.3)):
            heading, cost = shot.target(window, q)
            self.assertAlmostEqual(heading, want, places=9)
            self.assertAlmostEqual(cost, 1.0, places=9)
        self.assertEqual(shot.target(None, 0.5), (shot.centre_heading, 0.0))
        # tracked: the filmed run, and moving off it costs by the degree
        for filmed in (91.0, 91.0 - 360.0):
            shot.object_heading = filmed
            self.assertEqual(shot.target(window, 0.5), (91.0, 0.0))
        heading, cost = shot.target(window, 0.6)
        self.assertAlmostEqual(heading, 91.34, places=9)
        self.assertAlmostEqual(cost, (0.34 / fitshot.OBJECT_HEADING_DEG) ** 2, places=9)
        # a filmed run our pocket does not take: the nearest direction that drops
        shot.object_heading = 95.0
        self.assertEqual(shot.target(window, 0.5), (91.7, 0.0))

    def test_the_aim_is_solved_for_that_direction(self):
        shot = made_shot()
        centre, obj, cue, r2 = shot.centre_heading, shot.object_r, shot.cue, 2 * fitshot.R
        self.drops(shot, lambda s: centre + 1.2, lambda s: centre + 3.9)
        aims = []

        def sim(aim, tip_x, tip_y, speed, params=None):
            # the red leaves along the line of centres, thrown 1.5 degrees
            aims.append(aim)
            ux, uy = math.cos(aim), math.sin(aim)
            dx, dy = obj[0] - cue[0], obj[1] - cue[1]
            along = dx * ux + dy * uy
            across2 = dx * dx + dy * dy - along * along
            if across2 >= r2 * r2:
                return record(events=[], cue=[seg(0.0, cue, (ux, uy))])
            s = along - math.sqrt(r2 * r2 - across2)
            leaves = math.atan2(obj[1] - cue[1] - s * uy, obj[0] - cue[0] - s * ux) + math.radians(1.5)
            rec = record()
            rec["segments"][1] = [seg(0.0, obj), seg(0.4, obj, (1.2 * math.cos(leaves), 1.2 * math.sin(leaves)))]
            return rec
        shot.sim = sim
        rec = shot.shoot_break(None, 2.0, 0.0, 0.0)
        self.assertAlmostEqual(rec["want"], centre + 2.55, delta=0.03)
        self.assertAlmostEqual(shot.object_leaving(rec)[0], rec["want"], delta=0.03)
        self.assertEqual(rec["aim"], aims[-1])
        self.assertEqual(rec["aim_cost"], 0.0)
        self.assertLessEqual(len(aims), 4)
        # the same strike again starts from the aim just found
        del aims[:]
        again = shot.shoot_break(None, 2.0, 0.0, 0.0)
        self.assertEqual(len(aims), 1)
        self.assertAlmostEqual(again["aim"], rec["aim"], places=6)
        # q moves the object ball across the range
        across = shot.shoot_break(None, 2.0, 0.0, 0.0, 0.9)
        self.assertAlmostEqual(across["want"], centre + 2.55 + 0.4 * 2.1, delta=0.03)
        # a strike played again from its fixture is charged what the fit charged it
        self.assertGreater(across["aim_cost"], 0.5)
        self.assertEqual(shot.aim_cost(across, 0.9), across["aim_cost"])
        self.assertEqual(shot.aim_cost(rec, 0.5), 0.0)


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class Bands(unittest.TestCase):
    def test_height(self):
        for f, name in ((0.0, "centre"), (0.099, "centre"), (-0.099, "centre"), (0.10, "mid-high"), (0.45, "mid-high"),
                        (0.451, "high"), (-0.10, "mid-low"), (-0.45, "mid-low"), (-0.451, "low"), (0.9, "high")):
            self.assertEqual(fitshot.height_of(f), name, f)

    def test_side(self):
        for f, name in ((0.0, "centre"), (0.079, "centre"), (0.08, "touch right"), (0.35, "touch right"),
                        (0.351, "right"), (-0.08, "touch left"), (-0.35, "touch left"), (-0.351, "left")):
            self.assertEqual(fitshot.side_of(f), name, f)

    def test_every_label_has_a_band_that_names_it(self):
        for name, band in fitshot.HEIGHTS.items():
            inside = max(band[0], -0.9) + 0.01 if band[1] == fitshot.INF else min(band[1], 0.9) - 0.01
            self.assertEqual(fitshot.height_of(inside), name)
        for name, band in fitshot.SIDES.items():
            inside = max(band[0], -0.9) + 0.01 if band[1] == fitshot.INF else min(band[1], 0.9) - 0.01
            self.assertEqual(fitshot.side_of(inside), name)

    def test_pace_is_the_power_bars(self):
        gd = (ROOT / "game" / "scripts" / "input" / "pull_control.gd").read_text(encoding="utf-8")
        self.assertEqual(float(re.search(r"const POWER_EXPONENT := ([0-9.]+)", gd).group(1)), fitshot.PACE_EXPONENT)
        for power in (0.0, 0.25, 0.5, 1.0):
            self.assertAlmostEqual(fitshot.pace_of(6.5 * power ** fitshot.PACE_EXPONENT, 6.5), power)
        self.assertEqual(fitshot.pace_of(9.0, 6.5), 1.0)

    def test_align(self):
        self.assertEqual(fitshot.align(["top", "left"], ["top", "left"], True), ([(0, 0), (1, 1)], 0))
        self.assertEqual(fitshot.align(["top"], ["top", "left"], True)[1], 1)
        self.assertEqual(fitshot.align(["left", "top"], ["top", "left"], True)[1], 2)
        self.assertEqual(fitshot.align(["baulk", "top", "left"], ["top", "left"], False), ([(1, 0), (2, 1)], 0))
        self.assertEqual(fitshot.align(["top"], ["top", "left"], False)[1], 1)


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class TheSearch(unittest.TestCase):
    """fit_break on a made-up loss: a bowl about one strike, and nothing but missed points where
    the object ball is sent outside `aims`."""
    BEST = (2.3, 0.1, -0.2)

    def fit(self, aims):
        lo, hi = aims
        asked = []

        class Shot(fitshot.Shot):
            def objective_break(self, params):
                def f(x):
                    speed, tx, ty, q = (float(c) for c in x)
                    asked.append(q)
                    if not (0.0 <= q <= 1.0 and fitshot.MIN_SPEED <= speed <= 6.5):
                        return 1e4
                    if not lo <= q <= hi:
                        return fitshot.REQUIRED_COST
                    best = TheSearch.BEST
                    return (((speed - best[0]) / 0.1) ** 2 + ((tx - best[1]) / 0.05) ** 2 + ((ty - best[2]) / 0.05) ** 2
                            + ((q - (lo + hi) / 2) / 0.1) ** 2)
                return f

            def shoot_break(self, params, speed, tx, ty, q=None):
                return {"x": (speed, tx, ty, q)}

            def score_break(self, rec, x):
                return self.objective_break(None)(x), {"terms": {}}

        loss, x, info, rec = Shot(None, tag="test", data=copy.deepcopy(SHOT)).fit_break()
        return loss, x, asked

    def test_from_the_middle_of_the_pot(self):
        loss, x, asked = self.fit((0.3, 0.7))
        self.assertLess(loss, 0.5)
        for got, want in zip(x, self.BEST + (0.5,)):
            self.assertAlmostEqual(got, want, delta=0.05)
        # the grid was not laid again across the range
        self.assertNotIn(fitshot.WIDER_AIMS[0], asked)

    def test_free_of_the_films_speed(self):
        # held to the film's speed the strike sits at 2.3 m/s; left free, the rest of the film wants 2.0
        class Shot(fitshot.Shot):
            def objective_break(self, params):
                want = 2.3 if self.speed_held else 2.0
                return lambda x: ((float(x[0]) - want) / 0.1) ** 2 + ((float(x[3]) - 0.5) / 0.2) ** 2

            def shoot_break(self, params, speed, tx, ty, q=None):
                return record(cue=[seg(0.0, (0.0, -0.3), (0.0, speed + ROLL * 0.4)), seg(0.4, CONTACT, (0.5, 0.3))])

            def score_break(self, rec, x):
                return self.objective_break(None)(x), {"required": self.missed, "terms": {}, "m": {"t0": 0.4}}

        shot = Shot(None, tag="test", data=copy.deepcopy(SHOT))
        shot.missed = []
        best, before = shot.free_of_speed(None, (2.3, 0.0, 0.0, 0.5))
        self.assertAlmostEqual(best[0], 2.0, delta=0.01)
        self.assertAlmostEqual(before, best[0], places=6)
        self.assertTrue(shot.speed_held)
        shot.missed = ["the cue ball passes 3.0 cm from red (ball 2)"]
        self.assertIsNone(shot.free_of_speed(None, (2.3, 0.0, 0.0, 0.5)))

    def test_sets_out_again_from_across_the_range(self):
        # only a ball sent near one side of the pocket lets the cue ball do what the film's did
        loss, x, asked = self.fit((0.75, 0.95))
        self.assertLess(loss, 0.5)
        for got, want in zip(x, self.BEST + (0.85,)):
            self.assertAlmostEqual(got, want, delta=0.05)
        self.assertIn(fitshot.WIDER_AIMS[0], asked)


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class BallMovingSearch(unittest.TestCase):
    """Reds across the cue ball's way: ball 3 at (0.05, 0.12) before the first red, and in one test
    ball 4 just off its line after it. The stand-in refit clears a ball once it has moved `clear[i]`
    from where it was measured."""
    WAY = {3: (0.2, (0.0, 0.1), (0.0, 1.8)), 4: (1.0, (0.5196, 0.7475), (0.866, 0.5))}
    SECOND = {"ball": "red", "r": [0.4946, 0.7908]}

    def search(self, clear, balls=None):
        balls = balls or SHOT["balls"]

        def blocked_by(indices):
            rec = record(layout=balls)
            for i in indices:
                t, at, v = self.WAY[i]
                rec["events"].append({"kind": "ball_ball", "a": 0, "b": i, "t": t})
                rec["segments"][0].append(seg(t, at, v))
            rec["events"].sort(key=lambda e: e["t"])
            rec["segments"][0].sort(key=lambda s: s["t0"])
            return rec

        calls = []

        class Shot(fitshot.Shot):
            def refit(self, params, x0):
                moved = {i: math.hypot(self.start[i]["r"][0] - balls[i]["r"][0], self.start[i]["r"][1] - balls[i]["r"][1])
                         for i in clear}
                calls.append({i: round(m, 4) for i, m in moved.items() if m})
                rec = blocked_by([i for i in clear if moved[i] < clear[i]])
                loss, info = self.score_break(rec, x0)
                return loss, x0, info, rec

            def fit_break(self, params=None):
                return self.refit(params, (2.3, 0.0, 0.0))

        shot = Shot(None, tag="test", data=dict(copy.deepcopy(SHOT), balls=copy.deepcopy(balls)))
        first = shot.fit_break()
        self.assertFalse(first[2]["ok"])
        return shot.fit_moving(result=first), calls[1:]

    def test_moves_the_ball_aside_by_the_least_step_that_clears(self):
        (shot, result, moves), calls = self.search({3: 0.009})
        self.assertTrue(result[2]["ok"])
        self.assertEqual(calls, [{3: 0.005}, {3: 0.01}])
        self.assertEqual(moves, [{"ball": "red", "index": 3, "from": [0.05, 0.12], "to": [0.06, 0.12], "by_m": 0.01}])
        self.assertEqual(shot.start[3]["r"], [0.06, 0.12])

    def test_two_balls_in_the_way(self):
        (shot, result, moves), calls = self.search({3: 0.009, 4: 0.004}, SHOT["balls"] + [self.SECOND])
        self.assertTrue(result[2]["ok"])
        self.assertEqual([(m["index"], m["by_m"]) for m in moves], [(3, 0.01), (4, 0.005)])
        # aside from the cue ball's line at 30 degrees, on the side the ball lies
        self.assertEqual(moves[1]["to"], [round(0.4946 - 0.5 * 0.005, 4), round(0.7908 + 0.866 * 0.005, 4)])

    def test_stays_within_the_measuring_error(self):
        (shot, result, moves), calls = self.search({3: 0.02})
        self.assertFalse(result[2]["ok"])
        self.assertEqual(moves, [])
        self.assertEqual(shot.start[3]["r"], [0.05, 0.12])
        self.assertLessEqual(max(c[3] for c in calls), 0.015)

    def test_a_move_that_leaves_a_ball_in_the_way_is_not_kept(self):
        (shot, result, moves), calls = self.search({3: 0.009, 4: 0.02}, SHOT["balls"] + [self.SECOND])
        self.assertFalse(result[2]["ok"])
        self.assertEqual(moves, [])
        self.assertEqual(shot.start[3]["r"], [0.05, 0.12])

    def test_a_ball_stated_more_precisely_moves_less(self):
        balls = copy.deepcopy(SHOT["balls"])
        balls[3]["err_m"] = 0.006
        self.assertEqual(self.search({3: 0.003}, balls)[0][2][0]["by_m"], 0.004)
        self.assertEqual(self.search({3: 0.009}, balls)[0][2], [])

    def test_never_into_another_ball(self):
        (shot, result, moves), calls = self.search({3: 0.009}, SHOT["balls"] + [{"ball": "red", "r": [0.1, 0.12]}])
        self.assertEqual(moves, [])


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class FixtureWriter(unittest.TestCase):
    def write(self, rec, moves=()):
        shot = made_shot()
        shot.sim = lambda *a, **k: rec
        x = (2.3, 0.01234567, -0.0456789)
        return write_break.fixture(shot, (0.0, x, shot.score_break(rec, x)[1], rec), list(moves), 7, "os97_07",
                                   "docs/calibration/films/osullivan_1997/shot_07.json", "A v B, Event 1997")

    def test_the_shape(self):
        move = {"ball": "red", "index": 3, "from": [0.05, 0.12], "to": [0.06, 0.12], "by_m": 0.01}
        fx, row = self.write(record(), [move])
        self.assertEqual(list(fx), ["name", "note", "cue_ball", "start", "strike", "measured"])
        self.assertEqual(fx["name"], "os97_07")
        self.assertEqual(fx["strike"], {"aim_rad": 1.5, "tip_x": 0.0123, "tip_y": -0.0457, "elevation_rad": 0.0,
                                        "speed_m_s": 2.3})
        self.assertEqual([b["ball"] for b in fx["start"]["balls"]], ["cue", "red", "red", "red"])
        m = fx["measured"]
        self.assertEqual(list(m), ["cushions", "cannon", "stop", "object_ball", "allowed_on_the_way", "pocket"])
        self.assertEqual(m["cushions"], [{"cushion": "top", "r": [1.758, 0.3], "t_s": 2.0}])
        self.assertEqual(m["cannon"], {"ball": "red", "index": 2, "pack": [2], "r": [1.2, round(-0.2475, 3)], "t_s": 3.0})
        self.assertEqual(m["stop"], {"r": [0.9, -0.1], "t_s": 4.6})
        self.assertEqual((m["object_ball"], m["allowed_on_the_way"], m["pocket"]), (1, [], "middle_left"))
        self.assertIn("into the left middle pocket", fx["note"])
        self.assertIn("The red (ball 3) is moved 1.0 cm from (0.0500, 0.1200) to (0.0600, 0.1200)", fx["note"])
        self.assertNotIn("Loose", fx["note"])
        json.dumps(fx)
        self.assertEqual((row["cushions_ok"], row["loose"], row["required"]), (True, None, []))

    def test_every_pocket_name(self):
        names = {name for name, _ in fitshot.POCKETS}
        self.assertEqual(names, {"top_left", "top_right", "middle_left", "middle_right", "baulk_left", "baulk_right"})
        self.assertEqual(set(write_break.POCKET_WORDS), names)
        top_left = next(c for name, c in fitshot.POCKETS if name == "top_left")
        self.assertGreater(top_left[0], 0.0)
        self.assertGreater(top_left[1], 0.0)

    def test_a_loose_shot(self):
        fx, row = self.write(record(end=(0.9, 0.1)))
        self.assertEqual(fx["measured"]["loose"], {"why": "it stops 20 cm from the film's", "stop_off_m": 0.2})
        self.assertIn("Loose: it stops 20 cm from the film's.", fx["note"])
        self.assertIn("loose yes", write_break.line(row))

    def test_the_film_against_the_edit(self):
        shot = made_shot(named={"height": "low", "side": "centre", "pace": 0.9})
        said = write_break.against_edit(shot, (6.5 * 0.5 ** 1.5, 0.0, 0.0))
        self.assertEqual(said, ["the edit names the height low, the film centre", "the edit's pace bar shows 0.90, ours 0.50"])

    def test_the_break_file_and_the_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "break.json"
            path.write_text(json.dumps({"title": "T", "shots": [{"position": "os97_02", "ball": "black", "hint": "Screw back."},
                                                                 {"position": "os97_05", "ball": "red", "hint": "Kept."}]}))
            fx, row = self.write(record())
            rows = [dict(row, n=2, name="os97_02", ball="black", speeds=dict(row["speeds"], free_before=1.8, free_pace=0.41)),
                    dict(row, n=1, name="os97_01"),
                    {"n": 3, "name": "os97_03", "error": "ValueError: no stop"}]
            write_break.update_break(path, rows)
            shots = json.loads(path.read_text())["shots"]
            self.assertEqual(shots, [{"position": "os97_01", "ball": "red", "hint": ""},
                                     {"position": "os97_02", "ball": "black", "hint": "Screw back."},
                                     {"position": "os97_05", "ball": "red", "hint": "Kept."}])
            table = write_break.report(rows, "T")
            first_table = table.split("## The loose shots")[0]
            self.assertEqual(len([ln for ln in first_table.splitlines() if re.match(r"\| \d", ln)]), 3)
            self.assertIn("error: ValueError: no stop", table)
            for heading in ("## The loose shots", "## The 1997 cloth (recorded, not applied)",
                            "## How much softer our table plays the break (recorded, not applied)"):
                self.assertIn(heading, table)
            self.assertIn("None: every shot takes the film's cushions", table)
            # the made-up film's cue ball ran at 2.0 m/s before the red, as the made-up record's does
            self.assertIn("| 1 | 2.00 | 2.00 | 1.00 | - | - | 0.50 | ", table)
            # shot 2's fit, set free of the film's speed, sends the cue ball in at 1.8 m/s
            self.assertIn("| 2 | 2.00 | 2.00 | 1.00 | 1.80 | 0.90 | 0.50 | ", table)
            self.assertIn("median 0.90, from 0.90 to 0.90 over 1 shots", table)

    def test_the_report_says_what_decided_and_what_is_loose(self):
        fx, row = self.write(record(end=(0.9, 0.1)))
        row = dict(row, decided={"height": "film", "side": "edit", "pace": "film"}, remark="The pack opened another way.",
                   rolling_leg={"roll_friction": 0.0123, "points": 40, "length_m": 0.61, "first_speed_m_s": 0.4})
        table = write_break.report([row], "T")
        self.assertIn("| film: height, pace; edit: side |", table)
        self.assertIn("- **7, the red:** it stops 20 cm from the film's. The pack opened another way.", table)
        self.assertIn("median 0.0123", table)
        self.assertIn("| 7 | 0.61 | 40 | 0.40 | 0.0123 |", table)
        self.assertEqual(write_break.decided_words({"decided": {"height": "edit", "side": "edit", "pace": "edit"}}), "edit")

    def test_the_strips_words(self):
        self.assertEqual(write_break.strip_words("low", "touch left"), "low \u00b7 a touch of left")
        self.assertEqual(write_break.strip_words("centre", "touch right"), "a touch of right")
        self.assertEqual(write_break.strip_words("mid-high", "centre"), "mid-high")
        self.assertEqual(write_break.strip_words("centre", "centre"), "centre")
        gd = (ROOT / "game" / "scripts" / "play" / "tip_words.gd").read_text(encoding="utf-8")
        for name, value in (("HEIGHT_CENTRE", 0.10), ("HEIGHT_MID", 0.45), ("SIDE_CENTRE", 0.08), ("SIDE_TOUCH", 0.35)):
            self.assertEqual(float(re.search(r"const %s := ([0-9.]+)" % name, gd).group(1)), value)
        for words in ("a touch of right", "a touch of left", "mid-high", "mid-low"):
            self.assertIn('"%s"' % words, gd)

    def test_a_kiss_and_an_unseen_strike_in_the_fixture(self):
        events = [{"kind": "ball", "t": 0.3, "r": [0.03, 0.07], "with": "red", "ball_at": [0.05, 0.12]}] + SHOT["events"]
        shot = made_shot(events=events)
        rec = record(events=record()["events"][:1] + [{"kind": "ball_ball", "a": 0, "b": 3, "t": 0.3}] + record()["events"][1:])
        shot.sim = lambda *a, **k: rec
        x = (2.3, 0.0, 0.0)
        fx, row = write_break.fixture(shot, (0.0, x, shot.score_break(rec, x)[1], rec), [], 7, "os97_07", "shot_07.json", "A v B")
        self.assertEqual((fx["measured"]["first_ball"], fx["measured"]["object_ball"]), (3, 1))
        self.assertEqual(fx["measured"]["allowed_on_the_way"], [])
        self.assertIn("kisses the red (ball 3)", fx["note"])
        self.assertEqual(row["required"], [])
        # struck inside a cutaway: the film's times count from nothing known, so none is written
        shot = made_shot(events=SHOT["events"][1:], seen="start, finish and part of the run")
        rec = record()
        shot.sim = lambda *a, **k: rec
        fx, row = write_break.fixture(shot, (0.0, x, shot.score_break(rec, x)[1], rec), [], 7, "os97_07", "shot_07.json", "A v B")
        m = fx["measured"]
        self.assertEqual(m["cushions"], [{"cushion": "top", "r": [1.758, 0.3]}])
        self.assertEqual((m["stop"], "t_s" in m["cannon"]), ({"r": [0.9, -0.1]}, False))
        self.assertIn("inside a cutaway", fx["note"])

    def test_a_stop_the_film_never_shows(self):
        # the film ends with the cue ball rolling at 0.25 m/s, 4 cm short of the top cushion
        path = [{"t": 0.0, "r": [0.0, -0.3]}] + [{"t": 1.0 + 0.04 * k, "r": [1.688 + 0.01 * k, 0.3]} for k in range(4)]
        events = SHOT["events"][:1] + [{"kind": "stop", "t": 1.12, "r": [1.718, 0.3]}]
        shot = made_shot(events=events, cue_path=path, seen="start, finish and part of the run", moved=[],
                         object_ball=dict(SHOT["object_ball"], aim_heading_deg=90.0))
        self.assertTrue(shot.stop_unseen)
        self.assertEqual(shot.last_seen[0], [1.718, 0.3])
        self.assertAlmostEqual(math.hypot(*shot.last_seen[2]), 0.25, places=6)
        self.assertEqual([(c[0], c[2]) for c in shot.film_held], [("top", None)])
        self.assertAlmostEqual(shot.film_held[0][1][0], 1.7845 - 0.02625, places=4)
        # our cue ball passes that place at that pace, meets the top cushion and comes back 30 cm
        cue = [seg(0.0, (0.0, -0.3), (0.0, 2.0)), seg(0.4, CONTACT, (1.0, -0.1)), seg(1.5, (1.5, 0.3), (0.318, 0.0)),
               seg(2.5, (1.75825, 0.3), (-0.15, 0.0)), seg(4.5, (1.45, 0.3))]
        rec = record(cue=cue, end=(1.45, 0.3), events=record()["events"][:4])
        rec["events"][3]["t"] = 2.5
        loss, info = shot.score_break(rec, (2.3, 0.0, 0.0))
        self.assertTrue(info["ok"], info["required"])
        self.assertNotIn("stop", info["terms"])
        self.assertIsNone(info["stop_off"])
        self.assertLess(info["terms"]["last_seen"], 0.1)
        self.assertEqual(info["terms"]["order"], 0.0)
        judged = shot.judge(info)
        self.assertIsNone(judged["loose"])
        shot.sim = lambda *a, **k: rec
        fx, row = write_break.fixture(shot, (0.0, (2.3, 0.0, 0.0), info, rec), [], 36, "os97_36", "shot_36.json", "A v B")
        m = fx["measured"]
        self.assertNotIn("stop", m)
        self.assertIs(m["stop_unseen"], True)
        self.assertEqual(m["last_seen"], {"r": [1.718, 0.3], "speed_m_s": 0.25, "t_s": 0.72})
        self.assertEqual(m["cushions"], [{"cushion": "top", "r": [1.758, 0.3], "how": shot.unmeasured_how}])
        self.assertIn("about to meet when the film ends", shot.unmeasured_how)
        self.assertIn("A cushion with `how` in place of a time is not on film", fx["note"])
        self.assertIn("unseen", write_break.line(row))
        self.assertIn("| unseen |", write_break.report([row], "T"))
        # a track that ends at rest is a stop
        rest = path + [{"t": 1.16 + 0.04 * k, "r": [1.718, 0.3]} for k in range(4)]
        self.assertFalse(made_shot(events=events, cue_path=rest).stop_unseen)

    def test_cushions_seen_on_another_camera(self):
        # struck in a cutaway whose own camera shows the top cushion, which the overhead one never measured
        events = [e for e in SHOT["events"] if e["kind"] in ("ball", "stop")][1:]
        d = dict(copy.deepcopy(SHOT), events=events, seen="start, finish and part of the run")
        unknown = fitshot.Shot(None, tag="test", data=d)
        self.assertFalse(unknown.cushions_known)
        shot = fitshot.Shot(None, tag="test", data=dict(d, hand_cushions=["top"], hand_cushions_how="seen from the side camera"))
        self.assertTrue(shot.cushions_known)
        self.assertEqual(shot.film_held, [("top", None, None)])
        rec = record()
        loss, info = shot.score_break(rec, (2.3, 0.0, 0.0))
        self.assertEqual((info["terms"]["order"], info["terms"]["places"]), (0.0, 0.0))
        self.assertIsNone(shot.judge(info)["loose"])
        shot.sim = lambda *a, **k: rec
        fx, row = write_break.fixture(shot, (0.0, (2.3, 0.0, 0.0), info, rec), [], 18, "os97_18", "shot_18.json", "A v B")
        self.assertEqual(fx["measured"]["cushions"], [{"cushion": "top", "how": "seen from the side camera"}])
        # with the cushions known, taking another is a fault, not a thing nobody saw
        none = fitshot.Shot(None, tag="test", data=dict(d, hand_cushions=[]))
        loss, info = none.score_break(rec, (2.3, 0.0, 0.0))
        self.assertEqual(info["terms"]["order"], fitshot.ORDER_COST)
        self.assertIn("takes top where the film's takes none", none.judge(info)["loose"]["why"])
        self.assertIn("not seen whole", unknown.judge(unknown.score_break(rec, (2.3, 0.0, 0.0))[1])["loose"]["why"])
        # a measured cushion keeps its place among those given by hand; one left out is refused
        both = dict(copy.deepcopy(SHOT), seen="start, finish and part of the run", hand_cushions=["left", "top"])
        self.assertEqual(fitshot.Shot(None, tag="test", data=both).film_cushions, [("left", None, None), ("top", [1.758, 0.3], 2.4)])
        with self.assertRaises(ValueError):
            fitshot.Shot(None, tag="test", data=dict(both, hand_cushions=["left"]))

    def test_by_hand(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            (folder / "shot_07.json").write_text(json.dumps(SHOT))
            self.assertIsNone(write_break.load(folder, 7, folder / "shot_07.json")["object_ball"].get("heading_out_deg"))
            (folder / "fit_hand.json").write_text(json.dumps({"shots": {"7": {"object_heading_deg": 88.5, "remark": "By eye."}}}))
            self.assertEqual(write_break.load(folder, 7, folder / "shot_07.json")["object_ball"]["heading_out_deg"], 88.5)
            self.assertEqual(write_break.by_hand(folder, 7)["remark"], "By eye.")
            self.assertEqual(write_break.by_hand(folder, 8), {})
            (folder / "fit_hand.json").write_text(json.dumps({"shots": {"7": {"cushions": ["top"], "cushions_how": "side camera"}}}))
            d = write_break.load(folder, 7, folder / "shot_07.json")
            self.assertEqual((d["hand_cushions"], d["hand_cushions_how"]), (["top"], "side camera"))

    def test_a_rolling_leg(self):
        # a ball rolling to rest on a cloth of 0.012: the distance left is half a (T - t) squared
        a, stop_t = 0.012 * 9.81, 6.0
        path = [{"t": round(1.0 + 0.04 * k, 2), "r": [0.5 * a * (stop_t - (1.0 + 0.04 * k)) ** 2, 0.2]} for k in range(126)]
        d = {"events": [{"kind": "ball", "t": 0.3, "r": [1.6, 0.2], "with": "red"}, {"kind": "cushion", "t": 0.9, "r": [1.7, 0.2], "with": "top"},
                        {"kind": "stop", "t": 6.0, "r": [0.0, 0.2]}], "cue_path": path}
        leg = write_break.rolling_leg(d)
        self.assertAlmostEqual(leg["roll_friction"], 0.012, places=4)
        self.assertGreater(leg["length_m"], 1.0)
        # too short a leg, or one that is not a ball slowing evenly, gives nothing
        self.assertIsNone(write_break.rolling_leg(dict(d, cue_path=path[-30:])))
        bent = [dict(p, r=[p["r"][0] + (0.2 if k > 60 else 0.0), 0.2]) for k, p in enumerate(path)]
        self.assertIsNone(write_break.rolling_leg(dict(d, cue_path=bent)))

    def test_seen_and_named_from_the_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = pathlib.Path(tmp)
            bare = {k: v for k, v in SHOT.items() if k not in ("seen", "named")}
            (folder / "shot_07.json").write_text(json.dumps(bare))
            (folder / "index.json").write_text(json.dumps({"shots": [{"n": 7, "seen": "start and finish"}]}))
            (folder / "named.json").write_text(json.dumps({"shots": [{"n": 7, "height": "low", "side": "left", "pace": 0.4}]}))
            self.assertEqual(write_break.shot_files(folder), [(7, folder / "shot_07.json")])
            d = write_break.load(folder, 7, folder / "shot_07.json")
            self.assertEqual((d["seen"], d["named"]["height"]), ("start and finish", "low"))
            (folder / "index.json").unlink()
            with self.assertRaises(ValueError):
                fitshot.Shot(None, data=write_break.load(folder, 7, folder / "shot_07.json"))


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
class TheNineStops(unittest.TestCase):
    def test_each_fixture_holds_its_films_stop(self):
        with_stop = 0
        for n, (name, _) in write_fixtures.SHOTS.items():
            shot = fitshot.Shot(FILMS / f"shot_{n}.json")
            measured = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))["measured"]
            if shot.stop is None:
                self.assertNotIn("stop", measured, name)
                continue
            with_stop += 1
            self.assertEqual(measured["stop"], {"r": [round(shot.stop[0][0], 3), round(shot.stop[0][1], 3)],
                                                "t_s": round(shot.stop[1] - shot.t_first, 2)}, name)
        # Selby's blue was filmed only as far as the reds
        self.assertEqual(with_stop, 8)


@unittest.skipUnless(HAVE_NUMPY, "the film tools need numpy and scipy")
@unittest.skipUnless(CLI and CLI.is_file(), "no ofs_sim_cli (set OFS_SIM_CLI or build it)")
class OnTheSimulator(unittest.TestCase):
    def test_a_committed_film_fixture_meets_the_break_standard(self):
        fitshot.CLI = CLI
        d = json.loads((FILMS / "shot_7.json").read_text(encoding="utf-8"))
        first = next(e for e in d["events"] if e["kind"] == "ball")
        d.update(seen="all", named={"height": "low", "side": "left", "pace": 0.9},
                 after_contact={"speed": first["speed_out"], "heading_deg": first["heading_out_deg"]})
        shot = fitshot.Shot(None, tag="test_sim", data=d)
        strike = json.loads((FIXTURES / "film_trump_screw_left.json").read_text(encoding="utf-8"))["strike"]
        rec = shot.sim(strike["aim_rad"], strike["tip_x"], strike["tip_y"], strike["speed_m_s"])
        self.assertIsNotNone(rec)
        loss, info = shot.score_break(rec, (strike["speed_m_s"], strike["tip_x"], strike["tip_y"]))
        judged = shot.judge(info)
        self.assertTrue(info["ok"], info["required"])
        # C15's reading: the cushions before the cannon, as the fixture lists them
        fixture = json.loads((FIXTURES / "film_trump_screw_left.json").read_text(encoding="utf-8"))["measured"]
        self.assertEqual(judged["ours"], [c["cushion"] for c in fixture["cushions"]])
        self.assertEqual(judged["ours"], ["baulk", "right"])
        self.assertEqual([c["cushion"] for c in info["m"]["cushions"]][:3], ["baulk", "right", "top"])
        self.assertIsNone(judged["loose"])
        self.assertLess(info["stop_off"], 0.15)

    def test_the_black_from_its_spot_drops(self):
        # aimed at the drop centre it meets the top cushion's jaw and stays out; its filmed run is in the range that drops
        fitshot.CLI = CLI
        folder = FILMS / "osullivan_1997"
        shot = fitshot.Shot(None, tag="test_black", data=write_break.load(folder, 6, folder / "shot_06.json"))
        shot.values = fitshot.table_values()
        self.assertEqual((shot.start[shot.object]["ball"], shot.pocket_name), ("black", "top_right"))
        self.assertFalse(shot.object_alone(shot.centre_heading, 1.25))
        rec = shot.shoot_break(None, 1.0, 0.0, 0.0)
        lo, hi = rec["window"]
        self.assertLess(lo, shot.object_heading)
        self.assertLess(shot.object_heading, hi)
        self.assertFalse(lo < shot.centre_heading < hi)
        self.assertAlmostEqual(shot.object_leaving(rec)[0], shot.object_heading, delta=0.05)
        self.assertEqual(rec["final"]["balls"][shot.object]["pocket"], shot.pocket_i)


if __name__ == "__main__":
    unittest.main()
