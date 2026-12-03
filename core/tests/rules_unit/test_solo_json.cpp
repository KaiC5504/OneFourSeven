#include <doctest/doctest.h>

#include <fstream>
#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "ofs/log.hpp"
#include "ofs/log_schema.hpp"
#include "ofs/params.hpp"
#include "ofs/physics/rack.hpp"
#include "ofs/rules/match.hpp"
#include "ofs/rules/rules_log.hpp"
#include "test_solo_support.hpp"

using namespace ofs::rules;
using namespace ofs::rules::engine_test;
using namespace ofs::rules::solo_test;
using nlohmann::json;

namespace {

const ofs::phys::PhysicsParams kParams{};

json through_text(const json& j) { return json::parse(j.dump()); }

json fixture(const char* name) {
    std::ifstream in(std::string(OFS_TEST_FIXTURES_DIR) + "/rules/" + name, std::ios::binary);
    REQUIRE_MESSAGE(in.good(), name);
    return json::parse(in);
}

MatchConfig config(int best_of, int first_breaker, bool alone) {
    MatchConfig c;
    c.best_of = best_of;
    c.first_breaker = first_breaker;
    c.seed = 0xDEADBEEFCAFEF00DULL;
    c.concede_any_time = {true, false};
    c.solo = alone;
    return c;
}

// The section leaves open whether highest_break sits beside the frame's keys or inside "view": either
// is taken, but it must be in exactly one. Null when it is in neither.
json highest_break_of(const json& view) {
    const bool beside = view.contains("highest_break");
    const bool inside = view.contains("view") && view["view"].contains("highest_break");
    CHECK_FALSE((beside && inside));
    if (beside) return view["highest_break"];
    if (inside) return view["view"]["highest_break"];
    return nullptr;
}

struct Capture : ofs::log::Sink {
    std::vector<ofs::log::Event> events;
    std::vector<std::string> lines;
    void write(const ofs::log::Event& event, const std::string& line) override {
        events.push_back(event);
        lines.push_back(line);
    }
};

std::shared_ptr<Capture> logged(const std::function<void()>& emit) {
    auto sink = std::make_shared<Capture>();
    ofs::log::Logger::instance().clear_sinks();
    ofs::log::Logger::instance().add_sink(sink);
    emit();
    ofs::log::Logger::instance().clear_sinks();
    return sink;
}

// The one line of that event, as a tool reads it back from the log's text.
ofs::log::Event only(const Capture& sink, const std::string& event) {
    std::vector<std::size_t> found;
    for (std::size_t i = 0; i < sink.events.size(); ++i) {
        if (sink.events[i].event == event) found.push_back(i);
    }
    REQUIRE_MESSAGE(found.size() == 1, event);
    ofs::log::Event back;
    REQUIRE(ofs::log::from_jsonl(sink.lines[found[0]], back));
    return back;
}

const json& schema() {
    static const json s = ofs::log::load_schema(OFS_CORE_DATA_DIR "/log_schema.json");
    return s;
}

// The opening table with the cue ball placed, alone.
FrameState solo_full_table() {
    FrameState s = new_frame(0, ofs::phys::opening_rack(20261203, scenario::rig().params), 20261203);
    s.cue_in_hand = false;
    s.solo = true;
    return s;
}

// A stroke judged with the real table's oracle and logged as the game does it.
json decision_data(const FrameState& pre, const ShotInput& input, const ShotFacts& facts) {
    const scenario::Rig& rig = scenario::rig();
    const Judgement j = judge(pre, input, facts, *rig.oracle, rig.ref);
    const auto sink = logged([&] {
        log_decision(pre, input, facts, j, rig.ref, {{"match_id", "solo-1"}, {"frame", 1}, {"shot_id", "s1"}});
    });
    return only(*sink, "rules.decision").data;
}

}  // namespace

