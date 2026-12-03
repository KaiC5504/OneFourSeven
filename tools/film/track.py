# /// script
# dependencies = ["numpy", "scipy", "opencv-python-headless"]
# ///
"""Measure snooker shots from a broadcast's overhead camera: where every ball lay, the cue ball's
track frame by frame, each ball and cushion it met, the pot, the stop.

The shapes of what it writes are in docs/calibration/films/osullivan_1997/README.md; how well it
does on that film is in each shot file's `calibration` and in this folder's index.json. Films are
copyrighted: the video stays in the gitignored local/reference/films/<film>/, and every picture
this script makes goes to the gitignored build/film-track/. Never commit one.

    uv run tools/film/track.py index <video>             the film's index.json (ten minutes; once a film)
    uv run tools/film/track.py track <video> --shot N    shot_<NN>.json and its overlay pictures
    uv run tools/film/track.py sheet <video> --t A --to B [--step 0.2] [--box x0,y0,x1,y1] [--scale 0.25]
    uv run tools/film/track.py look  <video> --t T [--box x0,y0,x1,y1] [--zoom 4] [--balls]
    uv run tools/film/track.py fit   <video> --t T --px X,Y
    uv run tools/film/track.py point <video> --t T --px X,Y

Times are seconds into the video, pixels are the video's own. The index and the shot files go
beside each other in docs/calibration/films/<the video's folder name>/.

How it measures
  index   Finds the stretches filmed from above by one still camera (a framing) and what lies
          between them (cutaways). For each framing it fits a pinhole camera with one radial term
          to what the picture shows of the table: the four cushion noses (37 mm up), the baulk
          line and the D on the bed, and the colours standing on their spots (26.25 mm up). It
          then follows the white ball through the framing: a shot runs from the frame the ball
          first leaves its place to the frame every ball is at rest.
  track   The layout is every ball found at rest in the frames before the strike. A ball's
          place is the centre of its lit outline (never its shadow), fitted to a part of a
          pixel along rays from the centre; a red whose outline the pack hides is placed by the
          lamp's reflection on it and marked `glint`. The cue ball is followed frame by frame: at
          rest and slow by its outline, fast as a streak, whose centre is where the ball was
          half-way through the exposure (marked `streak`, good to 1 or 2 cm along the path).
          Corners of the track near a ball are contacts, near a cushion's nose are cushions (timed
          and placed where the leg in and the leg out cross), the rest are bends.

Measuring one shot
  1. `track <video> --shot N`. It prints the events, each cushion touch's distance from one ball
     radius off the nose (the check on the camera: within 1 cm), and warnings. Every warning
     wants an answer: a fix by hand (below) or a sentence in `confidence`.
  2. Read the pictures in build/film-track/shot_<NN>/ (open each one; they are the proof):
       1_before.png, 1_before_reds.png   every ball outlined where it was measured, on the frame
                                         before the strike. Each outline must sit on its ball's
                                         lit edge, each centre dot in the ball's middle; count
                                         the balls; no outline on a hand or a cue.
       2_track.png                       the cue ball's track on the frame at the stop, events
                                         numbered, the object ball's line to its pocket in green.
                                         The track must end on the cue ball and turn where the
                                         film shows it turn (check with `sheet`).
       3_after.png, 3_after_reds.png     the layout after the stop.
       4_event_<k>_<kind>.png            each ball contact and cushion close up, five times life
                                         size. Cyan: the cushion noses. Orange: where the centre
                                         of a ball touching a cushion must be. At a cushion the
                                         event's cross must lie on the orange line within 1 cm
                                         (5.7 mm a pixel down the picture at the baulk end, 3.2 mm
                                         at the black end, 1.5 to 1.9 mm across it).
     `sheet --t <strike> --to <stop> --step 0.08` shows the shot's frames side by side: use it to
     see which ball was played, where it went and what the cue ball met, and compare with the
     events. `look --t T --balls --box ... --zoom 4` shows what the finder sees in one frame.
  3. Write what is sure and what is rough as `"hand": {"confidence": {"sure": "...", "rough":
     "..."}}` in the shot file and run `track` again: `hand` is kept from run to run and is the
     only part of a shot file to edit. Commit the json, never a picture.

By hand, when the finder fails (all inside the shot file's `hand`, then `track` again)
  A ball the player hides before the strike (a warning names a missing colour, or the reds are
  one short): it has not moved since the last shot stopped. `sheet` over that time finds a frame
  that shows it, `look --t T --zoom 4 --box ...` gives a pixel on it, `fit --t T --px X,Y` fits
  its outline there and prints its centre on the table. Then
      "balls": [{"ball": "red", "r": [x, y], "why": "hidden by the player's arm from 41.2 s; from the frame at 39.80 s"}]
  The same for the cue ball ("ball": "cue") when it is hidden before the strike.
  Something found that is not a ball (two of a colour, sixteen reds):
      "drop": [{"near": [x, y]}]
  A ball the cue ball did not meet, given as met (an event noted "no change of direction seen"
  is only inferred: the ball moved, the cue ball passed touching where it had lain before it
  stopped, and the frame before still shows a ball of that colour there, which may be another
  red. `sheet` shows which):
      "not_met": [{"near": [x, y]}]               (where the ball lay; a turn read as that ball
                                                   becomes a bend)
  A ball the cue ball met at a time the track does not show, or shows as another ball's (`sheet`
  at --step 0.04 shows which ball and in which frame):
      "met": [{"near": [x, y], "video_s": 117.88}]   (where the ball lay before the strike, and
                                                   when they met: the turn within a frame and a
                                                   half of then becomes that contact, any other
                                                   event with that ball a bend; with no turn
                                                   there a contact is added, placed on the track)
  Balls of one colour paired the wrong way round in `moved`, which pairs each ball that moved
  with the nearest one found afterwards (follow each through the frames):
      "moved": [{"from": [x, y], "to": [x, y]}]   (near where it lay, near where it stopped)
  The strike or the stop mistimed (compare `sheet` at --step 0.04 with video_times):
      "strike_s": 41.92, "stop_s": 46.24          (the first frame it has moved; all at rest)
  The last ball still rolling after the index's stop_s, where the track itself wants no change:
      "all_at_rest_s": 120.44                     (it becomes video_times.all_at_rest)
  A strike inside a cutaway may be timed the same way from the cutaway's own frames (`sheet` over
  it): every time in the file then counts from `strike_s`, and the notes say it was given.
  Something white followed where the cue ball is hidden (a head or an arm over it, and a collar
  or a glove near its line: points off its path, bends that no ball makes):
      "hidden": [[161.48, 163.08]]                (video seconds, first and last frame: no point
                                                   is made there and the track joins across)
  The follower refuses such a thing by itself when the ball was rolling slowly in plain sight
  (it can only have slowed); a cue ball knocked on by another ball while rolling slowly is then
  lost too, and wants `cue_path` points.
  The cue ball lost for some frames it can be seen in (a warning lists them): for each frame that
  matters (the ones either side of a cushion or a ball), `look` at it, take the middle of the
  ball's lit top edge and of its sides, and give the centre `point --t T --px X,Y` prints:
      "cue_path": [{"video_s": 43.12, "r": [x, y]}]
  `point` maps a pixel to the table at ball-centre height: right for a ball's centre, wrong for
  its shadow or its top. A ball against the near cushion shows only its upper half.
  Travel inside a cutaway cannot be measured and is not guessed: the track has no points there,
  the events it hides are absent, and `seen` (from the index) says "start, finish and part of
  the run" or "start and finish". The stop is always given: where the cue ball lies when the
  camera returns, with a note when it stopped out of sight. When the strike is inside a cutaway
  (the index's note says so) the cue ball's way to its first ball is not seen: the object ball is
  then the one ball gone from the layout afterwards, and its pocket has to come from you. Read
  it from the cutaway's own pictures (`sheet` over the cutaway: most show the shot from the side)
  or from where the ball lay, and give
      "object_ball": {"pocket": "top left corner"}
  with one of: top left corner, top right corner, left middle, right middle, baulk left corner,
  baulk right corner (left and right as seen from baulk; the top end is the black's, at the
  bottom of the picture; the picture's right is the table's left). A potted colour is back on
  its spot before the layout is read again, so name it: {"ball": "black", "pocket": ...}; for a
  red when more than one ball is gone: {"near": [x, y], "pocket": ...}. In a shot seen whole the
  first ball the cue ball meets is taken as the object ball; when it is not (a kiss on the way,
  a plant) name the one played the same way, by `near` or `ball`: the first ball met stays the
  first event, and the object ball's contact is read from the track. The same key's `pocket`
  overrules the pocket the line of centres points at when a shot seen whole has it wrong, and is
  wanted (a warning asks) whenever the object ball was not followed off its place: then
  `heading_out_deg`, the ball's speed and the pot's time are null. A green never is followed
  (its colour is the cloth's), a black only in frames that have the cue ball's place (which
  passes for it by colour), and what leaves a potted ball's place is taken for the ball only
  if it makes for a pocket, the one given if one is, fast enough to get there. Say in
  `confidence` what was not seen.
  A shot the index has wrong (two shots run together, a shot missed, a hand taken for the cue
  ball) is put right in index.json's `hand`: "shots": {"<n>": {"strike_s", "stop_s", "ball",
  "seen", "note"}}, "not_shots": [strike times to drop], "more_shots": [{"strike_s", "stop_s"}],
  "cutaways": {"<from_s to 2 places>": "what it shows"}; then `index` again (the slow passes are
  kept in build/film-track).
"""
import json
import math
import sys
import warnings
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

REPO = Path(__file__).resolve().parents[2]
SCRATCH = REPO / "build/film-track"

# core/include/ofs/table_geometry.hpp
R = 0.02625
HALF_L, HALF_W = 3.569 / 2, 1.778 / 2
BAULK_X = -HALF_L + 0.737
D_RADIUS = 0.292
SPOTS = {"yellow": (BAULK_X, -D_RADIUS), "green": (BAULK_X, D_RADIUS), "brown": (BAULK_X, 0.0),
         "blue": (0.0, 0.0), "pink": (HALF_L / 2, 0.0), "black": (HALF_L - 0.324, 0.0)}
# left and right as seen from baulk: left is +y. The centres balls drop at (core/data/table_shape.json).
POCKETS = {"top left corner": (1.8244, 0.9289), "top right corner": (1.8244, -0.9289),
           "left middle": (0.0, 0.9394), "right middle": (0.0, -0.9394),
           "baulk left corner": (-1.8244, 0.9289), "baulk right corner": (-1.8244, -0.9289)}
NOSE_H = 0.037
# where a cushion's nose stops being straight (core/data/table_shape.json: the jaws start 0.103 m
# from a corner and 0.131 m from a middle pocket's centre line), with a margin
CORNER_CLEAR, MIDDLE_CLEAR = 0.16, 0.19


class Camera:
    """A pinhole camera: centre, rotation (world to camera, as a rotation vector), focal length in
    pixels down the picture, how much wider a pixel's worth is across it (a 4:3 picture stretched to
    16:9), and one radial distortion term. The principal point is the picture's centre."""

    N = 9

    def __init__(self, p, size=(1920, 1080)):
        self.p = np.asarray(p, dtype=float)
        self.size = tuple(size)
        self.c = self.p[0:3]
        self.rot = Rotation.from_rotvec(self.p[3:6]).as_matrix()
        self.f, self.aspect, self.k1 = self.p[6], self.p[7], self.p[8]
        self.u0, self.v0 = size[0] / 2.0, size[1] / 2.0

    @staticmethod
    def looking_at(centre, target, f, aspect, size=(1920, 1080)):
        """Picture right is the table's +y and picture down its +x, as from above the black end."""
        centre, target = np.asarray(centre, float), np.asarray(target, float)
        fwd = target - centre
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, np.array([-1.0, 0.0, 0.0]))
        right /= np.linalg.norm(right)
        down = np.cross(fwd, right)
        rot = np.vstack([right, down, fwd])
        return Camera(np.concatenate([centre, Rotation.from_matrix(rot).as_rotvec(), [f, aspect, 0.0]]), size)

    def project(self, pts):
        """World points (n, 3) to pixels (n, 2)."""
        pc = (np.atleast_2d(pts) - self.c) @ self.rot.T
        xn, yn = pc[:, 0] / pc[:, 2], pc[:, 1] / pc[:, 2]
        d = 1.0 + self.k1 * (xn * xn + yn * yn)
        return np.column_stack([self.u0 + self.f * self.aspect * xn * d, self.v0 + self.f * yn * d])

    def to_table(self, px, h):
        """Pixels (n, 2) to the table plane at height h: (n, 2) metres."""
        px = np.atleast_2d(np.asarray(px, float))
        xd, yd = (px[:, 0] - self.u0) / (self.f * self.aspect), (px[:, 1] - self.v0) / self.f
        xn, yn = xd.copy(), yd.copy()
        for _ in range(6):
            d = 1.0 + self.k1 * (xn * xn + yn * yn)
            xn, yn = xd / d, yd / d
        ray = np.column_stack([xn, yn, np.ones_like(xn)]) @ self.rot
        s = (h - self.c[2]) / ray[:, 2]
        return self.c[:2] + s[:, None] * ray[:, :2]

    def ball_px(self, xy):
        """Where a ball's centre shows, for a centre at table (x, y)."""
        xy = np.atleast_2d(xy)
        return self.project(np.column_stack([xy, np.full(len(xy), R)]))

    def ball_axes(self, xy):
        """The picture of a ball at (x, y): its centre and the 2x2 matrix that takes a unit circle
        to its outline (a sphere's limb is the circle of radius R square to the line of sight)."""
        b = np.array([xy[0], xy[1], R])
        view = self.c - b
        view /= np.linalg.norm(view)
        e1 = np.cross(view, [0.0, 0.0, 1.0])
        e1 /= np.linalg.norm(e1)
        e2 = np.cross(view, e1)
        p = self.project(np.vstack([b, b + R * e1, b + R * e2]))
        return p[0], np.column_stack([p[1] - p[0], p[2] - p[0]])

    def to_json(self):
        names = ["x", "y", "z", "rx", "ry", "rz", "f", "aspect", "k1"]
        out = {n: round(float(v), 7) for n, v in zip(names, self.p)}
        out["size"] = list(self.size)
        return out

    @staticmethod
    def from_json(d):
        return Camera([d[n] for n in ["x", "y", "z", "rx", "ry", "rz", "f", "aspect", "k1"]], d.get("size", (1920, 1080)))


class Video:
    def __init__(self, path):
        self.path = str(path)
        self.cap = cv2.VideoCapture(self.path)
        if not self.cap.isOpened():
            raise SystemExit(f"cannot open {path}")
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        self.size = (int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
        self.next = 0

    def frame(self, i):
        if i != self.next:
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, i)
        ok, f = self.cap.read()
        self.next = i + 1
        return f if ok else None

    def index(self, t):
        return int(round(t * self.fps))

    def time(self, i):
        return round(i / self.fps, 3)


def cloth_mask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    g = ((hsv[..., 0] > 40) & (hsv[..., 0] < 80) & (hsv[..., 1] > 90) & (hsv[..., 2] > 50)).astype(np.uint8)
    return cv2.morphologyEx(g, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


def cloth_hull(bgr):
    """The cloth with whatever stands on it: the largest green region's convex hull, as a mask."""
    mask = cloth_mask(bgr)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    if n < 2:
        return np.zeros(mask.shape, bool)
    big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    pts = cv2.findNonZero((labels == big).astype(np.uint8))
    out = np.zeros(mask.shape, np.uint8)
    cv2.fillConvexPoly(out, cv2.convexHull(pts), 1)
    return out.astype(bool)


def luma(bgr):
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)[..., 0].astype(np.float32)


def robust_line(t, v, tol=2.0, rounds=200, seed=1):
    """v = a + b t through most of the points: the best of random pairs, then least squares on its inliers."""
    rng = np.random.default_rng(seed)
    best, best_n = (float(np.median(v)), 0.0), -1
    for _ in range(rounds):
        i, j = rng.choice(len(t), 2, replace=False)
        if t[i] == t[j]:
            continue
        b = (v[j] - v[i]) / (t[j] - t[i])
        a = v[i] - b * t[i]
        n = int(np.sum(np.abs(v - a - b * t) < tol))
        if n > best_n:
            best, best_n = (a, b), n
    inl = np.abs(v - best[0] - best[1] * t) < tol
    b, a = np.polyfit(t[inl], v[inl], 1)
    return a, b


def cloth_corners(mask):
    """The four corners of the cloth in the picture: baulk-right, baulk-left, top-left, top-right
    seen from baulk (picture: top-left, top-right, bottom-right, bottom-left)."""
    h, w = mask.shape
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = np.percentile(ys, 2), np.percentile(ys, 98), np.percentile(xs, 2), np.percentile(xs, 98)
    rows = np.arange(int(y0 + 0.08 * (y1 - y0)), int(y1 - 0.08 * (y1 - y0)), 4)
    cols = np.arange(int(x0 + 0.3 * (x1 - x0)), int(x1 - 0.3 * (x1 - x0)), 4)
    gr = mask[rows]
    has = gr.any(axis=1)
    xl = np.argmax(gr, axis=1)[has].astype(float)
    xr = (w - 1 - np.argmax(gr[:, ::-1], axis=1))[has].astype(float)
    gc = mask[:, cols]
    yt = np.argmax(gc, axis=0).astype(float)
    yb = (h - 1 - np.argmax(gc[::-1], axis=0)).astype(float)
    rr = rows[has].astype(float)
    left, right = robust_line(rr, xl), robust_line(rr, xr)      # x = a + b y
    top, bottom = robust_line(cols.astype(float), yt), robust_line(cols.astype(float), yb)  # y = a + b x

    def cross(side, end):
        y = (end[0] + end[1] * side[0]) / (1.0 - end[1] * side[1])
        return np.array([side[0] + side[1] * y, y])

    return np.array([cross(left, top), cross(right, top), cross(right, bottom), cross(left, bottom)])


