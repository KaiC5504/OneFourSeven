"""tools/film/track.py on pictures and tracks made here, with no film: a table and balls drawn
through a known camera, from which the camera and every ball's centre must come back within
3 mm; a cue ball drawn frame by frame, whose strike and stop must be found; and a made-up
track, whose ball contact, cushion and stop must be read.

The gate's Python has no numpy or OpenCV, so without them every test here is skipped. Run with
uv run --with numpy --with scipy --with opencv-python-headless python -m unittest discover -s tools -p test_track.py
"""
import math
import pathlib
import sys
import unittest

try:
    import cv2
    import numpy as np
    import scipy  # noqa: F401  (track.py needs it)
    HAVE = True
except ImportError:
    HAVE = False

if HAVE:
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent / "film"))
    import track as T

NEED = "needs numpy, scipy and opencv-python-headless"
FLOOR, RAIL, BED, CUSHION, DARK = (40, 40, 120), (20, 30, 60), (40, 140, 50), (48, 165, 60), (10, 25, 12)
GLINT = {"gx": [0.0] * 6, "gy": [-0.42, 0.0, 0.0, 0.0, 0.0, 0.0]}
# on their spots but for the pink; the reds apart, two of them touching; the cue ball near a cushion
BALLS = [("yellow", None), ("green", None), ("brown", None), ("blue", None), ("black", None),
         ("pink", (0.80, 0.11)), ("red", (1.05, -0.30)), ("red", (1.20, 0.25)), ("red", (1.20 + 0.0525, 0.25)),
         ("red", (0.40, 0.55)), ("cue", (-0.55, 0.43))]


def true_camera():
    """About where the 1997 broadcast's camera is, with its stretch and its lens's bend."""
    cam = T.Camera.looking_at([7.9, -0.05, 4.5], [0.05, 0.0, 0.0], 4030.0, 1.26)
    return T.Camera(np.concatenate([cam.p[:8], [0.5]]))


FINE = 4


def _at(px, s):
    """Pixel centres in a picture drawn s times as large."""
    return np.round((np.asarray(px, float) + 0.5) * s - 0.5).astype(np.int32)


def _poly(img, cam, world, colour, s):
    cv2.fillPoly(img, [_at(cam.project(np.asarray(world, float)), s)], colour)


def _edge(a, b, n=40):
    t = np.linspace(0.0, 1.0, n)[:, None]
    return np.asarray(a, float) + t * (np.asarray(b, float) - np.asarray(a, float))


def _box(half_l, half_w, z_far, z_near=None):
    z_near = z_far if z_near is None else z_near
    return np.vstack([_edge([-half_l, -half_w, z_far], [-half_l, half_w, z_far]), _edge([-half_l, half_w, z_far], [half_l, half_w, z_near]),
                      _edge([half_l, half_w, z_near], [half_l, -half_w, z_near]), _edge([half_l, -half_w, z_near], [-half_l, -half_w, z_far])])


