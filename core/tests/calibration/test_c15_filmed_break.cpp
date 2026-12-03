#include <algorithm>
#include <cstdio>
#include <exception>
#include <filesystem>
#include <iomanip>

#include "calib.hpp"

using namespace calib;

// O'Sullivan's 147 of 1997 against the committed table (docs/superpowers/specs/
// 2026-12-03-practice-design.md, 7.2 and 7.3). Each os97_<nn> fixture is one shot of the break: its
// filmed layout, the strike fitted to the film, and `measured`, what the film shows the white and
// the potted ball doing. The break file lists the 36 shots in order.

namespace {

namespace fs = std::filesystem;

// Design 7.2, point 4; a loose shot is held to the miss its fixture records.
constexpr double kStopWithin = 0.15;
constexpr double kLooseSlack = 0.02;
// The films list a cushion only where the white's heading turns by this much across it, so a
// glancing touch that runs on along the cushion is not one.
constexpr double kCushionTurnDeg = 5.0;
constexpr std::size_t kBreakShots = 36;

const std::vector<std::string> kPocketNames = {"top_left",    "top_right",  "middle_left",
                                               "middle_right", "baulk_left", "baulk_right"};
const std::vector<std::string> kCushionNames = {"right", "left", "baulk", "top"};

std::string positions_dir() { return fixture_path("positions"); }
std::string break_path() { return std::string(OFS_TEST_FIXTURES_DIR) + "/../../data/breaks/osullivan_1997.json"; }

bool one_of(const std::string& s, const std::vector<std::string>& v) {
    return std::find(v.begin(), v.end(), s) != v.end();
}

bool contains(const std::vector<int>& v, int x) { return std::find(v.begin(), v.end(), x) != v.end(); }

std::string num(double v, int places = 3) {
    std::ostringstream o;
    o << std::fixed << std::setprecision(places) << v;
    return o.str();
}

std::string xy(Vec3 r) { return "(" + num(r.x) + ", " + num(r.y) + ")"; }

std::string ints(const std::vector<int>& v) {
    std::string s;
    for (std::size_t i = 0; i < v.size(); ++i) s += (i ? ", " : "") + std::to_string(v[i]);
    return s.empty() ? "none" : s;
}

std::string os97_name(int n) {
    char buf[16];
    std::snprintf(buf, sizeof buf, "os97_%02d", n);
    return buf;
}

std::vector<std::string> os97_fixtures(const std::string& dir) {
    std::vector<std::string> out;
    std::error_code ec;
    for (const fs::directory_entry& e : fs::directory_iterator(dir, ec)) {
        const std::string file = e.path().filename().string();
        if (file.rfind("os97_", 0) == 0 && e.path().extension() == ".json") out.push_back(e.path().stem().string());
    }
    std::sort(out.begin(), out.end());
    return out;
}

// Where the simulator drops a ball, named as the fixtures name pockets (top is +x, left is +y).
std::string pocket_named(Vec3 r) {
    const char* end = r.x > 1.0 ? "top" : r.x < -1.0 ? "baulk" : "middle";
    return std::string(end) + (r.y > 0.0 ? "_left" : "_right");
}

std::string nose_of_normal(table::Vec2 n) {
    if (std::abs(n.x) >= std::abs(n.y)) return n.x < 0.0 ? "top" : "baulk";
    return n.y < 0.0 ? "left" : "right";
}

// A jaw is tangent to the nose it ends, so its centre lies beyond that nose's line.
std::string nose_of_arc(const ArcCushion& a) {
    if (std::abs(a.centre.x) > table::kPlayingLength / 2.0) return a.centre.x > 0.0 ? "top" : "baulk";
    return a.centre.y > 0.0 ? "left" : "right";
}

// A pocket's facing runs on from a jaw's tip along its tangent: it belongs to that jaw's nose.
std::string nose_of_line(const TableShape& t, const LineCushion& l, bool& jaw) {
    jaw = false;
    if (std::abs(l.normal.x) > 0.999 || std::abs(l.normal.y) > 0.999) return nose_of_normal(l.normal);
    jaw = true;
    for (const ArcCushion& a : t.arcs) {
        for (const table::Vec2& p : {l.p1, l.p2}) {
            if (std::abs(std::hypot(p.x - a.centre.x, p.y - a.centre.y) - a.radius) < 1e-4) return nose_of_arc(a);
        }
    }
    return "facing";
}

std::string ball_named(const SimInput& in, int i) {
    if (i < 0 || static_cast<std::size_t>(i) >= in.start.balls.size()) return "ball " + std::to_string(i);
    return std::string(table::ball_name(in.start.balls[static_cast<std::size_t>(i)].ball)) + " (ball " +
           std::to_string(i) + ")";
}

struct Touch {
    std::string cushion;
    bool jaw = false;
    Vec3 r;
    double t = 0.0;
    double turn_deg = -1.0;  // the white's heading change across it; -1 for the film's
};

std::string touches(const std::vector<Touch>& v) {
    std::string s;
    for (std::size_t i = 0; i < v.size(); ++i) {
        s += (i ? "; " : "") + v[i].cushion + (v[i].jaw ? " (jaw)" : "") + " " + xy(v[i].r) + " at " + num(v[i].t, 2) +
             " s";
        if (v[i].turn_deg >= 0.0) s += " turning " + num(v[i].turn_deg, 1) + " deg";
    }
    return s.empty() ? "none" : s;
}

// What the film shows, read from a fixture.
struct Film {
    SimInput in;
    int cue = 0;
    int object = -1;
    int first = -1;  // the ball the white meets first: the object ball unless the fixture names a kiss
    std::string pocket;  // empty when the fixture names none
    std::vector<Touch> cushions;
    bool has_cannon = false;
    std::vector<int> cannon;   // its index and pack
    std::vector<int> allowed;  // every ball the white may touch
    bool has_stop = false;
    Vec3 stop;
    bool loose = false;
    double loose_off = 0.0;
};

bool ball_index(const nlohmann::json& j, std::size_t n, int& out) {
    if (!j.is_number_integer()) return false;
    out = j.get<int>();
    return out >= 0 && static_cast<std::size_t>(out) < n;
}

bool point(const nlohmann::json& j, Vec3& out) {
    if (!j.is_array() || j.size() < 2 || !j[0].is_number() || !j[1].is_number()) return false;
    out = {j[0].get<double>(), j[1].get<double>(), 0.0};
    return true;
}

// Every problem with the fixture's shape is appended; false when it cannot be played.
bool read_film(const nlohmann::json& fx, bool break_shot, Film& f, std::vector<std::string>& problems) {
    const std::size_t before = problems.size();
    std::string error;
    if (!fx.is_object() || !fx.contains("start") || !from_json(fx["start"], f.in.start, error)) {
        problems.push_back("start: " + (error.empty() ? std::string("missing") : error));
        return false;
    }
    if (!fx.contains("strike") || !from_json(fx["strike"], f.in.strike, error)) {
        problems.push_back("strike: " + (error.empty() ? std::string("missing") : error));
        return false;
    }
    const std::size_t n = f.in.start.balls.size();
    if (!fx.contains("cue_ball") || !ball_index(fx["cue_ball"], n, f.cue) ||
        f.in.start.balls[static_cast<std::size_t>(f.cue)].ball != table::Ball::cue) {
        problems.push_back("cue_ball is not the index of the cue ball in start.balls");
    }
    f.in.cue_ball = f.cue;
    f.in.has_strike = true;
    f.in.seed = 1;
    f.in.params_hash = "calibration";

    if (!fx.contains("measured") || !fx["measured"].is_object()) {
        problems.push_back("no measured");
        return false;
    }
    const nlohmann::json& m = fx["measured"];
    if (!m.contains("object_ball") || !ball_index(m["object_ball"], n, f.object) || f.object == f.cue) {
        problems.push_back("measured.object_ball is not the index of an object ball in start.balls");
    }
    if (m.contains("pocket")) {
        if (m["pocket"].is_string() && one_of(m["pocket"].get<std::string>(), kPocketNames)) {
            f.pocket = m["pocket"].get<std::string>();
        } else {
            problems.push_back("measured.pocket " + m["pocket"].dump() + " is not one of the six pockets");
        }
    } else if (break_shot) {
        problems.push_back("no measured.pocket");
    }
    if (!m.contains("cushions") || !m["cushions"].is_array()) {
        problems.push_back("no measured.cushions list");
    } else {
        for (const nlohmann::json& c : m["cushions"]) {
            Touch t;
            if (!c.is_object() || !c.contains("cushion") || !c["cushion"].is_string() ||
                !one_of(c["cushion"].get<std::string>(), kCushionNames)) {
                problems.push_back("measured.cushions entry " + c.dump() + " names no cushion");
                continue;
            }
            t.cushion = c["cushion"].get<std::string>();
            if (c.contains("r")) point(c["r"], t.r);
            if (c.contains("t_s") && c["t_s"].is_number()) t.t = c["t_s"].get<double>();
            f.cushions.push_back(t);
        }
    }
    if (m.contains("cannon")) {
        const nlohmann::json& c = m["cannon"];
        int index = -1;
        f.has_cannon = true;
        if (!c.is_object() || !c.contains("index") || !ball_index(c["index"], n, index)) {
            problems.push_back("measured.cannon.index is not a ball in start.balls");
        } else {
            f.cannon.push_back(index);
        }
        if (c.is_object() && c.contains("pack")) {
            if (!c["pack"].is_array()) problems.push_back("measured.cannon.pack is not a list");
            for (const nlohmann::json& p : c["pack"].is_array() ? c["pack"] : nlohmann::json::array()) {
                int k = -1;
                if (ball_index(p, n, k)) {
                    f.cannon.push_back(k);
                } else {
                    problems.push_back("measured.cannon.pack holds " + p.dump() + ", not a ball in start.balls");
                }
            }
        }
    }
    std::sort(f.cannon.begin(), f.cannon.end());
    f.cannon.erase(std::unique(f.cannon.begin(), f.cannon.end()), f.cannon.end());
    f.allowed = f.cannon;
    f.allowed.push_back(f.object);
    f.first = f.object;
    if (m.contains("first_ball")) {
        if (ball_index(m["first_ball"], n, f.first)) {
            f.allowed.push_back(f.first);
        } else {
            problems.push_back("measured.first_ball is not a ball in start.balls");
        }
    }
    if (!m.contains("allowed_on_the_way") || !m["allowed_on_the_way"].is_array()) {
        problems.push_back("no measured.allowed_on_the_way list");
    } else {
        for (const nlohmann::json& p : m["allowed_on_the_way"]) {
            int k = -1;
            if (ball_index(p, n, k)) {
                f.allowed.push_back(k);
            } else {
                problems.push_back("measured.allowed_on_the_way holds " + p.dump() + ", not a ball in start.balls");
            }
        }
    }
    std::sort(f.allowed.begin(), f.allowed.end());
    f.allowed.erase(std::unique(f.allowed.begin(), f.allowed.end()), f.allowed.end());
    if (m.contains("stop")) {
        f.has_stop = m["stop"].is_object() && m["stop"].contains("r") && point(m["stop"]["r"], f.stop);
        if (!f.has_stop) problems.push_back("measured.stop has no r [x, y]");
    } else if (break_shot && !(m.contains("stop_unseen") && m["stop_unseen"].is_boolean() && m["stop_unseen"].get<bool>())) {
        // The film cut away with the white still rolling: the fixture must say so, not just lack a stop.
        problems.push_back("no measured.stop, and no stop_unseen to say the film never shows it");
    }
    if (m.contains("loose")) {
        const nlohmann::json& l = m["loose"];
        f.loose = true;
        if (!l.is_object() || !l.contains("why") || !l["why"].is_string() || l["why"].get<std::string>().empty()) {
            problems.push_back("measured.loose says no why");
        }
        if (!l.is_object() || !l.contains("stop_off_m") || !l["stop_off_m"].is_number() ||
            l["stop_off_m"].get<double>() < 0.0) {
            problems.push_back("measured.loose has no stop_off_m");
        } else {
            f.loose_off = l["stop_off_m"].get<double>();
        }
    }
    return problems.size() == before;
}

// What our table does with the fixture's strike.
struct Run {
    int first_ball = -1;
    double first_t = 0.0;
    std::vector<std::pair<int, double>> met;  // every other ball the white touched, and when
    double cannon_t = -1.0;
    std::vector<Touch> cushions;  // up to the cannon, or all
    std::vector<Touch> glancing;  // the contacts that turn the white by less than kCushionTurnDeg
    bool potted = false;
    Vec3 drop;
    Vec3 object_end;
    bool cue_potted = false;
    Vec3 cue_end;
    std::string anomalies;
};

Run play(const Film& f) {
    const TableShape& t = loaded_table().t;
    const ShotRecord rec = simulate(f.in, t, params());
    Run out;
    for (const Anomaly& a : rec.anomalies) out.anomalies += " " + a.kind + " at " + num(a.t) + " s: " + a.detail + ";";

    for (const ShotEvent& e : rec.events) {
        if (e.kind == EventKind::ball_ball && (e.a == f.cue || e.b == f.cue)) {
            const int other = e.a == f.cue ? e.b : e.a;
            if (out.first_ball < 0) {
                out.first_ball = other;
                out.first_t = e.t;
            }
            out.met.push_back({other, e.t});
            if (out.cannon_t < 0.0 && contains(f.cannon, other)) out.cannon_t = e.t;
        } else if ((e.kind == EventKind::ball_line || e.kind == EventKind::ball_arc) && e.a == f.cue) {
            if (out.cannon_t >= 0.0) continue;
            Touch touch;
            touch.t = e.t;
            touch.r = rec.ball_at(f.cue, e.t).r;
            if (e.kind == EventKind::ball_line) {
                touch.cushion = nose_of_line(t, t.lines[static_cast<std::size_t>(e.body)], touch.jaw);
            } else {
                touch.cushion = nose_of_arc(t.arcs[static_cast<std::size_t>(e.body)]);
                touch.jaw = true;
            }
            // The record keeps the state after all of an instant's events, so the heading in is
            // read a hair before it.
            const Vec3 in = rec.ball_at(f.cue, e.t - 1e-9).v;
            const Segment* after = segment_from(rec, f.cue, e.t);
            const Vec3 leaving = after != nullptr ? after->start.v : rec.ball_at(f.cue, e.t).v;
            touch.turn_deg = norm_xy(in) > 1e-9 && norm_xy(leaving) > 1e-9
                                 ? std::abs(wrap(angle_of(leaving) - angle_of(in))) / kDeg
                                 : 180.0;
            (touch.turn_deg >= kCushionTurnDeg ? out.cushions : out.glancing).push_back(touch);
        } else if (e.kind == EventKind::pocket && e.a == f.object && !out.potted) {
            out.potted = true;
            out.drop = rec.ball_at(f.object, e.t).r;
        }
    }
    for (Touch& touch : out.cushions) touch.t -= out.first_t;
    for (Touch& touch : out.glancing) touch.t -= out.first_t;
    for (auto& [ball, when] : out.met) when -= out.first_t;
    if (out.cannon_t >= 0.0) out.cannon_t -= out.first_t;

    const BallState& object = rec.final_state.balls[static_cast<std::size_t>(f.object)];
    out.object_end = object.r;
    if (object.motion == Motion::pocketed && !out.potted) {
        out.potted = true;
        out.drop = object.r;
    }
    const BallState& cue = rec.final_state.balls[static_cast<std::size_t>(f.cue)];
    out.cue_potted = cue.motion == Motion::pocketed;
    out.cue_end = cue.r;
    return out;
}

// Design 7.2's points 1 and 2 always; 3 and 4 unless the shot is loose, and then its own miss.
// The stop is held only when `stops` and the fixture has one.
void judge(const std::string& name, const Film& f, const Run& run, bool stops, std::vector<std::string>& failures,
           std::string& told) {
    const std::size_t before = failures.size();
    auto fail = [&](const std::string& what) { failures.push_back(name + ": " + what); };
    const std::string object = ball_named(f.in, f.object);

    if (!run.potted) {
        fail("the " + object + " stays on the table at " + xy(run.object_end));
    } else if (!f.pocket.empty() && pocket_named(run.drop) != f.pocket) {
        fail("the " + object + " drops in " + pocket_named(run.drop) + " at " + xy(run.drop) + ", the film's " +
             f.pocket);
    }

    if (run.cue_potted) fail("the white goes in-off, at " + xy(run.cue_end));
    if (run.first_ball != f.first) {
        const std::string first = run.first_ball < 0 ? std::string("none") : ball_named(f.in, run.first_ball);
        fail("the white's first ball is " + first + ", the film's the " + ball_named(f.in, f.first));
    }
    std::vector<int> reported;
    for (const auto& [ball, when] : run.met) {
        if (contains(f.allowed, ball) || contains(reported, ball)) continue;
        reported.push_back(ball);
        fail("the white touches the " + ball_named(f.in, ball) + " at " + num(when, 2) +
             " s, outside the film's balls " + ints(f.allowed));
    }
    if (f.has_cannon && run.cannon_t < 0.0) {
        std::vector<int> met;
        for (const auto& [ball, when] : run.met) {
            if (!contains(met, ball)) met.push_back(ball);
        }
        fail("the white never reaches the cannon (balls " + ints(f.cannon) + "); it touches balls " + ints(met));
    }

    if (!f.loose) {
        bool same = run.cushions.size() == f.cushions.size();
        for (std::size_t i = 0; same && i < f.cushions.size(); ++i) {
            same = run.cushions[i].cushion == f.cushions[i].cushion;
        }
        if (!same) {
            fail(std::string("the white's cushions") + (f.has_cannon ? " before the cannon" : "") + " are " +
                 touches(run.cushions) + "; the film's " + touches(f.cushions) + "; glancing touches not counted: " +
                 touches(run.glancing));
        }
    }
    const double off = norm_xy(run.cue_end - f.stop);
    if (stops && f.has_stop) {
        if (!f.loose && off > kStopWithin) {
            fail("the white stops " + num(off) + " m from the film's, at " + xy(run.cue_end) + " against " +
                 xy(f.stop) + "; the standard is " + num(kStopWithin, 2) + " m");
        } else if (f.loose && off > f.loose_off + kLooseSlack) {
            fail("a loose shot whose white now stops " + num(off) + " m from the film's, at " + xy(run.cue_end) +
                 " against " + xy(f.stop) + "; its fixture records " + num(f.loose_off) + " m (+" +
                 num(kLooseSlack, 2) + ")");
        }
    }
    if (failures.size() > before && !run.anomalies.empty()) {
        failures.back() += "; the record's anomalies:" + run.anomalies;
    }

    std::ostringstream o;
    o << name << (f.loose ? " (loose)" : "") << ": the " << object << " "
      << (run.potted ? "in " + pocket_named(run.drop) : std::string("not potted")) << "; cushions "
      << touches(run.cushions);
    if (!run.glancing.empty()) o << "; glancing " << touches(run.glancing);
    if (f.has_cannon) {
        o << "; cannon " << (run.cannon_t < 0.0 ? std::string("missed") : "at " + num(run.cannon_t, 2) + " s");
    }
    o << "; the white stops at " << xy(run.cue_end);
    if (f.has_stop) o << ", " << num(off) << " m from the film's";
    told = o.str();
}

// One fixture through read_film, play and judge; every failure appended, named.
void check_fixture(const std::string& name, bool break_shot, std::vector<std::string>& failures,
                   std::vector<std::string>& told) {
    const nlohmann::json fx = read_json(positions_dir() + "/" + name + ".json");
    if (fx.is_null()) {
        failures.push_back(name + ": missing or not JSON");
        return;
    }
    try {
        std::vector<std::string> shape;
        if (break_shot && (!fx.contains("name") || fx["name"] != name)) shape.push_back("its name is not " + name);
        Film f;
        const bool playable = read_film(fx, break_shot, f, shape);
        for (const std::string& s : shape) failures.push_back(name + ": " + s);
        if (!playable) return;
        std::string line;
        judge(name, f, play(f), break_shot, failures, line);
        told.push_back(line);
    } catch (const std::exception& e) {
        failures.push_back(name + ": malformed (" + e.what() + ")");
    }
}

}  // namespace

