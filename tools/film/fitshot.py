# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Fit a filmed shot: the cue speed and tip offset that best reproduce its measured cushions and cannon.

The measurements are docs/calibration/films/shot_<n>.json (docs/calibration/targets.md, the filmed
shots). Needs the Release ofs_sim_cli (build/windows-physics, or the one OFS_SIM_CLI names). Working
files go to build/film-fit.

A break's shot (docs/calibration/films/osullivan_1997/README.md: it has `seen` and `named`) is
fitted to the practice design's 7.2 instead: the pot, the cue ball's balls and its staying on the
table are required; its cushions, stopping place, heading off the first ball and times are scored;
the edit's labels and the least spin decide what the film leaves open. When no strike meets the
required points, the ball in the way is moved within the measuring error.

usage: uv run tools/film/fitshot.py docs/calibration/films/shot_7.json [--params=FILE] [--max=6.5]
           [--tip-x=lo,hi] [--tip-y=lo,hi]
"""
import copy, json, math, os, subprocess, sys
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
ORDER_COST = 60.0
REQUIRED_COST = 1000.0
# The edit's labels are a hint, never a measurement: the next band costs about what 4 cm of stop does.
# The margin keeps a fitted tip off a band's edge, so the strip's words read as the edit's.
PRIOR_WEIGHT, PRIOR_UNIT, PRIOR_MARGIN, PACE_SLACK = 0.3, 0.1, 0.03, 0.1
LEAST_SPIN = 0.5
PACE_EXPONENT = 1.5  # game/scripts/input/pull_control.gd, POWER_EXPONENT
MEASURING_ERROR_M = 0.015
STOP_STANDARD_M = 0.15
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
        self.values = None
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
        self.moved = self.d.get("moved") or []
        self.pocket_i = min(range(len(POCKETS)), key=lambda i: math.hypot(POCKETS[i][1][0] - self.pocket[0],
                                                                         POCKETS[i][1][1] - self.pocket[1]))
        self.pocket_name = POCKETS[self.pocket_i][0]
        # every cushion after the first ball, as C8 counts them, not only those before the cannon
        self.film_cushions = [(e["with"], e["r"], e["t"]) for e in ev
                              if e["kind"] == "cushion" and e["t"] > self.t_first and turns(e)]
        self.film_balls = [(self.index_of(e["with"], None, near=e["r"]), e["r"], e["t"]) for e in balls_hit[1:]]
        self.touchable = {self.object} | {i for i in self.allowed if i is not None} | self.pack
        if self.seen != "all":
            # an unseen run may have touched any ball that moved, never one that stayed put
            for mv in self.moved:
                was = mv.get("from") or mv.get("r") or mv.get("was_at")
                i = self.index_of(mv["ball"], near=was) if mv.get("ball") and was else None
                if i is not None:
                    self.touchable.add(i)
        err = self.d.get("measuring_error_m")
        if err is None and isinstance(self.d.get("calibration"), dict):
            err = self.d["calibration"].get("error_m")
        self.error_m = float(err) if isinstance(err, (int, float)) else MEASURING_ERROR_M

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
        pos = {"cue_ball": 0, "start": {"balls": self.start},
               "strike": {"aim_rad": aim, "tip_x": tip_x, "tip_y": tip_y, "elevation_rad": 0.0, "speed_m_s": speed}}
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

    def shoot(self, params, speed, tip_x, tip_y):
        """Aim so the object ball leaves on its measured line (to the pocket when potted)."""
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
        """The cue ball in a simulated record: the balls it touches, its cushions after the first ball
        (running along a cushion is one touch of it), where it and the object ball end."""
        v = self.table()
        cue_ev = [e for e in rec["events"] if 0 in (e.get("a"), e.get("b"))]
        contacts = [(e["t"], e["b"] if e["a"] == 0 else e["a"]) for e in cue_ev if e["kind"] == "ball_ball"]
        t0 = contacts[0][0] if contacts else 0.0
        cushions = []
        for e in cue_ev:
            if not contacts or e["kind"] not in ("ball_line", "ball_arc") or e["t"] <= t0 + 1e-9:
                continue
            r = position(rec, 0, e["t"], v)
            name = rail_of(r)
            if cushions and cushions[-1]["cushion"] == name and self.along(rec, cushions[-1]["t_abs"], e["t"], name):
                continue
            cushions.append({"cushion": name, "r": r, "t": e["t"] - t0, "t_abs": e["t"]})
        final = rec["final"]["balls"]
        return {"t0": t0, "first": contacts[0][1] if contacts else None, "contacts": contacts, "cushions": cushions,
                "cue_potted": final[0]["pocket"] >= 0, "end": list(final[0]["r"][:2]),
                "object_pocket": final[self.object]["pocket"], "object_end": list(final[self.object]["r"][:2])}

    def along(self, rec, t_a, t_b, name):
        axis, val = CUSHIONS[name]
        return all(abs(position(rec, 0, t_a + (t_b - t_a) * k / 5, self.table())[axis] - val) < 0.02 for k in range(1, 5))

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

    def score_break(self, rec, x):
        """REQUIRED_COST for each required point missed, with how far it was missed, then the film's
        terms, the edit's labels and the least spin. info["required"] says what was missed."""
        speed, tx, ty = (float(c) for c in x)
        named, spin = self.prior(speed, tx, ty)
        info = {"required": [], "terms": {}, "stop_off": None, "ok": False}
        if rec is None:
            info["required"].append("the simulator refused the strike")
            return 5 * REQUIRED_COST, info
        v = self.table()
        m = self.follow(rec)
        info["m"] = m
        req, extra = info["required"], 0.0
        if m["first"] != self.object:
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
        if self.cannon and not any(b in self.pack for _, b in m["contacts"]):
            gap = self.closest(rec, m["t0"], self.pack)[0] if self.pack else 1.0
            req.append("the cue ball passes %.1f cm from %s" % (gap * 100, self.ball_name(self.cannon_i)))
            extra += min(max(gap, 0.0) / PLACE_M, 10.0) ** 2
        terms = info["terms"]
        info["stop_off"] = math.hypot(m["end"][0] - self.stop[0][0], m["end"][1] - self.stop[0][1])
        terms["stop"] = (info["stop_off"] / PLACE_M) ** 2
        if self.seen != "start and finish":
            ours = [c["cushion"] for c in m["cushions"]]
            pairs, cost = align(ours, [c[0] for c in self.film_cushions], self.seen == "all")
            terms["order"] = ORDER_COST * cost
            # a slope towards a cushion missed: how near the cue ball comes to where the film's touched it
            matched = {k for _, k in pairs}
            for k, (name, r, t) in enumerate(self.film_cushions):
                if k not in matched:
                    near = min(math.hypot(p[0] - r[0], p[1] - r[1]) for p in self.track(rec, m["t0"]))
                    terms["order"] += min(near / PLACE_M, 10.0) ** 2
            place = time = 0.0
            for i, k in pairs:
                c, (name, r, t) = m["cushions"][i], self.film_cushions[k]
                axis = CUSHIONS[name][0]
                place += ((c["r"][1 - axis] - r[1 - axis]) / PLACE_M) ** 2
                time += ((c["t"] - (t - self.t_first)) / TIME_S) ** 2
            for i, r, t in self.film_balls:
                group = self.pack if i in self.pack else {i}
                hit = next((tc for tc, b in m["contacts"][1:] if b in group), None)
                if i is not None and hit is not None:
                    p = position(rec, 0, hit, v)
                    place += (math.hypot(p[0] - r[0], p[1] - r[1]) / PLACE_M) ** 2
                    time += ((hit - m["t0"] - (t - self.t_first)) / TIME_S) ** 2
            terms["places"], terms["times"] = place, time
            if self.after_heading is not None:
                h = self.heading_after(rec, m["t0"])
                if h is not None:
                    terms["heading"] = (((h - self.after_heading + 180.0) % 360.0 - 180.0) / HEADING_DEG) ** 2
        terms["named"], terms["spin"] = named, spin
        info["ok"] = not req
        return REQUIRED_COST * len(req) + extra + sum(terms.values()), info

    def seeds(self, max_speed):
        """Cue speeds to search from: about the edit's pace and the speed the film shows before the first ball."""
        out = set()
        pace = self.named.get("pace")
        if isinstance(pace, (int, float)) and pace > 0:
            out |= {max_speed * pace ** PACE_EXPONENT * k for k in (0.7, 0.85, 1.0, 1.2, 1.45)}
        if self.cue_speed_before:
            # the ball leaves at about 1.25 times the cue's speed and slows on its way to the first ball
            out |= {self.cue_speed_before / 1.25 * k for k in (0.95, 1.15, 1.35)}
        if not out:
            out = {1.5, 2.2, 3.0, 4.0, 5.0, 6.0}
        return sorted({round(min(max(s, 0.5), max_speed), 3) for s in out})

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

    def fit_break(self, params=None):
        self.values = table_values(params)
        v = self.values
        return self.fit(params, v["roll_friction"], v["max_cue_speed_m_s"], (-0.45, 0.45), (-0.45, 0.45),
                        self.seeds(v["max_cue_speed_m_s"]), self.named_tips())

    def refit(self, params, x0):
        """A short search from x0, for a layout a hair from the one x0 was fitted on."""
        self.values = self.values or table_values(params)
        v = self.values
        f = self.objective(params, v["roll_friction"], v["max_cue_speed_m_s"], (-0.45, 0.45), (-0.45, 0.45))
        x0 = [float(c) for c in x0]
        res = minimize(f, x0, method="Nelder-Mead",
                       options={"xatol": 0.004, "fatol": 0.02, "maxfev": 60,
                                "initial_simplex": [x0, (x0[0] * 0.95, x0[1], x0[2]), (x0[0], x0[1] + 0.03, x0[2]),
                                                    (x0[0], x0[1], x0[2] + 0.03)]})
        x = res.x if res.fun < f(x0) else x0
        rec = self.shoot(params, *x)
        s, info = self.score_break(rec, x)
        return s, x, info, rec

    def with_ball_at(self, i, to):
        """This shot with ball i at `to`; None when that is off the bed or against another ball."""
        if abs(to[0]) > HALF_L - R or abs(to[1]) > HALF_W - R:
            return None
        if any(j != i and math.hypot(b["r"][0] - to[0], b["r"][1] - to[1]) < 2 * R + 1e-5 for j, b in enumerate(self.start)):
            return None
        d = copy.deepcopy(self.d)
        k = next(k for k, b in enumerate(self.d["balls"]) if b is self.balls[i])
        d["balls"][k]["r"] = [round(to[0], 4), round(to[1], 4)]
        shot = type(self)(self.path, self.tag, data=d)
        shot.values = self.values
        return shot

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

    def judge(self, info):
        """The design's standard for a fitted shot: the required points, the cushions in order, the
        stop within 15 cm. `loose` is what the fixture records when the last two are not met."""
        m = info.get("m") or {}
        ours = [c["cushion"] for c in m.get("cushions", [])]
        film = [c[0] for c in self.film_cushions]
        stop_off = info.get("stop_off")
        whys = []
        # a run not seen whole cannot be shown to take the film's cushions unless ours are exactly the ones seen
        if ours != film and self.seen == "all":
            whys.append("the cue ball takes %s where the film's takes %s" % (", ".join(ours) or "no cushion",
                                                                             ", ".join(film) or "none"))
        elif ours != film:
            whys.append("the run was not seen whole: the cue ball takes %s, the film saw %s" % (
                ", ".join(ours) or "no cushion", ", ".join(film) or "no cushion"))
        if stop_off is None or stop_off > STOP_STANDARD_M:
            whys.append("it stops %s from the film's" % ("?" if stop_off is None else "%.0f cm" % (stop_off * 100)))
        loose = {"why": "; ".join(whys), "stop_off_m": round(stop_off, 3) if stop_off is not None else None} if whys else None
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