def draw_table(cam, s=1):
    """The table as the tracker reads it, drawn s times as large (OpenCV's own smoothing puts an
    edge up to half a pixel out, so the fine pictures are drawn large and shrunk): cloth on the
    bed and the cushion tops, a dark line under each side cushion's nose, the baulk cushion's
    dark face, the lit top of the top cushion, the baulk line and the D."""
    img = np.zeros((1080 * s, 1920 * s, 3), np.uint8)
    img[:] = FLOOR
    _poly(img, cam, _box(T.HALF_L + 0.18, T.HALF_W + 0.18, 0.04), RAIL, s)
    _poly(img, cam, _box(T.HALF_L + 0.065, T.HALF_W + 0.065, T.NOSE_H), CUSHION, s)
    _poly(img, cam, _box(T.HALF_L, T.HALF_W, 0.0, T.NOSE_H), BED, s)
    _poly(img, cam, np.vstack([_edge([-T.HALF_L, -T.HALF_W, T.NOSE_H], [-T.HALF_L, T.HALF_W, T.NOSE_H]),
                               _edge([-T.HALF_L, T.HALF_W, 0.0], [-T.HALF_L, -T.HALF_W, 0.0])]), DARK, s)
    for y in (-T.HALF_W, T.HALF_W):
        line = cam.project(_edge([-T.HALF_L, y, T.NOSE_H / 2], [T.HALF_L, y, T.NOSE_H / 2], 80))
        cv2.polylines(img, [_at(line, s)], False, DARK, 4 * s)
    marks = (52, 152, 62)
    cv2.polylines(img, [_at(cam.project(_edge([T.BAULK_X, -T.HALF_W, 0], [T.BAULK_X, T.HALF_W, 0])), s)], False, marks, 2 * s)
    a = np.radians(np.arange(90, 271, 2))
    arc = np.column_stack([T.BAULK_X + T.D_RADIUS * np.cos(a), T.D_RADIUS * np.sin(a), np.zeros(len(a))])
    cv2.polylines(img, [_at(cam.project(arc), s)], False, marks, 2 * s)
    return img


def draw_ball(img, cam, name, xy, s=1):
    """A ball as the tracker reads one: its shadow below, its body the size the camera makes it,
    and on a dark ball the lamp's reflection near the top."""
    c, m = cam.ball_axes(xy)
    th = np.radians(np.arange(0, 360, 5))
    ring = (m @ np.vstack([np.cos(th), np.sin(th)])).T
    rx, ry = abs(m[0, 0]), abs(m[1, 1])
    cv2.fillPoly(img, [_at(c + ring * 0.9 + [0, 0.45 * ry], s)], (12, 40, 14))
    body = cv2.cvtColor(np.uint8([[T.BODY[name]]]), cv2.COLOR_YCrCb2BGR)[0, 0]
    cv2.fillPoly(img, [_at(c + ring, s)], tuple(int(v) for v in body))
    if T.BODY[name][0] < 120:
        g = c + [GLINT["gx"][0] * rx, GLINT["gy"][0] * ry]
        cv2.fillPoly(img, [_at(g + ring * 0.22, s)], (250, 250, 250))


def shrink(img, s):
    return cv2.resize(img, None, fx=1.0 / s, fy=1.0 / s, interpolation=cv2.INTER_AREA)


def soften(img):
    return cv2.GaussianBlur(img, (0, 0), 1.0)


def balls():
    return [(name, np.array(T.SPOTS[name] if xy is None else xy, float)) for name, xy in BALLS]


