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

`tools/film/track.py index` writes it, and adds to the above:

- at the top: `player`, `opponent`, `event`, copied into every shot file;
- in a framing, what `track` measures with:
  - `pinhole`: the fitted camera. `x`, `y`, `z` its centre in metres; `rx`, `ry`, `rz` its
    rotation, world to camera, as a rotation vector; `f` the focal length in pixels down the
    picture; `aspect` how much wider a pixel's worth is across it; `k1` the one radial term;
    `size` the picture's width and height;
  - `fit`: how well it fits. `lines`: for each of `right`, `left`, `baulk`, `top`, `baulk line`
    and `D`, the `points` used and how far they map from their line (`rms_m`, `mean_m`).
    `on_spots`: for each colour taken as standing on its spot, where it maps from the spot
    (`off_m`: along the table, across it), the same from a camera fitted to the lines alone
    (`lines_only_off_m`), the `frames` it was found in and its spread over them (`sd_m`);
  - `glint`: where the lamp's reflection sits on a dark ball, as a fraction of the ball's half
    width (`gx`) and half height (`gy`) from its centre, each six numbers multiplying 1, x, y,
    x², xy, y² of the ball's place; `balls` it was fitted to and what is left over
    (`rms_radii`);
  - `outline_scale`: by colour, the size of a ball's lit outline against the outline the
    camera gives it;
- `hand`: what was read off the film by eye. `index` keeps it from run to run and applies it:
  `shots` (`"<n>"`: any of `strike_s`, `stop_s`, `ball`, `seen`, `note`, each overruling the
  finder's), `not_shots` (strike times of finds that are not shots), `more_shots` (`strike_s`
  and `stop_s` of shots the finder missed), `cutaways` (`"<from_s to two places>"`: what it
  shows), `framings` (`"<id>"`: its note), and a `note`.

Shot 36's `seen` is "start, finish and part of the run" for want of a fourth word: its finish is
never on film. The camera leaves for good at 309.60 s with the cue ball still rolling, so its
`stop` is the last place the cue ball was seen, not where it stopped, and a fit must not score it.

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

`tools/film/track.py track` writes it, and adds:

- `ball`: the ball played, from `index.json`;
- `cue_path_note`: what the track's points are (which are a blurred ball's streak, which frames
  have none) and, when the strike was not seen, that t = 0 is the earliest it can have been, or
  the time given by hand (`video_times.note` says which);
- in `events`, two kinds a fit does not score: `bend` (the track turns with no ball or cushion
  near: a ball sliding with spin) and `pot` (the object ball's pocket as `r` and `with`, `ball`,
  and `t`, null when the ball was not followed to it). No event but a `pot` is later than the
  `stop`. A `ball` event noted "no change of direction seen" is inferred, not read from a turn
  of the track: a ball that moved, where the cue ball passed touching its place while the frame
  before still showed its colour there, or the object ball given by hand;
- in `object_ball`: `heading_out_deg` and `object_ball_speed` are from the ball's own track, and
  null when it was not followed (a green never is: its colour does not stand off the cloth's;
  a black is followed only in frames that have the cue ball's place, which by colour passes
  for it; and what leaves a potted ball's place is taken for the ball only if it makes for a
  pocket, within 8 degrees and fast enough to get there); `line_of_centres_deg`, `cut_deg` and
  `cue_ball_at_contact` are from where the cue ball met it, and null in the one case that its
  track does not reach an object ball given by hand. `aim_heading_deg` is always the cue ball's
  heading off the cue. When the object ball is not the first ball met (a kiss on the way, a
  plant), the first event is still the first ball met and the `note` says so;
- in `cue_speed_before`: `off_the_cue`, the speed over the first frames after the strike
  (`speed` is over the last frames before the first ball: a sliding ball slows), and `frames`;
- `warnings`: what the tracker could not settle by itself. Each is answered by a fix in `hand`
  or a sentence in `confidence`; absent when there are none;
- `hand`: what was put in by hand. `track` keeps it from run to run and applies it, and it is
  the only part of a shot file to edit. It may hold:
  - `confidence`: `sure` and `rough`, written after looking at the overlay pictures; it becomes
    the file's `confidence`;
  - `strike_s`, `stop_s`: seconds into the video, overruling the index's. A strike inside a
    cutaway may be given from the cutaway's own frames: every `t` then counts from it;
  - `balls`: balls the finder missed, each `ball`, `r` and `why` (`"ball": "cue"` for the cue
    ball); they appear in `balls` marked `"how": "hand"`;
  - `drop`: finds that are not balls, each `near` a place;
  - `cue_path`: the cue ball's centre in frames the tracker lost it, each `video_s` and `r`;
  - `hidden`: stretches in which the cue ball is not seen, each `[from, to]` in seconds into the
    video (first and last frame): no point is made there, whatever white thing the tracker
    would have followed, and the track joins across;
  - `not_met`: balls the cue ball did not meet though an event says it did, each `near` the
    place the ball lay: an inferred contact is dropped, a turn read as that ball becomes a
    `bend`, and the ball's entry in `moved` says so;
  - `object_ball`: `pocket` (one of `top left corner`, `top right corner`, `left middle`,
    `right middle`, `baulk left corner`, `baulk right corner`), overruling the pocket the line
    of centres points at; and which ball it was, by `ball` (a colour) or `near` (a place):
    when the strike was not seen, where the one ball gone afterwards does not say, and in a
    shot seen whole, when it is not the first ball the cue ball met.
