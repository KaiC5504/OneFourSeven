#include <doctest/doctest.h>

#include <functional>
#include <memory>
#include <string>
#include <vector>

#include "ofs/log.hpp"
#include "ofs/log_schema.hpp"
#include "ofs/rules/match.hpp"
#include "ofs/rules/rules_log.hpp"
#include "ofs/rules/serialize.hpp"

#include "test_engine_support.hpp"

using namespace ofs::rules;
using nlohmann::json;

namespace {

struct Capture : ofs::log::Sink {
    std::vector<ofs::log::Event> events;
    void write(const ofs::log::Event& event, const std::string&) override { events.push_back(event); }
};

std::vector<ofs::log::Event> logged(const std::function<void()>& emit) {
    auto sink = std::make_shared<Capture>();
    ofs::log::Logger::instance().clear_sinks();
    ofs::log::Logger::instance().add_sink(sink);
    emit();
    ofs::log::Logger::instance().clear_sinks();
    return sink->events;
}

ofs::log::Event only(const std::vector<ofs::log::Event>& events, const std::string& name) {
    std::vector<ofs::log::Event> found;
    for (const ofs::log::Event& e : events) {
        if (e.event == name) found.push_back(e);
    }
    REQUIRE_MESSAGE(found.size() == 1, name);
    return found[0];
}

const json& schema() {
    static const json s = ofs::log::load_schema(OFS_CORE_DATA_DIR "/log_schema.json");
    return s;
}

MatchConfig solo_config(std::uint64_t seed = 20261203) {
    MatchConfig c;
    c.solo = true;
    c.seed = seed;
    return c;
}

FrameState read_frame(const json& j) {
    FrameState back;
    std::string error;
    REQUIRE_MESSAGE(frame_from_json(json::parse(j.dump()), back, error), error);
    return back;
}

}  // namespace

TEST_CASE("solo is in a frame's JSON only when true, and reads back") {
    FrameState s = engine_test::open_table();
    const json two_player = frame_json(s);
    const std::string two_player_hash = frame_hash(s);
    CHECK_FALSE(two_player.contains("solo"));
    CHECK_FALSE(read_frame(two_player).solo);

    s.solo = true;
    const json alone = frame_json(s);
    CHECK(alone["solo"] == true);
    CHECK(frame_hash(s) != two_player_hash);
    const FrameState back = read_frame(alone);
    CHECK(back.solo);
    CHECK(frame_json(back) == alone);

    // Written false by hand it reads as false, and the frame is the two-player one again.
    json written = alone;
    written["solo"] = false;
    CHECK(frame_hash(read_frame(written)) == two_player_hash);

    written["solo"] = "yes";
    FrameState refused;
    std::string error;
    CHECK_FALSE(frame_from_json(written, refused, error));
    CHECK(error == "solo: want true or false");

    // The frame a decision keeps is read the same way.
    MatchState m = start_match(solo_config(), scenario::rig().params);
    json match = match_json(m);
    match["frame"]["solo"] = 1;
    MatchState bad;
    CHECK_FALSE(match_from_json(match, bad, error));
    CHECK(error == "frame.solo: want true or false");
}

TEST_CASE("solo is in a config's JSON only when true, and reads back") {
    MatchConfig c;
    CHECK_FALSE(config_json(c).contains("solo"));
    MatchConfig back;
    std::string error;
    REQUIRE_MESSAGE(config_from_json(json::parse(config_json(c).dump()), back, error), error);
    CHECK_FALSE(back.solo);

    c = solo_config();
    const json j = config_json(c);
    CHECK(j["solo"] == true);
    REQUIRE_MESSAGE(config_from_json(json::parse(j.dump()), back, error), error);
    CHECK(back.solo);
    CHECK(config_json(back) == j);

    json bad = j;
    bad["solo"] = "true";
    CHECK_FALSE(config_from_json(bad, back, error));
    CHECK(error == "solo: want true or false");
}