def camera_from_corners(corners, size, aspect, cushion=0.05):
    """A first camera from the cloth's corners, taking the cushions as `cushion` wide. Seen along
    the table a plane cannot tell a stretched picture from a flatter view, so `aspect` is given."""
    world = np.array([[-HALF_L - cushion, -HALF_W - cushion, NOSE_H], [-HALF_L - cushion, HALF_W + cushion, NOSE_H],
                      [HALF_L + cushion, HALF_W + cushion, NOSE_H], [HALF_L + cushion, -HALF_W - cushion, NOSE_H]])
    best = None
    for dist in (4.0, 7.0, 11.0):
        for height in (3.0, 5.0, 8.0):
            cam = Camera.looking_at([dist, 0.0, height], [0.0, 0.0, 0.0], 3000.0, aspect, size)

            def res(q):
                return (Camera(np.concatenate([q, [aspect, 0.0]]), size).project(world) - corners).ravel()

            fit = least_squares(res, cam.p[:7], x_scale=[1, 1, 1, 0.1, 0.1, 0.1, 1000])
            if fit.x[2] > 1.0 and (best is None or fit.cost < best.cost):
                best = fit
    return Camera(np.concatenate([best.x, [aspect, 0.0]]), size)


def sample_line(img, p, n, half, step=0.25):
    """Profiles of img across the points p (m, 2) along unit normals n (m, 2): (m, k) and the offsets."""
    s = np.arange(-half, half + step / 2, step)
    xs = (p[:, 0:1] + n[:, 0:1] * s).astype(np.float32)
    ys = (p[:, 1:2] + n[:, 1:2] * s).astype(np.float32)
    return cv2.remap(img, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), s


def _crossing(prof, s, k, level):
    """Where prof passes `level` between samples k and k+1."""
    a, b = prof[k], prof[k + 1]
    return s[k] + (s[k + 1] - s[k]) * ((level - a) / (b - a) if b != a else 0.5)


def find_dip(prof, s, min_depth=10.0):
    """The centre of a dark line across a profile, or None."""
    k = int(np.argmin(prof))
    base = np.median(prof)
    depth = base - prof[k]
    if depth < min_depth or k < 4 or k > len(prof) - 5:
        return None
    half = base - depth / 2
    a = k
    while a > 0 and prof[a] < half:
        a -= 1
    b = k
    while b < len(prof) - 1 and prof[b] < half:
        b += 1
    if (b - a) * (s[1] - s[0]) > 12:
        return None
    return 0.5 * (_crossing(prof, s, a, half) + _crossing(prof, s, b - 1, half))


def find_step(prof, s, min_step=6.0, flat=6):
    """The half-way point of the largest rise across a profile (smoothed), or None."""
    k = len(prof)
    sm = np.convolve(prof, np.ones(5) / 5, mode="same")
    g = sm[4:] - sm[:-4]
    i = int(np.argmax(g[4:-4])) + 6
    lo = np.median(prof[max(0, i - 4 - flat * 2):max(1, i - 4)])
    hi = np.median(prof[min(k - 1, i + 4):min(k, i + 4 + flat * 2)])
    if hi - lo < min_step:
        return None
    level = (lo + hi) / 2
    for j in range(max(1, i - 8), min(k - 1, i + 8)):
        if prof[j] <= level < prof[j + 1]:
            return _crossing(prof, s, j, level)
    return None


def find_ridge(prof, s, min_height=1.5):
    """The top of a faint bright line across a profile, or None."""
    sm = np.convolve(prof, np.ones(5) / 5, mode="same")
    trend = np.linspace(np.median(sm[:8]), np.median(sm[-8:]), len(sm))
    d = (sm - trend)[6:-6]
    k = int(np.argmax(d))
    if d[k] < min_height or k < 2 or k > len(d) - 3:
        return None
    w = np.clip(d[max(0, k - 6):k + 7] - d[k] / 2, 0, None)
    ss = s[6:-6][max(0, k - 6):k + 7]
    return float((w * ss).sum() / w.sum())


def _features(cam, y_img, half):
    """What the picture shows of the table near where `cam` expects it: a list of
    (kind, pixels (m, 2), height, target). A point's misfit is how far it maps from its line."""
    out = []

    def along(a, b, h, n=None):
        length = np.linalg.norm(np.subtract(b, a))
        n = n or max(8, int(length / 0.02))
        t = np.linspace(0.0, 1.0, n)[:, None]
        w = np.asarray(a) + t * (np.asarray(b) - np.asarray(a))
        return np.column_stack([w, np.full(n, h)])

    def across(world, inward):
        """Pixel points and unit normals pointing into the table."""
        p = cam.project(world)
        q = cam.project(world + np.array([inward[0], inward[1], 0.0]) * 0.01)
        n = q - p
        return p, n / np.linalg.norm(n, axis=1, keepdims=True)

    def collect(kind, world, inward, h, finder, flip=False):
        p, n = across(world, inward)
        prof, s = sample_line(y_img, p, n, half)
        pts = []
        for i in range(len(p)):
            pr = prof[i, ::-1] if flip else prof[i]
            at = finder(pr, s)
            if at is not None:
                pts.append(p[i] + n[i] * (-at if flip else at))
        if pts:
            out.append((kind, np.array(pts), h))

    side_runs = [(-HALF_L + CORNER_CLEAR, -MIDDLE_CLEAR), (MIDDLE_CLEAR, HALF_L - CORNER_CLEAR)]
    for name, y, inward in (("right", -HALF_W, (0, 1)), ("left", HALF_W, (0, -1))):
        for x0, x1 in side_runs:
            collect(name, along((x0, y), (x1, y), NOSE_H), inward, NOSE_H / 2, find_dip)
    end_run = (-HALF_W + CORNER_CLEAR, HALF_W - CORNER_CLEAR)
    # baulk cushion: lit top, then its dark face going into the table; top cushion: the bed, then the lit top going out
    collect("baulk", along((-HALF_L, end_run[0]), (-HALF_L, end_run[1]), NOSE_H), (1, 0), NOSE_H, find_step, flip=True)
    collect("top", along((HALF_L, end_run[0]), (HALF_L, end_run[1]), NOSE_H), (-1, 0), NOSE_H, find_step, flip=True)
    collect("baulk line", along((BAULK_X, -HALF_W + 0.06), (BAULK_X, HALF_W - 0.06), 0.0), (1, 0), 0.0, find_ridge)
    ang = np.radians(np.arange(100, 261, 2.0))
    arc = np.column_stack([BAULK_X + D_RADIUS * np.cos(ang), D_RADIUS * np.sin(ang), np.zeros(len(ang))])
    p = cam.project(arc)
    q = cam.project(arc + 0.01 * np.column_stack([np.cos(ang), np.sin(ang), np.zeros(len(ang))]))
    n = (q - p) / np.linalg.norm(q - p, axis=1, keepdims=True)
    prof, s = sample_line(y_img, p, n, half)
    pts = [p[i] + n[i] * at for i in range(len(p)) if (at := find_ridge(prof[i], s)) is not None]
    if pts:
        out.append(("D", np.array(pts), 0.0))
    return out


def _misfit(cam, kind, px, h):
    w = cam.to_table(px, h)
    if kind == "right":
        return w[:, 1] + HALF_W
    if kind == "left":
        return w[:, 1] - HALF_W
    if kind == "baulk":
        return w[:, 0] + HALF_L
    if kind == "top":
        return w[:, 0] - HALF_L
    if kind == "baulk line":
        return w[:, 0] - BAULK_X
    if kind == "D":
        return np.hypot(w[:, 0] - BAULK_X, w[:, 1]) - D_RADIUS
    raise ValueError(kind)


def fit_camera(image, aspect, start=None, spots=None, free_aspect=False, free_k1=True, spot_weight=3.0,
               use=("right", "left", "baulk", "top", "baulk line", "D"), rounds=4, log=None):
    """Fit the camera to a clean picture of the table (people and moving balls gone).
    `spots`: {colour: pixel centre} of balls known to stand on their spots, each counted as a
    point at ball-centre height. Returns the camera, a report and the points used."""
    size = (image.shape[1], image.shape[0])
    y_img = cv2.GaussianBlur(luma(image), (0, 0), 0.8)
    cam = start or camera_from_corners(cloth_corners(cloth_mask(image)), size, aspect)
    free = [0, 1, 2, 3, 4, 5, 6] + ([7] if free_aspect else []) + ([8] if free_k1 else [])
    scale = np.array([1, 1, 1, 0.1, 0.1, 0.1, 1000, 0.3, 0.05])
    feats = []
    for r in range(rounds):
        half = 14.0 if r == 0 and start is None else 7.0
        feats = [f for f in _features(cam, y_img, half) if f[0] in use]
        base = cam.p.copy()

        def make(q):
            p = base.copy()
            p[free] = q
            return Camera(p, size)

        def res(q):
            c = make(q)
            parts = [_misfit(c, kind, px, h) for kind, px, h in feats]
            if spots:
                for name, px in spots.items():
                    parts.append((c.to_table([px], R)[0] - SPOTS[name]) * spot_weight)
            return np.concatenate([np.ravel(p) for p in parts])

        fit = least_squares(res, base[free], loss="soft_l1", f_scale=0.004, x_scale=scale[free])
        cam = make(fit.x)
        if log:
            log(f"round {r}: " + ", ".join(f"{k} n={len(px)} rms={1000 * np.sqrt(np.mean(_misfit(cam, k, px, h) ** 2)):.1f}mm"
                                           for k, px, h in feats))
    report = {}
    for kind, px, h in feats:
        m = _misfit(cam, kind, px, h)
        e = report.setdefault(kind, {"n": 0, "sum2": 0.0, "sum": 0.0})
        e["n"] += len(m)
        e["sum2"] += float(np.sum(m * m))
        e["sum"] += float(np.sum(m))
    report = {k: {"points": e["n"], "rms_m": round(math.sqrt(e["sum2"] / e["n"]), 4), "mean_m": round(e["sum"] / e["n"], 4)}
              for k, e in report.items()}
    return cam, report, feats


def read_frames(video, frames):
    return np.stack([f for i in frames if (f := video.frame(i)) is not None])


def bed_mask(cam, h=0.0, grow_px=0):
    """The playing area between the cushion noses, as the picture shows it at height h."""
    xs, ys = np.linspace(-HALF_L, HALF_L, 60), np.linspace(-HALF_W, HALF_W, 30)
    ring = np.vstack([np.column_stack([xs, np.full(60, -HALF_W)]), np.column_stack([np.full(30, HALF_L), ys]),
                      np.column_stack([xs[::-1], np.full(60, HALF_W)]), np.column_stack([np.full(30, -HALF_L), ys[::-1]])])
    px = cam.project(np.column_stack([ring, np.full(len(ring), h)]))
    mask = np.zeros((cam.size[1], cam.size[0]), np.uint8)
    cv2.fillPoly(mask, [np.round(px).astype(np.int32)], 1)
    if grow_px:
        mask = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * grow_px + 1, 2 * grow_px + 1)))
    return mask.astype(bool)


def bare_table(stack, cam, chunk=120):
    """The table with nothing on it, from frames spread over a framing. Off the bed the plain median
    of the frames stands. On it a ball that seldom leaves its spot survives a median, so: a wide
    median blur of the plain median is the cloth without it, and each pixel takes the median of
    the frames in which it is close to that cloth, or the blurred cloth where it never is."""
    plain = np.median(stack, axis=0).astype(np.uint8)
    smooth = cv2.cvtColor(cv2.medianBlur(plain, 61), cv2.COLOR_BGR2YCrCb).astype(np.int16)
    bed = bed_mask(cam)
    out = plain.copy()
    for r0 in range(0, stack.shape[1], chunk):
        keep = bed[r0:r0 + chunk]
        if not keep.any():
            continue
        part = stack[:, r0:r0 + chunk]
        ycc = np.stack([cv2.cvtColor(p, cv2.COLOR_BGR2YCrCb) for p in part]).astype(np.int16)
        d = np.abs(ycc - smooth[r0:r0 + chunk])
        near = (d[..., 0] < 12) & (d[..., 1] < 6) & (d[..., 2] < 6)
        vals = part.astype(np.float32)
        vals[~near] = np.nan
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(vals, axis=0)
        fill = cv2.cvtColor(np.clip(smooth[r0:r0 + chunk], 0, 255).astype(np.uint8), cv2.COLOR_YCrCb2BGR).astype(np.float32)
        few = near.sum(axis=0) < 3
        med[few] = fill[few]
        rows = np.clip(np.round(med), 0, 255).astype(np.uint8)
        out[r0:r0 + chunk][keep] = rows[keep]
    return plain, out


# rays from a ball's centre, as angles on the unit circle that Camera.ball_axes maps to its outline:
# -90 degrees is straight up the picture. The bottom of a ball is dark and runs into its shadow,
# so the outline is read from 10 degrees below level on each side, over the top.
RAY_DEG = np.arange(-190.0, 10.1, 5.0)
RHO = np.arange(0.30, 1.901, 0.04)
TOP_DEG = 40.0

# body colours (luma, Cr, Cb) in the 1997 broadcast; another film may need its own
BODY = {"cue": (233, 127, 124), "yellow": (219, 144, 74), "pink": (175, 162, 121), "red": (48, 175, 107),
        "brown": (74, 148, 100), "blue": (57, 94, 166), "green": (57, 97, 112), "black": (10, 124, 125)}
VALUE = {"red": 1, "yellow": 2, "green": 3, "brown": 4, "blue": 5, "pink": 6, "black": 7}


def name_colour(ycc):
    """A ball's name from its body colour (luma, Cr, Cb): the nearest of BODY, luma counting half
    because it changes with the light across the table."""
    return min(BODY, key=lambda n: 0.25 * (ycc[0] - BODY[n][0]) ** 2 + (ycc[1] - BODY[n][1]) ** 2 + (ycc[2] - BODY[n][2]) ** 2)


def _quad(xy):
    x, y = xy
    return np.array([1.0, x, y, x * x, x * y, y * y])