TEST_CASE("C15 the filmed break: each os97 shot pots its ball in its pocket and the white goes where the film's went") {
    REQUIRE_MESSAGE(loaded_table().ok, join(loaded_table().problems));
    const std::vector<std::string> names = os97_fixtures(positions_dir());
    if (names.empty()) {
        MESSAGE("no os97_* fixtures in " << positions_dir() << " yet: the break is still being measured");
        return;
    }
    std::vector<std::string> failures;
    std::vector<std::string> told;
    for (const std::string& name : names) check_fixture(name, true, failures, told);
    MESSAGE(told.size() << " filmed shots on the committed table:\n" << join(told, told.size()));
    INFO(failures.size() << " failures over " << names.size() << " os97 fixtures (design 7.2: the pot and the balls "
                         << "met always; cushions and a stop within " << kStopWithin << " m unless loose):\n"
                         << join(failures, failures.size()));
    CHECK(failures.empty());
}

TEST_CASE("C15 the break file: 36 shots in order, red and colour fifteen times, the six colours, 147") {
    const std::string path = break_path();
    const nlohmann::json brk = read_json(path);
    REQUIRE_MESSAGE(brk.is_object(), path << " is missing or not a JSON object");
    std::vector<std::string> problems;
    for (const char* key : {"title", "player", "opponent", "event"}) {
        if (!brk.contains(key) || !brk[key].is_string() || brk[key].get<std::string>().empty()) {
            problems.push_back(std::string("no ") + key);
        }
    }
    if (!brk.contains("year") || !brk["year"].is_number_integer()) problems.push_back("no year");
    if (!brk.contains("shots") || !brk["shots"].is_array()) {
        problems.push_back("no shots list");
    } else if (brk["shots"].empty()) {
        MESSAGE(path << " lists no shots yet: the break is still being measured");
    } else {
        const nlohmann::json& shots = brk["shots"];
        if (shots.size() != kBreakShots) {
            problems.push_back(std::to_string(shots.size()) + " shots, a 147 is " + std::to_string(kBreakShots));
        }
        const char* const last_six[] = {"yellow", "green", "brown", "blue", "pink", "black"};
        int points = 0;
        for (std::size_t i = 0; i < shots.size(); ++i) {
            const nlohmann::json& s = shots[i];
            const std::string at = "shot " + std::to_string(i + 1);
            if (!s.is_object()) {
                problems.push_back(at + " is not an object");
                continue;
            }
            const std::string ball = s.contains("ball") && s["ball"].is_string() ? s["ball"].get<std::string>() : "";
            table::Ball kind = table::Ball::cue;
            if (!table::parse_ball(ball, kind) || kind == table::Ball::cue) {
                problems.push_back(at + " pots \"" + ball + "\", not a red or a colour");
            } else {
                points += table::ball_value(kind);
                std::string wanted;
                if (i < 30) {
                    wanted = i % 2 == 0 ? "red" : "colour";
                } else if (i < 36) {
                    wanted = last_six[i - 30];
                }
                const bool fits = wanted == "colour" ? kind != table::Ball::red : wanted.empty() || wanted == ball;
                if (!fits) problems.push_back(at + " is the " + ball + " where the sequence wants a " + wanted);
            }
            const std::string position =
                s.contains("position") && s["position"].is_string() ? s["position"].get<std::string>() : "";
            const std::string expected = os97_name(static_cast<int>(i) + 1);
            if (position != expected) {
                problems.push_back(at + " names position \"" + position + "\", in order it is " + expected);
            }
            if (!position.empty()) {
                const nlohmann::json fx = read_json(positions_dir() + "/" + position + ".json");
                int object = -1;
                if (fx.is_null()) {
                    problems.push_back(at + ": positions/" + position + ".json is missing or not JSON");
                } else if (!fx.contains("measured") || !fx["measured"].contains("object_ball") ||
                           !fx.contains("start") || !fx["start"].contains("balls") ||
                           !fx["start"]["balls"].is_array() ||
                           !ball_index(fx["measured"]["object_ball"], fx["start"]["balls"].size(), object)) {
                    problems.push_back(at + ": " + position + " has no object ball");
                } else {
                    const nlohmann::json& b = fx["start"]["balls"][static_cast<std::size_t>(object)];
                    const std::string theirs =
                        b.contains("ball") && b["ball"].is_string() ? b["ball"].get<std::string>() : "";
                    if (theirs != ball) {
                        problems.push_back(at + " is the " + ball + ", its fixture " + position + " pots the " +
                                           theirs + " (ball " + std::to_string(object) + ")");
                    }
                }
            }
            const std::string hint = s.contains("hint") && s["hint"].is_string() ? s["hint"].get<std::string>() : "";
            if (hint.find_first_not_of(" \t\r\n") == std::string::npos) problems.push_back(at + " has no hint");
        }
        if (points != 147) problems.push_back("the shots' points add to " + std::to_string(points) + ", not 147");
        const std::vector<std::string> fixtures = os97_fixtures(positions_dir());
        if (fixtures.size() != kBreakShots) {
            problems.push_back(std::to_string(fixtures.size()) + " os97_* fixtures in " + positions_dir() +
                               ", the break has " + std::to_string(kBreakShots));
        }
    }
    INFO(problems.size() << " problems with " << path << ":\n" << join(problems, problems.size()));
    CHECK(problems.empty());
}

TEST_CASE("C15 the checker on the nine filmed shots: the pot, only the film's balls, the cushions in order") {
    // The design's points 1 and 2 and the cushion order through the same functions as the break,
    // on the shots C8 holds. They name no pocket and their stops are not held here.
    REQUIRE_MESSAGE(loaded_table().ok, join(loaded_table().problems));
    const char* films[] = {"selby_blue",
                           "film_allen_two_cushions",
                           "film_osullivan_baulk_cushion",
                           "film_lee_hugs_cushion",
                           "film_trump_screw_left",
                           "film_trump_screw_check",
                           "film_selby_one_cushion",
                           "film_osullivan_stun_back",
                           "film_higgins_left_side"};
    std::vector<std::string> failures;
    std::vector<std::string> told;
    for (const char* name : films) check_fixture(name, false, failures, told);
    MESSAGE("the nine on the committed table:\n" << join(told, told.size()));
    INFO(failures.size() << " failures over the nine filmed shots:\n" << join(failures, failures.size()));
    CHECK(failures.empty());
}