TEST_CASE("a solo match is one frame for player 0, whatever the lots or the breaker asked for") {
    MatchConfig c = solo_config();
    std::string error;
    c.best_of = 3;
    CHECK_FALSE(valid_config(c, error));
    CHECK(error == "best_of: a frame played alone is best of 1, not 3");

    for (const int first_breaker : {-1, 0, 1}) {
        for (std::uint64_t seed = 1; seed <= 8; ++seed) {
            CAPTURE(first_breaker);
            CAPTURE(seed);
            c = solo_config(seed);
            c.first_breaker = first_breaker;
            REQUIRE_MESSAGE(valid_config(c, error), error);
            const MatchState m = start_match(c, scenario::rig().params);
            CHECK(m.breaker == 0);
            CHECK(m.frame.striker == 0);
            CHECK(m.frame.solo);
            CHECK(m.frame.cue_in_hand);

            MatchState back;
            REQUIRE_MESSAGE(match_from_json(json::parse(match_json(m).dump()), back, error), error);
            CHECK(back.config.solo);
            CHECK(back.frame.solo);
            CHECK(frame_hash(back.frame) == frame_hash(m.frame));
        }
    }
}

TEST_CASE("frame_view_json in a solo frame carries solo and the highest break, the break in progress counted") {
    FrameState s = engine_test::open_table();
    s.stats[0].highest_break = 12;
    s.break_points = 5;
    const json two_player = frame_view_json(s);
    CHECK_FALSE(two_player.contains("solo"));
    CHECK_FALSE(two_player.contains("highest_break"));

    s.solo = true;
    json view = frame_view_json(s);
    CHECK(view["solo"] == true);
    CHECK(view["highest_break"] == 12);
    CHECK(view["view"]["options"] == json::array({json::array(), json::array()}));

    s.break_points = 20;
    view = frame_view_json(s);
    CHECK(view["highest_break"] == 20);
    // What the view adds is not part of the frame.
    CHECK(frame_hash(read_frame(view)) == frame_hash(s));
}

TEST_CASE("match.started of a solo match carries solo in its config and beside it") {
    const MatchState m = start_match(solo_config(), scenario::rig().params);
    const json context = {{"match_id", "solo-1"}};
    const ofs::log::Event line = only(logged([&] { log_match_started(m, context); }), "match.started");
    const auto problem = ofs::log::check(line, schema());
    CHECK_MESSAGE(!problem, problem.value_or(""));
    CHECK(line.data["config"]["solo"] == true);
    CHECK(line.data["config"] == config_json(m.config));
    CHECK(line.data["solo"] == true);
    CHECK(line.data["breaker"] == 0);

    MatchConfig two;
    two.seed = 20261203;
    const ofs::log::Event plain =
        only(logged([&] { log_match_started(start_match(two, scenario::rig().params), context); }),
             "match.started");
    CHECK_FALSE(plain.data.contains("solo"));
    CHECK_FALSE(plain.data["config"].contains("solo"));
    CHECK(plain.data.size() == 3);
}

TEST_CASE("a solo stroke's rules.decision judges again as a solo stroke, and not as a two-player one") {
    const scenario::Rig& rig = scenario::rig();
    FrameState pre = engine_test::open_table();
    pre.solo = true;
    const ShotFacts facts = scenario::quiet_facts(pre);
    const Judgement j = judge(pre, {}, facts, *rig.oracle, rig.ref);
    REQUIRE(j.penalty == 4);

    const json context = {{"match_id", "solo-1"}, {"frame", 1}, {"shot_id", "s1"}};
    const ofs::log::Event line =
        only(logged([&] { log_decision(pre, {}, facts, j, rig.ref, context); }), "rules.decision");
    const auto problem = ofs::log::check(line, schema());
    CHECK_MESSAGE(!problem, problem.value_or(""));
    CHECK(line.data["pre"]["solo"] == true);
    CHECK(line.data["after"]["scores"] == json::array({0, 0}));
    CHECK(line.data["after"]["striker"] == 0);
    CHECK(line.data["after"]["pending"] == "none");
    CHECK(rejudge(line.data, rig.table) == "");

    json two_player = line.data;
    two_player["pre"].erase("solo");
    CHECK_FALSE(rejudge(two_player, rig.table).empty());
}
