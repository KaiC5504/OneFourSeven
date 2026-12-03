# O'Sullivan's 147, World Championship 1997: the measurements

Measured from World Snooker Tour's upload of the BBC broadcast (1920x1080, 25 frames a second, an
upscale of the 1997 picture). The footage itself is not in the repo (`local/reference/films/
osullivan_1997/broadcast.mp4`, gitignored), nor is the video edit whose labels are in `named.json`
(`reference_edit.mp4`, beside it). Design: `docs/superpowers/specs/2026-12-03-practice-design.md`,
section 7. How a shot is measured: `docs/calibration/targets.md`, "The filmed shots".

Coordinates are the core's: metres, origin at the table centre, +x towards the black, +y to the
left seen from baulk. Times in a shot file count from the strike; `video_times` are seconds into
`broadcast.mp4`.

## `index.json`

```
{
  "video": "broadcast.mp4", "fps": 25,
  "framings": [{"id": 1, "from_s": 0.0, "to_s": 6.2, "camera": "overhead", "note": ""}],
  "cutaways": [{"from_s": 6.24, "to_s": 9.44, "shows": "the player's face"}],
  "shots": [{"n": 1, "ball": "red", "strike_s": 3.48, "stop_s": 9.1, "framing": 1,
             "seen": "all" | "start and finish" | "start, finish and part of the run", "note": ""}]
}
```

36 shots: red, colour, red, colour for the fifteen reds, then yellow to black. `strike_s` is the
frame the cue ball first moves; `stop_s` the frame every ball is at rest.

## `named.json`

What the edit's strip says for each shot, a hint for the fit and never a measurement:

```
{"shots": [{"n": 1, "ball": "red", "height": "mid-low", "side": "touch left", "pace": 0.45,
            "edit_time_s": 0.0, "note": ""}]}
```

`height` is one of `high`, `mid-high`, `centre`, `mid-low`, `low`; `side` one of `left`,
`touch left`, `centre`, `touch right`, `right`; `pace` the filled fraction of the edit's pace bar,
0 to 1. The edit's shot names and its other wording are not copied.

## `shot_<nn>.json`

The shape of `docs/calibration/films/shot_<n>.json` (see `shot_5.json` for a full one): `n`,
`player`, `opponent`, `event`, `video_times`, `balls` with `balls_note`, `object_ball`, `cue_path`,
`events`, `cannon` when the cue ball meets another ball, `calibration`, `confidence`. A break's shot
also has:

- `named`: its entry from `named.json`;
- `seen`: as in `index.json`;
- in `object_ball`: `potted` true, `pocket` (its centre) and `pocket_name`;
- in `events`: a `stop` for the cue ball always, even when the run between is not seen;
- `cue_speed_before`: the cue ball's speed before the first ball, m/s, with its error, or null
  when not seen;
- `after_contact`: the cue ball's speed and heading over the first 0.12 s after the first ball, or
  null;
- `moved`: every other ball that moved, with where it lay and where it stopped;
- `next_start`: the layout the next shot starts from, when the referee has re-spotted a colour
  (the next shot's own `balls` is what its fixture uses).