@unittest.skipUnless(HAVE, NEED)
class CameraAndBalls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cam = true_camera()
        frame = draw_table(cls.cam, FINE)
        cls.bare = soften(shrink(frame, FINE))
        for name, xy in balls():
            draw_ball(frame, cls.cam, name, xy, FINE)
        cls.frame = soften(shrink(frame, FINE))
        cls.fit, cls.report, cls.glint, _, cls.spots = T.calibrate([cls.frame], cls.frame, cls.bare,
                                                                   ["yellow", "green", "brown", "blue", "black"], lambda *_: None)

    def test_the_lines_fit(self):
        for kind in ("left", "right", "baulk", "top", "baulk line", "D"):
            self.assertIn(kind, self.report)
            # three balls stand on the baulk line and the D, as in a film
            self.assertLess(self.report[kind]["rms_m"], 0.004 if kind in ("baulk line", "D") else 0.002, kind)

    def test_the_camera_maps_the_table_within_3_mm(self):
        xs, ys = np.meshgrid(np.linspace(-T.HALF_L + 0.03, T.HALF_L - 0.03, 15), np.linspace(-T.HALF_W + 0.03, T.HALF_W - 0.03, 9))
        grid = np.column_stack([xs.ravel(), ys.ravel()])
        back = self.fit.to_table(self.cam.ball_px(grid), T.R)
        self.assertLess(float(np.abs(back - grid).max()), 0.003)

    def test_every_ball_is_found_within_3_mm(self):
        found = T.Finder(self.fit, self.bare, GLINT).find(self.frame)
        self.assertEqual(len(found), len(BALLS))
        for name, xy in balls():
            near = min(found, key=lambda b: np.hypot(*(b["xy"] - xy)))
            self.assertEqual(near["ball"], name)
            self.assertLess(float(np.hypot(*(near["xy"] - xy))), 0.003, f"{name} at {xy}")

    def test_touching_balls_are_two_balls(self):
        found = T.Finder(self.fit, self.bare, GLINT).find(self.frame)
        pair = sorted((b for b in found if b["ball"] == "red" and abs(b["xy"][1] - 0.25) < 0.02), key=lambda b: b["xy"][0])
        self.assertEqual(len(pair), 2)
        self.assertAlmostEqual(float(pair[1]["xy"][0] - pair[0]["xy"][0]), 0.0525, delta=0.004)

    def test_the_colours_on_their_spots_are_reported_there(self):
        for name in ("yellow", "green", "brown", "blue", "black"):
            self.assertLess(float(np.hypot(*self.spots[name]["off_m"])), 0.003, name)

    def test_a_picture_that_is_not_the_table_is_refused(self):
        with self.assertRaises(Exception):
            T.calibrate([], np.full((1080, 1920, 3), 90, np.uint8), self.bare, [], lambda *_: None)


@unittest.skipUnless(HAVE, NEED)
class StrikeAndStop(unittest.TestCase):
    def test_a_drawn_cue_ball_gives_its_strike_and_stop(self):
        cam = true_camera()
        table = draw_table(cam)
        bare = soften(table)
        fnd = T.Finder(cam, bare)
        start, end = np.array([-0.6, 0.3]), np.array([0.7, -0.35])
        # at rest for 14 frames, then 20 frames of a slowing run, then at rest
        place = [start] * 14 + [start + (end - start) * (1 - (1 - k / 20) ** 2) for k in range(1, 21)] + [end] * 16

        def frames():
            for i, xy in enumerate(place):
                f = table.copy()
                draw_ball(f, cam, "cue", xy)
                draw_ball(f, cam, "yellow", np.array(T.SPOTS["yellow"]))
                yield 100 + i, soften(f)

        numbers, pos = T.cue_series(frames(), fnd)
        shots = T.strikes_and_stops(numbers, pos)
        self.assertEqual(len(shots), 1)
        self.assertEqual(shots[0]["strike"], 100 + 14)
        self.assertLessEqual(abs(shots[0]["stop"] - (100 + 34)), 1)
        self.assertTrue(shots[0]["seen_strike"] and shots[0]["seen_stop"])

    def test_a_shot_played_while_the_camera_was_away_is_not_seen(self):
        a, b = np.array([400.0, 300.0]), np.array([900.0, 600.0])
        numbers = list(range(0, 30)) + list(range(80, 110))
        shots = T.strikes_and_stops(numbers, np.array([a] * 30 + [b] * 30))
        self.assertEqual(len(shots), 1)
        self.assertFalse(shots[0]["seen_strike"])
        self.assertFalse(shots[0]["seen_stop"])
        self.assertEqual((shots[0]["strike"], shots[0]["stop"]), (30, 80))

    def test_a_ball_hidden_and_seen_again_in_place_has_not_been_played(self):
        a = np.array([400.0, 300.0])
        pos = np.array([a] * 20 + [[np.nan, np.nan]] * 10 + [a + 0.2] * 20)
        self.assertEqual(T.strikes_and_stops(list(range(50)), pos), [])

    def test_the_cue_laid_beside_the_ball_is_not_a_shot(self):
        # the white ferrule pulls the ball's lit centre a pixel and a half for half a second
        a, b = np.array([400.0, 300.0]), np.array([700.0, 500.0])
        run = [a + (b - a) * k / 10 for k in range(1, 10)]
        pos = np.array([a] * 20 + [a + [1.5, 0.0]] * 12 + run + [b] * 20)
        shots = T.strikes_and_stops(list(range(len(pos))), pos)
        self.assertEqual(len(shots), 1)
        self.assertEqual(shots[0]["strike"], 32)
        self.assertTrue(shots[0]["seen_strike"])

    def test_a_hand_is_not_taken_for_the_ball(self):
        last = np.array([400.0, 300.0])
        hand = {"c": np.array([470.0, 280.0]), "share": 3.4, "w": 6.5, "h": 5.3}
        knuckle = {"c": np.array([480.0, 300.0]), "share": 0.58, "w": 1.9, "h": 1.7}
        streak = {"c": np.array([330.0, 340.0]), "share": 1.3, "w": 2.6, "h": 2.4}
        self.assertIsNone(T.pick_cue([hand], last, 1))
        self.assertIs(T.pick_cue([hand, streak], last, 1), streak)
        # a ball-shaped part of the hand that was there a frame ago is known by that
        self.assertEqual(T.carried_on([hand, knuckle, streak], [np.array([480.5, 300.2])]), [knuckle])