class Finder:
    """Finds balls in a frame, given the framing's camera and its bare table. `glint`: where the
    lamp's reflection sits on a dark ball, as a fraction of the ball's half width and half height
    from its centre, each a quadratic in the ball's place ({"gx": six numbers, "gy": six})."""

    def __init__(self, cam, bare, glint=None):
        self.cam = cam
        self.bg = cv2.cvtColor(bare, cv2.COLOR_BGR2YCrCb).astype(np.float32)
        self.reach = bed_mask(cam, R, grow_px=14)
        self.cos, self.sin = np.cos(np.radians(RAY_DEG)), np.sin(np.radians(RAY_DEG))
        self.glint = glint

    def ycc(self, frame):
        return cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb).astype(np.float32)

    def _sample(self, ycc, px, m, ux, uy):
        """Frame minus bare table at centre + m (ux, uy), any shape; the frame and the bare table there."""
        x = (px[0] + m[0, 0] * ux + m[0, 1] * uy).astype(np.float32)
        y = (px[1] + m[1, 0] * ux + m[1, 1] * uy).astype(np.float32)
        f = cv2.remap(ycc, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        b = cv2.remap(self.bg, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        return f - b, f, b

    def axes(self, px):
        return self.cam.ball_axes(self.cam.to_table([px], R)[0])[1]

    def radii(self, px):
        """Half the width and half the height of a ball's picture at px."""
        m = self.axes(px)
        return abs(m[0, 0]), abs(m[1, 1])

    def body(self, ycc, px, m):
        """The colour of a ball's body at px: the median inside 0.6 of its radius, without the
        lamp's reflection. Returns (frame colour, colour minus bare table)."""
        g = np.linspace(-0.6, 0.6, 13)
        ux, uy = np.meshgrid(g, g)
        inside = ux * ux + uy * uy <= 0.36
        d, f, _ = self._sample(ycc, px, m, ux, uy)
        d, f = d[inside], f[inside]
        dull = f[:, 0] <= np.median(f[:, 0]) + 60.0
        return np.median(f[dull], axis=0), np.median(d[dull], axis=0)

    @staticmethod
    def likeness(d, dcol, col):
        """How like the ball's body each sample is, 0 on the cloth and 1 on the ball, from the
        sample's colour minus the bare table (d), the body's (dcol) and the body's colour (col).
        A ball brighter than the cloth, and the black, are read in luma alone: the edge is sharp
        there and their chroma is only the cloth's absence. A darker, coloured ball is lit along
        its top to about the cloth's own brightness, so it is the ball wherever either its luma
        or its chroma says so. Chroma is smeared sideways in this footage, evenly, which blurs
        an edge without moving it."""
        ly, lc2 = dcol[0], dcol[1] ** 2 + dcol[2] ** 2
        s_c = (d[..., 1] * dcol[1] + d[..., 2] * dcol[2]) / lc2 if lc2 >= 25.0 ** 2 else None
        s_l = d[..., 0] / ly if abs(ly) >= 30.0 else None
        grey = abs(col[1] - 128.0) < 12.0 and abs(col[2] - 128.0) < 12.0
        if s_l is not None and (ly > 40.0 or grey):
            return s_l
        if s_l is not None and s_c is not None:
            return np.maximum(s_l, s_c)
        if s_c is not None and abs(ly) < 20.0:
            return s_c
        return (d @ dcol) / float(dcol @ dcol)

    def outline(self, ycc, px, rounds=3, others=()):
        """Fit a ball's outline near px. Returns a dict with the centre in pixels, the outline's
        size against the camera's (`scale`), how many rays found the edge, the angle they span
        and how well they agree (`rms`, in radii), or None when there is no ball to fit."""
        px = np.array(px, float)
        scale, n_ok, rms, span, col, dcol = 1.0, 0, 9.0, 0.0, None, None
        for _ in range(rounds):
            m = self.axes(px)
            col, dcol = self.body(ycc, px, m)
            if float(dcol @ dcol) < 15.0 ** 2:
                return None
            d, f, b = self._sample(ycc, px, m, np.outer(self.cos, RHO), np.outer(self.sin, RHO))
            s = self.likeness(d, dcol, col)
            glint = (f[..., 0] > col[0] + 60.0) & (f[..., 0] > b[..., 0] + 40.0)
            s[glint] = 1.0
            edge = np.full(len(RAY_DEG), np.nan)
            far = RHO >= 1.45
            j0 = int(np.searchsorted(RHO, 1.45))
            for k in range(len(RAY_DEG)):
                if np.median(s[k, far]) > 0.35:
                    continue
                j = j0
                while j > 0 and s[k, j] < 0.5:
                    j -= 1
                if s[k, j] < 0.5 or RHO[j] < 0.55:
                    continue
                # a dark ball's edge behind the lamp's reflection is the reflection's, not the ball's
                if dcol[0] < 0 and glint[k, max(0, j - 8):j + 1].any():
                    continue
                edge[k] = _crossing(-s[k], RHO, j, -0.5)
            for o in others:
                rel = np.linalg.solve(m, np.asarray(o, float) - px)
                dist = math.hypot(rel[0], rel[1])
                if 0.3 < dist < 3.2:
                    ang = math.degrees(math.atan2(rel[1], rel[0]))
                    width = math.degrees(math.asin(min(1.0, 1.15 / dist)))
                    edge[np.abs((RAY_DEG - ang + 180.0) % 360.0 - 180.0) < width] = np.nan
            ok = ~np.isnan(edge)
            if ok.sum() < 8:
                return None
            ex, ey = edge[ok] * self.cos[ok], edge[ok] * self.sin[ok]

            def res(q):
                return np.hypot(ex - q[0], ey - q[1]) - q[2]

            fit = least_squares(res, [0.0, 0.0, 1.0], loss="soft_l1", f_scale=0.05)
            shift, scale = fit.x[:2].copy(), float(fit.x[2])
            r = res(fit.x)
            top = np.abs(RAY_DEG[ok] + 90.0) <= TOP_DEG
            if dcol[0] > 40.0 and top.sum() >= 6:
                # lit from above, a bright ball is dim down its sides and looks narrower than it
                # is; only along the top is its edge the ball's own
                up = least_squares(lambda q: np.hypot(ex[top] - shift[0], ey[top] - q[0]) - 1.0, [shift[1]],
                                   loss="soft_l1", f_scale=0.05)
                shift[1] = up.x[0]
            px = px + m @ shift
            good = np.abs(r) < 0.15
            rms = float(np.sqrt(np.mean(r[good] ** 2))) if good.any() else 9.0
            n_ok = int(good.sum())
            span = float(np.ptp(RAY_DEG[ok][good])) if good.any() else 0.0
        return {"px": px, "scale": scale, "rays": n_ok, "rms": rms, "span": span, "colour": col, "contrast": dcol}

    def good(self, f):
        return f is not None and f["rays"] >= 12 and f["rms"] <= 0.08 and 0.84 <= f["scale"] <= 1.13 and f["span"] >= 90.0

    def from_glint(self, g):
        """A dark ball's centre from the lamp's reflection on it."""
        rx, ry = self.radii(g)
        p = np.array([g[0], g[1] + 0.42 * ry])
        for _ in range(3):
            q = _quad(self.cam.to_table([p], R)[0])
            rx, ry = self.radii(p)
            p = np.array([g[0] - float(q @ self.glint["gx"]) * rx, g[1] - float(q @ self.glint["gy"]) * ry])
        return p

    def _bright(self, ycc):
        excess = ycc[..., 0] - self.bg[..., 0] - 50.0
        mask = ((excess > 0.0) & self.reach).astype(np.uint8)
        n, labels, stats, cents = cv2.connectedComponentsWithStats(mask)
        out = []
        for i in range(1, n):
            x0, y0, w, h, area = (int(v) for v in stats[i, :5])
            if area < 4:
                continue
            rx, ry = self.radii(cents[i])
            part = labels[y0:y0 + h, x0:x0 + w] == i
            wt = np.where(part, excess[y0:y0 + h, x0:x0 + w], 0.0)
            gy, gx = np.mgrid[y0:y0 + h, x0:x0 + w]
            c = np.array([(wt * gx).sum(), (wt * gy).sum()]) / wt.sum()
            out.append({"c": c, "share": area / (math.pi * rx * ry), "w": w / rx, "h": h / ry, "box": (x0, y0, w, h), "part": part})
        return out

    def candidates(self, ycc):
        """Rough centres of whatever may be a ball: anything much brighter than the bare table
        there, which is the whole of a white, yellow or pink ball and the lamp's reflection on
        each of the others (near the top of the ball)."""
        out = []
        for b in self._bright(ycc):
            if b["share"] < 0.01 or b["share"] > 1.4 or b["w"] > 2.6 or b["h"] > 2.6:
                continue
            rx, ry = self.radii(b["c"])
            glint = b["share"] < 0.22
            out.append({"px": np.array([b["c"][0], b["c"][1] + (0.45 if glint else 0.1) * ry]), "glint": b["c"] if glint else None})
        return out

    def find(self, frame):
        """Every ball the frame shows at rest: a list of dicts with `px`, `xy` (the centre on the
        table), `ball` (its colour's name), `how` ("outline", or "glint" when the outline is
        hidden by other balls and the centre comes from the lamp's reflection) and the outline
        fit's numbers."""
        ycc = self.ycc(frame)
        cands = self.candidates(ycc)
        for c in cands:
            c["by_glint"] = self.from_glint(c["glint"]) if c["glint"] is not None and self.glint else None
        rough = [c["by_glint"] if c["by_glint"] is not None else c["px"] for c in cands]
        fits = [None] * len(cands)
        for _ in range(2):
            for i, c in enumerate(rough):
                fits[i] = self.outline(ycc, c, others=[o for j, o in enumerate(rough) if j != i])
            rough = [f["px"] if self.good(f) and c["by_glint"] is None else r for f, c, r in zip(fits, cands, rough)]
        balls = []
        for f, c in zip(fits, cands):
            ok = self.good(f)
            if c["by_glint"] is not None:
                rx, ry = self.radii(c["by_glint"])
                if ok and math.hypot((f["px"][0] - c["by_glint"][0]) / rx, (f["px"][1] - c["by_glint"][1]) / ry) > 0.22:
                    ok = False
                if not ok:
                    col, dcol = self.body(ycc, c["by_glint"], self.axes(c["by_glint"]))
                    if float(dcol @ dcol) < 25.0 ** 2:
                        continue
                    f = {"px": c["by_glint"], "scale": 1.0, "rays": 0, "rms": 0.0, "span": 0.0, "colour": col, "contrast": dcol}
            elif not ok:
                continue
            f["how"] = "outline" if ok else "glint"
            f["xy"] = self.cam.to_table([f["px"]], R)[0]
            if abs(f["xy"][0]) > HALF_L + 0.03 or abs(f["xy"][1]) > HALF_W + 0.03:
                continue
            f["ball"] = name_colour(f["colour"])
            f["glint"] = c["glint"]
            balls.append(f)
        balls.sort(key=lambda b: b["how"] != "outline")
        kept = []
        for b in balls:
            if all(np.hypot(*(b["xy"] - k["xy"])) > R for k in kept):
                kept.append(b)
        return kept

    def whites(self, ycc):
        """Whatever may be the cue ball, at rest or a streak: each bright white blob on the bed with
        its lit centre (`c`), its size against a ball's (`share` of the area, `w`, `h` in half
        widths and half heights)."""
        out = []
        for b in self._bright(ycc):
            if b["share"] < 0.2 or b["share"] > 6.0:
                continue
            x0, y0, w, h = b["box"]
            col = ycc[y0:y0 + h, x0:x0 + w][b["part"]].mean(axis=0)
            # a streak is the ball mixed with the cloth, so greener than the ball at rest
            if col[0] < 150.0 or not 108.0 < col[1] < 144.0 or not 98.0 < col[2] < 144.0:
                continue
            out.append(b)
        return out


def fit_glint(balls):
    """The quadratic that places the lamp's reflection, from balls found by their outlines."""
    rows = [(b["xy"], b["g"]) for b in balls]
    if len(rows) < 12:
        # too few to bend a surface through: the same place on every ball
        g = np.median([gg for _, gg in rows], axis=0) if rows else (0.0, -0.42)
        return {"gx": [round(float(g[0]), 5)] + [0.0] * 5, "gy": [round(float(g[1]), 5)] + [0.0] * 5, "balls": len(rows), "rms_radii": None}
    a = np.array([_quad(xy) for xy, _ in rows])
    g = np.array([gg for _, gg in rows])
    keep = np.ones(len(rows), bool)
    cx = cy = None
    for _ in range(3):
        cx, *_ = np.linalg.lstsq(a[keep], g[keep, 0], rcond=None)
        cy, *_ = np.linalg.lstsq(a[keep], g[keep, 1], rcond=None)
        err = np.hypot(g[:, 0] - a @ cx, g[:, 1] - a @ cy)
        keep = err < max(0.08, 2.5 * np.median(err))
    err = np.hypot(g[keep, 0] - a[keep] @ cx, g[keep, 1] - a[keep] @ cy)
    return {"gx": [round(float(v), 5) for v in cx], "gy": [round(float(v), 5) for v in cy],
            "balls": int(keep.sum()), "rms_radii": round(float(np.sqrt(np.mean(err ** 2))), 4)}


def signature(frame):
    """Where the cloth's left, right and far edges fall on a comb of rows and columns: the camera's
    pose in numbers that a player leaning over one rail leaves mostly alone. Returns the three
    groups and the share of the comb's rows that is cloth."""
    h, w = frame.shape[:2]
    rows = np.arange(int(0.12 * h), int(0.82 * h), 6)
    cols = np.arange(int(0.29 * w), int(0.70 * w), 8)

    def cloth(part):
        hsv = cv2.cvtColor(np.ascontiguousarray(part), cv2.COLOR_BGR2HSV)
        return (hsv[..., 0] > 40) & (hsv[..., 0] < 80) & (hsv[..., 1] > 90) & (hsv[..., 2] > 50)

    g = cloth(frame[rows])
    run = np.lib.stride_tricks.sliding_window_view(g, 5, axis=1).all(axis=2)
    left = np.argmax(run, axis=1)
    right = run.shape[1] - 1 - np.argmax(run[:, ::-1], axis=1)
    g2 = cloth(frame[:, cols])
    run2 = np.lib.stride_tricks.sliding_window_view(g2, 5, axis=0).all(axis=2)
    far = np.argmax(run2, axis=0)
    return (left.astype(np.float32), right.astype(np.float32), far.astype(np.float32)), float(g.mean())


def same_pose(a, b, tol=1.5):
    """Two signatures are one pose when nearly half the comb finds the cloth's edge in the same
    place: a body across a rail moves the rest of the comb, another camera moves all of it."""
    return float(np.mean(np.concatenate([np.abs(x - y) < tol for x, y in zip(a, b)]))) > 0.45


def poses(sigs, cloth_share, fps):
    """Label every frame with the camera pose it shows (0, 1, ...) or -1 for none: a pose is a
    signature that holds for two seconds; stretches of it shorter than 0.3 s, and gaps in it
    shorter than 0.3 s, are noise (a body across two rails)."""
    n = len(sigs)
    refs, label = [], np.full(n, -1)
    hold, short = int(2 * fps), max(2, int(0.3 * fps))
    for i in range(n):
        if cloth_share[i] < 0.25:
            continue
        k = next((k for k, r in enumerate(refs) if same_pose(sigs[i], r)), None)
        if k is None and i + hold <= n:
            ahead = [same_pose(sigs[i], sigs[j]) for j in range(i, i + hold, 3)]
            if np.mean(ahead) > 0.8:
                refs.append(tuple(np.median([sigs[j][g] for j in range(i, i + hold)], axis=0) for g in range(3)))
                k = len(refs) - 1
        if k is not None:
            label[i] = k
    for _ in range(2):
        i = 0
        while i < n:
            j = i
            while j < n and label[j] == label[i]:
                j += 1
            if j - i < short and i > 0 and j < n and label[i - 1] == label[j]:
                label[i:j] = label[i - 1]
            i = j
    return label


def runs(mask):
    """[(first, one past last)] of each run of True."""
    out, start = [], None
    for i, v in enumerate(mask):
        if v and start is None:
            start = i
        if not v and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(mask)))
    return out


def strikes_and_stops(frames, pos, still_px=0.6, min_rest=8, min_move_px=8.0, lost=6):
    """Shots from where the cue ball is, frame by frame. `frames`: the frame numbers looked at,
    rising, with gaps where the camera was elsewhere; `pos`: the cue ball's place in each (n, 2),
    nan when not found. The ball rests where it holds still for `min_rest` frames; a shot lies
    between two rests more than `min_move_px` apart (the cue's white ferrule beside the ball
    pulls its lit centre a pixel or so). `strike` is the first frame in which the ball has left
    the first rest, `stop` the first frame of the second; each comes with whether it was seen:
    the camera stayed, and the ball was not out of sight for more than `lost` frames."""
    frames = np.asarray(frames)
    pos = np.asarray(pos, float)
    n = len(frames)
    known = ~np.isnan(pos[:, 0])
    rests = []
    i = 0
    while i < n:
        if not known[i]:
            i += 1
            continue
        j = i + 1
        while j < n and frames[j] - frames[j - 1] == 1 and known[j] and                 np.hypot(*(pos[j] - np.median(pos[i:j], axis=0))) <= still_px:
            j += 1
        if j - i >= min_rest:
            rests.append([i, j - 1, np.median(pos[i:j], axis=0), j - i])
        i = j
    merged = []
    for r in rests:
        if merged and np.hypot(*(r[2] - merged[-1][2])) < min_move_px:
            m = merged[-1]
            merged[-1] = [m[0], r[1], m[2] if m[3] >= r[3] else r[2], max(m[3], r[3])]
        else:
            merged.append(r)
    shots = []
    for a, b in zip(merged[:-1], merged[1:]):
        last, first = a[1], b[0]
        away = np.hypot(pos[:, 0] - a[2][0], pos[:, 1] - a[2][1])
        gone = next((k for k in range(last + 1, first + 1) if known[k] and away[k] > min_move_px), first)
        cut = next((k for k in range(last + 1, gone + 1) if frames[k] - frames[k - 1] != 1), None)
        if cut is not None:
            strike, seen_strike = int(frames[cut - 1]) + 1, False
        else:
            # back from the first frame it is clearly gone, over the frames it was on its way
            # (out of sight, or a little further off each frame)
            s, ahead, unseen = gone, away[gone], 0
            while s - 1 > last and (not known[s - 1] or 1.5 < away[s - 1] < ahead):
                s -= 1
                if known[s]:
                    ahead = away[s]
                else:
                    unseen += 1
            strike, seen_strike = int(frames[s]), unseen <= lost
        seen_stop = frames[first] - frames[first - 1] == 1 and known[first - 1]
        shots.append({"strike": strike, "stop": int(frames[first]), "seen_strike": bool(seen_strike),
                      "seen_stop": bool(seen_stop), "from": a[2], "to": b[2]})
    return shots


def ball_like(b):
    """A white blob the size and shape of a ball at rest."""
    return 0.5 <= b["share"] <= 1.3 and 1.6 <= b["w"] <= 2.4 and 1.2 <= b["h"] <= 2.3


def streak_like(b):
    """A white blob that may be a ball or a moving ball's streak: no thinner than a ball, no
    thicker than a streak is, and filling its box (a hand with the cue through it does not)."""
    thin = min(b["w"], b["h"])
    return 0.4 <= b["share"] <= 4.5 and 1.25 <= thin <= 3.2 and b["share"] * math.pi / (b["w"] * b["h"]) >= 0.45


def thin_streak(b):
    """A fast ball's streak that `streak_like` finds too thin: half as long again as a ball or
    more, and lit over less of its width than a ball at rest (its edges are mixed with the
    cloth), but not as thin as a cue's ferrule."""
    thin = min(b["w"], b["h"])
    return max(b["w"], b["h"]) >= 2.6 and 1.0 <= thin < 1.25 and 0.4 <= b["share"] <= 4.5 and b["share"] * math.pi / (b["w"] * b["h"]) >= 0.45


def carried_on(cands, stale, tol=4.0):
    """The blobs that were there a frame ago at one of the places in `stale`."""
    return [c for c in cands if any(np.hypot(*(c["c"] - s)) <= tol for s in stale)]


def pick_cue(cands, last, gap):
    """Of a frame's white blobs, the cue ball: the nearest to where it last was that is a ball
    (else a ball's streak; it cannot have gone further than about 160 pixels a frame), else the
    one most like a ball at rest, else none (a hand, a cuff and the cue's ferrule are white too)."""
    if last is not None:
        near = [b for b in cands if streak_like(b) and np.hypot(*(b["c"] - last)) < 160.0 * min(max(1, gap), 12)]
        if near:
            return min([b for b in near if ball_like(b)] or near, key=lambda b: np.hypot(*(b["c"] - last)))
    balls = [b for b in cands if ball_like(b)]
    if not balls:
        return None
    return min(balls, key=lambda b: abs(b["share"] - 0.8) + abs(b["w"] - 1.9) + abs(b["h"] - 1.7))


def scan_video(video, log):
    """One pass over every frame: the pose signature, the cloth's share, and how much the picture
    changed. Kept in build/film-track for the next run."""
    cache = SCRATCH / f"scan_{Path(video.path).stem}_{video.n}.npz"
    if cache.exists():
        d = np.load(cache)
        g = [d[f"g{k}"] for k in range(3)]
        return [tuple(a[i] for a in g) for i in range(len(g[0]))], d["share"]
    sigs, share = [], []
    for i in range(video.n):
        f = video.frame(i)
        if f is None:
            break
        s, c = signature(f)
        sigs.append(s)
        share.append(c)
        if i % 1000 == 0:
            log(f"scan: frame {i} of {video.n}")
    SCRATCH.mkdir(parents=True, exist_ok=True)
    np.savez(cache, share=np.array(share), **{f"g{k}": np.array([s[k] for s in sigs]) for k in range(3)})
    return sigs, np.array(share)


def whole_table(report):
    """Raise unless a camera fit found all four cushions where a table from above has them."""
    for c in ("left", "right", "baulk", "top"):
        if report.get(c, {"points": 0})["points"] < 20 or report[c]["rms_m"] > 0.006:
            raise ValueError(f"the {c} cushion does not fit")


