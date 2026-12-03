# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Fit every measured shot of a filmed break on the committed table and write it as a position fixture.

Each <films folder>/shot_<nn>.json present is fitted as fitshot.Shot fits a break's shot (the practice
design, 7.2), a ball in the way moved within its measuring error when no strike meets the required
points, and written as core/tests/fixtures/positions/<prefix>_<nn>.json. The break file's `shots` gain
each one's position and ball, keeping any hint already there. One line a shot is printed and the same
table written to <films folder>/fit_report.md. A shot file without `seen` or `named` takes them from
the folder's index.json and named.json.

usage: uv run tools/film/write_break.py docs/calibration/films/osullivan_1997 core/data/breaks/osullivan_1997.json
           [--only=1,2,3] [--jobs=2] [--prefix=os97] [--out=DIR] [--report=FILE]
"""
import json, re, sys
from multiprocessing import Pool
from pathlib import Path

import fitshot

OUT = fitshot.REPO / "core/tests/fixtures/positions"
POCKET_WORDS = {"top_left": "the top left corner", "top_right": "the top right corner",
                "middle_left": "the left middle pocket", "middle_right": "the right middle pocket",
                "baulk_left": "the baulk left corner", "baulk_right": "the baulk right corner"}
SEEN_WORDS = {"all": "Seen whole.",
              "start and finish": "Seen at its start and finish only: the fit holds the pot, the balls and where the cue ball stops.",
              "start, finish and part of the run": "Seen at its start and finish and in part between: the fit holds what was seen."}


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


def load(folder, n, path):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if "seen" not in d:
        d["seen"] = (entry(Path(folder) / "index.json", n) or {}).get("seen")
    if "named" not in d:
        d["named"] = entry(Path(folder) / "named.json", n) or {}
    return d


def describe_strike(shot, x):
    v = shot.table()
    lim = v["miscue_limit"]
    return fitshot.height_of(x[2] / lim), fitshot.side_of(x[1] / lim), fitshot.pace_of(x[0], v["max_cue_speed_m_s"])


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


def note(shot, n, film_path, judged, moves, x, who):
    ball = shot.start[shot.object]["ball"]
    parts = [f"{who}, shot {n} of the break: the {ball} into {POCKET_WORDS[shot.pocket_name]}.",
             SEEN_WORDS[shot.seen],
             f"Measured from the broadcast ({film_path}): `measured` holds each cushion's place and time, the cannon, "
             "where the cue ball stopped and the pocket, with times counted from the first ball contact. The strike is "
             "the pace and tip offset that fit the film best on the committed table."]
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


def fixture(shot, result, moves, n, name, film_path, who):
    """The position fixture of a fitted shot, the rounded strike played again for what it records."""
    s, x, info, rec = result
    strike = {"aim_rad": rec["aim"], "tip_x": round(float(x[1]), 4), "tip_y": round(float(x[2]), 4),
              "elevation_rad": 0.0, "speed_m_s": round(float(x[0]), 3)}
    rec2 = shot.sim(strike["aim_rad"], strike["tip_x"], strike["tip_y"], strike["speed_m_s"])
    loss, info2 = shot.score_break(rec2, (strike["speed_m_s"], strike["tip_x"], strike["tip_y"]))
    judged = shot.judge(info2)
    t_first = shot.t_first if shot.first_seen else (info2.get("m") or {}).get("t0", 0.0)
    measured = {"cushions": [{"cushion": c, "r": [round(r[0], 3), round(r[1], 3)], "t_s": round(t - t_first, 2)}
                             for c, r, t in shot.film_cushions]}
    if shot.cannon:
        measured["cannon"] = {"ball": shot.start[shot.cannon_i]["ball"], "index": shot.cannon_i, "pack": sorted(shot.pack),
                              "r": [round(shot.cannon["r"][0], 3), round(shot.cannon["r"][1], 3)],
                              "t_s": round(shot.cannon["t"] - t_first, 2)}
    measured["stop"] = {"r": [round(shot.stop[0][0], 3), round(shot.stop[0][1], 3)], "t_s": round(shot.stop[1] - t_first, 2)}
    measured["object_ball"] = shot.object
    measured["allowed_on_the_way"] = sorted(shot.touchable - shot.pack - {shot.object})
    measured["pocket"] = shot.pocket_name
    if judged["loose"]:
        measured["loose"] = judged["loose"]
    fx = {"name": name, "note": note(shot, n, film_path, judged, moves, x, who), "cue_ball": 0,
          "start": {"balls": shot.start}, "strike": strike, "measured": measured}
    row = {"n": n, "name": name, "ball": shot.start[shot.object]["ball"], "pocket": shot.pocket_name, "seen": shot.seen,
           "loss": loss, "stop_off": judged["stop_off"], "cushions_ok": judged["cushions_ok"], "ours": judged["ours"],
           "film": judged["film"], "required": judged["required"], "loose": judged["loose"], "moves": moves,
           "strike": describe_strike(shot, x)}
    return fx, row


def work(job):
    n, path, folder, prefix, who = job
    name = f"{prefix}_{n:02d}"
    try:
        shot = fitshot.Shot(path, tag=f"{prefix}{n:02d}", data=load(folder, n, path))
        shot, result, moves = shot.fit_moving()
        if result[3] is None:
            raise RuntimeError("the simulator refused every strike tried")
        film_path = Path(path).resolve()
        try:
            film_path = film_path.relative_to(fitshot.REPO).as_posix()
        except ValueError:
            film_path = film_path.name
        return n, fixture(shot, result, moves, n, name, film_path, who)
    except Exception as e:  # one bad shot file must not stop the break
        return n, (None, {"n": n, "name": name, "error": f"{type(e).__name__}: {e}"})


def moved_words(moves):
    return ", ".join("%s %d by %.1f cm" % (m["ball"], m["index"], m["by_m"] * 100) for m in moves) or "-"


def line(row):
    if "error" in row:
        return "%2d  error: %s" % (row["n"], row["error"])
    cushions = "matched" if row["cushions_ok"] else "ours %s, film %s" % (",".join(row["ours"]) or "none", ",".join(row["film"]) or "none")
    req = "" if not row["required"] else "  REQUIRED NOT MET: " + "; ".join(row["required"])
    return "%2d  %-6s %-12s loss %7.2f  stop off %5.1f cm  cushions %s  loose %s  moved %s%s" % (
        row["n"], row["ball"], row["pocket"], row["loss"], row["stop_off"] * 100, cushions,
        "yes" if row["loose"] else "no", moved_words(row["moves"]), req)


def report(rows, title):
    out = [f"# {title}: the fit", "",
           "Written by `tools/film/write_break.py`: each measured shot fitted on the committed table (the practice "
           "design, 7.2). Stop off is the distance from the film's stop to ours; a shot is loose when its cushions "
           "differ from the film's or it stops more than 15 cm away.", "",
           "| Shot | Ball | Pocket | Seen | Loss | Stop off (cm) | Cushions | Strike | Loose | Moved | Required |",
           "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in rows:
        if "error" in row:
            out.append(f"| {row['n']} | | | | | | | | | | error: {row['error']} |")
            continue
        h, s, p = row["strike"]
        cushions = "matched: " + (", ".join(row["film"]) or "none") if row["cushions_ok"] else \
            "ours %s; film %s" % (", ".join(row["ours"]) or "none", ", ".join(row["film"]) or "none")
        out.append("| %d | %s | %s | %s | %.2f | %.1f | %s | %s, %s, pace %.2f | %s | %s | %s |" % (
            row["n"], row["ball"], row["pocket"], row["seen"], row["loss"], row["stop_off"] * 100, cushions, h, s, p,
            row["loose"]["why"] if row["loose"] else "no", moved_words(row["moves"]),
            "; ".join(row["required"]) or "met"))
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
    only, jobs_n, prefix, out_dir, report_path = None, 2, "os97", OUT, folder / "fit_report.md"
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
    b = json.loads(break_path.read_text(encoding="utf-8"))
    who = "%s v %s, %s %s" % (b.get("player", "?"), b.get("opponent", "?"), b.get("event", "?"), b.get("year", ""))
    files = shot_files(folder, only)
    if not files:
        sys.exit(f"no shot_<nn>.json in {folder}")
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    with Pool(jobs_n) as pool:
        for n, (fx, row) in pool.imap_unordered(work, [(n, str(p), str(folder), prefix, who.strip()) for n, p in files]):
            if fx is not None:
                (out_dir / f"{fx['name']}.json").write_text(json.dumps(fx, indent=2) + "\n", encoding="utf-8", newline="\n")
            rows.append(row)
            print(line(row), flush=True)
    rows.sort(key=lambda r: r["n"])
    update_break(break_path, rows)
    report_path.write_text(report(rows, b.get("title", folder.name)), encoding="utf-8", newline="\n")
    print("wrote %d fixtures to %s, the break's shots to %s, the table to %s" % (
        sum("error" not in r for r in rows), out_dir, break_path, report_path))


if __name__ == "__main__":
    main(sys.argv[1:])