TEST_CASE("solo 8: a solo config goes to JSON with solo true and comes back solo") {
    const MatchConfig c = config(1, 0, true);
    const json j = config_json(c);
    REQUIRE(j.contains("solo"));
    CHECK(j["solo"] == true);
    MatchConfig back;
    std::string error;
    REQUIRE_MESSAGE(config_from_json(through_text(j), back, error), error);
    CHECK(back.solo);
    CHECK(back.best_of == 1);
    CHECK(back.first_breaker == 0);
    CHECK(back.seed == c.seed);
    CHECK(back.concede_any_time == c.concede_any_time);
    CHECK(config_json(back) == j);
}

TEST_CASE("solo 8: a match's config has no solo key, as before, and a config without one reads as a match") {
    for (const int best_of : {1, 3, 35}) {
        for (const int first_breaker : {-1, 0, 1}) {
            CAPTURE(best_of);
            CAPTURE(first_breaker);
            const json j = config_json(config(best_of, first_breaker, false));
            CHECK_FALSE(j.contains("solo"));
            CHECK(j.size() == 4);
            MatchConfig back;
            back.solo = true;
            std::string error;
            REQUIRE_MESSAGE(config_from_json(through_text(j), back, error), error);
            CHECK_FALSE(back.solo);
        }
    }
    CHECK(config_json(MatchConfig{}) == json{{"best_of", 1},
                                             {"first_breaker", -1},
                                             {"seed", "0"},
                                             {"concede_any_time", json::array({false, false})}});
}

TEST_CASE("solo 8: a solo frame round-trips with solo true, its other keys a match's") {
    FrameState s = solo(open_table(6));
    s.scores = {41, 0};
    s.break_points = 9;
    s.stats[0] = {20, 9, 12, 2, 0, 0, 33};
    s.strokes = 20;
    s.last_penalty = 6;
    const json j = frame_json(s);
    REQUIRE(j.contains("solo"));
    CHECK(j["solo"] == true);

    FrameState back;
    std::string error;
    REQUIRE_MESSAGE(frame_from_json(through_text(j), back, error), error);
    CHECK(back.solo);
    CHECK(same(back, s));
    CHECK(frame_json(back) == j);

    FrameState match = s;
    match.solo = false;
    CHECK_FALSE(frame_json(match).contains("solo"));
    CHECK(frame_hash(match) != frame_hash(s));
    json without = j;
    without.erase("solo");
    CHECK(without == frame_json(match));
}

TEST_CASE("solo 8: a frame without the key reads as a match's, and solo written false reads the same") {
    const FrameState s = open_table(6);
    const json plain = frame_json(s);
    CHECK_FALSE(plain.contains("solo"));

    FrameState back = solo(open_table(2));
    std::string error;
    REQUIRE_MESSAGE(frame_from_json(plain, back, error), error);
    CHECK_FALSE(back.solo);
    CHECK(frame_hash(back) == frame_hash(s));

    json written_false = plain;
    written_false["solo"] = false;
    back.solo = true;
    REQUIRE_MESSAGE(frame_from_json(written_false, back, error), error);
    CHECK_FALSE(back.solo);
    CHECK(frame_json(back) == plain);
}

TEST_CASE("solo 8: solo is refused when it is not true or false") {
    for (const json& bad : {json(1), json("true"), json::array(), json::object()}) {
        CAPTURE(bad.dump());
        json frame = frame_json(solo(open_table(6)));
        frame["solo"] = bad;
        FrameState s;
        std::string error;
        CHECK_FALSE(frame_from_json(frame, s, error));
        CHECK_MESSAGE(error.find("solo") != std::string::npos, error);

        json c = config_json(config(1, 0, true));
        c["solo"] = bad;
        MatchConfig m;
        error.clear();
        CHECK_FALSE(config_from_json(c, m, error));
        CHECK_MESSAGE(error.find("solo") != std::string::npos, error);
    }
}

