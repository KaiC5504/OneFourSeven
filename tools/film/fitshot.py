# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Fit a filmed shot: the cue speed and tip offset that best reproduce its measured cushions and cannon.

The measurements are docs/calibration/films/shot_<n>.json (docs/calibration/targets.md, the filmed
shots). Needs the Release ofs_sim_cli (build/windows-physics, or the one OFS_SIM_CLI names). Working
files go to build/film-fit.

A break's shot (docs/calibration/films/osullivan_1997/README.md: it has `seen` and `named`) is
fitted to the practice design's 7.2 instead: the pot, the cue ball's balls and its staying on the
table are required; its cushions, stopping place, heading off the first ball, the track between and
times are scored; the edit's labels and the least spin decide what the film leaves open. Where the
other balls come to rest is scored weakly, in a second search that keeps the cue ball's stop. The
object ball is sent into the range of directions that drop on our table (found on the simulator), at
its filmed run where that was tracked, and where in that range is part of the fit. Cushions are read
as C15 reads them (core/tests/calibration/test_c15_filmed_break.cpp): one wherever the cue ball's
heading turns by 5 degrees or more. When no strike meets the required points, the ball in the way
is moved within the measuring error.

usage: uv run tools/film/fitshot.py docs/calibration/films/shot_7.json [--params=FILE] [--max=6.5]
           [--tip-x=lo,hi] [--tip-y=lo,hi]
"""
import copy, json, math, os, random, subprocess, sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

REPO = Path(__file__).resolve().parents[2]
FILMS = REPO / "docs/calibration/films"
HERE = REPO / "build/film-fit"
HERE.mkdir(parents=True, exist_ok=True)
CLI = Path(os.environ.get("OFS_SIM_CLI") or REPO / "build/windows-physics/tools/sim_cli/Release/ofs_sim_cli.exe")
R = 0.02625
HALF_L, HALF_W = 1.7845, 0.889
CUSHIONS = {"right": (1, -(HALF_W - R)), "left": (1, HALF_W - R), "baulk": (0, -(HALF_L - R)), "top": (0, HALF_L - R)}

# A break's loss, in the units the film's errors and the standard suggest. Times are weak: the 1997
# cloth was slower than ours, so places win over times.
PLACE_M, HEADING_DEG, TIME_S = 0.05, 5.0, 0.3
HEADING_PLACE_M = 0.007  # how well the two places that give the heading off the first ball are known
ORDER_COST = 60.0
REQUIRED_COST = 1000.0
# The edit's labels are a hint, never a measurement: the next band costs about what 4 cm of stop does.
# The margin keeps a fitted tip off a band's edge, so the strip's words read as the edit's.
PRIOR_WEIGHT, PRIOR_UNIT, PRIOR_MARGIN, PACE_SLACK = 0.3, 0.1, 0.03, 0.1
LEAST_SPIN = 0.5
PACE_EXPONENT = 1.5  # game/scripts/input/pull_control.gd, POWER_EXPONENT
MEASURING_ERROR_M = 0.015
STOP_STANDARD_M = 0.15
# Where the other balls come to rest: weak, the cue ball and the pot being what a viewer follows. A
# ball 16 cm from the film's costs what 5 cm of the cue ball's stop does; one further off than
# OTHERS_CAP places, or one of ours that drops, counts as that far.
OTHERS_WEIGHT, OTHERS_CAP = 0.1, 10.0
# They are fitted after the cue ball: a second search is made when some ball rests further than
# OTHERS_WORTH_M from the film's, and it may put the cue ball's stop no further from the film's than
# STOP_KEEP_M, or than the first search left it.
OTHERS_WORTH_M, STOP_KEEP_M, STOP_KEEP_STEP_M = 0.01, 0.05, 0.002
# fit_opening()'s trials: how far one moves the strike (a fraction of the speed, the tip offsets,
# across the pot's range), and what a second of the cue ball spinning on the spot after every ball
# has stopped costs, which only chooses between openings that fit as well.
OPENING_STEP, SPIN_ON_COST = (0.02, 0.01, 0.01, 0.05), 0.05
CUSHION_TURN_DEG = 5.0  # C15's kCushionTurnDeg
LYING_AGAINST_M = 0.12  # centres this near a struck ball count as that ball
# The track between the events: the mean of the film's points' distances from ours, weighed as this
# many places.
PATH_WEIGHT = 3.0
# The cue ball's measured speed into the first ball: weak, since a slower cloth would want more
# pace for the same shot. This far off, as a fraction, costs one place.
SPEED_SLACK = 0.15
# Where in the range of directions that drop the object ball is sent: a tracked run is good to about
# this; untracked, the edge of the range costs one place.
OBJECT_HEADING_DEG = 2.0
WINDOW_SPEEDS = [0.2 * 1.3 ** k for k in range(14)]
# A ball last seen still rolling is taken to reach a cushion it would reach on any cloth this slow or faster.
SLOWEST_CLOTH = 0.02
STILL_MOVING_M_S = 0.05
LAST_SEEN_M_S = 0.1
MIN_SPEED = 0.2
KISS_SPAN_DEG = 6.0
# A part of the strike is the film's when moving it this far (of the miscue limit, or of the pace),
# the pace fitted again, costs the film's terms this much: about 5 cm of stop.
DECIDED_STEP, DECIDED_PACE, DECIDED_COST = 0.2, 0.15, 1.0
# A search from the middle of the pot's range that ends worse than this (a stop 15 cm off costs 9)
# sets out again from across the range: a cannon long after the pot can turn on where in the pocket
# the ball is sent, and no strike aimed at the middle comes near it.
WIDER_ABOVE = 9.0
WIDER_AIMS = (0.1, 0.3, 0.7, 0.9)
SEEN = ("all", "start and finish", "start, finish and part of the run")
# Fractions of the miscue limit: height is tip_y (top positive), side tip_x (right positive).
INF = float("inf")
HEIGHTS = {"high": (0.45, INF), "mid-high": (0.10, 0.45), "centre": (-0.10, 0.10), "mid-low": (-0.45, -0.10),
           "low": (-INF, -0.45)}
SIDES = {"right": (0.35, INF), "touch right": (0.08, 0.35), "centre": (-0.08, 0.08), "touch left": (-0.35, -0.08),
         "left": (-INF, -0.35)}


def table_pockets():
    """(name, drop centre) in the simulator's pocket order; the baulk end is `baulk_`, not `bottom_`."""
    shape = json.loads((REPO / "core/data/table_shape.json").read_text(encoding="utf-8"))
    return [(p["name"].replace("bottom_", "baulk_"), p["drop_centre"]) for p in shape["pockets"]]


POCKETS = table_pockets()
SHAPE = json.loads((REPO / "core/data/table_shape.json").read_text(encoding="utf-8"))


def nose_of_arc(arc):
    """The cushion a jaw belongs to, as C15 names it: its centre lies beyond that nose's line."""
    c = arc["centre"]
    if abs(c[0]) > SHAPE["dimensions"]["playing_length_m"] / 2.0:
        return "top" if c[0] > 0.0 else "baulk"
    return "left" if c[1] > 0.0 else "right"


def nose_of_line(line):
    """(cushion, jaw) of a line of the outline, as C15 names it: a pocket's facing belongs to the jaw it runs on from."""
    n = line["normal"]
    if abs(n[0]) > 0.999 or abs(n[1]) > 0.999:
        if abs(n[0]) >= abs(n[1]):
            return ("top" if n[0] < 0.0 else "baulk"), False
        return ("left" if n[1] < 0.0 else "right"), False
    for arc in SHAPE["arcs"]:
        for p in (line["p1"], line["p2"]):
            if abs(math.hypot(p[0] - arc["centre"][0], p[1] - arc["centre"][1]) - arc["radius"]) < 1e-4:
                return nose_of_arc(arc), True
    return "facing", True


def wrap_deg(a):
    return (a + 180.0) % 360.0 - 180.0


def table_values(params=None):
    return json.loads(Path(params or REPO / "core/data/table_params.json").read_text(encoding="utf-8"))["values"]


def number(v, keys):
    """A measurement given as a bare number or as a dict under one of `keys`; None when absent."""
    if v is None or isinstance(v, (int, float)):
        return v
    return next((float(v[k]) for k in keys if isinstance(v, dict) and v.get(k) is not None), None)


def height_of(f):
    if abs(f) < 0.10:
        return "centre"
    return ("mid-" if abs(f) <= 0.45 else "") + ("high" if f > 0 else "low")


def side_of(f):
    if abs(f) < 0.08:
        return "centre"
    return ("touch " if abs(f) <= 0.35 else "") + ("right" if f > 0 else "left")


def outside(f, band, margin=0.0):
    """How far `f` lies outside `band` shrunk by `margin` at each finite edge."""
    lo, hi = band
    return max(lo + margin - f, f - (hi - margin), 0.0)


def label(v):
    return " ".join(str(v).lower().replace("_", " ").split()) if v is not None else None


def pace_of(speed, max_speed):
    return min(max(speed / max_speed, 0.0), 1.0) ** (1.0 / PACE_EXPONENT)


def rail_of(r):
    return min(CUSHIONS, key=lambda name: abs(r[CUSHIONS[name][0]] - CUSHIONS[name][1]))


def position(rec, ball, t, values):
    """Where `ball` is at time `t` in a simulated record, from the segment it is in (the nap left out)."""
    segs = rec["segments"][ball]
    seg = segs[0]
    for s in segs:
        if s["t0"] <= t + 1e-12:
            seg = s
    st, dt = seg["start"], max(t - seg["t0"], 0.0)
    r, v = st["r"], st["v"]
    if st["motion"] == "sliding":
        w = st["w"]
        u = (v[0] - R * w[1], v[1] + R * w[0])
        a = values["slide_friction"] * values["gravity_m_s2"]
    elif st["motion"] == "rolling":
        u = v
        a = values["roll_friction"] * values["gravity_m_s2"]
        sp = math.hypot(v[0], v[1])
        dt = min(dt, sp / a) if a > 0 else dt
    else:
        return list(r[:2])
    n = math.hypot(u[0], u[1])
    ux, uy = (u[0] / n, u[1] / n) if n > 1e-12 else (0.0, 0.0)
    return [r[0] + v[0] * dt - 0.5 * a * ux * dt * dt, r[1] + v[1] * dt - 0.5 * a * uy * dt * dt]