@unittest.skipUnless(HAVE, NEED)
class Events(unittest.TestCase):
    def track(self):
        """Along +x at 2 m/s into a red, off it at 60 degrees and 1 m/s to the left cushion, back
        off that slowing to a stop: 25 points a second."""
        start = np.array([0.0, 0.0])
        red = np.array([0.5, 0.02])
        s_c = red[0] - math.sqrt((2 * T.R) ** 2 - red[1] ** 2)
        contact = np.array([s_c, 0.0])
        t_c = s_c / 2.0
        u1 = np.array([math.cos(math.radians(60)), math.sin(math.radians(60))])
        wall = T.HALF_W - T.R
        t_w = t_c + (wall - contact[1]) / u1[1] / 1.0
        at_wall = contact + u1 * (t_w - t_c)
        u2 = np.array([u1[0], -u1[1]])
        t, xy = [], []
        for k in range(1, 120):
            tk = k / 25.0 - 0.013
            if tk <= t_c:
                p = start + np.array([2.0 * tk, 0.0])
            elif tk <= t_w:
                p = contact + u1 * (tk - t_c)
            else:
                d = tk - t_w
                p = at_wall + u2 * (0.8 * min(d, 2.0) - 0.2 * min(d, 2.0) ** 2)
            t.append(tk)
            xy.append(p)
        return np.array(t), np.array(xy), start, red, contact, t_c, at_wall, t_w

    def test_the_first_ball_the_cushion_and_the_stop(self):
        t, xy, start, red, contact, t_c, at_wall, t_w = self.track()
        others = [("red", red), ("black", np.array(T.SPOTS["black"]))]
        hit = T.first_contact(t, xy, start, others)
        self.assertEqual(hit["index"], 0)
        self.assertLess(float(np.hypot(*(hit["r"] - contact))), 0.003)
        self.assertAlmostEqual(hit["t"], t_c, delta=0.01)
        self.assertAlmostEqual(hit["speed"], 2.0, delta=0.05)
        later = t > hit["t"]
        events = T.read_events(np.concatenate([[hit["t"]], t[later]]), np.vstack([hit["r"], xy[later]]), hit["r"], others, 0)
        self.assertEqual([e["kind"] for e in events], ["cushion", "stop"])
        cushion, stop = events
        self.assertEqual(cushion["with"], "left")
        self.assertLess(abs(cushion["off_m"]), 0.003)
        self.assertLess(float(np.hypot(*(cushion["r"] - at_wall))), 0.005)
        self.assertAlmostEqual(cushion["t"], t_w, delta=0.03)
        self.assertLess(float(np.hypot(*(stop["r"] - xy[-1]))), 0.002)

    def test_a_ball_passed_touching_is_met_and_one_run_through_is_not(self):
        t = np.arange(40) / 25.0
        xy = np.column_stack([0.05 * np.arange(40), np.zeros(40)])
        brushed = T.passed_by(t, xy, np.array([1.0, 2 * T.R + 0.003]), 0.0, 9.0)
        self.assertTrue(brushed["touching"])
        self.assertAlmostEqual(brushed["t"], 0.8, delta=0.001)
        self.assertAlmostEqual(brushed["gap"], 0.003, delta=0.0005)
        # the cue ball's centre crosses 1 cm from where the ball lay: it was no longer there
        through = T.passed_by(t, xy, np.array([1.0, 0.01]), 0.0, 9.0)
        self.assertFalse(through["touching"])
        self.assertLess(through["gap"], -0.04)
        self.assertIsNone(T.passed_by(t, xy, np.array([1.0, 0.2]), 0.0, 9.0))

    def test_nothing_is_met_after_the_stop_or_where_the_track_was_lost(self):
        t = np.arange(40) / 25.0
        xy = np.column_stack([0.05 * np.arange(40), np.zeros(40)])
        place = np.array([1.0, 2 * T.R + 0.003])
        self.assertIsNone(T.passed_by(t, xy, place, 0.0, 0.7))
        self.assertIsNone(T.passed_by(t, xy, place, 0.9, 9.0))
        lost = (t < 0.6) | (t > 1.0)
        self.assertIsNone(T.passed_by(t[lost], xy[lost], place, 0.0, 9.0))

    def test_where_the_track_comes_to_touch_a_ball_named_by_hand(self):
        t, xy, start, red, contact, t_c, at_wall, t_w = self.track()
        # off the red the track runs at 60 degrees: a second ball stands on that line
        u1 = np.array([math.cos(math.radians(60)), math.sin(math.radians(60))])
        second = contact + u1 * 0.4 + np.array([u1[1], -u1[0]]) * 0.02
        met = T.reaches(t, xy, second, t_c, 9.0)
        s = 0.4 - math.sqrt((2 * T.R) ** 2 - 0.02 ** 2)
        self.assertLess(float(np.hypot(*(met["r"] - (contact + u1 * s)))), 0.003)
        self.assertAlmostEqual(met["t"], t_c + s / 1.0, delta=0.01)
        self.assertAlmostEqual(met["heading_deg"], 60.0, delta=1.0)
        self.assertIsNone(T.reaches(t, xy, second + np.array([u1[1], -u1[0]]) * 0.06, t_c, 9.0))
        self.assertIsNone(T.reaches(t, xy, second, t_c, t_c + 0.1))

    def test_balls_met_given_by_hand(self):
        # the track took its first turn for ball a and its second for ball b; the frames show a met at the second, b later
        a, b, c = np.array([1.0, 0.08]), np.array([1.04, 0.0]), np.array([0.5, 0.5])
        t = np.arange(50) / 25.0
        xy = np.column_stack([1.2 - 0.1 * t, np.zeros(50)])

        def read():
            return [{"kind": "ball", "t": 0.1, "r": np.array([1.4, 0.0]), "with": "black", "ball_at": np.array([1.45, 0.0])},
                    {"kind": "ball", "t": 0.56, "r": np.array([1.08, 0.09]), "with": "red", "ball_at": a},
                    {"kind": "ball", "t": 0.65, "r": np.array([1.05, 0.085]), "with": "red", "ball_at": b},
                    {"kind": "stop", "t": 1.9, "r": np.array([1.03, -0.04])}]
        events = read()
        T.met_by_hand(events, [{"ball": "red", "at": b, "t": 0.92}, {"ball": "red", "at": a, "t": 0.66}], t, xy, first=1)
        events.sort(key=lambda e: e["t"])
        self.assertEqual([(e["kind"], e["t"]) for e in events], [("ball", 0.1), ("bend", 0.56), ("ball", 0.65), ("ball", 0.92), ("stop", 1.9)])
        self.assertNotIn("ball_at", events[1])
        self.assertIn("hand.met", events[1]["note"])
        self.assertIs(events[2]["ball_at"], a)
        self.assertIn("given by hand", events[2]["note"])
        # no turn at 0.92 s: the contact is put on the track there
        self.assertIs(events[3]["ball_at"], b)
        self.assertLess(float(np.hypot(*(events[3]["r"] - [1.108, 0.0]))), 1e-9)
        self.assertIn("no change of direction seen", events[3]["note"])
        # the first ball is never another's, and a turn already that ball's at that time stays as read
        events = read()
        T.met_by_hand(events, [{"ball": "red", "at": c, "t": 0.1}, {"ball": "red", "at": a, "t": 0.57}], t, xy, first=1)
        self.assertEqual(events[0]["with"], "black")
        self.assertEqual([e["kind"] for e in events], ["ball", "ball", "ball", "stop", "ball"])
        self.assertIs(events[1]["ball_at"], a)
        self.assertIs(events[4]["ball_at"], c)

    def test_moved_balls_paired_by_hand(self):
        # two reds side by side: one is knocked on into the other's place, the other runs far
        struck, far, still = np.array([0.9656, -0.0269]), np.array([0.9114, -0.0389]), np.array([0.54, 0.27])
        others = [{"ball": "red", "xy": still, "after": still}, {"ball": "red", "xy": far}, {"ball": "red", "xy": struck},
                  {"ball": "pink", "xy": np.array([0.8, 0.0])}]
        after = [{"ball": "red", "xy": np.array([0.9717, -0.0734])}, {"ball": "red", "xy": np.array([0.522, -0.1726])},
                 {"ball": "pink", "xy": np.array([0.8, 0.0])}]
        pairs = [{"from": [0.966, -0.027], "to": [0.972, -0.073]}, {"from": [0.911, -0.039], "to": [0.522, -0.173]}]
        self.assertEqual(T.paired_by_hand(others, after, [0, 1, 2], pairs), {2: 0, 1: 1})
        self.assertEqual(T.paired_by_hand(others, after, [0, 1, 2], pairs[1:]), {1: 1})
        self.assertEqual(T.paired_by_hand(others, after, [0, 1, 2], []), {})
        for wrong in ({"from": [0.3, 0.3], "to": [0.972, -0.073]}, {"from": [0.966, -0.027], "to": [0.3, 0.3]},
                      {"from": [0.54, 0.27], "to": [0.522, -0.173]}):
            with self.assertRaises(SystemExit):
                T.paired_by_hand(others, after, [0, 1, 2], [wrong])
        # a place already taken is not given twice
        with self.assertRaises(SystemExit):
            T.paired_by_hand(others, after, [0, 1, 2], [pairs[0], {"from": [0.911, -0.039], "to": [0.972, -0.073]}])

    def test_a_strike_given_by_hand_is_said_to_be(self):
        by_hand = T.strike_note(False, True, 157.92)
        self.assertIn("given by hand (hand.strike_s)", by_hand)
        self.assertNotIn("earliest", by_hand)
        self.assertIn("157.92", by_hand)
        self.assertIn("earliest it can have been", T.strike_note(False, False, 157.92))
        self.assertNotIn("not seen", T.strike_note(True, False, 10.0))