TEST_CASE("solo 8: a solo match round-trips, its config and its frame both solo") {
    MatchState m = start_match(config(1, 0, true), kParams);
    const json j = match_json(m);
    CHECK(j["config"].value("solo", false));
    CHECK(j["frame"].value("solo", false));
    MatchState back;
    std::string error;
    REQUIRE_MESSAGE(match_from_json(through_text(j), back, error), error);
    CHECK(back.config.solo);
    CHECK(back.frame.solo);
    CHECK(match_json(back) == j);
}

TEST_CASE("solo 8: the rules fixtures read and write back byte for byte, with no solo key and their hashes as before") {
    std::string error;
    const json frame_file = fixture("example_frame.json");
    FrameState s;
    REQUIRE_MESSAGE(frame_from_json(frame_file, s, error), error);
    CHECK_FALSE(s.solo);
    CHECK_FALSE(frame_json(s).contains("solo"));
    CHECK(frame_json(s).dump() == frame_file.dump());
    CHECK(frame_hash(s) == ofs::params::content_hash(frame_file));
    CHECK(frame_hash(s) == "f69f41626953bbbb");

    const json match_file = fixture("example_match.json");
    MatchState m;
    REQUIRE_MESSAGE(match_from_json(match_file, m, error), error);
    CHECK_FALSE(m.config.solo);
    CHECK_FALSE(m.frame.solo);
    CHECK_FALSE(match_json(m)["config"].contains("solo"));
    CHECK_FALSE(match_json(m)["frame"].contains("solo"));
    CHECK(match_json(m).dump() == match_file.dump());

    const json judgement_file = fixture("example_judgement.json");
    FrameState post;
    REQUIRE_MESSAGE(frame_from_json(judgement_file["post"], post, error), error);
    CHECK(frame_json(post).dump() == judgement_file["post"].dump());

    const json view_file = fixture("example_frame_view.json");
    const json view = frame_view_json(s);
    CHECK(view.dump() == view_file.dump());
    CHECK(highest_break_of(view).is_null());
}

// The hashes are the engine's at 8598fad, before the solo setting did anything.
TEST_CASE("solo 8: frames the engine makes for a match hash as they did before solo existed") {
    MatchConfig c;
    c.best_of = 3;
    c.first_breaker = 0;
    c.seed = 147;
    const MatchState m = start_match(c, kParams);
    CHECK_FALSE(frame_json(m.frame).contains("solo"));
    CHECK(frame_hash(m.frame) == "dc76aad272222dcd");

    // A FOUL AND A MISS, its choice pending.
    const FrameState s = open_table(6);
    const FrameState post = judged(s, scenario::quiet_facts(s)).post;
    CHECK_FALSE(frame_json(post).contains("solo"));
    CHECK(frame_hash(post) == "6f6067df8036d15d");

    // A pot, the same player on.
    const FrameState after_pot = judged(s, potting(s, Ball::red, 2)).post;
    CHECK(frame_hash(after_pot) == "2050f5770adcf9cb");
}

TEST_CASE("solo 8: the frame view in solo carries the highest break, the break in progress counted") {
    FrameState s = solo(start_match(config(1, 0, true), kParams).frame);
    json view = frame_view_json(s);
    CHECK(view.value("solo", false));
    CHECK(highest_break_of(view) == 0);

    s = solo(open_table(15));
    s = judged(s, potting(s, Ball::red, 0)).post;
    s = judged(s, potting(s, Ball::black), scenario::nominate(Ball::black)).post;
    REQUIRE(s.break_points == 8);
    view = frame_view_json(s);
    CHECK(view.value("solo", false));
    CHECK(view["break_points"] == 8);
    CHECK(view["scores"] == json::array({8, 0}));
    CHECK(highest_break_of(view) == 8);
    CHECK(highest_break_of(view) == s.stats[0].highest_break);

    s = judged(s, hit(s, Ball::red, 1)).post;
    REQUIRE(s.break_points == 0);
    CHECK(highest_break_of(frame_view_json(s)) == 8);

    s = judged(s, potting(s, Ball::red, 1)).post;
    s = judged(s, potting(s, Ball::pink), scenario::nominate(Ball::pink)).post;
    s = judged(s, potting(s, Ball::red, 2)).post;
    REQUIRE(s.break_points == 8);
    CHECK(highest_break_of(frame_view_json(s)) == 8);
    s = judged(s, potting(s, Ball::blue), scenario::nominate(Ball::blue)).post;
    REQUIRE(s.break_points == 13);
    CHECK(highest_break_of(frame_view_json(s)) == 13);
}