def framing_images(video, frames, tag, log):
    """The plain median and the bare table of a framing, kept in build/film-track."""
    plain_path, bare_path = SCRATCH / f"plain_{tag}.png", SCRATCH / f"bare_{tag}.png"
    if plain_path.exists() and bare_path.exists():
        return cv2.imread(str(plain_path)), cv2.imread(str(bare_path))
    log(f"reading {len(frames)} frames for the bare table")
    stack = read_frames(video, frames)
    plain = np.median(stack, axis=0).astype(np.uint8)
    cam, report, _ = fit_camera(plain, 1.3, free_aspect=True)
    whole_table(report)
    _, bare = bare_table(stack, cam)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(plain_path), plain)
    cv2.imwrite(str(bare_path), bare)
    return plain, bare


def calibrate(shots, plain, bare, on_spots, log):
    """Fit a framing's camera: the table's lines first (on `plain`, the framing's median picture),
    then with the colours that stand on their spots, found in `shots` (frames spread over the
    framing) with the camera so far, so the two are repeated until they agree. Returns the camera,
    the fit's report, the reflection's quadratic, the outline's size by colour, and where the
    colours on their spots map."""
    cam, report, _ = fit_camera(plain, 1.3, free_aspect=True)
    whole_table(report)
    lines_only = cam
    found, spots = [], {}
    for it in range(4):
        fnd = Finder(cam, bare)
        found = [fnd.find(f) for f in shots]
        spots = {}
        for name in on_spots:
            px = [b["px"] for balls in found for b in balls
                  if b["ball"] == name and np.hypot(*(b["xy"] - SPOTS[name])) < 0.03]
            if len(px) >= 0.4 * len(shots):
                spots[name] = np.median(px, axis=0)
        log(f"camera round {it}: aspect {cam.aspect:.4f}, on their spots: " + ", ".join(
            f"{n} ({1000 * d[0]:+.1f}, {1000 * d[1]:+.1f}) mm" for n, d in ((n, cam.to_table([p], R)[0] - SPOTS[n]) for n, p in spots.items())))
        if it == 3:
            break
        cam, report, _ = fit_camera(plain, cam.aspect, start=cam, spots=spots, free_aspect=True, rounds=2)
    balls = [b for fr in found for b in fr]
    with_glint = []
    for b in balls:
        if b["glint"] is not None and b["rays"] >= 28 and b["rms"] < 0.06:
            rx, ry = Finder(cam, bare).radii(b["px"])
            with_glint.append({"xy": b["xy"], "g": ((b["glint"][0] - b["px"][0]) / rx, (b["glint"][1] - b["px"][1]) / ry)})
    glint = fit_glint(with_glint)
    scales = {n: round(float(np.median([b["scale"] for b in balls if b["ball"] == n and b["rays"] >= 28])), 3)
              for n in BODY if any(b["ball"] == n and b["rays"] >= 28 for b in balls)}
    spot_report = {}
    for name, px in spots.items():
        here = np.array([b["xy"] for fr in found for b in fr if b["ball"] == name and np.hypot(*(b["xy"] - SPOTS[name])) < 0.03])
        off = np.median(here, axis=0) - SPOTS[name]
        spot_report[name] = {"off_m": [round(float(off[0]), 4), round(float(off[1]), 4)],
                             "lines_only_off_m": [round(float(v), 4) for v in lines_only.to_table([px], R)[0] - SPOTS[name]],
                             "frames": len(here), "sd_m": [round(float(here[:, 0].std()), 4), round(float(here[:, 1].std()), 4)]}
    return cam, report, glint, scales, spot_report


def cue_series(frames, fnd, log=None):
    """The cue ball's lit centre in each of `frames` ((number, picture) pairs): the numbers and an
    (n, 2) array, nan where no white ball shows. A white blob that was there while the cue ball
    lay still elsewhere (the bridge hand) is not the ball, nor is what it turns into a frame at a
    time."""
    numbers, pos = [], []
    last, last_i, stale = None, None, []
    for i, f in frames:
        i = int(i)
        if numbers and i - numbers[-1] != 1:
            stale = []
        cands = fnd.whites(fnd.ycc(f))
        old = carried_on(cands, stale)
        b = pick_cue([c for c in cands if not any(c is o for o in old)], last, 1 if last_i is None else i - last_i)
        at_rest = b is not None and ball_like(b) and last is not None and np.hypot(*(b["c"] - last)) < 1.0
        stale = [c["c"] for c in (cands if at_rest else old) if c is not b]
        numbers.append(i)
        pos.append(b["c"] if b is not None else (np.nan, np.nan))
        if b is not None:
            last, last_i = b["c"], i
        if log and len(numbers) % 1000 == 0:
            log(f"cue ball: {len(numbers)} frames")
    return numbers, np.array(pos, float).reshape(-1, 2)


def scan_cue(video, frames, fnd, tag, log):
    """cue_series over a framing's frames, kept in build/film-track."""
    cache = SCRATCH / f"cue_{tag}.npy"
    if cache.exists():
        got = np.load(cache)
        if len(got) == len(frames):
            return got
    _, pos = cue_series(((int(i), video.frame(int(i))) for i in frames), fnd, log)
    np.save(cache, pos)
    return pos


def settle(video, fnd, shot, next_strike, fps):
    """The first frame from the cue ball's stop on in which no found ball is away from where it
    lies half a second later."""
    f = shot["stop"]
    limit = min(next_strike - 3, f + int(4 * fps)) if next_strike else f + int(4 * fps)
    while f + int(0.5 * fps) < limit:
        now, later = (fnd.find(video.frame(k)) for k in (f, f + int(0.5 * fps)))
        moving = False
        for b in now:
            # by its outline only: a glove or a cuff is found by a bright spot, and moves
            d = min((np.hypot(*(b["px"] - c["px"])) for c in later if c["ball"] == b["ball"] and c["how"] == "outline"), default=None)
            if b["how"] == "outline" and d is not None and 0.8 < d < 60.0:
                moving = True
        if not moving:
            return f
        f += 2
    return f


def potted_colour(video, fnd, shot, fps):
    """The colour a shot potted: one that stood on the table before the strike and is gone as the cue ball stops."""
    def present(frames):
        seen = {}
        for i in frames:
            for b in fnd.find(video.frame(int(i))):
                seen[b["ball"]] = seen.get(b["ball"], 0) + 1
        return seen

    before = present([shot["strike"] - int(1.0 * fps), shot["strike"] - int(0.6 * fps), shot["strike"] - int(0.2 * fps)])
    # as the cue ball stops: the referee has it back on its spot soon after
    after = present([shot["stop_cue"] - 3, shot["stop_cue"], shot["stop_cue"] + 3])
    gone = [c for c in VALUE if c != "red" and before.get(c, 0) >= 2 and after.get(c, 0) == 0]
    return gone[0] if len(gone) == 1 else None