class Film:
    """Frames held in memory, handed out as track.py's Video does."""
    fps = 25.0

    def __init__(self, frames):
        self.frames = frames

    def frame(self, i):
        return self.frames[i]


@unittest.skipUnless(HAVE, NEED)
class Following(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cam = true_camera()
        cls.table = draw_table(cls.cam)
        cls.fnd = T.Finder(cls.cam, soften(cls.table))

    def picture(self, *balls):
        f = self.table.copy()
        for name, xy in balls:
            draw_ball(f, self.cam, name, np.asarray(xy, float))
        return soften(f)

    def ball(self, name, xy):
        return {"ball": name, "xy": np.asarray(xy, float), "px": self.cam.ball_px(np.asarray(xy, float))[0]}

    def test_which_colours_tell_a_ball_from_the_cue_ball(self):
        cloth = np.array([110.0, 103.0, 95.0])
        for name in ("red", "yellow", "brown", "blue", "pink"):
            self.assertTrue(T.told_by_colour(np.array(T.BODY[name], float) - cloth, cloth), name)
        for name in ("black", "green", "cue"):
            self.assertFalse(T.told_by_colour(np.array(T.BODY[name], float) - cloth, cloth), name)
        self.assertIsNone(T.cue_likeness(np.array(T.BODY["green"], float) - cloth, cloth))
        self.assertGreater(T.cue_likeness(np.array(T.BODY["black"], float) - cloth, cloth), 0.9)
        self.assertLess(T.cue_likeness(np.array(T.BODY["red"], float) - cloth, cloth), 0.5)

    def test_a_struck_ball_is_followed_and_not_the_cue_ball(self):
        cue = [np.array([0.44 + 0.01 * k, -0.02 - 0.05 * k]) for k in range(8)]
        where = {k: self.cam.ball_px(cue[k])[0] for k in range(8)}
        for name in ("red", "black", "green"):
            at = [np.array([0.5 + 0.06 * k, 0.1 + 0.02 * k]) for k in range(8)]
            film = Film([self.picture((name, at[k]), ("cue", cue[k]), ("blue", (0.0, 0.0))) for k in range(8)])
            layout = [self.ball(name, at[0]), self.ball("blue", (0.0, 0.0))]
            run = T.follow_ball(film, self.fnd, 0, 0, 7, layout[0], layout, where)
            if name == "green":
                self.assertIsNone(run)
                continue
            self.assertGreaterEqual(len(run), 6, name)
            for p in run:
                self.assertLess(float(np.hypot(*(self.cam.to_table([p["px"]], T.R)[0] - at[p["frame"]]))), 0.02, (name, p["frame"]))

    def test_the_cue_ball_is_not_followed_for_a_black(self):
        # a black gone from the picture at once (as into a pocket's shadow), the cue ball running on
        # from beside its place: by chroma a cue ball is as black as the black
        at = np.array([0.5, 0.1])
        cue = [at + [-0.03, -0.05] + np.array([0.01, -0.06]) * k for k in range(7)]
        film = Film([self.picture(("black", at), ("cue", cue[0]))] + [self.picture(("cue", cue[k])) for k in range(1, 7)])
        layout = [self.ball("black", at)]
        where = {k: self.cam.ball_px(cue[k])[0] for k in range(7)}
        self.assertEqual(T.follow_ball(film, self.fnd, 0, 0, 6, layout[0], layout, where), [])
        # nor where the cue ball's place is not known: those frames give no point
        self.assertEqual(T.follow_ball(film, self.fnd, 0, 0, 6, layout[0], layout, {}), [])
        red = Film([self.picture(("red", at), ("cue", cue[0]))] + [self.picture(("red", at + [0.05 * k, 0.0]), ("cue", cue[k])) for k in range(1, 7)])
        self.assertGreaterEqual(len(T.follow_ball(red, self.fnd, 0, 0, 6, self.ball("red", at), [self.ball("red", at)], {})), 5)

    def test_a_fast_ball_across_the_picture_is_a_thin_streak(self):
        # shot 22 of the 1997 break at 2.7 m/s; a cue's ferrule
        streak, ferrule = {"share": 0.93, "w": 3.1, "h": 1.2}, {"share": 0.2, "w": 1.6, "h": 0.5}
        self.assertFalse(T.streak_like(streak))
        self.assertTrue(T.thin_streak(streak))
        self.assertFalse(T.thin_streak(ferrule))
        self.assertFalse(T.thin_streak({"share": 0.75, "w": 1.9, "h": 1.6}))

    def test_a_place_with_only_shadow_on_it_has_no_ball(self):
        at = np.array([1.0, 0.1])
        red = self.ball("red", at)
        rest = self.fnd.ycc(self.picture(("red", at)))
        beside = self.picture(("red", at), ("cue", at + [0.0, 2 * T.R + 0.004]))
        self.assertIs(T.lies_there(self.fnd, rest, self.fnd.ycc(beside), red), True)
        gone = self.table.copy()
        m = self.fnd.axes(red["px"])
        cv2.ellipse(gone, (int(red["px"][0]), int(red["px"][1])), (int(abs(m[0, 0])), int(abs(m[1, 1]))), 0, 0, 360, (16, 56, 20), -1)
        self.assertIs(T.lies_there(self.fnd, rest, self.fnd.ycc(soften(gone)), red), False)
        black = self.ball("black", at)
        self.assertIsNone(T.lies_there(self.fnd, self.fnd.ycc(self.picture(("black", at))), self.fnd.ycc(soften(gone)), black))

    def rolling(self):
        """At rest for 6 frames, then 12 frames at 4 mm a frame across the table."""
        start = np.array([0.3, -0.2])
        return start, [start] * 6 + [start + [0.0, 0.004 * k] for k in range(1, 13)]

    def test_no_point_is_made_in_frames_given_as_hidden(self):
        start, place = self.rolling()
        film = Film([self.picture(("cue", xy)) for xy in place])
        pts = T.follow_cue(film, self.fnd, 0, 17, self.cam.ball_px(start)[0], [], skip={9, 10, 11, 12})
        self.assertEqual([p["frame"] for p in pts if p["px"] is None], [9, 10, 11, 12])
        for p in pts:
            if p["px"] is not None:
                self.assertLess(float(np.hypot(*(self.cam.to_table([p["px"]], T.R)[0] - place[p["frame"]]))), 0.003, p["frame"])

    def test_a_rolling_ball_does_not_jump(self):
        # hidden for five frames while something white lies 7 cm on, then at rest 1.5 cm on
        start, place = self.rolling()
        last = place[-1]
        frames = [self.picture(("cue", xy)) for xy in place]
        frames += [self.picture(("cue", last + [0.0, 0.07]))] * 5 + [self.picture(("cue", last + [0.0, 0.015]))] * 10
        pts = {p["frame"]: p for p in T.follow_cue(Film(frames), self.fnd, 0, len(frames) - 1, self.cam.ball_px(start)[0], [])}
        self.assertEqual([i for i in range(18, 23) if pts[i]["px"] is not None], [])
        for i in range(23, 30):
            self.assertLess(float(np.hypot(*(self.cam.to_table([pts[i]["px"]], T.R)[0] - (last + [0.0, 0.015])))), 0.003, i)

    def test_how_far_a_rolling_ball_can_have_got(self):
        # shot 18 of the 1997 break: 7.5 cm/s when a head hid it; a collar on its line; found at rest
        trail = [(k, np.array([0.9 - 0.003 * k, 0.27]), "outline" if k < 7 else "streak") for k in range(8)]
        v = T.rolling_pace(trail, 25.0)
        self.assertAlmostEqual(v, 0.075, delta=0.001)
        self.assertFalse(T.can_be_rolling(False, 0.34, v, 0.28))
        self.assertFalse(T.can_be_rolling(False, 0.10, v, 1.48))
        self.assertTrue(T.can_be_rolling(True, 0.058, v, 1.64))
        self.assertIsNone(T.rolling_pace(trail[:7], 25.0))
        self.assertIsNone(T.rolling_pace([(k, p, "streak") for k, p, _ in trail], 25.0))
        self.assertIsNone(T.rolling_pace([(k, np.array([0.9, 0.27]), "outline") for k in range(8)], 25.0))


if __name__ == "__main__":
    unittest.main()