def velocity(rec, ball, t, values, before=False):
    """`ball`'s velocity at time `t`, as position() places it; `before` reads the segment that ends at t."""
    segs = rec["segments"][ball]
    seg = segs[0]
    for s in segs:
        if s["t0"] <= (t - 1e-9 if before else t + 1e-12):
            seg = s
    st, dt = seg["start"], max(t - seg["t0"], 0.0)
    v = st["v"]
    if st["motion"] == "sliding":
        w = st["w"]
        u = (v[0] - R * w[1], v[1] + R * w[0])
        a = values["slide_friction"] * values["gravity_m_s2"]
    elif st["motion"] == "rolling":
        u = v
        a = values["roll_friction"] * values["gravity_m_s2"]
        sp = math.hypot(v[0], v[1])
        dt = min(dt, sp / a) if a > 0 else dt
    else:
        return [0.0, 0.0]
    n = math.hypot(u[0], u[1])
    ux, uy = (u[0] / n, u[1] / n) if n > 1e-12 else (0.0, 0.0)
    return [v[0] - a * ux * dt, v[1] - a * uy * dt]


def align(ours, film, exact):
    """Match the cue ball's cushions to the film's by name, in order. Returns the matched index pairs
    and the cost in cushions: the edit distance when the whole run was seen, else the film's cushions
    that ours lacks (cushions nobody saw are no fault)."""
    if not exact:
        pairs, i = [], 0
        for k, name in enumerate(film):
            while i < len(ours) and ours[i] != name:
                i += 1
            if i == len(ours):
                return pairs, len(film) - len(pairs)
            pairs.append((i, k))
            i += 1
        return pairs, 0
    n, m = len(ours), len(film)
    d = [[i + k if i == 0 or k == 0 else 0 for k in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for k in range(1, m + 1):
            d[i][k] = min(d[i - 1][k] + 1, d[i][k - 1] + 1, d[i - 1][k - 1] + (ours[i - 1] != film[k - 1]))
    pairs, i, k = [], n, m
    while i and k:
        if ours[i - 1] == film[k - 1] and d[i][k] == d[i - 1][k - 1]:
            pairs.append((i - 1, k - 1))
            i, k = i - 1, k - 1
        elif d[i][k] == d[i - 1][k] + 1:
            i -= 1
        elif d[i][k] == d[i][k - 1] + 1:
            k -= 1
        else:
            i, k = i - 1, k - 1
    return pairs[::-1], d[n][m]


class ByHand(tuple):
    """A cushion measured by hand off a camera the tracker does not read: (name, place, time) as a
    tracked one is, its time counted from the first ball even when the film does not show the
    strike, and `how` it was measured."""

    def __new__(cls, name, r, t, how):
        self = super().__new__(cls, (name, [float(r[0]), float(r[1])], t))
        self.how = how
        return self


class Shot:
    def __init__(self, path, tag="s", data=None):
        self.path = path
        self.d = data if data is not None else json.loads(Path(path).read_text(encoding="utf-8"))
        self.tag = tag
        balls = self.d["balls"]
        cue = next(b for b in balls if b["ball"] == "cue")
        rest = [b for b in balls if b["ball"] != "cue"]
        self.balls = [cue] + rest
        counts = {}
        self.start = []
        for b in self.balls:
            i = counts.get(b["ball"], 0)
            counts[b["ball"]] = i + 1
            # a ball measured a fraction inside a cushion lies against it; the game refuses one past the nose
            self.start.append({"ball": b["ball"], "index": i,
                               "r": [max(R - HALF_L, min(HALF_L - R, float(b["r"][0]))), max(R - HALF_W, min(HALF_W - R, float(b["r"][1])))]})
        # balls measured overlapping lie touching: the later one moves out along the line of centres,
        # as the simulator would move it (and warn at every shot)
        for i in range(len(self.start)):
            for j in range(i + 1, len(self.start)):
                a, b = self.start[i]["r"], self.start[j]["r"]
                gap = math.hypot(b[0] - a[0], b[1] - a[1])
                if gap < 2 * R:
                    k = (2 * R + 2e-6) / gap
                    self.start[j]["r"] = [round(a[0] + (b[0] - a[0]) * k, 7), round(a[1] + (b[1] - a[1]) * k, 7)]
        self.cue = self.start[0]["r"]
        ob = self.d["object_ball"]
        self.object = self.index_of(ob["ball"], ob.get("r"))
        self.object_r = self.start[self.object]["r"]
        self.potted = bool(ob.get("potted"))
        self.pocket = ob.get("pocket")
        ev = self.d["events"]
        balls_hit = [e for e in ev if e["kind"] == "ball"]
        t_cannon = balls_hit[-1]["t"] if len(balls_hit) > 1 else 1e9

        def turns(e):
            a, b = e.get("heading_in_deg"), e.get("heading_out_deg")
            return a is None or b is None or abs((b - a + 180.0) % 360.0 - 180.0) >= 5.0

        # cushions before the cannon; a ball running along a cushion and touching it again is not one
        self.cushions = [(e["with"], e["r"], e["t"]) for e in ev
                         if e["kind"] == "cushion" and e["t"] < t_cannon and turns(e)]
        self.t_first = balls_hit[0]["t"] if balls_hit else 0.0
        self.cannon = balls_hit[-1] if len(balls_hit) > 1 else None
        self.cannon_i = self.index_of(self.cannon["with"], None, near=self.cannon["r"]) if self.cannon else None
        self.allowed = {self.index_of(e["with"], None, near=e["r"]) for e in balls_hit[1:]}
        # balls lying against the cannon ball count as reaching it
        self.pack = set()
        if self.cannon_i is not None:
            c = self.start[self.cannon_i]["r"]
            self.pack = {i for i, b in enumerate(self.start)
                         if i > 0 and math.hypot(b["r"][0] - c[0], b["r"][1] - c[1]) < 0.12}
        self.object_heading = ob.get("heading_out_deg")
        stops = [e for e in ev if e["kind"] == "stop" and label(e.get("with") or "cue").split()[0] == "cue"]
        self.stop = (stops[-1]["r"], stops[-1]["t"]) if stops else None
        self.seen = self.d.get("seen")
        self.break_shot = "seen" in self.d or "named" in self.d
        self.values, self.starts = None, 4
        # off only for free_of_speed(), which asks what pace our table wants for the shot
        self.speed_held = True
        # off only for fit_break()'s first search, which settles the cue ball before the other balls are weighed
        self.others_held, self.stop_keep = True, None
        if self.break_shot:
            self.read_break(ev, balls_hit, turns)

    def read_break(self, ev, balls_hit, turns):
        if self.seen not in SEEN:
            raise ValueError("%s: seen is %r, not one of: %s" % (self.tag, self.seen, "; ".join(SEEN)))
        if self.object is None or not self.potted or not self.pocket:
            raise ValueError(f"{self.tag}: a break's object_ball must be in the layout, with potted true and its pocket")
        if self.stop is None:
            raise ValueError(f"{self.tag}: a break's shot needs the cue ball's stop event")
        self.named = self.d.get("named") or {}
        self.first_seen = bool(balls_hit)
        self.cue_speed_before = number(self.d.get("cue_speed_before"), ("speed", "speed_m_s", "v", "value"))
        self.after_heading = number(self.d.get("after_contact"), ("heading_deg", "heading_out_deg", "heading"))
        # a heading read over a centimetre or two of travel is only as good as the two places it joins
        self.after_heading_err = HEADING_DEG
        after = self.d.get("after_contact")
        if isinstance(after, dict) and isinstance(after.get("speed"), (int, float)):
            run = after["speed"] * (after.get("over_s") if isinstance(after.get("over_s"), (int, float)) else 0.12)
            self.after_heading_err = max(HEADING_DEG, math.degrees(math.atan2(HEADING_PLACE_M, max(run, 1e-6))))
        self.moved = self.d.get("moved") or []
        self.pocket_i = min(range(len(POCKETS)), key=lambda i: math.hypot(POCKETS[i][1][0] - self.pocket[0],
                                                                         POCKETS[i][1][1] - self.pocket[1]))
        self.pocket_name = POCKETS[self.pocket_i][0]
        drop = POCKETS[self.pocket_i][1]
        self.centre_heading = math.degrees(math.atan2(drop[1] - self.object_r[1], drop[0] - self.object_r[0]))

        def ball_of(e):
            # where the ball lay, not where the cue ball met it: in a pack the nearest red to the contact can be another
            return self.index_of(e["with"], None, near=e.get("ball_at") or e["r"])

        # a strike inside a cutaway: the first ball event on film is not the first ball met, and the
        # times count from the earliest the strike can have been
        if self.seen != "all" and self.d["object_ball"].get("aim_heading_deg") is None:
            self.first_seen, self.t_first = False, 0.0
        # the first ball met is the object ball unless the film shows a kiss on the way to it
        self.first_i = (ball_of(balls_hit[0]) if self.first_seen else None) or self.object
        later = [(ball_of(e), e) for e in (balls_hit[1:] if self.first_seen else balls_hit)]
        later = [(i, e) for k, (i, e) in enumerate(later) if i is not None and i not in [j for j, _ in later[:k]]]
        self.film_balls = [(i, e["r"], e["t"]) for i, e in later]
        cannons = [(i, e) for i, e in later if i not in (self.object, self.first_i)]
        self.cannon = cannons[-1][1] if cannons else None
        self.cannon_i = cannons[-1][0] if cannons else None
        self.pack = self.lying_against(self.cannon_i) if cannons else set()
        self.allowed = {i for i, _ in cannons}
        # every ball the film's cue ball met after the first, each with the balls lying against it
        self.film_groups = [(i, {i} if i == self.object else self.lying_against(i)) for i, _ in later]
        self.touchable = {self.object, self.first_i} | self.pack
        for i, group in self.film_groups:
            self.touchable |= group
        t_cannon = min((e["t"] for i, e in later if i in self.pack), default=INF)
        turning = [(e["with"], e["r"], e["t"]) for e in ev if e["kind"] == "cushion" and turns(e)]
        # every cushion after the first ball is scored; C15 holds those before the cannon
        self.film_cushions = [c for c in turning if c[2] > self.t_first]
        self.film_held = [c for c in turning if c[2] < t_cannon]
        # a cushion with no time is one the overhead camera did not measure; this says how it is known
        self.unmeasured_how = None
        self.cushions_known = self.seen == "all"
        self.read_stop()
        by_hand = self.d.get("hand_cushions")
        if by_hand is not None:
            # every cushion the film shows on any camera, in order: those measured keep their place and time
            merged, left = [], list(self.film_cushions)
            names = [c["cushion"] if isinstance(c, dict) else c for c in by_hand]
            for name, c in zip(names, by_hand):
                if left and left[0][0] == name:
                    merged.append(left.pop(0))
                elif isinstance(c, dict) and c.get("r"):
                    after = c.get("after_first_ball_s")
                    merged.append(ByHand(name, c["r"], None if after is None else self.t_first + float(after), c.get("how")))
                else:
                    merged.append((name, None, None))
            if left:
                raise ValueError("%s: the cushions given by hand (%s) leave out the measured %s" % (
                    self.tag, ", ".join(names) or "none", ", ".join(c[0] for c in left)))
            self.film_cushions = merged
            self.film_held = [c for c in merged if c[2] is None or c[2] < t_cannon]
            self.cushions_known = True
            self.unmeasured_how = self.d.get("hand_cushions_how") or "seen on another camera, not measured"
        if self.seen != "all":
            # an unseen run may have touched any ball that moved, never one that stayed put
            for mv in self.moved:
                was = mv.get("from") or mv.get("r") or mv.get("was_at")
                i = self.index_of(mv["ball"], near=was) if mv.get("ball") and was else None
                if i is not None:
                    self.touchable.add(i)
        # where the film's other balls came to rest: the ones it saw move; every other, where it lay
        self.film_rest = {}
        for mv in self.moved:
            was = mv.get("from") or mv.get("r") or mv.get("was_at")
            i = self.index_of(mv["ball"], near=was) if mv.get("ball") and was and mv.get("to") else None
            if i is not None and i != self.object:
                self.film_rest[i] = [float(mv["to"][0]), float(mv["to"][1])]
        err = self.d.get("measuring_error_m")
        if err is None and isinstance(self.d.get("calibration"), dict):
            err = self.d["calibration"].get("error_m")
        self.error_m = float(err) if isinstance(err, (int, float)) else MEASURING_ERROR_M
        self._windows, self._launch, self._aim_delta, self._object_pace, self._film_path = {}, None, 0.0, None, None

    def lying_against(self, i):
        c = self.start[i]["r"]
        return {j for j, b in enumerate(self.start)
                if j > 0 and math.hypot(b["r"][0] - c[0], b["r"][1] - c[1]) < LYING_AGAINST_M}

    def read_stop(self):
        """A `stop` at which the track is still moving is only the last sight of the cue ball: neither
        it nor anything after it is scored as a stop. The cushion the ball was then about to meet,
        on any cloth, is taken as met."""
        self.stop_unseen, self.last_seen = False, None
        path = [p for p in self.d.get("cue_path") or [] if p.get("r") and p.get("t") is not None]
        if len(path) < 4 or path[-1]["t"] > self.stop[1] + 0.05:
            return
        a, b = path[-4], path[-1]
        dt = b["t"] - a["t"]
        if dt <= 0.0:
            return
        v = [(b["r"][0] - a["r"][0]) / dt, (b["r"][1] - a["r"][1]) / dt]
        speed = math.hypot(v[0], v[1])
        if speed <= STILL_MOVING_M_S:
            return
        self.stop_unseen, self.last_seen = True, (list(b["r"]), b["t"], v)
        reach = speed * speed / (2.0 * SLOWEST_CLOTH * 9.81)
        best = None
        for name, (axis, val) in CUSHIONS.items():
            u = v[axis] / speed
            d = (val - b["r"][axis]) / u if abs(u) > 1e-9 else -1.0
            if 0.0 < d < reach and (best is None or d < best[0]):
                best = (d, name, [b["r"][0] + v[0] / speed * d, b["r"][1] + v[1] / speed * d])
        if best and all(c[2] is not None and c[2] <= b["t"] for c in self.film_cushions):
            unseen = (best[1], [round(c, 4) for c in best[2]], None)
            self.film_cushions.append(unseen)
            self.unmeasured_how = "not on film: the cushion the cue ball was about to meet when the film ends"
            if not self.cannon:
                self.film_held.append(unseen)

    def error_of(self, i):
        e = self.balls[i].get("err_m")
        return float(e) if isinstance(e, (int, float)) else self.error_m

    def index_of(self, name, r=None, near=None):
        name = name.split()[0].lower()
        best, best_d = None, 1e9
        for i, b in enumerate(self.start):
            if b["ball"] != name or i == 0:
                continue
            ref = r or near
            d = math.hypot(b["r"][0] - ref[0], b["r"][1] - ref[1]) if ref else 0.0
            if d < best_d:
                best, best_d = i, d
        return best

    def sim(self, aim, tip_x, tip_y, speed, params=None):
        return self.run({"cue_ball": 0, "start": {"balls": self.start},
                         "strike": {"aim_rad": aim, "tip_x": tip_x, "tip_y": tip_y, "elevation_rad": 0.0,
                                    "speed_m_s": speed}}, params)

    def run(self, pos, params=None):
        pf, rf = HERE / f"pos_{self.tag}.json", HERE / f"rec_{self.tag}.json"
        pf.write_text(json.dumps(pos))
        cmd = [str(CLI), "simulate", str(pf), "--out", str(rf)]
        if params:
            cmd += ["--params", str(params)]
        out = subprocess.run(cmd, capture_output=True, text=True)
        if out.returncode != 0:
            return None
        return json.loads(rf.read_text())

    def object_heading_of(self, rec):
        seg = next((s for s in rec["segments"][self.object] if s["start"]["motion"] != "stationary"), None)
        if seg is None:
            return None
        v = seg["start"]["v"]
        return math.degrees(math.atan2(v[1], v[0]))

    def shoot(self, params, speed, tip_x, tip_y, q=None):
        """Aim so the object ball leaves on its measured line (to the pocket when potted)."""
        if self.break_shot:
            return self.shoot_break(params, speed, tip_x, tip_y, q)
        aim_heading = self.d["object_ball"].get("aim_heading_deg")
        if self.potted and self.pocket and aim_heading is not None and math.hypot(
                self.pocket[0] - self.object_r[0], self.pocket[1] - self.object_r[1]) < 0.15:
            # a ball hanging in the jaws drops however it is hit: play the filmed line
            rec = self.sim(math.radians(aim_heading), tip_x, tip_y, speed, params)
            if rec is not None:
                rec["aim"] = math.radians(aim_heading)
            return rec
        if self.potted and self.pocket:
            want = math.degrees(math.atan2(self.pocket[1] - self.object_r[1], self.pocket[0] - self.object_r[0]))
        else:
            want = self.object_heading
        # ghost-ball aim for that departure
        gx = self.object_r[0] - 2 * R * math.cos(math.radians(want))
        gy = self.object_r[1] - 2 * R * math.sin(math.radians(want))
        a1 = math.atan2(gy - self.cue[1], gx - self.cue[0])
        a0 = a1 + math.radians(0.4)

        def err(rec):
            h = self.object_heading_of(rec) if rec else None
            return None if h is None else (h - want + 180.0) % 360.0 - 180.0

        rec = self.sim(a1, tip_x, tip_y, speed, params)
        f1 = err(rec)
        if f1 is None:
            return None
        f0 = err(self.sim(a0, tip_x, tip_y, speed, params))
        for _ in range(8):
            if abs(f1) < 0.03 or f0 is None or f1 == f0:
                break
            a0, a1, f0 = a1, a1 - f1 * (a1 - a0) / (f1 - f0), f1
            rec = self.sim(a1, tip_x, tip_y, speed, params)
            f1 = err(rec)
            if f1 is None:
                return None
        rec["aim"] = a1
        return rec

    # A break's aim: the object ball into the range of directions that drop on our table.

    def object_leaving(self, rec):
        """(heading in degrees, speed) with which the object ball first moves in a record, or None."""
        seg = next((s for s in rec["segments"][self.object] if s["start"]["motion"] != "stationary"), None)
        if seg is None:
            return None
        v = seg["start"]["v"]
        return math.degrees(math.atan2(v[1], v[0])), math.hypot(v[0], v[1])

    def object_alone(self, heading_deg, speed, params=None):
        """Whether the object ball, sent off at `speed` on `heading_deg` with every other ball where it
        lies, drops in the filmed pocket. A centre strike starts it sliding without spin, as a struck
        object ball starts."""
        if self._launch is None:
            rec = self.run({"cue_ball": 0, "start": {"balls": [{"ball": "cue", "index": 0, "r": [0.0, 0.0]}]},
                            "strike": {"aim_rad": 0.0, "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0, "speed_m_s": 1.0}},
                           params)
            v = rec["segments"][0][0]["start"]["v"]
            self._launch = math.hypot(v[0], v[1])
        rec = self.run({"cue_ball": self.object, "start": {"balls": self.start},
                        "strike": {"aim_rad": math.radians(heading_deg), "tip_x": 0.0, "tip_y": 0.0, "elevation_rad": 0.0,
                                   "speed_m_s": speed / self._launch}}, params)
        return rec is not None and rec["final"]["balls"][self.object]["pocket"] == self.pocket_i

    def window_at(self, k, params=None):
        """The directions (degrees, about the line to the drop centre) on which the object ball drops
        at WINDOW_SPEEDS[k]: the run of them nearest its filmed run, its edges found to 0.02 degrees.
        None when it drops on none."""
        key = (k, params)
        if key in self._windows:
            return self._windows[key]
        speed, centre = WINDOW_SPEEDS[k], self.centre_heading
        dist = math.hypot(self.pocket[0] - self.object_r[0], self.pocket[1] - self.object_r[1])
        span = min(45.0, max(5.0, math.degrees(math.atan2(0.16, dist))))
        ref = centre + wrap_deg(self.object_heading - centre) if self.object_heading is not None else centre
        found = None
        for n in (40, 120):
            hs = [centre - span + 2.0 * span * i / n for i in range(n + 1)]
            ok = [self.object_alone(h, speed, params) for h in hs]
            runs, i = [], 0
            while i <= n:
                if ok[i]:
                    j = i
                    while j < n and ok[j + 1]:
                        j += 1
                    runs.append((i, j))
                    i = j + 1
                else:
                    i += 1
            if runs:
                a, b = min(runs, key=lambda r: (max(hs[r[0]] - ref, ref - hs[r[1]], 0.0), r[0] - r[1]))

                def edge(inside, outside):
                    for _ in range(6):
                        mid = (inside + outside) / 2.0
                        if self.object_alone(mid, speed, params):
                            inside = mid
                        else:
                            outside = mid
                    return inside

                found = (edge(hs[a], hs[a - 1]) if a > 0 else hs[a], edge(hs[b], hs[b + 1]) if b < n else hs[b])
                break
        self._windows[key] = found
        return found

    def pot_window(self, speed, params=None):
        """The directions that drop for an object ball leaving at `speed`, between the speeds tried."""
        x = math.log(max(speed, WINDOW_SPEEDS[0]) / WINDOW_SPEEDS[0]) / math.log(WINDOW_SPEEDS[1] / WINDOW_SPEEDS[0])
        k = min(int(x), len(WINDOW_SPEEDS) - 2)
        f = min(x - k, 1.0)
        lo, hi = self.window_at(k, params), self.window_at(k + 1, params)
        if lo is None or hi is None:
            return lo or hi
        return lo[0] + (hi[0] - lo[0]) * f, lo[1] + (hi[1] - lo[1]) * f

    def target(self, window, q):
        """The direction to send the object ball and what choosing it costs: its filmed run where that
        was tracked (kept inside the range that drops), else the middle of the range; q moves it
        across the range, 0.5 leaving it there."""
        if window is None:
            return self.centre_heading, 0.0
        lo, hi = window
        margin = min(0.3, 0.2 * (hi - lo))
        lo, hi = lo + margin, hi - margin
        tracked = self.object_heading is not None
        base = (lo + hi) / 2.0
        if tracked:
            base = min(max(self.centre_heading + wrap_deg(self.object_heading - self.centre_heading), lo), hi)
        want = min(max(base + (q - 0.5) * (hi - lo), lo), hi)
        cost = ((want - base) / OBJECT_HEADING_DEG) ** 2 if tracked else ((q - 0.5) / 0.5) ** 2
        return want, cost

    def aim_cost(self, rec, q, params=None):
        """What shoot_break charged a strike it played for sending the object ball q across its range."""
        if self.first_i != self.object:
            return ((q - 0.5) / 0.5) ** 2
        leaving = self.object_leaving(rec)
        return self.target(self.pot_window(leaving[1], params), q)[1] if leaving else 0.0

    def shoot_break(self, params, speed, tip_x, tip_y, q=None):
        """The strike played with the object ball sent where target() says; rec["aim"] is the aim found."""
        q = 0.5 if q is None else min(max(float(q), 0.0), 1.0)
        if self.first_i != self.object:
            # a kiss on the way: there is no one line to solve for, so q is the aim itself, about the filmed one
            filmed = self.d["object_ball"].get("aim_heading_deg")
            first = self.start[self.first_i]["r"]
            base = math.radians(filmed) if filmed is not None else math.atan2(first[1] - self.cue[1], first[0] - self.cue[0])
            aim = base + math.radians((q - 0.5) * KISS_SPAN_DEG)
            rec = self.sim(aim, tip_x, tip_y, speed, params)
            if rec is not None:
                rec["aim"], rec["aim_cost"] = aim, ((q - 0.5) / 0.5) ** 2
            return rec

        def ghost(heading):
            gx = self.object_r[0] - 2 * R * math.cos(math.radians(heading))
            gy = self.object_r[1] - 2 * R * math.sin(math.radians(heading))
            return math.atan2(gy - self.cue[1], gx - self.cue[0])

        guess = self.centre_heading
        if self._object_pace is not None:
            guess = self.target(self.pot_window(self._object_pace * speed, params), q)[0]
        a = ghost(guess) + self._aim_delta
        tried, best = [], None
        for _ in range(10):
            rec = self.sim(a, tip_x, tip_y, speed, params)
            leaving = self.object_leaving(rec) if rec else None
            if leaving is None:
                break
            self._object_pace = leaving[1] / speed
            window = self.pot_window(leaving[1], params)
            want, cost = self.target(window, q)
            f = wrap_deg(leaving[0] - want)
            rec["aim"], rec["aim_cost"], rec["want"], rec["window"] = a, cost, want, window
            if best is None or abs(f) < best[0]:
                best = (abs(f), rec, a, want)
            if abs(f) < 0.03:
                break
            tried.append((a, leaving[0]))
            step = None
            if len(tried) >= 2:
                (a0, h0), (a1, h1) = tried[-2], tried[-1]
                dh = wrap_deg(h1 - h0)
                if abs(dh) > 1e-6 and abs(a1 - a0) > 1e-12:
                    step = -f * (a1 - a0) / dh
            if step is None or abs(step) > math.radians(3.0):
                # the ghost ball's geometry: exact but for the throw, which changes little over a step
                step = ghost(want) - ghost(leaving[0])
            a += step
        if best is None:
            if rec is not None:
                rec["aim"] = a
            return rec
        self._aim_delta = wrap_deg(math.degrees(best[2] - ghost(best[3]))) * math.pi / 180.0
        return best[1]

    def measure(self, rec):
        segs = rec["segments"][0]
        ev = [e for e in rec["events"] if 0 in (e.get("a"), e.get("b"))]
        hit = next((e for e in ev if e["kind"] == "ball_ball"), None)
        if hit is None:
            return None
        first = hit["b"] if hit["a"] == 0 else hit["a"]
        out = {"t0": hit["t"], "first": first, "cushions": [], "balls": [], "cue_potted": False}
        for e in ev:
            if e["t"] <= hit["t"] + 1e-9:
                continue
            if e["kind"] in ("ball_line", "ball_arc"):
                after = next(s for s in segs if abs(s["t0"] - e["t"]) < 1e-9)
                roll = next((s for s in segs if s["t0"] > e["t"] + 1e-9 and s["start"]["motion"] == "rolling"), after)
                out["cushions"].append({"t": e["t"] - hit["t"], "r": after["start"]["r"], "kind": e["kind"],
                                        "v_roll": roll["start"]["v"], "roll_r": roll["start"]["r"],
                                        "roll_t": roll["t0"] - hit["t"]})
            elif e["kind"] == "ball_ball":
                other = e["b"] if e["a"] == 0 else e["a"]
                at = next(s for s in segs if abs(s["t0"] - e["t"]) < 1e-9)
                out["balls"].append({"t": e["t"] - hit["t"], "ball": other, "r": at["start"]["r"]})
            elif e["kind"] == "pocket" and e.get("a") == 0:
                out["cue_potted"] = True
        out["end"] = rec["final"]["balls"][0]["r"]
        out["object_potted"] = rec["final"]["balls"][self.object]["pocket"] >= 0
        return out

    def score(self, rec, roll_friction):
        if rec is None:
            return 1e3, None
        m = self.measure(rec)
        if m is None or m["first"] != self.object:
            return 1e3, None
        info = {"m": m}
        terms = []
        if self.potted and not m["object_potted"]:
            terms.append(3.0)
        if m["cue_potted"]:
            terms.append(6.0)
        t_shift = self.t_first
        k_cush = 0
        for k, (name, r, t) in enumerate(self.cushions):
            axis, val = CUSHIONS[name]
            if len(m["cushions"]) <= k:
                return 60.0 * (len(self.cushions) - k) + sum(x * x for x in terms), info
            c = m["cushions"][k]
            if abs(c["r"][axis] - val) > 0.03:
                return 60.0 * (len(self.cushions) - k) + 5.0 * abs(c["r"][axis] - val) + sum(x * x for x in terms), info
            # a ball contact before this cushion that the film does not have
            early = [b for b in m["balls"] if b["t"] < c["t"] and b["ball"] not in self.allowed]
            if early:
                return 60.0 * (len(self.cushions) - k) + sum(x * x for x in terms), info
            terms.append((c["r"][1 - axis] - r[1 - axis]) / 0.05)
            terms.append((c["t"] - (t - t_shift)) / 0.15)
            k_cush = k + 1
        if self.cannon:
            want_r, want_t = self.cannon["r"], self.cannon["t"] - t_shift
            last_t = m["cushions"][k_cush - 1]["t"] if k_cush else 0.0
            later = [b for b in m["balls"] if b["t"] > last_t and b["ball"] not in self.allowed - self.pack]
            hit = next((b for b in later if b["ball"] in self.pack), None)
            wrong = next((b for b in later if b["ball"] not in self.pack), None)
            if hit and (wrong is None or wrong["t"] > hit["t"]):
                terms.append(math.hypot(hit["r"][0] - want_r[0], hit["r"][1] - want_r[1]) / 0.05)
                terms.append((hit["t"] - want_t) / 0.4)
                info["cannon"] = "hit at %.2f s" % hit["t"]
            else:
                # how far the cue ball's line passes from the filmed contact, and whether it gets there
                if k_cush:
                    c = m["cushions"][k_cush - 1]
                    r0, v = c["roll_r"], c["v_roll"]
                else:
                    roll = next((s for s in rec["segments"][0] if s["t0"] > m["t0"] and s["start"]["motion"] == "rolling"), None)
                    if roll is None:
                        return 40.0 + sum(x * x for x in terms), info
                    r0, v = roll["start"]["r"], roll["start"]["v"]
                sp = math.hypot(v[0], v[1])
                if sp < 1e-6:
                    return 40.0 + sum(x * x for x in terms), info
                ux, uy = v[0] / sp, v[1] / sp
                dx, dy = want_r[0] - r0[0], want_r[1] - r0[1]
                along, across = dx * ux + dy * uy, -dx * uy + dy * ux
                reach = sp * sp / (2 * roll_friction * 9.81)
                terms.append(2.0 + abs(across) / 0.05)
                if along < 0:
                    terms.append(5.0)
                elif reach < along:
                    terms.append((along - reach) / 0.15)
                info["cannon"] = "missed by %.3f m across, reach %.2f of %.2f m%s" % (
                    across, reach, along, ", hit ball %d first" % wrong["ball"] if wrong else "")
        info["terms"] = [round(t, 2) for t in terms]
        return float(sum(x * x for x in terms)), info

    def score_strike(self, rec, x, roll_friction):
        if self.break_shot:
            return self.score_break(rec, x)
        return self.score(rec, roll_friction)

    def objective(self, params, roll_friction, max_speed, tip_x_range, tip_y_range):
        def f(x):
            speed, tx, ty = x
            if not (0.3 <= speed <= max_speed) or math.hypot(tx, ty) > 0.53:
                return 1e4
            if not (tip_x_range[0] <= tx <= tip_x_range[1]) or not (tip_y_range[0] <= ty <= tip_y_range[1]):
                return 1e4
            return self.score_strike(self.shoot(params, speed, tx, ty), x, roll_friction)[0]
        return f

    def fit(self, params, roll_friction, max_speed, tip_x_range, tip_y_range, speeds=None, tips=()):
        f = self.objective(params, roll_friction, max_speed, tip_x_range, tip_y_range)
        grid = []
        speeds = speeds or [1.5, 2.2, 3.0, 4.0, 5.0, 6.0]
        for sp in speeds:
            if sp > max_speed:
                continue
            for tx in np.linspace(tip_x_range[0], tip_x_range[1], 5):
                for ty in np.linspace(tip_y_range[0], tip_y_range[1], 5):
                    grid.append((f((sp, tx, ty)), (sp, float(tx), float(ty))))
            for tx, ty in tips:
                grid.append((f((sp, tx, ty)), (sp, tx, ty)))
        grid.sort()
        best = (1e9, None)
        for _, x0 in grid[:3]:
            res = minimize(f, x0, method="Nelder-Mead",
                           options={"xatol": 0.004, "fatol": 0.02, "maxfev": 140,
                                    "initial_simplex": [x0, (x0[0] * 0.9, x0[1], x0[2]), (x0[0], x0[1] + 0.05, x0[2]),
                                                        (x0[0], x0[1], x0[2] + 0.05)]})
            if res.fun < best[0]:
                best = (res.fun, res.x)
        rec = self.shoot(params, *best[1])
        s, info = self.score_strike(rec, best[1], roll_friction)
        return s, best[1], info, rec

    # A break's shot (docs/superpowers/specs/2026-12-03-practice-design.md, 7.2).

    def table(self):
        if self.values is None:
            self.values = table_values()
        return self.values

    def ball_name(self, i):
        return "nothing" if i is None else "%s (ball %d)" % (self.start[i]["ball"], i)

    def prior(self, speed, tx, ty):
        """The edit's labels where it gives them, and the least spin: (labels' loss, spin's loss)."""
        v = self.table()
        lim = v["miscue_limit"]
        named = self.named if self.break_shot else {}
        terms = []
        height, side = HEIGHTS.get(label(named.get("height"))), SIDES.get(label(named.get("side")))
        if height:
            terms.append(outside(ty / lim, height, PRIOR_MARGIN) / PRIOR_UNIT)
        if side:
            terms.append(outside(tx / lim, side, PRIOR_MARGIN) / PRIOR_UNIT)
        pace = named.get("pace")
        if isinstance(pace, (int, float)):
            terms.append(max(abs(pace_of(speed, v["max_cue_speed_m_s"]) - pace) - PACE_SLACK, 0.0) / PRIOR_UNIT)
        return PRIOR_WEIGHT * sum(t * t for t in terms), LEAST_SPIN * ((tx / lim) ** 2 + (ty / lim) ** 2)

    def follow(self, rec):
        """The cue ball in a simulated record: the balls it touches, its cushions as C15 reads them
        (one wherever its heading turns by 5 degrees or more; `cushions` those after the first ball,
        `held` those before the cannon, `glancing` the touches that turn it less), where it and the
        object ball end."""
        v = self.table()
        cue_ev = [e for e in rec["events"] if 0 in (e.get("a"), e.get("b"))]
        contacts = [(e["t"], e["b"] if e["a"] == 0 else e["a"]) for e in cue_ev if e["kind"] == "ball_ball"]
        t0 = contacts[0][0] if contacts else 0.0
        t_cannon = min((t for t, b in contacts if b in self.pack), default=INF)
        counted, glancing = [], []
        for e in cue_ev:
            if e["kind"] not in ("ball_line", "ball_arc") or e.get("a") != 0:
                continue
            r = position(rec, 0, e["t"], v)
            name, jaw = self.cushion_of(e, r)
            v_in = velocity(rec, 0, e["t"], v, before=True)
            v_out = next((s["start"]["v"] for s in rec["segments"][0] if abs(s["t0"] - e["t"]) < 1e-9), None)
            v_out = v_out if v_out is not None else velocity(rec, 0, e["t"], v)
            turn = 180.0
            if math.hypot(v_in[0], v_in[1]) > 1e-9 and math.hypot(v_out[0], v_out[1]) > 1e-9:
                turn = abs(wrap_deg(math.degrees(math.atan2(v_out[1], v_out[0]) - math.atan2(v_in[1], v_in[0]))))
            touch = {"cushion": name, "jaw": jaw, "r": r, "t": e["t"] - t0, "t_abs": e["t"], "turn": turn}
            (counted if turn >= CUSHION_TURN_DEG else glancing).append(touch)
        final = rec["final"]["balls"]
        return {"t0": t0, "first": contacts[0][1] if contacts else None, "contacts": contacts,
                "cushions": [c for c in counted if contacts and c["t_abs"] > t0 + 1e-9],
                "held": [c for c in counted if c["t_abs"] < t_cannon], "glancing": glancing,
                "cue_potted": final[0]["pocket"] >= 0, "end": list(final[0]["r"][:2]),
                "object_pocket": final[self.object]["pocket"], "object_end": list(final[self.object]["r"][:2])}

    def cushion_of(self, e, r):
        """(cushion, jaw) of a cushion event, named from the outline as C15 names it; a record that
        does not say which part of the outline was met is named by the nearest cushion."""
        body = e.get("body")
        parts = SHAPE["lines"] if e["kind"] == "ball_line" else SHAPE["arcs"]
        if not isinstance(body, int) or not 0 <= body < len(parts):
            return rail_of(r), False
        return nose_of_line(parts[body]) if e["kind"] == "ball_line" else (nose_of_arc(parts[body]), True)

    def film_path(self):
        """The film's cue-ball points after the first ball, thinned to one every 3 cm."""
        if self._film_path is None:
            pts = []
            for p in self.d.get("cue_path") or []:
                r = p.get("r")
                if not r or p.get("t") is None or p["t"] <= self.t_first + 0.04:
                    continue
                if math.hypot(r[0] - self.cue[0], r[1] - self.cue[1]) < 0.01:
                    continue
                if not pts or math.hypot(r[0] - pts[-1][0], r[1] - pts[-1][1]) >= 0.03:
                    pts.append([float(r[0]), float(r[1])])
            self._film_path = np.array(pts) if pts else np.zeros((0, 2))
        return self._film_path

    def heading_after(self, rec, t0):
        """The cue ball's heading over the 0.12 s after the first ball, as the film measures it."""
        a, b = position(rec, 0, t0, self.table()), position(rec, 0, t0 + 0.12, self.table())
        if math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-4:
            return None
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    def track(self, rec, t0):
        """The cue ball's places every 0.01 s from t0 to the end of the record."""
        cached = getattr(self, "_track", None)
        if cached is None or cached[0] is not rec or cached[1] != t0:
            v, t_end = self.table(), rec["t_end"]
            n = max(int((t_end - t0) / 0.01), 1)
            self._track = (rec, t0, [position(rec, 0, t0 + (t_end - t0) * k / n, v) for k in range(n + 1)])
        return self._track[2]

    def closest(self, rec, t0, group):
        """How near the cue ball comes to any ball of `group` where it lay (gap between surfaces), and where."""
        best = (1e9, None, None)
        for p in self.track(rec, t0):
            for i in group:
                q = self.start[i]["r"]
                g = math.hypot(p[0] - q[0], p[1] - q[1]) - 2 * R
                if g < best[0]:
                    best = (g, i, p)
        return best

    def rests(self, rec):
        """Every ball but the cue ball and the potted one, as (index, how far ours comes to rest from
        the film's, how far ours ran, how far the film's ran). One of ours that drops is infinitely far."""
        out, final = [], rec["final"]["balls"]
        for i, b in enumerate(self.start):
            if i in (0, self.object):
                continue
            was, want, ours = b["r"], self.film_rest.get(i, b["r"]), final[i]["r"]
            gap = math.hypot(ours[0] - want[0], ours[1] - want[1]) if final[i]["pocket"] < 0 else INF
            out.append((i, gap, math.hypot(ours[0] - was[0], ours[1] - was[1]), math.hypot(want[0] - was[0], want[1] - was[1])))
        return out

    def cost(self, rec, x):
        """score_break's loss and info, with what it costs a search told to keep the cue ball's stop
        (stop_keep) to carry it further from the film's than that."""
        loss, info = self.score_break(rec, x)
        off = info.get("stop_off")
        if self.stop_keep is not None and off is not None and off > self.stop_keep:
            loss += ((off - self.stop_keep) / STOP_KEEP_STEP_M) ** 2
        return loss, info

    def score_break(self, rec, x):
        """REQUIRED_COST for each required point missed, with how far it was missed, then the film's
        terms, the edit's labels and the least spin. info["required"] says what was missed."""
        speed, tx, ty = (float(c) for c in x[:3])
        named, spin = self.prior(speed, tx, ty)
        info = {"required": [], "terms": {}, "stop_off": None, "ok": False}
        if rec is None:
            info["required"].append("the simulator refused the strike")
            return 5 * REQUIRED_COST, info
        v = self.table()
        m = self.follow(rec)
        info["m"] = m
        req, extra = info["required"], 0.0
        if m["first"] != self.first_i:
            req.append("the cue ball's first ball is %s" % self.ball_name(m["first"]))
        if m["object_pocket"] != self.pocket_i:
            p = m["object_pocket"]
            req.append("the %s %s" % (self.ball_name(self.object),
                                      "stays on the table" if p < 0 else "goes in " + POCKETS[p][0]))
            off = math.hypot(m["object_end"][0] - self.pocket[0], m["object_end"][1] - self.pocket[1])
            extra += min(off / PLACE_M, 10.0) ** 2
        if m["cue_potted"]:
            req.append("the cue ball goes in")
        wrong = [b for _, b in m["contacts"] if b not in self.touchable]
        if wrong:
            req.append("the cue ball touches %s" % self.ball_name(wrong[0]))
        touched = {b for _, b in m["contacts"]}
        for i, group in self.film_groups:
            if not touched & group:
                gap = self.closest(rec, m["t0"], group)[0]
                req.append("the cue ball passes %.1f cm from %s" % (gap * 100, self.ball_name(i)))
                extra += min(max(gap, 0.0) / PLACE_M, 10.0) ** 2
        terms = info["terms"]
        if self.stop_unseen:
            # the film ends with the ball rolling: it should pass that place at about that pace
            r, _, v_seen = self.last_seen
            track = self.track(rec, m["t0"])
            off = [math.hypot(p[0] - r[0], p[1] - r[1]) for p in track]
            # the first time it is there: it may come back the same way off a cushion
            k = next(k for k, d in enumerate(off) if d <= min(off) + 0.005)
            v_ours = velocity(rec, 0, m["t0"] + (rec["t_end"] - m["t0"]) * k / max(len(track) - 1, 1), v)
            terms["last_seen"] = (math.hypot(track[k][0] - r[0], track[k][1] - r[1]) / PLACE_M) ** 2 + (
                (math.hypot(v_ours[0], v_ours[1]) - math.hypot(v_seen[0], v_seen[1])) / LAST_SEEN_M_S) ** 2
        else:
            info["stop_off"] = math.hypot(m["end"][0] - self.stop[0][0], m["end"][1] - self.stop[0][1])
            terms["stop"] = (info["stop_off"] / PLACE_M) ** 2
        info["others"] = self.rests(rec)
        if self.others_held:
            terms["others"] = OTHERS_WEIGHT * sum(min(g / PLACE_M, OTHERS_CAP) ** 2 for _, g, _, _ in info["others"])
        if self.seen != "start and finish":
            ours = [c["cushion"] for c in m["cushions"]]
            pairs, cost = align(ours, [c[0] for c in self.film_cushions], self.cushions_known)
            terms["order"] = ORDER_COST * cost
            # a slope towards a cushion missed: how near the cue ball comes to where the film's touched it
            matched = {k for _, k in pairs}
            for k, (name, r, t) in enumerate(self.film_cushions):
                if k not in matched:
                    axis, val = CUSHIONS[name]
                    near = min((math.hypot(p[0] - r[0], p[1] - r[1]) if r else abs(p[axis] - val))
                               for p in self.track(rec, m["t0"]))
                    terms["order"] += min(near / PLACE_M, 10.0) ** 2
            place = time = 0.0
            # a strike inside a cutaway leaves the film's times counting from an unknown moment
            timed = self.first_seen
            for i, k in pairs:
                c, (name, r, t) = m["cushions"][i], self.film_cushions[k]
                if r is None:
                    continue
                axis = CUSHIONS[name][0]
                place += ((c["r"][1 - axis] - r[1 - axis]) / PLACE_M) ** 2
                if (timed or isinstance(self.film_cushions[k], ByHand)) and t is not None:
                    time += ((c["t"] - (t - self.t_first)) / TIME_S) ** 2
            # one ball of the cannon's pack met: any ball of the pack stands for it. Several met in
            # turn (the frames say which): each is itself, and one ours never meets costs as one met
            # a place away, or as far as ours passes from where the film's met it
            several = sum(i in self.pack for i, _, _ in self.film_balls) > 1
            for i, r, t in self.film_balls:
                group = self.pack if i in self.pack and not several else {i}
                hit = next((tc for tc, b in m["contacts"][1:] if b in group), None)
                if hit is not None:
                    p = position(rec, 0, hit, v)
                    place += (math.hypot(p[0] - r[0], p[1] - r[1]) / PLACE_M) ** 2
                    if timed:
                        time += ((hit - m["t0"] - (t - self.t_first)) / TIME_S) ** 2
                elif several:
                    near = min(math.hypot(p[0] - r[0], p[1] - r[1]) for p in self.track(rec, m["t0"]))
                    place += min(max(near / PLACE_M, 1.0), 10.0) ** 2
            terms["places"], terms["times"] = place, time
            film = self.film_path()
            if len(film):
                ours = np.array(self.track(rec, m["t0"]))
                d2 = ((film[:, None, :] - ours[None, :, :]) ** 2).sum(axis=2).min(axis=1)
                terms["path"] = PATH_WEIGHT * float(d2.mean()) / PLACE_M ** 2
            if self.after_heading is not None:
                h = self.heading_after(rec, m["t0"])
                if h is not None:
                    terms["heading"] = (((h - self.after_heading + 180.0) % 360.0 - 180.0) / self.after_heading_err) ** 2
            if self.cue_speed_before and self.first_seen and self.speed_held:
                # the film's own speed into the first ball settles pace against screw before the edit's bar does
                v_in = velocity(rec, 0, m["t0"], v, before=True)
                terms["speed"] = ((math.hypot(v_in[0], v_in[1]) - self.cue_speed_before)
                                  / (SPEED_SLACK * self.cue_speed_before)) ** 2
        if "aim_cost" in rec:
            terms["aim"] = rec["aim_cost"]
        terms["named"], terms["spin"] = named, spin
        info["ok"] = not req
        return REQUIRED_COST * len(req) + extra + sum(terms.values()), info

    def film_loss(self, info):
        """What a strike costs against the film alone: the required points and every term the film measured."""
        return REQUIRED_COST * len(info["required"]) + sum(
            t for k, t in info["terms"].items() if k not in ("named", "spin", "aim", "times"))

    def seeds(self, max_speed):
        """Cue speeds to search from: about the edit's pace and the speed the film shows before the first ball."""
        out = set()
        pace = self.named.get("pace")
        if isinstance(pace, (int, float)) and pace > 0:
            out |= {max_speed * pace ** PACE_EXPONENT * k for k in (0.7, 0.85, 1.0, 1.2, 1.45)}
        if self.cue_speed_before:
            # the ball leaves at about 1.39 times the cue's speed and slows on its way to the first
            # ball; our cloth runs further than the 1997 one, so the same shot may want less
            out |= {self.cue_speed_before / 1.39 * k for k in (0.7, 0.85, 1.0, 1.15, 1.35)}
        if not out:
            out = {1.5, 2.2, 3.0, 4.0, 5.0, 6.0}
        out = sorted({round(min(max(s, MIN_SPEED + 0.05), max_speed), 3) for s in out})
        # seeds a few per cent apart search the same ground
        return [s for k, s in enumerate(out) if k == 0 or s > 1.07 * out[k - 1]] if len(out) > 1 else out

    def named_tips(self):
        """Tip offsets about the middle of the edit's bands, to search from beside the even grid."""
        lim = self.table()["miscue_limit"]

        def middle(band):
            lo, hi = band
            f = lo + 0.2 if hi == INF else hi - 0.2 if lo == -INF else (lo + hi) / 2
            return max(-0.45, min(0.45, f * lim))

        height, side = HEIGHTS.get(label(self.named.get("height"))), SIDES.get(label(self.named.get("side")))
        if not height and not side:
            return []
        tx, ty = middle(side) if side else 0.0, middle(height) if height else 0.0
        return [(tx, ty), (tx - 0.08, ty), (tx + 0.08, ty), (tx, ty - 0.08), (tx, ty + 0.08)]

    def objective_break(self, params):
        """The loss of a strike (cue speed, tip_x, tip_y, q): q is where in the range of directions
        that drop the object ball is sent (target())."""
        max_speed = self.table()["max_cue_speed_m_s"]

        def f(x):
            speed, tx, ty, q = (float(c) for c in x)
            if not (MIN_SPEED <= speed <= max_speed) or math.hypot(tx, ty) > 0.53 or max(abs(tx), abs(ty)) > 0.45:
                return 1e4
            if not 0.0 <= q <= 1.0:
                return 1e4
            return self.cost(self.shoot_break(params, speed, tx, ty, q), x)[0]
        return f

    def search(self, f, x0, steps, maxfev):
        x0 = [float(c) for c in x0]
        simplex = [x0] + [[c + (steps[k] if k == i else 0.0) for k, c in enumerate(x0)] for i in range(len(x0))]
        simplex[1][0] = x0[0] * (1.0 - steps[0])
        simplex[4][3] = x0[3] + (steps[3] if x0[3] <= 0.5 else -steps[3])
        return minimize(f, x0, method="Nelder-Mead",
                        options={"xatol": 0.003, "fatol": 0.01, "maxfev": maxfev, "initial_simplex": simplex})

    def fit_break(self, params=None):
        """The strike fitted in two searches. The first leaves the other balls' rest places out of
        the loss, so the cue ball and the pot are settled as if nothing else were scored. When it
        leaves some ball further than OTHERS_WORTH_M from the film's, the second weighs them too,
        with the cue ball's stop kept (stop_keep), and is taken if it meets the required points,
        is no looser and costs less."""
        self.values = table_values(params)
        self.others_held, self.stop_keep = False, None
        try:
            first = self.search_break(params)
        finally:
            self.others_held = True
        if first[3] is None:
            return first
        s, info = self.score_break(first[3], first[1])
        first = (s, first[1], info, first[3])
        gaps = [g for _, g, _, _ in info.get("others") or []]
        if not info.get("ok") or not gaps or max(gaps) <= OTHERS_WORTH_M:
            return first
        if info.get("stop_off") is not None:
            self.stop_keep = max(info["stop_off"], STOP_KEEP_M)
        second = self.search_break(params, [first[1]])
        if second[3] is not None and second[2].get("ok") and self.cost(second[3], second[1])[0] < self.cost(first[3], first[1])[0] \
                and (self.judge(second[2])["loose"] is None or self.judge(info)["loose"] is not None):
            return second
        self.stop_keep = None
        return first

    def search_break(self, params=None, also=()):
        """The search itself, from a grid of strikes and from those of `also`."""
        f = self.objective_break(params)
        tips = [(float(tx), float(ty)) for tx in np.linspace(-0.42, 0.42, 7) for ty in np.linspace(-0.42, 0.42, 7)
                if math.hypot(tx, ty) <= 0.53]
        seeds = self.seeds(self.values["max_cue_speed_m_s"])
        if len(seeds) > 1:
            # a screw shot's finish can turn on a few per cent of pace: ten paces across what the seeds span
            seeds = [float(s) for s in np.geomspace(seeds[0], seeds[-1], 10)]

        def descend(aims, given=()):
            grid = sorted((f(x), x) for x in ((sp, tx, ty, q) for q in aims for sp in seeds
                                              for tx, ty in tips + list(self.named_tips())))
            best = (INF, None)
            chosen = []
            for loss, x in grid:
                # starts apart from each other, so one basin is not searched three times
                if all(abs(x[0] - c[0]) > 0.12 * c[0] or math.hypot(x[1] - c[1], x[2] - c[2]) > 0.15
                       or abs(x[3] - c[3]) > 0.15 for c in chosen):
                    chosen.append(x)
                if len(chosen) == self.starts:
                    break
            for x0 in chosen + [tuple(x) for x in given]:
                res = self.search(f, x0, (0.1, 0.05, 0.05, 0.2), 220)
                if res.fun < best[0]:
                    best = (res.fun, res.x)
            return best

        best = descend((0.5,), also)
        if best[0] > WIDER_ABOVE:
            wider = descend(WIDER_AIMS)
            if wider[0] < best[0]:
                best = wider
        res = self.search(f, best[1], (0.03, 0.02, 0.02, 0.1), 120)
        if res.fun < best[0]:
            best = (res.fun, res.x)
        x = [float(c) for c in best[1]]
        rec = self.shoot_break(params, *x)
        s, info = self.score_break(rec, x)
        return s, x, info, rec

    def refit(self, params, x0):
        """A short search from x0, for a layout a hair from the one x0 was fitted on."""
        self.values = self.values or table_values(params)
        f = self.objective_break(params)
        x0 = [float(c) for c in x0] + ([0.5] if len(x0) == 3 else [])
        res = self.search(f, x0, (0.05, 0.03, 0.03, 0.1), 80)
        x = [float(c) for c in res.x] if res.fun < f(x0) else x0
        rec = self.shoot_break(params, *x)
        s, info = self.score_break(rec, x)
        return s, x, info, rec

    def free_of_speed(self, params, x):
        """The strike a short search from x settles on when the film's speed into the first ball is
        left out of the loss, and our cue ball's speed into the first ball with it: the pace our
        table wants for the shot, for the report's finding. None when it loses a required point.
        A stop kept for the fit (stop_keep) is not kept here: a fixture judged again has none."""
        self.values = self.values or table_values(params)
        self.speed_held, keep, self.stop_keep = False, self.stop_keep, None
        try:
            f = self.objective_break(params)
            x0 = [float(c) for c in x] + ([0.5] if len(x) == 3 else [])
            res = self.search(f, x0, (0.05, 0.03, 0.03, 0.1), 150)
            best = [float(c) for c in res.x] if res.fun < f(x0) else x0
            rec = self.shoot_break(params, *best)
            info = self.score_break(rec, best)[1]
        finally:
            self.speed_held, self.stop_keep = True, keep
        if info["required"] or not info.get("m"):
            return None
        v_in = velocity(rec, 0, info["m"]["t0"], self.table(), before=True)
        return best, math.hypot(v_in[0], v_in[1])

    def clear_of_edges(self, t, edges):
        """A tip offset moved PRIOR_MARGIN clear of TipWords' band edges, staying in the band it is in."""
        lim = self.table()["miscue_limit"]
        f = t / lim
        for e in (edges[0], edges[1], -edges[0], -edges[1]):
            if abs(f - e) < PRIOR_MARGIN:
                return (e + (PRIOR_MARGIN if f >= e else -PRIOR_MARGIN)) * lim
        return t

    def finish(self, params, result):
        """The strike as a fixture holds it: the tip clear of the strip's band edges and rounded as
        written, the pace and the object ball's line fitted again around it. A tip that cannot be
        moved without losing a required point stays where it was fitted."""
        s, x, info, rec = result
        if rec is None:
            return result
        f = self.objective_break(params)
        x = [float(c) for c in x] + ([0.5] if len(x) == 3 else [])
        best = None
        for tx, ty in ((self.clear_of_edges(x[1], (0.08, 0.35)), self.clear_of_edges(x[2], (0.10, 0.45))), (x[1], x[2])):
            tx, ty = round(tx, 4), round(ty, 4)
            res = minimize(lambda y: f((y[0], tx, ty, y[1])), [x[0], x[3]], method="Nelder-Mead",
                           options={"xatol": 0.002, "fatol": 0.01, "maxfev": 60, "initial_simplex": [
                               [x[0], x[3]], [x[0] * 0.97, x[3]], [x[0], x[3] + (0.1 if x[3] <= 0.5 else -0.1)]]})
            q = round(min(max(float(res.x[1]), 0.0), 1.0), 3)
            for d in (0.0, 0.001, -0.001, 0.002, -0.002):
                # the aim found is kept with the record it gave: solving it again can land a hair away
                cand = [round(float(res.x[0]) + d, 3), tx, ty, q]
                cand_rec = self.shoot_break(params, *cand)
                val, cand_info = self.cost(cand_rec, cand)
                if best is None or val < best[0]:
                    best = (val, cand, cand_info, cand_rec)
                if val <= res.fun + 0.05:
                    break
            if best[0] < REQUIRED_COST or s >= REQUIRED_COST:
                break
        return best

    def decided(self, params, x, info):
        """What fixed each part of a fitted strike. `film`: moving that part a band's worth, the pace
        fitted again, costs the film's terms more than DECIDED_COST either way (or the film pulled it
        out of the band the edit names). `edit`: the film leaves it open and the fit sits in the
        edit's band. `least spin`: the film leaves it open and the edit names nothing for it."""
        v = self.table()
        lim, max_speed = v["miscue_limit"], v["max_cue_speed_m_s"]
        speed, tx, ty, q = (float(c) for c in x)
        base = self.film_loss(info)

        def loss(s, a, b, at=q):
            if not (MIN_SPEED <= s <= max_speed) or math.hypot(a, b) > 0.53 or not 0.0 <= at <= 1.0:
                return 1e4
            return self.film_loss(self.score_break(self.shoot_break(params, s, a, b, at), (s, a, b, at))[1])

        def open_to(a, b):
            # the film leaves the tip here open if some pace and some line of the object ball play it as well
            best = min(loss(speed * k, a, b) for k in (0.8, 1.0, 1.25))
            if best - base <= DECIDED_COST:
                return True
            res = minimize(lambda y: loss(y[0], a, b, y[1]), [speed, q], method="Nelder-Mead",
                           options={"xatol": 0.01, "fatol": 0.05, "maxfev": 40, "initial_simplex": [
                               [speed, q], [speed * 0.9, q], [speed, q + (0.2 if q <= 0.5 else -0.2)]]})
            return res.fun - base <= DECIDED_COST

        step = DECIDED_STEP * lim
        named = self.named or {}
        out = {}
        for part, moves, word, bands in (("height", [(tx, ty - step), (tx, ty + step)], height_of(ty / lim), HEIGHTS),
                                         ("side", [(tx - step, ty), (tx + step, ty)], side_of(tx / lim), SIDES)):
            moves = [(a, b) for a, b in moves if max(abs(a), abs(b)) <= 0.45 and math.hypot(a, b) <= 0.53]
            said = label(named.get(part))
            if moves and not any(open_to(a, b) for a, b in moves):
                out[part] = "film"
            elif said in bands:
                out[part] = "edit" if said == word else "film"
            else:
                out[part] = "least spin"
        pace_open = any(loss(speed * k, tx, ty) - base <= DECIDED_COST for k in (1.0 - DECIDED_PACE, 1.0 + DECIDED_PACE))
        out["pace"] = "film" if not pace_open else "edit" if isinstance(named.get("pace"), (int, float)) else "least spin"
        return out

    def with_ball_at(self, i, to):
        """This shot with ball i at `to`; None when that is off the bed or against another ball."""
        return self.with_balls_at({i: to})

    def with_balls_at(self, places, touching=False):
        """This shot with each ball i of `places` at places[i]; None when one is off the bed or,
        unless `touching`, against another ball. Balls put touching are parted as measured ones are."""
        now = [places.get(j, b["r"]) for j, b in enumerate(self.start)]
        for i, to in places.items():
            if abs(to[0]) > HALF_L - R or abs(to[1]) > HALF_W - R:
                return None
            if not touching and any(j != i and math.hypot(r[0] - to[0], r[1] - to[1]) < 2 * R + 1e-5 for j, r in enumerate(now)):
                return None
        d = copy.deepcopy(self.d)
        for i, to in places.items():
            k = next(k for k, b in enumerate(self.d["balls"]) if b is self.balls[i])
            d["balls"][k]["r"] = [round(to[0], 4), round(to[1], 4)]
        shot = type(self)(self.path, self.tag, data=d)
        shot.values, shot.starts, shot.stop_keep = self.values, self.starts, self.stop_keep
        return shot

    def moves_from(self, measured, why=None):
        """Every ball that lies elsewhere than in `measured`, the same shot as the film has it: a move
        is {"ball", "index", "from", "to", "by_m"}, with `why` when it is given."""
        out = []
        for i, (a, b) in enumerate(zip(measured.start, self.start)):
            by = math.hypot(b["r"][0] - a["r"][0], b["r"][1] - a["r"][1])
            if by > 1e-9:
                out.append({"ball": a["ball"], "index": i, "from": [round(c, 4) for c in a["r"]], "to": [round(c, 4) for c in b["r"]],
                            "by_m": round(by, 4)})
                if why:
                    out[-1]["why"] = why
        return out

    def spins_on(self, rec):
        """How long the cue ball goes on spinning on the spot after every ball has stopped moving, seconds."""
        cue = rec["segments"][0]
        if len(cue) < 2 or cue[-2]["start"]["motion"] != "spinning":
            return 0.0
        # a ball's last segment begins when it comes to rest or drops
        others = max((segs[-1]["t0"] for segs in rec["segments"][1:] if len(segs) > 1), default=0.0)
        return max(rec["t_end"] - max(cue[-2]["t0"], others), 0.0)

    def in_the_way(self, rec, m):
        """Balls that a move of a centimetre or so might clear, each with the way to move it: one the
        cue ball should not touch, one the object ball meets short of its pocket, the cannon ball the
        cue ball passes."""
        v = self.table()
        out = []

        def aside(i, mover, t):
            c, before = position(rec, mover, t, v), position(rec, mover, max(t - 0.02, 0.0), v)
            q = self.start[i]["r"]
            ux, uy = c[0] - before[0], c[1] - before[1]
            n = math.hypot(ux, uy) or 1.0
            ux, uy = ux / n, uy / n
            dx, dy = q[0] - c[0], q[1] - c[1]
            along = dx * ux + dy * uy
            px, py = dx - along * ux, dy - along * uy
            p = math.hypot(px, py)
            if p < 1e-6:
                return [(i, (-uy, ux)), (i, (uy, -ux))]
            return [(i, (px / p, py / p))]

        wrong = next(((t, b) for t, b in m["contacts"] if b not in self.touchable), None)
        if wrong:
            out += aside(wrong[1], 0, wrong[0])
        if m["object_pocket"] != self.pocket_i:
            hit = next((e for e in rec["events"] if e["kind"] == "ball_ball" and self.object in (e["a"], e["b"])
                        and 0 not in (e["a"], e["b"])), None)
            if hit:
                out += aside(hit["b"] if hit["a"] == self.object else hit["a"], self.object, hit["t"])
        if self.cannon and self.pack and not any(b in self.pack for _, b in m["contacts"]):
            gap, i, p = self.closest(rec, m["t0"], self.pack)
            q = self.start[i]["r"]
            n = math.hypot(p[0] - q[0], p[1] - q[1]) or 1.0
            out.append((i, ((p[0] - q[0]) / n, (p[1] - q[1]) / n)))
        return out

    def fit_moving(self, params=None, result=None, rounds=2):
        """fit_break, and when no strike meets the required points, the ball in the way moved within
        its measuring error (design 7.1) and fitted again. Returns (shot, result, moves); a move is
        {"ball", "index", "from", "to", "by_m"} from where the film measured it. A move that leaves a
        required point missed is not kept."""
        first = result = result or self.fit_break(params)
        shot, moved = self, {}
        for _ in range(rounds):
            if result[2].get("ok") or result[3] is None:
                break
            found = partial = None
            missed = len(result[2]["required"])

            def weigh(trial, res, i):
                # a move that clears every required point wins; one that clears some is kept for the next round
                nonlocal partial
                if res[2].get("ok"):
                    return trial, res, i
                if partial is None and len(res[2]["required"]) < missed:
                    partial = (trial, res, i)
                return None

            tries = shot.in_the_way(result[3], result[2]["m"])
            for i, (dx, dy) in tries:
                was, now, err = self.start[i]["r"], shot.start[i]["r"], self.error_of(i)
                for frac in (1 / 3, 2 / 3, 1.0):
                    to = [now[0] + dx * err * frac, now[1] + dy * err * frac]
                    if math.hypot(to[0] - was[0], to[1] - was[1]) > err + 1e-9:
                        break
                    trial = shot.with_ball_at(i, to)
                    if trial is not None:
                        found = weigh(trial, trial.refit(params, result[1]), i)
                    if found:
                        break
                if found:
                    break
            if not found:
                # a short search from the old strike was not enough: fit afresh with the full move
                for i, (dx, dy) in tries[:2]:
                    was, now, err = self.start[i]["r"], shot.start[i]["r"], self.error_of(i)
                    left = err - math.hypot(now[0] - was[0], now[1] - was[1])
                    trial = shot.with_ball_at(i, [now[0] + dx * left, now[1] + dy * left]) if left > 1e-4 else None
                    if trial is not None:
                        found = weigh(trial, trial.fit_break(params), i)
                    if found:
                        break
            found = found or partial
            if not found:
                break
            shot, result, i = found
            was, to = self.start[i]["r"], shot.start[i]["r"]
            moved[i] = {"ball": self.start[i]["ball"], "index": i, "from": [round(c, 4) for c in was],
                        "to": [round(c, 4) for c in to], "by_m": round(math.hypot(to[0] - was[0], to[1] - was[1]), 4)}
        if not result[2].get("ok"):
            return self, first, []
        return shot, result, list(moved.values())

    def fit_opening(self, params, result, tries, reach_m, seed=1):
        """The opening of a pack turns on a hair: a red a millimetre off, or a strike a hundredth
        softer, sends the reds elsewhere, and no search by slope finds the film's. This one goes by
        trial, `tries` of them from the fitted `result`. Each moves the strike a little, or the
        balls the cue ball meets after the pot (each within `reach_m` of where this shot has it,
        never beyond its measuring error), from the best so far, and is kept when it costs less:
        cost(), and a little for a cue ball left spinning on the spot. A strike is tried as a
        fixture holds it, its aim solved on this layout, so what is found is what the fixture
        plays. The cue ball's stop is kept as fit_break's second search keeps it, from where
        `result` has it. At the end a ball whose move the opening does not need is put back.
        Returns (shot, result); the same seed makes the same trials."""
        rng = random.Random(seed)
        if result[2].get("stop_off") is not None:
            self.stop_keep = max(result[2]["stop_off"], STOP_KEEP_M)
        max_speed = self.table()["max_cue_speed_m_s"]
        movable = sorted(self.touchable - {self.object, self.first_i})
        reach = {i: min(reach_m, self.error_of(i)) for i in movable}

        def trial(x, aim, offsets):
            places = {i: [self.start[i]["r"][0] + d[0], self.start[i]["r"][1] + d[1]] for i, d in offsets.items() if d != (0.0, 0.0)}
            shot = self.with_balls_at(places, touching=True) if places else self
            # balls put overlapping are parted: none may end beyond its reach, or move at all if it is not one of these
            if shot is None or any(math.hypot(b["r"][0] - a["r"][0], b["r"][1] - a["r"][1]) > reach.get(i, 0.0) + 1e-9
                                   for i, (a, b) in enumerate(zip(self.start, shot.start))):
                return None
            rec = shot.sim(aim[0], x[1], x[2], x[0], params)
            if rec is None:
                return None
            rec["aim"], rec["aim_cost"] = aim
            loss, info = shot.cost(rec, x)
            return loss + SPIN_ON_COST * self.spins_on(rec), shot, (loss, x, info, rec)

        x = [round(float(result[1][0]), 3), round(float(result[1][1]), 4), round(float(result[1][2]), 4), round(float(result[1][3]), 3)]
        aim = (result[3]["aim"], result[3].get("aim_cost", 0.0))
        offsets = {i: (0.0, 0.0) for i in movable}
        best = trial(x, aim, offsets)
        if best is None:
            return self, result
        for _ in range(tries):
            new_x, new_aim, new_offsets, roll = x, aim, dict(offsets), rng.random()
            if roll < 0.4:
                new_x = [round(x[0] * (1.0 + rng.gauss(0.0, OPENING_STEP[0])), 3), round(x[1] + rng.gauss(0.0, OPENING_STEP[1]), 4),
                         round(x[2] + rng.gauss(0.0, OPENING_STEP[2]), 4), round(min(max(x[3] + rng.gauss(0.0, OPENING_STEP[3]), 0.0), 1.0), 3)]
                if not (MIN_SPEED <= new_x[0] <= max_speed) or math.hypot(new_x[1], new_x[2]) > 0.53 or max(abs(new_x[1]), abs(new_x[2])) > 0.45:
                    continue
                # the aim is solved on this layout: the balls moved are met after the pot
                rec = self.shoot_break(params, *new_x)
                if rec is None:
                    continue
                new_aim = (rec["aim"], rec.get("aim_cost", 0.0))
            if roll >= 0.25:
                for i in movable:
                    if rng.random() < 0.5:
                        dx, dy = offsets[i][0] + rng.gauss(0.0, reach[i] / 3.0), offsets[i][1] + rng.gauss(0.0, reach[i] / 3.0)
                        over = math.hypot(dx, dy) / reach[i] if reach[i] > 0.0 else INF
                        new_offsets[i] = (0.0, 0.0) if over == INF else (round(dx / max(over, 1.0), 4), round(dy / max(over, 1.0), 4))
            got = trial(new_x, new_aim, new_offsets)
            if got is not None and got[0] < best[0] - 1e-9:
                best, x, aim, offsets = got, new_x, new_aim, new_offsets
        # a ball the opening does not need moved goes back where it was measured
        for i in sorted(movable, key=lambda i: -math.hypot(*offsets[i])):
            if offsets[i] != (0.0, 0.0):
                back = dict(offsets)
                back[i] = (0.0, 0.0)
                got = trial(x, aim, back)
                if got is not None and got[0] <= best[0] + 1e-9:
                    best, offsets = got, back
        return best[1], best[2]

    def judge(self, info):
        """The design's standard for a fitted shot: the required points, the cushions in order, the
        stop within 15 cm. `loose` is what the fixture records when the last two are not met."""
        m = info.get("m") or {}
        ours = [c["cushion"] for c in m.get("held", [])]
        film = [c[0] for c in self.film_held]
        stop_off = info.get("stop_off")
        whys = []
        # a run not seen whole cannot be shown to take the film's cushions unless ours are exactly the ones seen
        if ours != film and self.cushions_known:
            whys.append("the cue ball takes %s where the film's takes %s" % (", ".join(ours) or "no cushion",
                                                                             ", ".join(film) or "none"))
        elif ours != film:
            whys.append("the run was not seen whole: the cue ball takes %s, the film saw %s" % (
                ", ".join(ours) or "no cushion", ", ".join(film) or "no cushion"))
        if not self.stop_unseen and (stop_off is None or stop_off > STOP_STANDARD_M):
            whys.append("it stops %s from the film's" % ("?" if stop_off is None else "%.0f cm" % (stop_off * 100)))
        # C15 wants a number even where the film shows no stop to be off from
        loose = {"why": "; ".join(whys), "stop_off_m": round(stop_off, 3) if stop_off is not None else 0.0} if whys else None
        return {"ok": bool(info.get("ok")), "required": list(info.get("required", [])), "cushions_ok": ours == film,
                "ours": ours, "film": film, "stop_off": stop_off, "loose": loose}

    def line(self, m):
        txt = ""
        for c in m["cushions"][:4]:
            v = c["v_roll"]
            txt += " | %s (%.2f,%.2f) t%.2f out %.2f m/s %.0f deg" % (
                "L" if c["kind"] == "ball_line" else "J", c["r"][0], c["r"][1], c["t"], math.hypot(v[0], v[1]),
                math.degrees(math.atan2(v[1], v[0])))
        txt += " | balls %s | end (%.2f,%.2f)" % ([(round(b["t"], 2), b["ball"]) for b in m["balls"][:4]], m["end"][0], m["end"][1])
        return txt


def real_line(shot):
    txt = "film:"
    for name, r, t in shot.cushions:
        txt += " | %s (%.2f,%.2f) t%.2f" % (name, r[0], r[1], t - shot.t_first)
    if shot.cannon:
        txt += " | cannon ball %d at (%.2f,%.2f) t%.2f" % (shot.cannon_i, shot.cannon["r"][0], shot.cannon["r"][1],
                                                           shot.cannon["t"] - shot.t_first)
    return txt


if __name__ == "__main__":
    path = sys.argv[1]
    params, max_speed = None, 6.5
    tip_x, tip_y = (-0.45, 0.45), (-0.45, 0.45)
    for a in sys.argv[2:]:
        if a.startswith("--params="):
            params = a[9:]
        elif a.startswith("--max="):
            max_speed = float(a[6:])
        elif a.startswith("--tip-x="):
            tip_x = tuple(float(v) for v in a[8:].split(","))
        elif a.startswith("--tip-y="):
            tip_y = tuple(float(v) for v in a[8:].split(","))
    values = json.loads(Path(params or REPO / "core/data/table_params.json").read_text())["values"]
    shot = Shot(path, tag=Path(path).stem)
    print(real_line(shot), flush=True)
    if shot.break_shot:
        shot, (s, x, info, rec), moves = shot.fit_moving(params)
        j = shot.judge(info)
        print("loss %.2f speed %.3f tip (%.4f, %.4f) aim %.5f required %s; cushions ours %s, film %s; stop off %s; loose %s; moved %s" % (
            s, x[0], x[1], x[2], rec["aim"] if rec else float("nan"), j["required"] or "met", j["ours"], j["film"],
            "-" if j["stop_off"] is None else "%.1f cm" % (j["stop_off"] * 100), j["loose"], moves or "none"))
        print("terms", {k: round(t, 2) for k, t in info["terms"].items()})
        sys.exit(0)
    s, x, info, rec = shot.fit(params, values["roll_friction"], max_speed, tip_x, tip_y)
    print("loss %.2f speed %.2f tip (%.3f, %.3f) aim %.4f terms %s cannon: %s" % (
        s, x[0], x[1], x[2], rec["aim"] if rec else float("nan"), info.get("terms") if info else None,
        info.get("cannon") if info else None))
    if info and info.get("m"):
        print("ours:" + shot.line(info["m"]))