def cmd_index(args, log):
    video = Video(args.video)
    out_path = Path(args.out)
    old = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    hand = old.get("hand", {})
    sigs, share = scan_video(video, log)
    label = poses(sigs, share, video.fps)
    framings, cutaways, shots = [], [], []
    table = np.zeros(len(label), bool)
    for k in range(int(label.max()) + 1):
        idx = np.nonzero(label == k)[0]
        if len(idx) < 2 * video.fps:
            continue
        step = max(int(video.fps), len(idx) // 110)
        tag = f"{Path(video.path).stem}_pose{k + 1}"
        try:
            plain, bare = framing_images(video, idx[::step], tag, log)
            cal = idx[::max(1, len(idx) // 40)]
            cam, report, glint, scales, spot_report = calibrate([video.frame(int(i)) for i in cal], plain, bare, args.spots.split(","), log)
        except Exception as e:  # a still camera, but not on the whole table from above
            log(f"pose {k + 1} ({video.time(idx[0])} to {video.time(idx[-1])} s) is not the table from above: {e}")
            continue
        table |= label == k
        fid = len(framings) + 1
        cv2.imwrite(str(SCRATCH / f"bare_{Path(video.path).stem}_{fid}.png"), bare)
        framings.append({
            "id": fid, "from_s": video.time(idx[0]), "to_s": video.time(idx[-1] + 1), "camera": "overhead",
            "note": hand.get("framings", {}).get(str(fid), ""),
            "pinhole": cam.to_json(),
            "fit": {"lines": report, "on_spots": spot_report,
                    "note": "lines: how far each kind of point maps from its line, metres. on_spots: where each colour "
                            "taken as standing on its spot maps (median of the frames used), with the same from a "
                            "camera fitted to the lines alone."},
            "glint": glint, "outline_scale": scales, "pose": k})
    if not framings:
        raise SystemExit("no framing shows the whole table from above")
    for a, b in runs(~table):
        cutaways.append({"from_s": video.time(a), "to_s": video.time(b), "shows": hand.get("cutaways", {}).get(f"{video.time(a):.2f}", "")})
    for fr in framings:
        tag = f"{Path(video.path).stem}_{fr['id']}"
        cam = Camera.from_json(fr["pinhole"])
        fnd = Finder(cam, cv2.imread(str(SCRATCH / f"bare_{tag}.png")), fr["glint"])
        idx = np.nonzero(label == fr["pose"])[0]
        pos = scan_cue(video, idx, fnd, tag, log)
        found = strikes_and_stops(idx, pos)
        kept_path = SCRATCH / f"settled_{tag}.json"
        kept = json.loads(kept_path.read_text(encoding="utf-8")) if kept_path.exists() else {}
        for s, nxt in zip(found, found[1:] + [None]):
            s["framing"] = fr["id"]
            s["stop_cue"] = s["stop"]
            key = f"{s['strike']} {s['stop']} {nxt['strike'] if nxt else None}"
            if key not in kept:
                kept[key] = [settle(video, fnd, s, nxt["strike"] if nxt else None, video.fps) if s["seen_stop"] else s["stop"],
                             potted_colour(video, fnd, s, video.fps) if s["seen_strike"] else None]
                kept_path.write_text(json.dumps(kept), encoding="utf-8")
            s["stop"], s["colour"] = kept[key]
            log(f"shot {len(shots) + 1}: strike {video.time(s['strike'])} stop {video.time(s['stop'])} "
                f"{'' if s['seen_strike'] else '(strike not seen) '}{'' if s['seen_stop'] else '(stop not seen) '}{s['colour'] or ''}")
            shots.append(s)
        del fr["pose"]
    shots = [s for s in shots if not any(abs(video.time(s["strike"]) - t) < 0.5 for t in hand.get("not_shots", []))]
    for m in hand.get("more_shots", []):
        at = next((f["id"] for f in framings if f["from_s"] <= m["strike_s"] < f["to_s"]), framings[0]["id"])
        shots.append({"strike": video.index(m["strike_s"]), "stop": video.index(m["stop_s"]), "seen_strike": True, "seen_stop": True,
                      "framing": at, "colour": None})
    shots.sort(key=lambda s: s["strike"])
    out_shots = []
    for n, s in enumerate(shots, 1):
        h = hand.get("shots", {}).get(str(n), {})
        strike_s, stop_s = h.get("strike_s", video.time(s["strike"])), h.get("stop_s", video.time(s["stop"]))
        inside = [c for c in cutaways if c["from_s"] < stop_s and c["to_s"] > strike_s]
        if not inside:
            seen = "all"
        elif any(c["from_s"] <= strike_s + 0.05 and c["to_s"] >= stop_s - 0.05 for c in inside):
            seen = "start and finish"
        else:
            seen = "start, finish and part of the run"
        note = []
        if not s["seen_strike"] and "strike_s" not in h:
            note.append("the strike was not seen: strike_s is the frame after the cue ball was last seen at rest")
        if not s["seen_stop"] and "stop_s" not in h:
            note.append("the stop was not seen: stop_s is the first frame the cue ball is seen at rest")
        if h.get("note"):
            note.append(h["note"])
        ball = h.get("ball") or ("red" if n % 2 == 1 and n <= 30 else s["colour"] or "colour")
        out_shots.append({"n": n, "ball": ball, "strike_s": strike_s, "stop_s": stop_s, "framing": s["framing"],
                          "seen": h.get("seen", seen), "note": " ".join(note)})
    out = {"video": Path(video.path).name, "fps": round(video.fps, 3), "framings": framings, "cutaways": cutaways, "shots": out_shots}
    for key in ("player", "opponent", "event"):
        if key in old:
            out[key] = old[key]
    if hand:
        out["hand"] = hand
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    log(f"{len(out_shots)} shots, {len(framings)} framing(s), {len(cutaways)} cutaway(s) written to {out_path}")


def rest_layout(video, fnd, frames):
    """The balls at rest over some frames: what the finder sees in the same place in at least a
    quarter of them (the player hides different balls at different times). Each ball has its
    median centre, how it was found, how often, and how far it wandered (`sd`, metres)."""
    frames = [int(i) for i in frames]
    clusters = []
    for i in frames:
        for b in fnd.find(video.frame(i)):
            b["frame"] = i
            for c in clusters:
                if np.hypot(*(b["px"] - c["px"])) < 2.5:
                    c["all"].append(b)
                    c["px"] = np.median([x["px"] for x in c["all"]], axis=0)
                    break
            else:
                clusters.append({"px": b["px"].copy(), "all": [b]})
    balls = []
    for c in clusters:
        if len(c["all"]) < max(3.0, 0.25 * len(frames)):
            continue
        by_outline = [x for x in c["all"] if x["how"] == "outline"]
        if len(by_outline) >= 3:
            # the frames that show most of its outline: a head or an arm hides part of it in others
            most = max(x["rays"] for x in by_outline)
            clear = [x for x in by_outline if x["rays"] >= 0.85 * most]
            by_outline = clear if len(clear) >= 3 else by_outline
        use = by_outline if len(by_outline) >= 3 else c["all"]
        px = np.median([x["px"] for x in use], axis=0)
        names = [x["ball"] for x in c["all"]]
        xy = np.array([x["xy"] for x in use])
        balls.append({"ball": max(set(names), key=names.count), "px": px, "xy": fnd.cam.to_table([px], R)[0],
                      "how": "outline" if use is by_outline else "glint", "seen": len(c["all"]), "of": len(frames),
                      "sd": xy.std(axis=0), "worst": np.abs(xy - np.median(xy, axis=0)).max(axis=0),
                      "colour": np.median([x["colour"] for x in c["all"]], axis=0)})
    balls.sort(key=lambda b: (b["how"] != "outline", -b["seen"]))
    kept = []
    for b in balls:
        # there is one of each colour: a second, found only by a bright spot, is a cuff or a hand
        twin = b["ball"] != "red" and b["how"] != "outline" and any(k["ball"] == b["ball"] for k in kept)
        if not twin and all(np.hypot(*(b["xy"] - k["xy"])) > R for k in kept):
            kept.append(b)
    return kept


# The least a rolling ball slows, m/s^2: the slowest cloth read off the filmed shots (0.0075 g).
ROLLING_SLOWS = 0.07


def rolling_pace(trail, fps):
    """The speed (m/s) of a ball that has been rolling slowly and in plain sight: `trail` is its
    last eight points ((frame, xy, how)), within twelve frames, at least six of them fitted
    outlines (so not blurred: under about 0.3 m/s, and for long enough that no spin is still
    speeding it up). None if it is not that, or lies still."""
    if len(trail) < 8 or trail[-1][0] - trail[0][0] > 11 or sum(p[2] == "outline" for p in trail) < 6:
        return None
    v = float(np.median([np.hypot(*(b[1] - a[1])) * fps / (b[0] - a[0]) for a, b in zip(trail[:-1], trail[1:])]))
    return v if v >= 0.02 else None


def can_be_rolling(like_a_ball, dist, v, dt):
    """Whether a white blob `dist` metres from where a rolling ball was last seen, going at `v`,
    can be that ball `dt` seconds later: a rolling ball only slows, so it gets no further than
    its pace takes it, nor than where it stops. 3 cm is for a ball half hidden, whose lit centre
    is not its own; a blob that is not a ball's shape gets no more allowance than that."""
    v *= 1.3 if like_a_ball else 1.0
    return dist <= 0.03 + min(v * dt, v * v / (2.0 * ROLLING_SLOWS))


def follow_cue(video, fnd, f0, f1, start_px, others, skip=()):
    """The cue ball's centre in each frame from f0 to f1 (none in the frames of `skip`, where the
    camera is elsewhere or the ball is hidden). Slow, it is the fitted outline; fast, it is a
    streak, whose lit centre is moved by as much as the lit centre of the ball at rest stands off
    its outline's centre."""
    rx, ry = fnd.radii(start_px)
    pts, last, vel, gap = [], np.array(start_px, float), np.zeros(2), 1
    offs, size0, stale, struck, trail = [], None, [], False, []
    for i in range(f0, f1 + 1):
        if i in skip:
            pts.append({"frame": i, "px": None})
            gap += 1
            stale = []
            continue
        ycc = fnd.ycc(video.frame(i))
        every = fnd.whites(ycc)
        old = carried_on(every, stale)
        cands = [c for c in every if (streak_like(c) or thin_streak(c)) and not any(c is o for o in old)]
        pred = last + vel * min(gap, 3)
        rx, ry = fnd.radii(last)
        # before the strike it may be struck (to about 160 pixels a frame); on its way it only
        # slows, so however long it is out of sight it is no further than its pace takes it. The
        # frame it is struck in shows part of a frame's travel, so its pace is known a frame later
        pace = np.hypot(*vel)
        reach = 3.0 * rx + (1.3 * max(pace, 1.0) if len(trail) >= 2 else 170.0) * gap
        within = [c for c in cands if np.hypot(*(c["c"] - last)) <= reach]
        roll = rolling_pace(trail, video.fps)
        if roll is not None:
            # (a white collar or glove passing over a slow ball's line is within the reach above)
            within = [c for c in within if can_be_rolling(ball_like(c), np.hypot(*(fnd.cam.to_table([c["c"]], R)[0] - trail[-1][1])),
                                                          roll, (i - trail[-1][0]) / video.fps)]
        b = min(within, key=lambda c: np.hypot(*(c["c"] - pred)), default=None)
        if b is None:
            pts.append({"frame": i, "px": None})
            gap += 1
            stale = [c["c"] for c in old]
            continue
        at_rest = ball_like(b) and np.hypot(*(b["c"] - last)) < 1.0 + 0.2 * ry
        stale = [c["c"] for c in (every if at_rest else old) if c is not b]
        rx, ry = fnd.radii(b["c"])
        if size0 is None:
            size0 = (b["w"], b["h"])
        # blurred by less than a quarter of itself, a ball's outline still fits, about where the
        # ball was half-way through the exposure
        streak = b["w"] > size0[0] + 0.45 or b["h"] > size0[1] + 0.45 or np.hypot(*(b["c"] - last)) > rx * gap
        fit = None if streak else fnd.outline(ycc, b["c"] + np.array([0.0, 0.1 * ry]), others=others)
        if fit is not None and fit["rays"] >= 20 and fit["rms"] <= 0.06:
            px, how = fit["px"], "outline"
            if len(offs) < 40:
                offs.append((px - b["c"]) / (rx, ry))
        else:
            off = np.median(offs, axis=0) if offs else np.array([0.0, 0.12])
            px, how = b["c"] + off * (rx, ry), "streak"
        pts.append({"frame": i, "px": px, "how": how, "long": max(b["w"] - (size0[0] if size0 else b["w"]), b["h"] - (size0[1] if size0 else b["h"]))})
        vel, last, gap = (px - last) / gap, px, 1
        struck = struck or np.hypot(*(px - np.array(start_px, float))) > 0.5 * rx
        if struck:
            trail = trail[-7:] + [(i, fnd.cam.to_table([px], R)[0], how)]
        # once it has run and lain still for a third of a second the shot's track is over: what
        # moves there afterwards is the referee's glove
        tail = [q["px"] for q in pts[-9:] if q["px"] is not None]
        if len(tail) == 9 and np.hypot(*(tail[0] - np.array(start_px, float))) > 2.0 * rx and                 max(np.hypot(*(q - tail[-1])) for q in tail) < 0.6:
            break
    return pts


def cue_likeness(dcol, bg):
    """How far the cue ball passes for a ball by colour, 1 being as far as the ball itself:
    `dcol` the ball's body colour minus the bare table, `bg` the bare table's colour there. By
    chroma, luma being no use (a dark ball is like the shadow under every moving ball). None
    when the ball's own colour does not stand off the cloth's (the green)."""
    lc2 = float(dcol[1] ** 2 + dcol[2] ** 2)
    if lc2 < 25.0 ** 2:
        return None
    white = np.array(BODY["cue"][1:], float) - np.asarray(bg[1:], float)
    return float(white @ np.asarray(dcol[1:], float)) / lc2


def told_by_colour(dcol, bg):
    """Whether its colour says a ball is at a place: not the green's, nor the black's, which is
    only the cloth's absence, as a shadow's and the cue ball's are."""
    like = cue_likeness(dcol, bg)
    return like is not None and like < 0.8


def follow_ball(video, fnd, f_rest, f0, f1, ball, layout, cue=None):
    """A struck ball's lit centre in the frames after the contact (f0 to f1): the blob of its
    colour, as it showed at rest in frame f_rest, that is not one of the balls lying where they
    lay nor the cue ball (`cue`: its centre's pixel by frame). Where the cue ball would pass for
    the ball (a black, a brown), a frame that does not have the cue ball's place gives no point.
    Coarse (a centimetre or two): it is for the ball's heading and its pocket. None when its
    colour does not stand off the cloth's."""
    px0 = ball["px"]
    ycc0 = fnd.ycc(video.frame(f_rest))
    col, dcol = fnd.body(ycc0, px0, fnd.axes(px0))
    shared = cue_likeness(dcol, fnd.bg[int(round(px0[1])), int(round(px0[0]))])
    if shared is None:
        return None
    cue = cue or {}
    still = np.zeros(fnd.bg.shape[:2], np.uint8)
    for b in layout:
        if b is ball:
            continue
        m = fnd.axes(b["px"])
        cv2.ellipse(still, (int(round(b["px"][0])), int(round(b["px"][1]))), (int(abs(m[0, 0]) * 1.35) + 1, int(abs(m[1, 1]) * 1.5) + 1), 0, 0, 360, 1, -1)
    out, last = [], np.array(px0, float)
    for i in range(f0 + 1, f1 + 1):
        white = cue.get(i)
        if white is None and shared >= 0.6:
            continue
        ycc = fnd.ycc(video.frame(i))
        d = ycc - fnd.bg
        like = (d[..., 1] * dcol[1] + d[..., 2] * dcol[2]) / (dcol[1] ** 2 + dcol[2] ** 2)
        mask = ((like > 0.6) & fnd.reach & (still == 0)).astype(np.uint8)
        n, _, stats, cents = cv2.connectedComponentsWithStats(mask)
        rx, ry = fnd.radii(last)
        best = None
        for k in range(1, n):
            share = stats[k, cv2.CC_STAT_AREA] / (math.pi * rx * ry)
            d = np.hypot(*(cents[k] - last))
            if white is not None and math.hypot((cents[k][0] - white[0]) / rx, (cents[k][1] - white[1]) / ry) < 1.2:
                continue
            if 0.25 < share < 5.0 and d < 12.0 * rx and (best is None or d < best[0]):
                best = (d, cents[k])
        if best is None:
            if out:
                break
            continue
        if best[0] > 0.3 * rx or out:
            out.append({"frame": i, "px": best[1].copy()})
        last = best[1]
    return out


def straight_run(xy, start):
    """How many of a struck ball's points lie on its first straight line: up to the first that
    turns more than 20 degrees off the line so far, speeds up, or is at a pocket (after which
    the finder would be following some other ball)."""
    far = [k for k in range(len(xy)) if np.hypot(*(xy[k] - start)) > 0.05]
    if not far:
        return 0
    n = far[0] + 1
    for k in far[1:]:
        # the line so far is read only from points far enough off for it to mean something
        step, whole, before = xy[k] - xy[k - 1], xy[k] - start, xy[k - 1] - start
        cos = float(whole @ before) / max(1e-9, np.hypot(*whole) * np.hypot(*before))
        longer = k - 2 >= far[0] and np.hypot(*step) > 1.6 * max(np.hypot(*(xy[k - 1] - xy[k - 2])), 0.02)
        if cos < math.cos(math.radians(20.0)) or np.hypot(*whole) < np.hypot(*before) or longer:
            break
        if any(np.hypot(*(xy[k - 1] - np.asarray(p))) < 0.11 for p in POCKETS.values()):
            break
        n = k + 1
    return n


def rdp(pts, tol):
    """Indices of the corners of a path (Ramer-Douglas-Peucker)."""
    keep = [0, len(pts) - 1]
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        ab = pts[b] - pts[a]
        length = np.hypot(*ab)
        rel = pts[a + 1:b] - pts[a]
        d = np.abs(rel[:, 0] * ab[1] - rel[:, 1] * ab[0]) / length if length > 1e-9 else np.hypot(rel[:, 0], rel[:, 1])
        k = int(np.argmax(d))
        if d[k] > tol:
            keep.append(a + 1 + k)
            stack += [(a, a + 1 + k), (a + 1 + k, b)]
    return sorted(keep)


def _line(pts):
    """A point on and the direction of the straight line through some points, in their order."""
    c = pts.mean(axis=0)
    _, _, vt = np.linalg.svd(pts - c)
    u = vt[0]
    return c, u if u @ (pts[-1] - pts[0]) >= 0 else -u


def _deg(v):
    return math.degrees(math.atan2(v[1], v[0]))


CUSHION_AT = {"left": (1, HALF_W), "right": (1, -HALF_W), "top": (0, HALF_L), "baulk": (0, -HALF_L)}


def read_events(t, xy, start, balls, object_i):
    """What happened to the cue ball, from its track: `t` seconds, `xy` (n, 2) metres, `start`
    where it lay, `balls` where the others lay ([(name, xy)]), `object_i` the ball it met first
    (already found, or None). Corners of the path within reach of a cushion's nose are cushions,
    within reach of a ball are balls; the rest are the bends of a ball sliding with spin.
    Returns the events after the first contact, in order, the stop last."""
    final = np.median(xy[-min(5, len(xy)):], axis=0)
    last = len(xy) - 1
    while last > 0 and np.hypot(*(xy[last - 1] - final)) < 0.0025:
        last -= 1
    first = 0
    while first < last and np.hypot(*(xy[first] - start)) < 0.003:
        first += 1
    path = xy[max(0, first - 1):last + 1]
    tt = t[max(0, first - 1):last + 1]
    events = []
    here = [i for i in range(len(balls)) if i != object_i]
    if len(path) >= 3:
        corners = rdp(path, 0.012)
        for a, v, b in zip(corners[:-2], corners[1:-1], corners[2:]):
            p = path[v]
            seg_in, seg_out = path[max(a, v - 6):v], path[v + 1:min(b, v + 6) + 1]
            if len(seg_in) < 1 or len(seg_out) < 1:
                continue
            u_in = _line(np.vstack([seg_in, p]))[1] if len(seg_in) >= 2 else (p - seg_in[-1]) / max(1e-9, np.hypot(*(p - seg_in[-1])))
            u_out = _line(np.vstack([p, seg_out]))[1] if len(seg_out) >= 2 else (seg_out[0] - p) / max(1e-9, np.hypot(*(seg_out[0] - p)))
            turn = math.degrees(math.acos(max(-1.0, min(1.0, float(u_in @ u_out)))))
            if turn < 8.0:
                continue
            where, t_at = p, tt[v]
            if len(seg_in) >= 2 and len(seg_out) >= 2 and turn > 15.0:
                # where the line in meets the line out, and when the ball got there at the pace it came
                c1, c2 = seg_in.mean(axis=0), seg_out.mean(axis=0)
                k = np.linalg.solve(np.column_stack([u_in, -u_out]), c2 - c1)
                meet = c1 + k[0] * u_in
                if np.hypot(*(meet - p)) < 0.06:
                    where = meet
                    v_in = np.hypot(*(seg_in[-1] - seg_in[-2])) / (tt[v - 1] - tt[v - 2])
                    t_at = tt[v - 1] + ((where - seg_in[-1]) @ u_in) / max(v_in, 1e-6)
                    t_at = float(min(max(t_at, tt[v - 1]), tt[v + 1]))
            speed_in = np.hypot(*(path[v - 1] - path[max(a, v - 3)])) / max(1e-9, tt[v - 1] - tt[max(a, v - 3)]) if v - 1 > max(a, v - 3) else None
            speed_out = np.hypot(*(path[min(b, v + 3)] - path[v + 1])) / max(1e-9, tt[min(b, v + 3)] - tt[v + 1]) if min(b, v + 3) > v + 1 else None
            ev = {"t": float(t_at), "r": where, "heading_in_deg": _deg(u_in), "heading_out_deg": _deg(u_out),
                  "speed_in": speed_in, "speed_out": speed_out}
            cushion = None
            for name, (axis, nose) in CUSHION_AT.items():
                if abs(nose - where[axis]) - R < 0.03 and (u_in[axis] * nose > 0) and (u_out[axis] * nose < 0):
                    along = where[1 - axis]
                    straight = (abs(along) < HALF_L - CORNER_CLEAR and abs(along) > MIDDLE_CLEAR) if axis == 1 else abs(along) < HALF_W - CORNER_CLEAR
                    cushion = (name, axis, nose, straight)
            near = min(here, key=lambda i: np.hypot(*(balls[i][1] - where)), default=None)
            if cushion:
                name, axis, nose, straight = cushion
                expected = nose - math.copysign(R, nose)
                # The touch falls between two frames. Towards the cushion the ball's place is a
                # straight line in time before it and another after: where they cross is when and
                # how deep, at any angle (the path's own two lines are nearly one when it comes
                # in square).
                i_in, i_out = list(range(max(a, v - 3), v)), list(range(v + 1, min(b, v + 3) + 1))
                if len(i_in) >= 2 and len(i_out) >= 2:
                    k_in = np.polyfit(tt[i_in] - tt[v], path[i_in, axis], 1)
                    k_out = np.polyfit(tt[i_out] - tt[v], path[i_out, axis], 1)
                    if k_in[0] * nose > 0 and k_out[0] * nose < 0:
                        dt = (k_out[1] - k_in[1]) / (k_in[0] - k_out[0])
                        if tt[v - 1] - tt[v] <= dt <= tt[v + 1] - tt[v]:
                            side = np.polyfit(tt[i_in] - tt[v], path[i_in, 1 - axis], 1)
                            where = np.zeros(2)
                            where[axis], where[1 - axis] = np.polyval(k_in, dt), np.polyval(side, dt)
                            ev.update(t=float(tt[v] + dt), r=where)
                ev.update(kind="cushion", **{"with": name}, measured=float(where[axis]), expected=expected,
                          off_m=float((where[axis] - expected) * math.copysign(1.0, nose)), straight=straight)
                events.append(ev)
            elif near is not None and np.hypot(*(balls[near][1] - where)) < 2 * R + 0.03:
                ev.update(kind="ball", **{"with": balls[near][0]}, ball_at=balls[near][1], ball_index=near)
                here.remove(near)
                events.append(ev)
            elif max(tt[v] - tt[v - 1], tt[v + 1] - tt[v]) <= 1.5 * float(np.median(np.diff(tt))):
                # (a corner beside frames with no point is where the track was lost, not a bend)
                ev.update(kind="bend")
                events.append(ev)
    stop = {"kind": "stop", "t": float(t[last]), "r": final}
    if last > 0 and t[last] - t[last - 1] > 1.5 * float(np.median(np.diff(t))):
        stop["note"] = (f"came to rest out of sight: last seen moving {t[last - 1]:.2f} s after the strike, "
                        f"first seen at rest at t (it stopped between the two)")
    events.append(stop)
    return events


def first_contact(t, xy, start, balls):
    """The first ball in the cue ball's way along the line it set off on: (index, the cue ball's
    centre at contact, the time, the heading, the cue ball's speed before with its error)."""
    moving = [i for i in range(len(xy)) if np.hypot(*(xy[i] - start)) > 0.003]
    if len(moving) < 1:
        return None
    best = None
    for n_use in range(1, min(len(moving), 12) + 1):
        pts = np.vstack([start, xy[moving[:n_use]]])
        u = (pts[-1] - start) / np.hypot(*(pts[-1] - start)) if n_use < 3 else _line(pts)[1]
        hit = None
        for i, (_, b) in enumerate(balls):
            along, across = (b - start) @ u, abs((b - start)[0] * u[1] - (b - start)[1] * u[0])
            if along > 0 and across < 2 * R + 0.012:
                s = along - math.sqrt(max(0.0, (2 * R) ** 2 - across ** 2))
                if hit is None or s < hit[1]:
                    hit = (i, s, across)
        if hit is None:
            continue
        # a point counts while the whole of its exposure (half a frame's travel) is short of the
        # ball: the frame the two meet in shows the cue ball part of the way round the corner
        gone = (xy[moving[n_use - 1]] - start) @ u
        step = gone - ((xy[moving[n_use - 2]] - start) @ u if n_use > 1 else 0.0)
        clear = gone + 0.3 * step <= hit[1]
        if best is None or clear:
            best = (hit, u, n_use)
        if not clear:
            break
    if best is None:
        return None
    (i, s, across), u, n_use = best
    along = np.array([(xy[k] - start) @ u for k in moving[:n_use]])
    before = [k for k in range(len(along)) if along[k] < s - 0.002]
    steps = [(along[b2] - along[b1]) / (t[moving[b2]] - t[moving[b1]]) for b1, b2 in zip(before[:-1], before[1:])]
    first_speed = float(np.median(steps[:3])) if steps else None
    # a sliding ball slows on its way: the speed it arrives with is that of its last steps
    steps = steps[-4:]
    if steps:
        speed = float(np.median(steps))
        err = max(0.03 * speed, float(np.std(steps)) / math.sqrt(len(steps)) if len(steps) > 1 else 0.012 / (t[1] - t[0]))
        k = before[-1]
        t_c = t[moving[k]] + (s - along[k]) / speed
    else:
        # met within a frame or two of the strike: timed by its mean pace since the strike
        speed, err = None, None
        k = before[-1] if before else 0
        pace = along[k] / t[moving[k]] if t[moving[k]] > 1e-6 else None
        if pace and before:
            t_c = t[moving[k]] + (s - along[k]) / pace
        else:
            t_c = min(t[moving[0]], s / pace) if pace else 0.0
    return {"index": i, "r": start + u * s, "t": float(t_c), "heading_deg": _deg(u), "speed": speed, "err": err,
            "first_speed": first_speed, "across": across, "frames_before": len(before)}


def _r(v, nd=4):
    return [round(float(x), nd) for x in v]


def _pocket_for(start, heading):
    """The pocket a ball leaving `start` along `heading` (unit vector) is going to, with how many
    degrees off its middle the line is."""
    best = None
    for name, p in POCKETS.items():
        d = np.asarray(p) - start
        off = math.degrees(math.acos(max(-1.0, min(1.0, float(d @ heading) / max(1e-9, np.hypot(*d))))))
        if best is None or off < best[1]:
            best = (name, off)
    return best


# Two layouts of one ball differ by this much when a head or an arm hides a different part of it.
MOVED_M = 0.008


def passed_by(t, xy, place, after, before):
    """How near the cue ball on its track (`t`, `xy`) came to where a ball lay (`place`), between
    the times `after` and `before` (the first ball, the stop): the time, the cue ball's centre
    and `gap`, the distance between the two surfaces then (negative: the cue ball went through
    the place, so the ball had already been moved off it). `touching` is a gap the measuring can
    take for a touch, 8 mm inside to 1 cm outside. None if it came within reach at no time."""
    step = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
    best = None
    for k in range(len(t) - 1):
        # across frames with no point the straight line is not the track
        if t[k + 1] <= after or t[k] >= before or t[k + 1] - t[k] > 2.5 * step:
            continue
        a, ab = xy[k], xy[k + 1] - xy[k]
        s = float(np.clip(((place - a) @ ab) / (ab @ ab), 0.0, 1.0)) if ab @ ab > 1e-12 else 0.0
        at = t[k] + s * (t[k + 1] - t[k])
        if not after < at < before:
            continue
        gap = float(np.hypot(*(a + s * ab - place))) - 2 * R
        if best is None or gap < best["gap"]:
            best = {"t": float(at), "r": a + s * ab, "gap": gap}
    if best is None or best["gap"] > 0.05:
        return None
    best["touching"] = -0.008 <= best["gap"] <= 0.010
    return best


def reaches(t, xy, place, after, before):
    """When and where the cue ball on its track first touches a ball lying at `place`, between
    the times `after` and `before`, and its heading then; coming within 1 cm counts where it
    never touches. None if it does neither. Good to a frame: the track is straight lines
    between its points."""
    step = float(np.median(np.diff(t))) if len(t) > 1 else 0.0
    close = None
    for k in range(len(t) - 1):
        if t[k + 1] <= after or t[k] >= before or t[k + 1] - t[k] > 2.5 * step:
            continue
        a, ab = xy[k], xy[k + 1] - xy[k]
        if ab @ ab < 1e-12:
            continue
        w = a - place
        c = w @ w - (2 * R) ** 2
        disc = (w @ ab) ** 2 - (ab @ ab) * c
        s = 0.0 if c <= 0 else (-(w @ ab) - math.sqrt(disc)) / (ab @ ab) if disc >= 0 else None
        if s is not None and 0.0 <= s <= 1.0 and after < t[k] + s * (t[k + 1] - t[k]) < before:
            return {"t": float(t[k] + s * (t[k + 1] - t[k])), "r": a + s * ab, "heading_deg": _deg(ab), "gap": 0.0}
        s = float(np.clip(-(w @ ab) / (ab @ ab), 0.0, 1.0))
        gap = float(np.hypot(*(w + s * ab))) - 2 * R
        if after < t[k] + s * (t[k + 1] - t[k]) < before and (close is None or gap < close["gap"]):
            close = {"t": float(t[k] + s * (t[k + 1] - t[k])), "r": a + s * ab, "heading_deg": _deg(ab), "gap": gap}
    return close if close is not None and close["gap"] <= 0.010 else None


def lies_there(fnd, ycc_rest, ycc, ball):
    """Whether the place a ball lay at (as `ycc_rest` shows it) still shows its colour in `ycc`.
    By chroma alone: the shadows of the balls around a place a ball has left are as dark as it
    was. None for a ball with no colour to go by (the black, the green)."""
    px = ball["px"]
    m = fnd.axes(px)
    dcol = fnd.body(ycc_rest, px, m)[1]
    if not told_by_colour(dcol, fnd.bg[int(round(px[1])), int(round(px[0]))]):
        return None
    d = fnd.body(ycc, px, m)[1]
    return bool(d[1] * dcol[1] + d[2] * dcol[2] > 0.5 * (dcol[1] ** 2 + dcol[2] ** 2))


def met_by_hand(events, met, t, xy, first=0, within=0.06):
    """hand.met applied to the events read from the track (`t`, `xy`), from index `first` on and
    in place. Each of `met` is a ball (`ball` its name, `at` where it lay) and `t`, when the
    frames show the cue ball meet it. The turn within `within` seconds of then is that contact,
    whatever the track took it for; any other event with that ball becomes a bend; where the
    track turns at no such time a contact is added at `t`, placed on the track."""
    for m in sorted(met, key=lambda m: m["t"]):
        turn = min((e for e in events[first:] if e["kind"] in ("ball", "bend") and e["t"] is not None
                    and abs(e["t"] - m["t"]) <= within and not e.get("by_hand")), key=lambda e: abs(e["t"] - m["t"]), default=None)
        for e in events[first:]:
            if e["kind"] == "ball" and e is not turn and np.hypot(*(np.asarray(e["ball_at"], float) - m["at"])) < 0.003:
                e.update(kind="bend", note=f"a {e.pop('with')} lay within reach of this turn; by hand (hand.met), the cue ball met it at another time")
                del e["ball_at"]
        if turn is None:
            events.append({"kind": "ball", "t": float(m["t"]), "r": np.array([np.interp(m["t"], t, xy[:, 0]), np.interp(m["t"], t, xy[:, 1])]),
                           "with": m["ball"], "ball_at": m["at"], "by_hand": True,
                           "note": "no change of direction seen: met at the time given by hand (hand.met), where the track was then"})
        elif turn["kind"] == "ball" and np.hypot(*(np.asarray(turn["ball_at"], float) - m["at"])) < 0.003:
            turn["by_hand"] = True
        else:
            turn.update(kind="ball", **{"with": m["ball"]}, ball_at=m["at"], by_hand=True,
                        note="the ball this turn was with is given by hand (hand.met)")


def paired_by_hand(others, after, unmatched, pairs):
    """hand.moved: which ball of `others` each ball found afterwards (`after`, those still
    `unmatched`) is, where the nearest place pairs them wrongly. Each of `pairs` has `from`, near
    where a ball lay, and `to`, near where it was found. Returns {index in others: index in after}."""
    out = {}
    for p in pairs:
        i = min((i for i, b in enumerate(others) if "after" not in b and i not in out),
                key=lambda i: np.hypot(*(others[i]["xy"] - np.array(p["from"], float))), default=None)
        if i is None or np.hypot(*(others[i]["xy"] - np.array(p["from"], float))) > 0.03:
            raise SystemExit(f"hand.moved: no ball that moved lay within 3 cm of {p['from']}")
        k = min((k for k in unmatched if after[k]["ball"] == others[i]["ball"] and k not in out.values()),
                key=lambda k: np.hypot(*(after[k]["xy"] - np.array(p["to"], float))), default=None)
        if k is None or np.hypot(*(after[k]["xy"] - np.array(p["to"], float))) > 0.03:
            raise SystemExit(f"hand.moved: no {others[i]['ball']} was found within 3 cm of {p['to']} after the shot")
        out[i] = k
    return out


def strike_note(seen, by_hand, first_seen_s):
    """What video_times says of its strike."""
    if seen:
        return "strike is when the cue ball set off; strike_frame the first frame that shows it moved."
    if by_hand:
        return ("The strike was not seen from above: strike is the time given by hand (hand.strike_s), read from the pictures of the "
                f"cutaway it falls in, and the cue ball is first seen on its way at {first_seen_s} s. Every time in this file counts from it.")
    return ("The strike was not seen: strike is the earliest it can have been (the frame after the cue ball was last seen at rest), "
            f"and the cue ball is first seen on its way at {first_seen_s} s. Every time in this file counts from that earliest strike, "
            "so each is late by as long as the strike was after it.")


def measure_shot(video, index, n, log, pictures=None, hand=None):
    """Measure shot n. Returns the shot file's content."""
    hand = hand or {}
    fps = video.fps
    shots = index["shots"]
    entry = shots[n - 1]
    fr = next(f for f in index["framings"] if f["id"] == entry["framing"])
    cam = Camera.from_json(fr["pinhole"])
    fnd = Finder(cam, framing_bare(video, index, fr, log), fr["glint"])
    strike_f = video.index(hand.get("strike_s", entry["strike_s"]))
    stop_f = video.index(hand.get("stop_s", entry["stop_s"]))
    prev_stop = video.index(shots[n - 2]["stop_s"]) if n > 1 else max(0, strike_f - int(4 * fps))
    next_strike = video.index(shots[n]["strike_s"]) if n < len(shots) else min(video.n - 1, stop_f + int(4 * fps))
    cuts = [(video.index(c["from_s"]), video.index(c["to_s"])) for c in index["cutaways"]]

    def shown(frames):
        return [int(i) for i in frames if not any(a <= i < b for a, b in cuts)]

    # the layout: the two seconds before the strike, and the time since the last shot stopped
    early = np.linspace(prev_stop + 5, strike_f - int(2 * fps), 10) if strike_f - int(2 * fps) > prev_stop + 5 else []
    late = np.linspace(max(prev_stop + 3, strike_f - int(2 * fps)), strike_f - 2, 12)
    before_frames = shown(sorted(set(int(v) for v in list(early) + list(late))))
    before = rest_layout(video, fnd, before_frames)
    for d in hand.get("drop", []):
        before = [b for b in before if np.hypot(*(b["xy"] - np.array(d["near"]))) > 0.03]
    for h in hand.get("balls", []):
        before = [b for b in before if np.hypot(*(b["xy"] - np.array(h["r"]))) > 0.03]
        xy = np.array(h["r"], float)
        before.append({"ball": h["ball"], "px": cam.ball_px(xy)[0], "xy": xy, "how": "hand", "seen": 0, "of": len(before_frames),
                       "sd": np.zeros(2), "worst": np.zeros(2), "why": h.get("why", "")})
    cue = next((b for b in before if b["ball"] == "cue"), None)
    if cue is None:
        raise SystemExit("no cue ball found at rest before the strike: give it by hand (see the docstring)")
    others = [b for b in before if b is not cue]
    log(f"shot {n}: {len(before)} balls before the strike ({sum(b['ball'] == 'red' for b in before)} reds), cue ball at ({cue['xy'][0]:.3f}, {cue['xy'][1]:.3f})")

    # the cue ball's track, at rest for a few frames either side
    f0, f1 = strike_f - 6, min(next_strike - 1, stop_f + 8)
    by_hand_hidden = {i for a, b in hand.get("hidden", []) for i in range(video.index(a), video.index(b) + 1)}
    raw = follow_cue(video, fnd, f0, f1, cue["px"], [b["px"] for b in others],
                     skip={i for a, b in cuts for i in range(max(a, f0), min(b, f1 + 1))} | by_hand_hidden)
    for h in hand.get("cue_path", []):
        fi = video.index(h["video_s"])
        for p in raw:
            if p["frame"] == fi:
                p.update(px=cam.ball_px(np.array(h["r"], float))[0], how="hand")
    seen_pts = [p for p in raw if p["px"] is not None and not any(a <= p["frame"] < b for a, b in cuts)]
    frames = np.array([p["frame"] for p in seen_pts])
    xy = cam.to_table(np.array([p["px"] for p in seen_pts]), R)
    how = [p["how"] for p in seen_pts]
    rest0 = xy[frames < strike_f]
    start = np.median(rest0, axis=0) if len(rest0) else cue["xy"]
    # when within the strike's frame the ball set off: by how far it got in that frame
    moving = np.nonzero((frames >= strike_f) & (np.hypot(*(xy - start).T) > 0.003))[0]
    frac = 0.5
    first_moving = int(frames[moving[0]]) if len(moving) else strike_f
    still = frames[(frames < first_moving) & (np.hypot(*(xy - start).T) <= 0.003)]
    # struck while the camera was elsewhere (or behind a body): its way to the first ball is not on film
    strike_seen = len(still) > 0 and first_moving - still.max() <= 6
    if len(moving) >= 3 and frames[moving[2]] - frames[moving[0]] == 2:
        d1, d2 = np.hypot(*(xy[moving[0]] - start)), np.hypot(*(xy[moving[1]] - xy[moving[0]]))
        # no further back than the last frame that shows it at rest
        frac = float(min(first_moving - still.max() if len(still) else 1.0, max(0.05, d1 / max(d2, 1e-9))))
    t0 = (first_moving - frac) / fps if strike_seen else strike_f / fps
    t = frames / fps - t0

    ball_list = [(b["ball"], b["xy"]) for b in others]
    hit = first_contact(t[frames >= strike_f - 1], xy[frames >= strike_f - 1], start, ball_list) if strike_seen else None
    events = []
    obj, first, met = None, None, None
    if hit:
        obj = first = others[hit["index"]]
        events.append({"kind": "ball", "t": hit["t"], "r": hit["r"], "with": first["ball"], "heading_in_deg": hit["heading_deg"],
                       "speed_in": hit["speed"], "ball_at": first["xy"]})
        met = {"t": hit["t"], "r": hit["r"], "heading_deg": hit["heading_deg"]}
    later = t > (hit["t"] if hit else -1.0)
    t_on, xy_on = (np.concatenate([[hit["t"]], t[later]]), np.vstack([hit["r"], xy[later]])) if hit else (t, xy)
    tail = read_events(t_on, xy_on, hit["r"] if hit else start, ball_list, hit["index"] if hit else None)
    events += tail
    ho = hand.get("object_ball", {})
    if hit and "near" in ho:
        obj = min(others, key=lambda b: np.hypot(*(b["xy"] - np.array(ho["near"], float))))
    elif hit and ho.get("ball", first["ball"]) != first["ball"]:
        obj = next((b for b in others if b["ball"] == ho["ball"]), first)
    if obj is not first:
        # the ball played is not the first one met (a kiss on the way, a plant): by hand
        e = next((e for e in tail if e["kind"] == "ball" and e["ball_at"] is obj["xy"]), None)
        met = {"t": e["t"], "r": e["r"], "heading_deg": e["heading_in_deg"]} if e else reaches(
            t_on, xy_on, obj["xy"], hit["t"], next(e["t"] for e in tail if e["kind"] == "stop"))
        if met and not e:
            events.append({"kind": "ball", "t": met["t"], "r": met["r"], "with": obj["ball"], "ball_at": obj["xy"], "heading_in_deg": met["heading_deg"],
                           "note": "no change of direction seen: where the track first comes to touch the object ball (given by hand), good to a frame"})

    # after the stop: what lies where
    # from the stop to the next strike: the referee and the player hide different balls at different times
    after_frames = shown(sorted(set(int(v) for v in np.linspace(stop_f + 2, max(stop_f + 3, next_strike - 2), 24))))
    after = rest_layout(video, fnd, after_frames) if len(after_frames) >= 4 else []
    moved, potted, unmatched = [], [], list(range(len(after)))

    def nearest(b):
        return min((k for k in unmatched if after[k]["ball"] == b["ball"]), key=lambda k: np.hypot(*(after[k]["xy"] - b["xy"])), default=None)

    for b in others:
        k = nearest(b)
        if b is not obj and k is not None and np.hypot(*(after[k]["xy"] - b["xy"])) < MOVED_M:
            unmatched.remove(k)
            b["after"] = after[k]["xy"]
    given = paired_by_hand(others, after, unmatched, hand.get("moved", []))
    unmatched = [k for k in unmatched if k not in given.values()]
    if obj is not None:
        k = nearest(obj)
        fewer = sum(b["ball"] == obj["ball"] for b in others) > sum(b["ball"] == obj["ball"] for b in after)
        # a potted colour may be back on its spot before the layout after the shot is read
        respotted = k is not None and obj["ball"] in SPOTS and np.hypot(*(after[k]["xy"] - SPOTS[obj["ball"]])) < 0.015
        if fewer or respotted or not after:
            potted.append(obj)
            if respotted:
                unmatched.remove(k)
    for i, b in enumerate(others):
        if "after" in b or any(b is p for p in potted):
            continue
        k = given[i] if i in given else nearest(b)
        if k is not None:
            if i not in given:
                unmatched.remove(k)
            b["after"] = after[k]["xy"]
            moved.append({"ball": b["ball"], "from": _r(b["xy"]), "to": _r(after[k]["xy"]), "by_m": round(float(np.hypot(*(after[k]["xy"] - b["xy"]))), 4)})
            if i in given:
                moved[-1]["how"] = "hand"
        else:
            potted.append(b)
    cue_after = next((after[k] for k in unmatched if after[k]["ball"] == "cue"), None)
    arrivals = [after[k] for k in unmatched if after[k]["ball"] != "cue"]

    # the object ball: where it went
    ob_json, pot_event, unfollowed = None, None, None
    if obj is not None:
        line, cut = None, None
        if met:
            line = obj["xy"] - met["r"]
            line /= np.hypot(*line)
            cut = abs((_deg(line) - met["heading_deg"] + 180.0) % 360.0 - 180.0)
        t_met = met["t"] if met else hit["t"]
        f_hit = int((t0 + t_met) * fps)
        run = follow_ball(video, fnd, strike_f - 2, f_hit, min(stop_f + 4, f_hit + int(2.5 * fps)), obj, before,
                          {p["frame"]: p["px"] for p in raw if p["px"] is not None})
        if run is None:
            run, lost = [], f"a {obj['ball']} ball's colour does not stand off the cloth's"
        else:
            lost = "no blob of its colour was found leaving its place"
        run_xy = cam.to_table(np.array([p["px"] for p in run]), R) if run else np.zeros((0, 2))
        keep = straight_run(run_xy, obj["xy"])
        run, run_xy = run[:keep], run_xy[:keep]
        own, speed, seen_to = None, None, None
        if len(run) >= 2 and np.hypot(*(run_xy[-1] - obj["xy"])) > 0.08:
            own = (run_xy[-1] - obj["xy"]) / np.hypot(*(run_xy[-1] - obj["xy"]))
            steps = [np.hypot(*(run_xy[k + 1] - run_xy[k])) * fps / (run[k + 1]["frame"] - run[k]["frame"]) for k in range(min(3, len(run) - 1))]
            speed = float(np.median(steps))
            seen_to = run_xy[-1]
        is_potted = any(obj is p for p in potted)
        if own is not None and is_potted:
            # an arm, a shadow or the cue ball can pass for a ball: what left a potted ball's place
            # is that ball only if it made for a pocket fast enough to get there
            away = np.asarray(POCKETS[ho.get("pocket") or _pocket_for(obj["xy"], own)[0]]) - obj["xy"]
            wide = math.degrees(math.acos(max(-1.0, min(1.0, float(away @ own) / np.hypot(*away)))))
            if wide > 8.0 or speed ** 2 / (2.0 * ROLLING_SLOWS) < np.hypot(*away):
                lost = (f"what left its place, at {_deg(own):.1f} degrees and {speed:.2f} m/s, was not on its way into "
                        + ("the pocket given" if "pocket" in ho else "a pocket") + ", so is not taken for the ball")
                own, speed, seen_to = None, None, None
        aimed = line if own is None else own
        pocket, off = _pocket_for(obj["xy"], aimed) if aimed is not None else (None, None)
        by_hand = "pocket" in ho
        pocket = ho.get("pocket", pocket)
        ob_json = {"ball": obj["ball"], "r": _r(obj["xy"]), "cue_ball_at_contact": _r(met["r"]) if met else None,
                   "cut_deg": None if cut is None else round(cut, 1),
                   "aim_heading_deg": round(hit["heading_deg"], 2), "potted": bool(is_potted),
                   "pocket": _r(POCKETS[pocket]) if pocket else None, "pocket_name": pocket + " seen from baulk" if pocket else None,
                   "heading_out_deg": None if own is None else round(_deg(own), 1),
                   "line_of_centres_deg": None if line is None else round(_deg(line), 1),
                   "object_ball_speed": None if speed is None else round(speed, 2),
                   "note": ("" if obj is first else
                            f"The object ball is given by hand (hand.object_ball); the cue ball met the {first['ball']} at "
                            f"({first['xy'][0]:.4f}, {first['xy'][1]:.4f}) first, and aim_heading_deg is its heading off the cue. "
                            + ("" if met else "Its track does not come to touch the object ball, so where the two met is not known. "))
                           + ("The pocket is given by hand; " if by_hand else "The pocket is not known; " if pocket is None else
                              f"The pocket is the one its line points at ({off:.1f} degrees off the pocket's middle); ")
                           + ("heading_out_deg is from the ball's own blurred track over %d frames, to (%.2f, %.2f)" % (len(run), seen_to[0], seen_to[1])
                              if own is not None else f"the ball itself was not followed ({lost}), so heading_out_deg is null and its line is the line of centres")
                           + "; line_of_centres_deg is from the cue ball's place at contact, good to a few degrees when that is a streak."}
        if own is None and not by_hand:
            unfollowed = (f"the {obj['ball']} was not followed after the contact ({lost}): heading_out_deg, its speed and the pot's time "
                          "are null, and its pocket " + (f"({pocket}) is only where the line of centres points" if pocket else "is not known")
                          + "; check it against the film and give hand.object_ball.pocket (which also answers this warning)")
        if is_potted and pocket:
            dist = np.hypot(*(np.asarray(POCKETS[pocket]) - obj["xy"]))
            if seen_to is not None and np.hypot(*(seen_to - np.asarray(POCKETS[pocket]))) < 0.11:
                t_pot, why = run[-1]["frame"] / fps - t0, "the last frame that shows the ball, at the pocket"
            elif speed:
                t_pot, why = t_met + dist / speed, "from the ball's first speed over the distance to the pocket: early, since it slows"
            else:
                t_pot, why = None, "not timed"
            pot_event = {"kind": "pot", "t": None if t_pot is None else round(float(t_pot), 2), "r": _r(POCKETS[pocket]),
                         "with": pocket + " seen from baulk", "ball": obj["ball"], "note": why}

    if obj is None:
        # the strike was not seen from above: the object ball is the one gone afterwards, or given by hand
        if "near" in ho:
            gone = min(others, key=lambda b: np.hypot(*(b["xy"] - np.array(ho["near"], float))))
        elif "ball" in ho:
            gone = next((b for b in others if b["ball"] == ho["ball"]), None)
        else:
            gone = potted[0] if len(potted) == 1 else None
        if gone is not None:
            pocket = ho.get("pocket")
            ob_json = {"ball": gone["ball"], "r": _r(gone["xy"]), "potted": True,
                       "pocket": _r(POCKETS[pocket]) if pocket else None,
                       "pocket_name": pocket + " seen from baulk" if pocket else None,
                       "note": "The cue ball's way to it was not seen from above: the object ball is "
                               + ("the one given by hand" if ho.get("near") or ho.get("ball") else "the one ball gone from the table afterwards")
                               + (", its pocket given by hand." if pocket else "; its pocket is not known.")}
            if pocket:
                events.insert(0, {"kind": "pot", "t": None, "r": POCKETS[pocket], "with": pocket + " seen from baulk",
                                  "ball": gone["ball"], "note": "not seen from above"})

    not_met = [np.array(h["near"], float) for h in hand.get("not_met", [])]

    def by_hand_not_met(place):
        return any(np.hypot(*(np.asarray(place, float) - q)) < 0.03 for q in not_met)

    for e in events[1 if hit else 0:]:
        if e["kind"] == "ball" and by_hand_not_met(e["ball_at"]):
            e.update(kind="bend", note=f"a {e.pop('with')} lay within reach of this turn; by hand (hand.not_met), the cue ball did not meet it")
            del e["ball_at"]
    met_hand = []
    for h in hand.get("met", []):
        b = min(others, key=lambda b: np.hypot(*(b["xy"] - np.array(h["near"], float))))
        met_hand.append({"ball": b["ball"], "at": b["xy"], "t": h["video_s"] - t0})
    met_by_hand(events, met_hand, t, xy, 1 if hit else 0, 1.5 / fps)
    # a ball that moved and that the cue ball passed touching was met, though the track shows no turn
    t_stop = next(e["t"] for e in events if e["kind"] == "stop")
    ycc_rest = fnd.ycc(video.frame(before_frames[-1]))
    for mv in moved:
        if any(e["kind"] == "ball" and np.hypot(*(np.asarray(e.get("ball_at", [9, 9])) - mv["from"])) < 0.003 for e in events):
            continue
        if by_hand_not_met(mv["from"]):
            mv["note"] = "by hand (hand.not_met): not met by the cue ball, moved by another ball"
            continue
        near = passed_by(t, xy, np.array(mv["from"]), hit["t"] if hit else 0.0, t_stop)
        # the frame before the two would meet: was the ball still there?
        f_near = int((t0 + near["t"]) * fps) - 1 if near else None
        if near and near["touching"] and shown([f_near]) and lies_there(
                fnd, ycc_rest, fnd.ycc(video.frame(f_near)), next(b for b in others if _r(b["xy"]) == mv["from"])) is False:
            mv["note"] = (f"the cue ball passed touching where it lay ({near['t']:.2f} s after the strike), but the frame before shows "
                          "no ball of its colour there: moved by another ball first")
        elif near and near["touching"]:
            events.append({"kind": "ball", "t": near["t"], "r": near["r"], "with": mv["ball"], "ball_at": np.array(mv["from"]),
                           "note": f"no change of direction seen: taken from the ball having moved and the cue ball passing {1000 * near['gap']:+.0f} mm "
                                   "from touching where it lay. If another ball had moved it first, drop this with hand.not_met"})
        elif near:
            mv["note"] = ("the cue ball later went through where it lay, so it had gone by then: moved by another ball" if near["gap"] < 0
                          else "not on the cue ball's path: moved by another ball")
        else:
            mv["note"] = "not on the cue ball's path: moved by another ball"
    # nothing happens to a cue ball that has stopped
    events = [e for e in events if e["kind"] == "stop" or e["t"] is None or e["t"] <= t_stop]
    events.sort(key=lambda e: -1.0 if e["t"] is None else e["t"] + (1e-6 if e["kind"] == "stop" else 0.0))
    if pot_event:
        # in its place by time, but never after the stop, which ends the list: a ball may drop after the cue ball lies still
        at = len([e for e in events if pot_event["t"] is not None and e["t"] is not None and e["t"] < pot_event["t"]])
        events.insert(min(max(1, at), len(events) - 1), pot_event)
        if pot_event["t"] is not None and pot_event["t"] > t_stop:
            pot_event["note"] += "; after the cue ball stopped"

    # numbers out
    out_events, checks = [], []
    for e in events:
        o = {"kind": e["kind"], "t": None if e["t"] is None else round(float(e["t"]), 3), "r": _r(e["r"])}
        for key in ("with", "ball"):
            if key in e:
                o[key] = e[key]
        if e["kind"] == "ball" and "ball_at" in e:
            o["ball_at"] = _r(e["ball_at"])
        for key in ("heading_in_deg", "heading_out_deg"):
            if e.get(key) is not None:
                o[key] = round(float(e[key]), 1)
        for key in ("speed_in", "speed_out"):
            if e.get(key) is not None:
                o[key] = round(float(e[key]), 2)
        if e["kind"] == "cushion":
            o["note"] = (f"The cue ball's centre at the turn maps {abs(e['off_m']) * 1000:.0f} mm "
                         f"{'past' if e['off_m'] > 0 else 'short of'} one ball radius off the nose"
                         + ("" if e["straight"] else "; in a pocket's jaws, where the nose is not straight"))
            if e["straight"]:
                checks.append({"with": e["with"], "t": round(float(e["t"]), 2), "measured": round(e["measured"], 4),
                               "expected": round(e["expected"], 4), "off_m": round(e["off_m"], 4)})
        if e.get("note"):
            o["note"] = e["note"]
        out_events.append(o)

    path, streaks = [], []
    for k in range(len(t)):
        if frames[k] < strike_f - 1:
            continue
        p = {"t": round(float(max(t[k], 0.0) if frames[k] >= first_moving else 0.0), 3), "r": _r(xy[k])}
        if how[k] != "outline":
            p["how"] = how[k]
            if how[k] == "streak":
                streaks.append(p["t"])
        path.append(p)
    hidden = [p["frame"] for p in raw if p["px"] is None and first_moving < p["frame"] <= stop_f]
    in_cut = [f for f in hidden if any(a <= f < b for a, b in cuts)]
    path_note = ("t = 0 is the strike, placed within its frame by how far the ball got in it (0.02 s). " if strike_seen else
                 "The strike was not seen from above: t = 0 is the time given by hand (video_times), and the first point is where the cue ball "
                 "is first seen on its way. " if "strike_s" in hand else
                 "The strike was not seen: t = 0 is the earliest it can have been (video_times), and the first point after the one at rest is "
                 "where the cue ball is first seen on its way. ")
    path_note += (f"The points from t {min(streaks):.2f} to {max(streaks):.2f} marked `streak` are a blurred ball: the lit streak's centre, "
                  "moved by as much as the lit centre of the ball at rest stands off its outline's centre (1 to 2 cm along the path). "
                  if streaks else "")
    path_note += "Every other point is the centre of the ball's fitted outline."
    if hidden:
        said = len([f for f in hidden if f in by_hand_hidden])
        path_note += (f" Not seen in {len(hidden)} frames ({len(in_cut)} of them in a cutaway"
                      + (f", {said} given by hand: hand.hidden" if said else "") + "): no point is given there.")

    after_c = None
    if hit:
        # not the frame the two met in (its streak is part before, part after), nor past the next ball or cushion
        then = min([e["t"] for e in events if e["t"] is not None and e["t"] > hit["t"] and e["kind"] in ("ball", "cushion")], default=1e9)
        w = (t > hit["t"] + 0.5 / fps) & (t <= hit["t"] + 0.125) & (t < then)
        if w.sum() >= 2:
            pts = np.vstack([hit["r"], xy[w]])
            d = pts[-1] - pts[0]
            after_c = {"speed": round(float(np.sum(np.hypot(*np.diff(pts, axis=0).T)) / (t[w][-1] - hit["t"])), 2),
                       "heading_deg": round(_deg(d), 1), "over_s": round(float(t[w][-1] - hit["t"]), 3),
                       "note": "from the place of contact to the last point within 0.12 s of it"}

    rest_xy = xy[(frames < strike_f)]
    stop_ev = next(e for e in events if e["kind"] == "stop")
    rest_end = xy[t >= stop_ev["t"]]

    def spread(a):
        return {"frames": int(len(a)), "sd_m": _r(a.std(axis=0), 5), "worst_m": _r(np.abs(a - np.median(a, axis=0)).max(axis=0), 5)} if len(a) >= 3 else None

    seen_all = [b for b in before if b["how"] == "outline" and b["seen"] >= 5]
    balls_json = [{"ball": "cue", "r": _r(start)}]
    for b in sorted(others, key=lambda b: (-VALUE.get(b["ball"], 0) if b["ball"] != "red" else 1, b["xy"][0], b["xy"][1])):
        o = {"ball": b["ball"], "r": _r(b["xy"])}
        if b["how"] != "outline":
            o["how"] = b["how"]
        if b.get("why"):
            o["why"] = b["why"]
        balls_json.append(o)
    on_spot = [f"{b['ball']} {1000 * np.hypot(*(b['xy'] - SPOTS[b['ball']])):.0f} mm" for b in others
               if b["ball"] in SPOTS and np.hypot(*(b["xy"] - SPOTS[b["ball"]])) < 0.012]
    counts = {c: sum(b["ball"] == c for b in others) for c in VALUE}
    balls_note = (f"Found in {len(before_frames)} frames between {video.time(before_frames[0])} and {video.time(before_frames[-1])} s; "
                  f"{counts['red']} reds. " + ("Within 12 mm of their spots: " + ", ".join(on_spot) + ". " if on_spot else "")
                  + (f"{sum(b['how'] == 'glint' for b in others)} balls marked `glint` have their outlines hidden by other balls and are placed "
                     f"by the lamp's reflection on them (about 3 mm). " if any(b["how"] == "glint" for b in others) else "")
                  + ("Balls marked `hand` were measured by hand. " if any(b["how"] == "hand" for b in others) else ""))
    doubles = [c for c in VALUE if c != "red" and counts[c] > 1]
    missing = [c for c in VALUE if c != "red" and counts[c] == 0]

    cutting = [c for c in index["cutaways"] if c["from_s"] < entry["stop_s"] and c["to_s"] > entry["strike_s"]]
    out = {
        "n": n, "player": index.get("player", ""), "opponent": index.get("opponent", ""), "event": index.get("event", ""),
        "ball": entry["ball"], "seen": entry["seen"], "named": None,
        "video_times": {"strike": round(t0, 3), "strike_frame": round(math.ceil(t0 * fps - 1e-6) / fps, 2), "stop": round(t0 + stop_ev["t"], 2),
                        "all_at_rest": hand.get("all_at_rest_s", entry["stop_s"]), "framing": fr["id"],
                        "cutaways": [[c["from_s"], c["to_s"]] for c in cutting],
                        "note": "Seconds into broadcast.mp4, 25 frames a second. "
                                + strike_note(strike_seen, "strike_s" in hand, video.time(first_moving))},
        "balls": balls_json, "balls_note": balls_note.strip(),
        "object_ball": ob_json,
        "cue_path": path, "cue_path_note": path_note,
        "events": out_events,
        "cue_speed_before": None if not hit or hit["speed"] is None else {
            "speed": round(hit["speed"], 2), "err": round(hit["err"], 2), "off_the_cue": round(hit["first_speed"], 2),
            "frames": hit["frames_before"],
            "note": "speed: over the last frames before the first ball; off_the_cue: over the first frames after the strike"},
        "after_contact": after_c,
        "moved": moved,
        "measuring_error_m": 0.01,
        "calibration": {
            "reference": "the framing's camera in index.json: the four cushion noses, the baulk line, the D and the colours on their spots, from the median of frames across the framing",
            "model": "pinhole camera with one radial term; balls at 26.25 mm, cushion noses at 37 mm, the side cushions' dark lines at 18.5 mm, the baulk line and the D on the bed",
            "lines_rms_m": {k: v["rms_m"] for k, v in fr["fit"]["lines"].items()},
            "spot_residuals_m": {k: v["off_m"] for k, v in fr["fit"]["on_spots"].items()},
            "cushion_contact_check": checks,
            "at_rest": {"cue_ball_before": spread(rest_xy), "cue_ball_after": spread(rest_end),
                        "other_balls_sd_m": _r(np.median([b["sd"] for b in seen_all], axis=0), 5) if seen_all else None,
                        "other_balls_worst_m": _r(np.max([b["worst"] for b in seen_all], axis=0), 5) if seen_all else None,
                        "note": "How far a ball at rest wanders from frame to frame, along the table and across it: the cue ball over the frames "
                                "before the strike and after the stop, the other balls over the layout's frames (outline fits only)."},
        },
        "confidence": hand.get("confidence") or {"sure": "", "rough": "", "note": "not yet looked at: check the overlay pictures and write this by hand"},
    }
    if any(e["kind"] == "ball" for e in out_events[1:]):
        met = [e for e in out_events[1:] if e["kind"] == "ball"]
        out["cannon"] = {"reaches": "; ".join(f"{e['with']} at ({e['ball_at'][0]}, {e['ball_at'][1]}), {e['t']} s after the strike" for e in met),
                         "cue_ball_finish": _r(stop_ev["r"]), "moved": [m for m in moved if "note" not in m]}
    if potted and obj is not None and obj["ball"] != "red":
        nxt = rest_layout(video, fnd, shown(np.linspace(max(stop_f + 2, next_strike - int(2 * fps)), next_strike - 2, 10)))
        back = next((b for b in nxt if b["ball"] == obj["ball"]), None)
        if back is not None:
            out["next_start"] = {"balls": [{"ball": b["ball"], "r": _r(b["xy"])} for b in nxt],
                                 "note": f"The {obj['ball']} put back by the referee at ({back['xy'][0]:.4f}, {back['xy'][1]:.4f}), "
                                         f"{1000 * np.hypot(*(back['xy'] - SPOTS[obj['ball']])):.0f} mm from its spot; as found in the two seconds before the next strike."}
    warn = []
    if doubles:
        warn.append(f"two of: {', '.join(doubles)} (one is not a ball: remove it with hand.drop)")
    if missing:
        warn.append(f"not found before the strike: {', '.join(missing)}")
    if hit is None:
        names = ", ".join(POCKETS)
        if ob_json is None:
            warn.append("the cue ball's way to its first ball was not seen and no one ball is gone afterwards: give "
                        f"hand.object_ball {{\"ball\" or \"near\", \"pocket\"}} (pockets: {names})")
        elif ob_json["pocket"] is None:
            warn.append(f"the {ob_json['ball']} at ({ob_json['r'][0]}, {ob_json['r'][1]}) is gone but its pocket was not seen: "
                        f"give hand.object_ball.pocket, one of: {names}")
    elif not ob_json["potted"]:
        warn.append(f"the {obj['ball']} " + ("it met first" if obj is first else "given by hand as the object ball") + " is still on the table afterwards")
    if hit is not None and met is None:
        warn.append(f"the cue ball's track does not come to touch the {obj['ball']} given by hand as the object ball at "
                    f"({obj['xy'][0]:.4f}, {obj['xy'][1]:.4f}): where they met, the cut and the line of centres are null")
    if len(potted) > 1:
        warn.append(f"{len(potted)} balls gone after the shot: " + ", ".join(f"{b['ball']} at ({b['xy'][0]:.3f}, {b['xy'][1]:.3f})" for b in potted))
    if arrivals:
        warn.append("balls after the shot that match none before: " + ", ".join(f"{b['ball']} at ({b['xy'][0]:.3f}, {b['xy'][1]:.3f})" for b in arrivals))
    if unfollowed:
        warn.append(unfollowed)
    if hidden:
        gaps = runs(np.isin(np.arange(strike_f, stop_f + 1), hidden))
        warn.append(f"cue ball not seen in {len(hidden)} frames of the run: " + ", ".join(
            f"{video.time(strike_f + a)}" + (f" to {video.time(strike_f + b - 1)}" if b - a > 1 else "") for a, b in gaps) + " s")
    if cue_after is None and after:
        warn.append("cue ball not found at rest after the stop")
    if any(abs(c["off_m"]) > 0.01 for c in checks):
        warn.append("a cushion touch maps more than 1 cm off one radius from the nose")
    if warn:
        out["warnings"] = warn
    if hand:
        out["hand"] = hand
    if pictures:
        draw_shot(video, cam, fnd, pictures, n, strike_f, stop_f, next_strike, before, after, seen_pts, xy, out, cuts)
    return out


PAINT = {"cue": (255, 255, 255), "red": (60, 60, 255), "yellow": (0, 255, 255), "green": (0, 200, 0), "brown": (40, 110, 200),
         "blue": (255, 120, 0), "pink": (200, 160, 255), "black": (40, 40, 40)}


def draw_table(img, cam, shift=3):
    k = 1 << shift

    def poly(w, colour, closed=False):
        cv2.polylines(img, [np.round(cam.project(np.asarray(w, float)) * k).astype(np.int32)], closed, colour, 1, cv2.LINE_AA, shift)

    for h, colour in ((NOSE_H, (255, 255, 0)), (R, (0, 165, 255))):
        inset = 0.0 if h == NOSE_H else R
        xs, ys = np.linspace(-HALF_L + inset, HALF_L - inset, 40), np.linspace(-HALF_W + inset, HALF_W - inset, 20)
        ring = np.vstack([np.column_stack([xs, np.full(40, -HALF_W + inset)]), np.column_stack([np.full(20, HALF_L - inset), ys]),
                          np.column_stack([xs[::-1], np.full(40, HALF_W - inset)]), np.column_stack([np.full(20, -HALF_L + inset), ys[::-1]])])
        poly(np.column_stack([ring, np.full(len(ring), h)]), colour, True)
    poly([[BAULK_X, -HALF_W, 0], [BAULK_X, HALF_W, 0]], (255, 0, 255))
    a = np.radians(np.arange(90, 271, 3))
    poly(np.column_stack([BAULK_X + D_RADIUS * np.cos(a), D_RADIUS * np.sin(a), np.zeros(len(a))]), (255, 0, 255))
    for s in SPOTS.values():
        p = cam.ball_px(np.array(s))[0]
        cv2.drawMarker(img, (int(round(p[0])), int(round(p[1]))), (255, 0, 255), cv2.MARKER_TILTED_CROSS, 7, 1, cv2.LINE_AA)


def draw_ball(img, cam, xy, colour, label=None, shift=3):
    k = 1 << shift
    c, m = cam.ball_axes(xy)
    th = np.radians(np.arange(0, 361, 10))
    ring = c + (m @ np.vstack([np.cos(th), np.sin(th)])).T
    cv2.polylines(img, [np.round(ring * k).astype(np.int32)], True, colour, 1, cv2.LINE_AA, shift)
    cv2.circle(img, (int(round(c[0] * k)), int(round(c[1] * k))), k, colour, -1, cv2.LINE_AA, shift)
    if label:
        cv2.putText(img, label, (int(c[0] + abs(m[0, 0]) + 2), int(c[1] - 2)), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (255, 255, 255), 1, cv2.LINE_AA)


def _crop(img, box, zoom):
    x0, y0, x1, y1 = (int(v) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(img.shape[1], x1), min(img.shape[0], y1)
    part = img[y0:y1, x0:x1]
    return cv2.resize(part, None, fx=zoom, fy=zoom, interpolation=cv2.INTER_CUBIC) if zoom != 1 else part


def draw_shot(video, cam, fnd, folder, n, strike_f, stop_f, next_strike, before, after, seen_pts, xy, out, cuts):
    """Overlay pictures for checking a shot by eye: the table's lines as the camera places them
    (cyan the noses, orange where a touching ball's centre must be, magenta the baulk line, the D
    and the spots), each measured ball's outline and centre, the cue ball's track and its events.
    They are drawn on frames of the film: never commit them."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*.png"):
        old.unlink()
    table = cam.project(np.array([[-HALF_L, -HALF_W, 0], [-HALF_L, HALF_W, 0], [HALF_L, HALF_W, 0], [HALF_L, -HALF_W, 0]], float))
    box = (table[:, 0].min() - 70, table[:, 1].min() - 40, table[:, 0].max() + 70, table[:, 1].max() + 30)

    def lay(frame_i, balls, name, title):
        img = video.frame(int(frame_i)).copy()
        draw_table(img, cam)
        for b in balls:
            draw_ball(img, cam, b["xy"], (0, 255, 255) if b["how"] == "outline" else (0, 140, 255), b["ball"][:2] + ("" if b["how"] == "outline" else "*"))
        cv2.putText(img, title, (int(box[0]) + 80, int(box[1]) + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.imwrite(str(folder / f"{name}.png"), _crop(img, box, 1))
        reds = np.array([cam.ball_px(b["xy"])[0] for b in balls if b["ball"] in ("red", "pink", "black")])
        if len(reds):
            pb = (reds[:, 0].min() - 40, reds[:, 1].min() - 40, reds[:, 0].max() + 40, reds[:, 1].max() + 40)
            zoom = int(max(1, min(4, 1500 // max(pb[2] - pb[0], pb[3] - pb[1]))))
            cv2.imwrite(str(folder / f"{name}_reds.png"), _crop(img, pb, zoom))

    lay(strike_f - 2, before, "1_before", f"shot {n}: before the strike (frame {strike_f - 2}); * = by the lamp's reflection or by hand")
    if after:
        at = min(next_strike - 2, stop_f + 30)
        while any(a <= at < b for a, b in cuts) and at < next_strike - 2:
            at += 1
        lay(at, after, "3_after", f"shot {n}: after the stop (frame {at})")
    img = video.frame(int(stop_f)).copy()
    draw_table(img, cam)
    px = np.array([p["px"] for p in seen_pts])
    for a, b, p in zip(px[:-1], px[1:], seen_pts[1:]):
        cv2.line(img, (int(round(a[0] * 8)), int(round(a[1] * 8))), (int(round(b[0] * 8)), int(round(b[1] * 8))),
                 (0, 255, 255) if p["how"] == "outline" else (0, 140, 255), 1, cv2.LINE_AA, 3)
    for p in seen_pts:
        cv2.circle(img, (int(round(p["px"][0] * 8)), int(round(p["px"][1] * 8))), 12, (0, 255, 255) if p["how"] == "outline" else (0, 140, 255), -1, cv2.LINE_AA, 3)
    marks = {"ball": (0, 0, 255), "cushion": (255, 255, 0), "stop": (255, 255, 255), "bend": (160, 160, 160), "pot": (0, 255, 0)}
    for k, e in enumerate(out["events"]):
        p = cam.ball_px(np.array(e["r"]))[0]
        cv2.drawMarker(img, (int(round(p[0])), int(round(p[1]))), marks[e["kind"]], cv2.MARKER_CROSS, 15, 1, cv2.LINE_AA)
        cv2.putText(img, f"{k}:{e['kind']}" + (f" {e['with']}" if e.get("with") and e["kind"] != "pot" else ""), (int(p[0]) + 8, int(p[1]) - 6),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1, cv2.LINE_AA)
    ob = out.get("object_ball")
    if ob and ob.get("pocket"):
        a, b = cam.ball_px(np.array(ob["r"]))[0], cam.ball_px(np.array(ob["pocket"]))[0]
        cv2.line(img, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (0, 255, 0), 1, cv2.LINE_AA)
    cv2.putText(img, f"shot {n}: the cue ball's track (yellow outline fits, orange streaks) on the frame at the stop",
                (int(box[0]) + 80, int(box[1]) + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.imwrite(str(folder / "2_track.png"), _crop(img, box, 1))
    # each cushion and ball event close up, on the frame nearest to it
    shown_events = [e for e in out["events"] if e["kind"] in ("cushion", "ball")][:8]
    t0_frame = out["video_times"]["strike"] * video.fps
    for k, e in enumerate(shown_events):
        fi = int(round(t0_frame + e["t"] * video.fps))
        if any(a <= fi < b for a, b in cuts):
            continue
        img = video.frame(fi).copy()
        draw_table(img, cam)
        for p in seen_pts:
            if abs(p["frame"] - fi) <= 6:
                colour = (0, 255, 255) if p["how"] == "outline" else (0, 140, 255)
                cv2.circle(img, (int(round(p["px"][0] * 8)), int(round(p["px"][1] * 8))), 6, colour, -1, cv2.LINE_AA, 3)
                if p["frame"] == fi:
                    draw_ball(img, cam, cam.to_table([p["px"]], R)[0], colour)
        p = cam.ball_px(np.array(e["r"]))[0]
        cv2.drawMarker(img, (int(round(p[0])), int(round(p[1]))), marks[e["kind"]], cv2.MARKER_CROSS, 9, 1, cv2.LINE_AA)
        crop = _crop(img, (p[0] - 110, p[1] - 80, p[0] + 110, p[1] + 80), 5)
        cv2.putText(crop, f"event {out['events'].index(e)}: {e['kind']} {e.get('with', '')} t={e['t']} frame {fi}", (8, 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.imwrite(str(folder / f"4_event_{out['events'].index(e)}_{e['kind']}.png"), crop)


def _setup(args):
    video = Video(args.video)
    index = json.loads(Path(args.index).read_text(encoding="utf-8"))
    return video, index


def framing_bare(video, index, fr, log):
    """A framing's bare table: `index` leaves it in build/film-track; a checkout that has only
    index.json makes it again from the framing's frames and the camera written there."""
    path = SCRATCH / f"bare_{Path(video.path).stem}_{fr['id']}.png"
    if path.exists():
        return cv2.imread(str(path))
    cuts = [(video.index(c["from_s"]), video.index(c["to_s"])) for c in index["cutaways"]]
    frames = [i for i in range(video.index(fr["from_s"]), min(video.n, video.index(fr["to_s"])))
              if not any(a - 2 <= i < b + 2 for a, b in cuts)]
    frames = frames[::max(1, len(frames) // 110)]
    log(f"reading {len(frames)} frames for the bare table (once: it is kept in {path.parent})")
    _, bare = bare_table(read_frames(video, frames), Camera.from_json(fr["pinhole"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), bare)
    return bare


def _finder_at(video, index, t):
    fr = next((f for f in index["framings"] if f["from_s"] <= t <= f["to_s"]), index["framings"][0])
    cam = Camera.from_json(fr["pinhole"])
    return cam, Finder(cam, framing_bare(video, index, fr, print), fr["glint"])


def cmd_track(args, log):
    video, index = _setup(args)
    out_dir = Path(args.out) if args.out else Path(args.index).parent
    path = out_dir / f"shot_{args.shot:02d}.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    pictures = Path(args.pictures) if args.pictures else SCRATCH / f"shot_{args.shot:02d}"
    out = measure_shot(video, index, args.shot, log, pictures, old.get("hand"))
    named = Path(args.index).parent / "named.json"
    if named.exists():
        out["named"] = next((s for s in json.loads(named.read_text(encoding="utf-8"))["shots"] if s["n"] == args.shot), None)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    log(f"wrote {path}; pictures in {pictures}")
    for e in out["events"]:
        log(f"  {e['kind']:8s} t={e['t']} r={e['r']} {e.get('with', '')} {e.get('note', '')}")
    for c in out["calibration"]["cushion_contact_check"]:
        log(f"  cushion check: {c['with']} off {1000 * c['off_m']:+.1f} mm")
    for w in out.get("warnings", []):
        log(f"  WARNING: {w}")


def cmd_look(args, log):
    video, index = _setup(args)
    cam, fnd = _finder_at(video, index, args.t)
    img = video.frame(video.index(args.t)).copy()
    box = [int(v) for v in args.box.split(",")] if args.box else [0, 0, img.shape[1], img.shape[0]]
    draw_table(img, cam)
    if args.balls:
        for b in fnd.find(video.frame(video.index(args.t))):
            draw_ball(img, cam, b["xy"], (0, 255, 255) if b["how"] == "outline" else (0, 140, 255), b["ball"][:2])
            log(f"{b['ball']:7s} {b['how']:8s} px ({b['px'][0]:.1f}, {b['px'][1]:.1f}) table ({b['xy'][0]:.4f}, {b['xy'][1]:.4f})")
    crop = _crop(img, box, args.zoom)
    step = 10 if args.zoom >= 4 else 50
    for x in range(box[0] - box[0] % step + step, box[2], step):
        cv2.putText(crop, str(x), ((x - box[0]) * args.zoom, 10), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
        cv2.line(crop, ((x - box[0]) * args.zoom, 12), ((x - box[0]) * args.zoom, 18), (255, 255, 255), 1)
    for y in range(box[1] - box[1] % step + step, box[3], step):
        cv2.putText(crop, str(y), (0, (y - box[1]) * args.zoom + 3), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (255, 255, 255), 1)
        cv2.line(crop, (26, (y - box[1]) * args.zoom), (32, (y - box[1]) * args.zoom), (255, 255, 255), 1)
    out = Path(args.out) if args.out else SCRATCH / f"look_{args.t:.2f}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), crop)
    log(f"wrote {out}")


def cmd_sheet(args, log):
    """Frames side by side, each with its time: what happened between two moments, at a glance."""
    video = Video(args.video)
    box = [int(v) for v in args.box.split(",")] if args.box else [0, 0, video.size[0], video.size[1]]
    first, last = video.index(args.t), video.index(args.to)
    step = max(1, int(round(args.step * video.fps)))
    tiles = []
    for i in range(first, last + 1, step):
        f = video.frame(i)
        if f is None:
            break
        tile = cv2.resize(f[box[1]:box[3], box[0]:box[2]], None, fx=args.scale, fy=args.scale, interpolation=cv2.INTER_AREA)
        cv2.putText(tile, f"{video.time(i):.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 3)
        cv2.putText(tile, f"{video.time(i):.2f}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        tiles.append(tile)
    rows = [np.hstack(tiles[k:k + args.across] + [np.zeros_like(tiles[0])] * (args.across - len(tiles[k:k + args.across])))
            for k in range(0, len(tiles), args.across)]
    out = Path(args.out) if args.out else SCRATCH / f"sheet_{args.t:.2f}_{args.to:.2f}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack(rows))
    log(f"wrote {out}: {len(tiles)} frames")


def cmd_point(args, log):
    video, index = _setup(args)
    cam, _ = _finder_at(video, index, args.t)
    px = [float(v) for v in args.px.split(",")]
    xy = cam.to_table([px], R)[0]
    log(f"a ball centred at pixel ({px[0]:.1f}, {px[1]:.1f}) is at ({xy[0]:.4f}, {xy[1]:.4f}) on the table")


def cmd_fit(args, log):
    video, index = _setup(args)
    cam, fnd = _finder_at(video, index, args.t)
    px = [float(v) for v in args.px.split(",")]
    f = fnd.outline(fnd.ycc(video.frame(video.index(args.t))), px)
    if f is None:
        log("no ball's outline found there")
        return
    xy = cam.to_table([f["px"]], R)[0]
    log(f"{name_colour(f['colour'])}: centre pixel ({f['px'][0]:.2f}, {f['px'][1]:.2f}), table ({xy[0]:.4f}, {xy[1]:.4f}); "
        f"{f['rays']} rays over {f['span']:.0f} degrees agree to {f['rms']:.3f} of a radius, outline {f['scale']:.2f} of the camera's")


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("index", help="framings, cutaways and the shots' strike and stop times")
    p.add_argument("video")
    p.add_argument("--out", default=None, help="index.json (default: beside the film's measurements)")
    p.add_argument("--spots", default="yellow,green,brown,blue,black",
                   help="the colours that stand on their spots for most of the film")
    p = sub.add_parser("sheet", help="frames between two moments, side by side")
    p.add_argument("video")
    p.add_argument("--t", type=float, required=True, help="from, seconds into the video")
    p.add_argument("--to", type=float, required=True)
    p.add_argument("--step", type=float, default=0.2, help="seconds between frames")
    p.add_argument("--box", default=None, help="x0,y0,x1,y1 in pixels (default: the whole picture)")
    p.add_argument("--scale", type=float, default=0.25)
    p.add_argument("--across", type=int, default=4)
    p.add_argument("--out", default=None)
    for name in ("track", "look", "point", "fit"):
        p = sub.add_parser(name)
        p.add_argument("video")
        p.add_argument("--index", default=None, help="index.json (default: beside the film's measurements)")
        if name == "track":
            p.add_argument("--shot", type=int, required=True)
            p.add_argument("--out", default=None, help="folder for shot_<nn>.json (default: the index's folder)")
            p.add_argument("--pictures", default=None, help="folder for the overlay pictures (default: build/film-track/shot_<nn>)")
        else:
            p.add_argument("--t", type=float, required=True, help="seconds into the video")
        if name == "look":
            p.add_argument("--box", default=None, help="x0,y0,x1,y1 in pixels (default: the whole picture)")
            p.add_argument("--zoom", type=int, default=1)
            p.add_argument("--balls", action="store_true", help="draw every ball the finder sees")
            p.add_argument("--out", default=None)
        if name in ("point", "fit"):
            p.add_argument("--px", required=True, help="x,y in pixels")
    args = ap.parse_args(argv)
    film = Path(args.video).resolve().parent.name
    default_dir = REPO / "docs/calibration/films" / film
    if args.cmd == "index":
        args.out = args.out or str(default_dir / "index.json")
        return cmd_index(args, print)
    if args.cmd == "sheet":
        return cmd_sheet(args, print)
    args.index = args.index or str(default_dir / "index.json")
    return {"track": cmd_track, "look": cmd_look, "point": cmd_point, "fit": cmd_fit}[args.cmd](args, print)


if __name__ == "__main__":
    main()
