# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Fit every measured shot of a filmed break on the committed table and write it as a position fixture.

Each <films folder>/shot_<nn>.json present is fitted as fitshot.Shot fits a break's shot (the practice
design, 7.2), a ball in the way moved within its measuring error when no strike meets the required
points, and written as core/tests/fixtures/positions/<prefix>_<nn>.json. The break file's `shots` gain
each one's position and ball, keeping any hint already there. One line a shot is printed; what the fit
found for each is kept in <films folder>/fit.json, and <films folder>/fit_report.md is written from
that: the table, the loose shots, the 1997 cloth's pace off the rolling legs and how much softer our
table plays the break. A shot file without `seen` or `named` takes them from the folder's index.json
and named.json.

<films folder>/fit_hand.json holds what the fit is told by hand, by shot number: `object_heading_deg`
(the potted ball's run read off the frames where the tracker could not follow it), `cushions` (every
cushion the film shows the cue ball take, in order, where a cutaway's own camera shows what the
overhead one missed, and `cushions_how` for one never measured), `speeds` (cue speeds to search from),
`starts` (how many places the search sets out from, 4 unless given) and `remark` (a sentence for the
fixture's note and the report).

--only fits those shots and leaves the others' fixtures and their lines in fit.json as they are.
--judge fits no fixture: every fixture's strike is played again and judged, and the report rewritten.
Either way each strike is also searched again with the film's speed into the first ball left out of
the loss (fitshot.free_of_speed), for the report's pace finding only.

usage: uv run tools/film/write_break.py docs/calibration/films/osullivan_1997 core/data/breaks/osullivan_1997.json
           [--only=1,2,3] [--jobs=2] [--prefix=os97] [--out=DIR] [--report=FILE] [--judge]
"""
import json, math, re, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import fitshot

OUT = fitshot.REPO / "core/tests/fixtures/positions"
POCKET_WORDS = {"top_left": "the top left corner", "top_right": "the top right corner",
                "middle_left": "the left middle pocket", "middle_right": "the right middle pocket",
                "baulk_left": "the baulk left corner", "baulk_right": "the baulk right corner"}
SEEN_WORDS = {"all": "Seen whole.",
              "start and finish": "Seen at its start and finish only: the fit holds the pot, the balls and where the cue ball stops.",
              "start, finish and part of the run": "Seen at its start and finish and in part between: the fit holds what was seen."}
STRIP_SIDES = {"touch right": "a touch of right", "touch left": "a touch of left"}


def shot_files(folder, only=None):
    out = []
    for p in Path(folder).glob("shot_*.json"):
        m = re.fullmatch(r"shot_(\d+)", p.stem)
        if m and (only is None or int(m.group(1)) in only):
            out.append((int(m.group(1)), p))
    return sorted(out)


def entry(path, n):
    if not path.exists():
        return None
    return next((s for s in json.loads(path.read_text(encoding="utf-8")).get("shots", []) if s.get("n") == n), None)


def by_hand(folder, n):
    path = Path(folder) / "fit_hand.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8")).get("shots", {}).get(str(n), {})


def load(folder, n, path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if "seen" not in d:
        d["seen"] = (entry(Path(folder) / "index.json", n) or {}).get("seen")
    if "named" not in d:
        d["named"] = entry(Path(folder) / "named.json", n) or {}
    hand = by_hand(folder, n)
    if isinstance(hand.get("object_heading_deg"), (int, float)):
        d["object_ball"]["heading_out_deg"] = float(hand["object_heading_deg"])
    if isinstance(hand.get("cushions"), list):
        d["hand_cushions"], d["hand_cushions_how"] = hand["cushions"], hand.get("cushions_how")
    return d


def describe_strike(shot, x):
    v = shot.table()
    lim = v["miscue_limit"]
    return fitshot.height_of(x[2] / lim), fitshot.side_of(x[1] / lim), fitshot.pace_of(x[0], v["max_cue_speed_m_s"])


def strip_words(height, side):
    """The tip as the game's strip says it (TipWords.describe)."""
    side = STRIP_SIDES.get(side, side)
    if side == "centre":
        return height
    return side if height == "centre" else f"{height} · {side}"


def against_edit(shot, x):
    """Where the fitted strike reads differently from the edit's labels: the film wins, the note says so."""
    named = shot.named or {}
    height, side, pace = describe_strike(shot, x)
    said = []
    if fitshot.label(named.get("height")) in fitshot.HEIGHTS and fitshot.label(named.get("height")) != height:
        said.append(f"the edit names the height {fitshot.label(named['height'])}, the film {height}")
    if fitshot.label(named.get("side")) in fitshot.SIDES and fitshot.label(named.get("side")) != side:
        said.append(f"the edit names the side {fitshot.label(named['side'])}, the film {side}")
    if isinstance(named.get("pace"), (int, float)) and abs(pace - named["pace"]) > fitshot.PACE_SLACK:
        said.append("the edit's pace bar shows %.2f, ours %.2f" % (named["pace"], pace))
    return said


def note(shot, n, film_path, judged, moves, x, who, remark=""):
    ball = shot.start[shot.object]["ball"]
    parts = [f"{who}, shot {n} of the break: the {ball} into {POCKET_WORDS[shot.pocket_name]}.",
             SEEN_WORDS[shot.seen],
             f"Measured from the broadcast ({film_path}): `measured` holds each cushion's place and time, the cannon, "
             "where the cue ball stopped and the pocket, with times counted from the first ball contact. The strike is "
             "the pace and tip offset that fit the film best on the committed table."]
    if shot.first_i != shot.object:
        parts.append("The cue ball kisses the %s (ball %d) on its way to the %s: `first_ball`." % (
            shot.start[shot.first_i]["ball"], shot.first_i, ball))
    if not shot.first_seen:
        parts.append("The strike is inside a cutaway, so no time is given.")
    if shot.stop_unseen:
        parts.append("The film ends with the cue ball still rolling: `last_seen` is its last place on film and there is "
                     "no stop to hold.")
    if any(c[2] is None for c in shot.film_held):
        parts.append("A cushion with `how` in place of a time is %s." % shot.unmeasured_how)
    if remark:
        parts.append(remark)
    said = against_edit(shot, x)
    if said:
        parts.append("Where the film and the edit differ the film wins: " + "; ".join(said) + ".")
    for mv in moves:
        parts.append("The %s (ball %d) is moved %.1f cm from (%.4f, %.4f) to (%.4f, %.4f), within the measuring "
                     "error, so the shot can be played." % (mv["ball"], mv["index"], mv["by_m"] * 100, *mv["from"], *mv["to"]))
    if judged["required"]:
        parts.append("It misses the required points: " + "; ".join(judged["required"]) + ".")
    if judged["loose"]:
        parts.append("Loose: " + judged["loose"]["why"] + ".")
    return " ".join(parts)


def measured_of(shot, judged):
    """A fixture's `measured`: what the film shows, in the shape C15 reads."""
    timed = shot.first_seen
    t_first = shot.t_first

    def place(r):
        return [round(r[0], 3), round(r[1], 3)]

    cushions = []
    for c, r, t in shot.film_held:
        cushions.append({"cushion": c})
        if r is not None:
            cushions[-1]["r"] = place(r)
        if t is None:
            cushions[-1]["how"] = shot.unmeasured_how
        elif timed:
            cushions[-1]["t_s"] = round(t - t_first, 2)
    measured = {"cushions": cushions}
    if shot.cannon:
        measured["cannon"] = {"ball": shot.start[shot.cannon_i]["ball"], "index": shot.cannon_i, "pack": sorted(shot.pack),
                              "r": place(shot.cannon["r"])}
        if timed:
            measured["cannon"]["t_s"] = round(shot.cannon["t"] - t_first, 2)
    if shot.stop_unseen:
        r, t, v = shot.last_seen
        measured["stop_unseen"] = True
        measured["last_seen"] = {"r": place(r), "speed_m_s": round(math.hypot(v[0], v[1]), 2)}
        if timed:
            measured["last_seen"]["t_s"] = round(t - t_first, 2)
    else:
        measured["stop"] = {"r": place(shot.stop[0])}
        if timed:
            measured["stop"]["t_s"] = round(shot.stop[1] - t_first, 2)
    measured["object_ball"] = shot.object
    if shot.first_i != shot.object:
        measured["first_ball"] = shot.first_i
    measured["allowed_on_the_way"] = sorted(shot.touchable - shot.pack - {shot.object, shot.first_i})
    measured["pocket"] = shot.pocket_name
    if judged["loose"]:
        measured["loose"] = judged["loose"]
    return measured


def speeds(shot, rec, m):
    """The cue ball's speed off the cue and just before the first ball, the film's beside ours (m/s)."""
    v = shot.table()
    off = rec["segments"][0][0]["start"]["v"]
    before = fitshot.velocity(rec, 0, m["t0"], v, before=True)
    film = shot.d.get("cue_speed_before") if isinstance(shot.d.get("cue_speed_before"), dict) else {}
    return {"ours_off_the_cue": round(math.hypot(off[0], off[1]), 3), "ours_before": round(math.hypot(before[0], before[1]), 3),
            "film_off_the_cue": film.get("off_the_cue"), "film_before": film.get("speed")}


def free_speeds(shot, x):
    """What `speeds` gains from the fit set free of the film's speed: our pace and our cue ball's
    speed into the first ball then. Empty where the film measured no speed or the free fit fails."""
    if not (shot.cue_speed_before and shot.first_seen):
        return {}
    free = shot.free_of_speed(None, x)
    if free is None:
        return {}
    best, before = free
    pace = (best[0] / shot.table()["max_cue_speed_m_s"]) ** (1.0 / fitshot.PACE_EXPONENT)
    return {"free_before": round(before, 3), "free_pace": round(pace, 3)}


def rolling_leg(d, min_points=10, min_m=0.25):
    """The cloth's rolling resistance from a shot's last leg: the cue ball's points from 0.4 s after
    its last ball, cushion or bend down to rest, fitted as a ball slowing evenly (the root of the
    distance left falls in a line). None when the leg is short, bent or not seen to its end."""
    events = [e for e in d.get("events", []) if e.get("t") is not None]
    stops = [e for e in events if e["kind"] == "stop"]
    if not stops:
        return None
    stop = stops[-1]
    last = max([e["t"] for e in events if e["kind"] in ("ball", "cushion", "bend") and e["t"] < stop["t"]], default=None)
    if last is None:
        return None
    pts = [(p["t"], math.hypot(p["r"][0] - stop["r"][0], p["r"][1] - stop["r"][1])) for p in d.get("cue_path") or []
           if p.get("r") and last + 0.4 <= p["t"] <= stop["t"]]
    pts = [(t, s) for t, s in pts if s >= 0.03]
    if len(pts) < min_points or pts[0][1] - pts[-1][1] < min_m:
        return None
    t, root = np.array([p[0] for p in pts]), np.sqrt(np.array([p[1] for p in pts]))
    slope, at = np.polyfit(t, root, 1)
    left = root - (slope * t + at)
    if slope >= 0.0 or float(np.sqrt((left ** 2).mean())) > 0.01:
        return None
    return {"roll_friction": round(float(2.0 * slope * slope / 9.81), 4), "points": len(pts),
            "length_m": round(pts[0][1] - pts[-1][1], 2), "first_speed_m_s": round(float(-2.0 * slope * root[0]), 2)}


def fixture(shot, result, moves, n, name, film_path, who, remark=""):
    """The position fixture of a fitted shot, its strike played again for what it records."""
    s, x, info, rec = result
    strike = {"aim_rad": rec["aim"], "tip_x": round(float(x[1]), 4), "tip_y": round(float(x[2]), 4),
              "elevation_rad": 0.0, "speed_m_s": round(float(x[0]), 3)}
    rec2 = shot.sim(strike["aim_rad"], strike["tip_x"], strike["tip_y"], strike["speed_m_s"])
    if "aim_cost" in rec:
        rec2["aim_cost"] = rec["aim_cost"]
    loss, info2 = shot.score_break(rec2, (strike["speed_m_s"], strike["tip_x"], strike["tip_y"]))
    judged = shot.judge(info2)
    fx = {"name": name, "note": note(shot, n, film_path, judged, moves, x, who, remark), "cue_ball": 0,
          "start": {"balls": shot.start}, "strike": strike, "measured": measured_of(shot, judged)}
    return fx, row_of(shot, n, name, strike, loss, info2, judged, moves, rec2)


def row_of(shot, n, name, strike, loss, info, judged, moves, rec):
    x = (strike["speed_m_s"], strike["tip_x"], strike["tip_y"])
    m = info.get("m") or {}
    return {"n": n, "name": name, "ball": shot.start[shot.object]["ball"], "pocket": shot.pocket_name, "seen": shot.seen,
            "loss": loss, "terms": {k: round(t, 3) for k, t in info["terms"].items()},
            "stop_off": judged["stop_off"], "cushions_ok": judged["cushions_ok"], "ours": judged["ours"],
            "film": judged["film"], "all_ours": [c["cushion"] for c in m.get("cushions", [])],
            "all_film": [c[0] for c in shot.film_cushions], "required": judged["required"], "loose": judged["loose"],
            "moves": moves, "strike": list(describe_strike(shot, x)),
            "speeds": speeds(shot, rec, m) if rec is not None and m else None,
            "rolling_leg": None if shot.stop_unseen else rolling_leg(shot.d),
            "against_edit": against_edit(shot, x), "first_seen": shot.first_seen, "stop_unseen": shot.stop_unseen,
            "named": {k: shot.named.get(k) for k in ("height", "side", "pace")}}


def film_path_of(path):
    film_path = Path(path).resolve()
    try:
        return film_path.relative_to(fitshot.REPO).as_posix()
    except ValueError:
        return film_path.name


def work(job):
    n, path, folder, prefix, who = job
    name = f"{prefix}_{n:02d}"
    try:
        hand = by_hand(folder, n)
        shot = fitshot.Shot(path, tag=f"{prefix}{n:02d}", data=load(folder, n, path))
        if hand.get("speeds"):
            shot.seeds = lambda max_speed, given=hand["speeds"]: [min(float(s), max_speed) for s in given]
        if hand.get("starts"):
            shot.starts = int(hand["starts"])
        shot, result, moves = shot.fit_moving()
        if result[3] is None:
            raise RuntimeError("the simulator refused every strike tried")
        result = shot.finish(None, result)
        fx, row = fixture(shot, result, moves, n, name, film_path_of(path), who, hand.get("remark", ""))
        row["decided"] = shot.decided(None, result[1], result[2])
        row["q"] = round(float(result[1][3]), 3)
        if row["speeds"]:
            row["speeds"].update(free_speeds(shot, [fx["strike"]["speed_m_s"], fx["strike"]["tip_x"], fx["strike"]["tip_y"], row["q"]]))
        row["remark"] = hand.get("remark", "")
        return n, (fx, row)
    except Exception as e:  # one bad shot file must not stop the break
        return n, (None, {"n": n, "name": name, "error": f"{type(e).__name__}: {e}"})


def judge_again(job):
    """A fixture's strike played again on its own layout and judged: nothing is fitted or written."""
    n, path, folder, prefix, out_dir, kept = job
    name = f"{prefix}_{n:02d}"
    try:
        fx = json.loads((Path(out_dir) / f"{name}.json").read_text(encoding="utf-8"))
        d = load(folder, n, path)
        # the layout the fixture holds: a ball moved by the fit stays moved
        layout = {(b["ball"], b["index"]): b["r"] for b in fx["start"]["balls"]}
        shot = fitshot.Shot(path, tag=f"{prefix}{n:02d}j", data=d)
        for b in shot.start:
            b["r"] = layout[(b["ball"], b["index"])]
        shot.cue, shot.object_r = shot.start[0]["r"], shot.start[shot.object]["r"]
        s = fx["strike"]
        rec = shot.sim(s["aim_rad"], s["tip_x"], s["tip_y"], s["speed_m_s"])
        shot.values = fitshot.table_values()
        if kept and "q" in kept:
            rec["aim_cost"] = shot.aim_cost(rec, kept["q"])
        loss, info = shot.score_break(rec, (s["speed_m_s"], s["tip_x"], s["tip_y"]))
        row = row_of(shot, n, name, s, loss, info, shot.judge(info), (kept or {}).get("moves", []), rec)
        for key in ("decided", "q", "remark"):
            if kept and key in kept:
                row[key] = kept[key]
        if row["speeds"] and "q" in row:
            row["speeds"].update(free_speeds(shot, [s["speed_m_s"], s["tip_x"], s["tip_y"], row["q"]]))
        return n, (None, row)
    except Exception as e:
        return n, (None, {"n": n, "name": name, "error": f"{type(e).__name__}: {e}"})


def moved_words(moves):
    return ", ".join("%s %d by %.1f cm" % (m["ball"], m["index"], m["by_m"] * 100) for m in moves) or "-"


def stop_words(row):
    return "unseen" if row.get("stop_off") is None else "%.1f" % (row["stop_off"] * 100)


def line(row):
    if "error" in row:
        return "%2d  error: %s" % (row["n"], row["error"])
    cushions = "matched" if row["cushions_ok"] else "ours %s, film %s" % (",".join(row["ours"]) or "none", ",".join(row["film"]) or "none")
    req = "" if not row["required"] else "  REQUIRED NOT MET: " + "; ".join(row["required"])
    h, s, p = row["strike"]
    return "%2d  %-6s %-12s loss %7.2f  stop off %6s cm  cushions %s  %s, pace %.2f  loose %s  moved %s%s" % (
        row["n"], row["ball"], row["pocket"], row["loss"], stop_words(row), cushions, strip_words(h, s), p,
        "yes" if row["loose"] else "no", moved_words(row["moves"]), req)


def decided_words(row):
    d = row.get("decided")
    if not d:
        return "-"
    kinds = sorted(set(d.values()), key=["film", "edit", "least spin"].index)
    if len(kinds) == 1:
        return kinds[0]
    return "; ".join("%s: %s" % (kind, ", ".join(part for part in ("height", "side", "pace") if d[part] == kind)) for kind in kinds)


def median(values):
    values = sorted(values)
    k = len(values) // 2
    return None if not values else values[k] if len(values) % 2 else (values[k - 1] + values[k]) / 2.0


def report(rows, title):
    good = [r for r in rows if "error" not in r]
    out = [f"# {title}: the fit", "",
           "Written by `tools/film/write_break.py` from `fit.json` beside it: each measured shot fitted on the "
           "committed table (the practice design, 7.2). Tip is where the tip struck in the strip's words and pace "
           "where the power bar would stand (0 to 1). Stop off is the distance from the film's stop to ours. "
           "Cushions are read as C15 reads them: one wherever the cue ball's heading turns by 5 degrees or more, up "
           "to the cannon. A shot is loose when those cushions differ from the film's or it stops more than 15 cm "
           "away. Decided says what fixed the strike: the film, the edit's labels where the film leaves a part open, "
           "or the least spin where the edit names nothing.", "",
           "| Shot | Ball | Pocket | Seen | Tip | Pace | Stop off (cm) | Cushions | Loose | Decided | Moved | Required |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        if "error" in row:
            out.append(f"| {row['n']} | | | | | | | | | | | error: {row['error']} |")
            continue
        h, s, p = row["strike"]
        cushions = "matched: " + (", ".join(row["film"]) or "none") if row["cushions_ok"] else \
            "ours %s; film %s" % (", ".join(row["ours"]) or "none", ", ".join(row["film"]) or "none")
        out.append("| %d | %s | %s | %s | %s | %.2f | %s | %s | %s | %s | %s | %s |" % (
            row["n"], row["ball"], row["pocket"].replace("_", " "), "whole" if row["seen"] == "all" else "in part",
            strip_words(h, s), p, stop_words(row), cushions, "yes" if row["loose"] else "no", decided_words(row),
            moved_words(row["moves"]), "; ".join(row["required"]) or "met"))
    loose = [r for r in good if r["loose"]]
    out += ["", "## The loose shots", ""]
    if not loose:
        out.append("None: every shot takes the film's cushions and stops within 15 cm of the film's.")
    for row in loose:
        out.append("- **%d, the %s:** %s.%s" % (row["n"], row["ball"], row["loose"]["why"],
                                               " " + row["remark"] if row.get("remark") else ""))
    remarks = [r for r in good if r.get("remark") and not r["loose"]]
    if remarks:
        out += ["", "## By hand", ""] + ["- **%d, the %s:** %s" % (r["n"], r["ball"], r["remark"]) for r in remarks]
    said = [r for r in good if r.get("against_edit")]
    if said:
        out += ["", "## Where the film overruled the edit", ""]
        out += ["- **%d, the %s:** %s." % (r["n"], r["ball"], "; ".join(r["against_edit"])) for r in said]
    legs = [r for r in good if r.get("rolling_leg")]
    out += ["", "## The 1997 cloth (recorded, not applied)", ""]
    if legs:
        mus = [r["rolling_leg"]["roll_friction"] for r in legs]
        out += ["The cue ball's last leg of each shot, from 0.4 s after its last ball, cushion or bend down to rest, "
                "fitted as a ball slowing evenly: %d legs of 25 cm or more. Rolling resistance: median %.4f, from %.4f "
                "to %.4f. Our table's is %.4f (`roll_friction`), fitted to modern broadcasts." % (
                    len(legs), median(mus), min(mus), max(mus), fitshot.table_values()["roll_friction"]), "",
                "| Shot | Leg (m) | Points | First speed (m/s) | Rolling resistance |", "| --- | --- | --- | --- | --- |"]
        out += ["| %d | %.2f | %d | %.2f | %.4f |" % (r["n"], r["rolling_leg"]["length_m"], r["rolling_leg"]["points"],
                                                    r["rolling_leg"]["first_speed_m_s"], r["rolling_leg"]["roll_friction"])
                for r in legs]
    else:
        out.append("No rolling leg long enough to read.")
    fast = [r for r in good if r.get("speeds") and r["speeds"].get("film_before")]
    out += ["", "## How much softer our table plays the break (recorded, not applied)", ""]
    if fast:
        free = [r for r in fast if r["speeds"].get("free_before")]
        held = [r["speeds"]["ours_before"] / r["speeds"]["film_before"] for r in fast]
        out.append("The cue ball's speed just before the first ball, ours over the film's, for the %d shots whose run to "
                   "the first ball was measured. A ratio under 1 is our table wanting less pace for the same shot. The "
                   "fit holds our speed to the film's, weakly (15 per cent off costs what 5 cm of stop costs): so held, "
                   "median %.2f, from %.2f to %.2f." % (len(fast), median(held), min(held), max(held)))
        if free:
            ratios = [r["speeds"]["free_before"] / r["speeds"]["film_before"] for r in free]
            out[-1] += (" Free is each fitted strike searched again with the film's speed left out, the pace our table "
                        "wants to send the cue ball where the film's went: median %.2f, from %.2f to %.2f over %d shots." % (
                            median(ratios), min(ratios), max(ratios), len(free)))
        paces = [r["strike"][2] - r["named"]["pace"] for r in good if isinstance(r["named"].get("pace"), (int, float))]
        if paces:
            out.append("")
            out.append("The edit's pace bar is not our power bar: over the %d shots it names, ours stands %.2f higher at "
                       "the median (from %+.2f to %+.2f) for strikes whose measured speeds agree." % (
                           len(paces), median(paces), min(paces), max(paces)))
        out += ["", "| Shot | Film (m/s) | Ours, held (m/s) | Held / film | Ours, free (m/s) | Free / film | Edit's pace | Our pace | Our pace, free |",
                "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        for r, ratio in zip(fast, held):
            pace, sp = r["named"].get("pace"), r["speeds"]
            out.append("| %d | %.2f | %.2f | %.2f | %s | %s | %s | %.2f | %s |" % (
                r["n"], sp["film_before"], sp["ours_before"], ratio,
                "%.2f" % sp["free_before"] if sp.get("free_before") else "-",
                "%.2f" % (sp["free_before"] / sp["film_before"]) if sp.get("free_before") else "-",
                "%.2f" % pace if isinstance(pace, (int, float)) else "-", r["strike"][2],
                "%.2f" % sp["free_pace"] if sp.get("free_pace") else "-"))
    else:
        out.append("No shot's run to the first ball was measured.")
    return "\n".join(out) + "\n"


def update_break(path, rows):
    b = json.loads(Path(path).read_text(encoding="utf-8"))
    shots = {s["position"]: s for s in b.get("shots", [])}
    for row in rows:
        if "error" in row:
            continue
        old = shots.get(row["name"], {})
        shots[row["name"]] = {"position": row["name"], "ball": row["ball"], "hint": old.get("hint", "")}

    def order(s):
        m = re.search(r"_(\d+)$", s["position"])
        return (0, int(m.group(1))) if m else (1, 0)

    b["shots"] = sorted(shots.values(), key=order)
    Path(path).write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        sys.exit(__doc__)
    folder, break_path = Path(args[0]), Path(args[1])
    only, jobs_n, prefix, out_dir, report_path, judge = None, 2, "os97", OUT, folder / "fit_report.md", False
    for a in argv:
        if a.startswith("--only="):
            only = {int(v) for v in a[7:].split(",")}
        elif a.startswith("--jobs="):
            jobs_n = int(a[7:])
        elif a.startswith("--prefix="):
            prefix = a[9:]
        elif a.startswith("--out="):
            out_dir = Path(a[6:])
        elif a.startswith("--report="):
            report_path = Path(a[9:])
        elif a == "--judge":
            judge = True
    b = json.loads(break_path.read_text(encoding="utf-8"))
    who = "%s v %s, %s %s" % (b.get("player", "?"), b.get("opponent", "?"), b.get("event", "?"), b.get("year", ""))
    files = shot_files(folder, only)
    if not files:
        sys.exit(f"no shot_<nn>.json in {folder}")
    out_dir.mkdir(parents=True, exist_ok=True)
    kept_path = folder / "fit.json"
    kept = {r["n"]: r for r in json.loads(kept_path.read_text(encoding="utf-8")).get("shots", [])} if kept_path.exists() else {}
    if judge:
        jobs = [(n, str(p), str(folder), prefix, str(out_dir), kept.get(n)) for n, p in files
                if (out_dir / f"{prefix}_{n:02d}.json").exists()]
        run = judge_again
    else:
        jobs = [(n, str(p), str(folder), prefix, who.strip()) for n, p in files]
        run = work
    with Pool(jobs_n) as pool:
        for n, (fx, row) in pool.imap_unordered(run, jobs):
            if fx is not None:
                (out_dir / f"{fx['name']}.json").write_text(json.dumps(fx, indent=2) + "\n", encoding="utf-8", newline="\n")
            if "error" not in row or n not in kept:
                kept[n] = row
            print(line(row), flush=True)
    rows = [kept[n] for n in sorted(kept)]
    kept_path.write_text(json.dumps({
        "note": "What tools/film/write_break.py found for each shot: fit_report.md is written from this. Not read by the game or a test.",
        "shots": rows}, indent=1) + "\n", encoding="utf-8", newline="\n")
    update_break(break_path, rows)
    report_path.write_text(report(rows, b.get("title", folder.name)), encoding="utf-8", newline="\n")
    print("wrote %d fixtures to %s, the break's shots to %s, the table to %s" % (
        len(jobs) if not judge else 0, out_dir, break_path, report_path))


if __name__ == "__main__":
    main(sys.argv[1:])