TEST_CASE("solo 8: a match's frame view is as it was, with no highest_break beside the frame or in the view") {
    FrameState s = open_table(15);
    s = judged(s, potting(s, Ball::red, 0)).post;
    json view = frame_view_json(s);
    CHECK(highest_break_of(view).is_null());
    CHECK(view["view"].size() == 6);
    view.erase("view");
    CHECK(view == frame_json(s));
}

TEST_CASE("solo 9: match.started's config carries solo, and a match's does not") {
    const MatchState alone = start_match(config(1, 0, true), kParams);
    const json context = {{"match_id", "solo-1"}, {"person", 0}};
    ofs::log::Event line = only(*logged([&] { log_match_started(alone, context); }), "match.started");
    const auto problem = ofs::log::check(line, schema());
    CHECK_MESSAGE(!problem, problem.value_or(""));
    REQUIRE(line.data.contains("config"));
    CHECK(line.data["config"].value("solo", false));
    CHECK(line.data["config"] == config_json(alone.config));
    CHECK(line.data["breaker"] == 0);

    const MatchState match = start_match(config(3, 0, false), kParams);
    line = only(*logged([&] { log_match_started(match, context); }), "match.started");
    CHECK_FALSE(line.data["config"].contains("solo"));
}

TEST_CASE("solo 9: a solo stroke's rules.decision line is judged again to the same frame") {
    const FrameState pre = solo_full_table();

    // Nothing hit: in a match a FOUL AND A MISS, alone a foul and play on.
    json data = decision_data(pre, {}, scenario::quiet_facts(pre));
    CHECK(data["pre"].value("solo", false));
    CHECK(data["after"]["pending"] == "none");
    CHECK(data["after"]["striker"] == 0);
    CHECK(data["after"]["scores"] == json::array({0, 0}));
    CHECK(rejudge(data, scenario::rig().table) == "");

    // The line's own solo is what makes it so: without it the stroke is a match's and judges otherwise.
    json as_match = data;
    as_match["pre"].erase("solo");
    CHECK(rejudge(as_match, scenario::rig().table) != "");

    // A red hit first, nothing potted.
    ShotFacts facts = scenario::quiet_facts(pre);
    facts.first_hit = {scenario::place_of(pre, Ball::red, 0)};
    facts.first_hit_t = 0.8;
    facts.closest_gap_m[std::size_t(facts.first_hit[0])] = 0.0;
    facts.cue_travel_m = 2.4;
    facts.object_travel_m = 0.9;
    data = decision_data(pre, {}, facts);
    CHECK(data["after"]["striker"] == 0);
    CHECK(rejudge(data, scenario::rig().table) == "");
}

TEST_CASE("solo 9: a stroke retaken after a rewind repeats its stroke number, and each line still judges again") {
    const FrameState pre = solo_full_table();
    const json first = decision_data(pre, {}, scenario::quiet_facts(pre));

    ShotFacts facts = scenario::quiet_facts(pre);
    facts.first_hit = {scenario::place_of(pre, Ball::red, 3)};
    facts.first_hit_t = 0.7;
    facts.closest_gap_m[std::size_t(facts.first_hit[0])] = 0.0;
    facts.cue_travel_m = 2.1;
    const json retaken = decision_data(pre, {}, facts);

    CHECK(first["pre"]["strokes"] == retaken["pre"]["strokes"]);
    CHECK(first["post_hash"] != retaken["post_hash"]);
    CHECK(rejudge(first, scenario::rig().table) == "");
    CHECK(rejudge(retaken, scenario::rig().table) == "");
}
