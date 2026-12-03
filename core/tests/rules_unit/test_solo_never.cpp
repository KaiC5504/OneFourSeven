#include <doctest/doctest.h>

#include <string>
#include <utility>
#include <vector>

#include "ofs/rules/match.hpp"
#include "test_solo_support.hpp"

using namespace ofs::rules;
using namespace ofs::rules::engine_test;
using namespace ofs::rules::solo_test;
using nlohmann::json;

namespace {

const ofs::phys::PhysicsParams kParams{};

// A legal safety off the first ball on that moves the object balls `travel` metres in all.
Judgement safety(const FrameState& s, double travel = 0.1) {
    ShotFacts f = hit(s, places_on(s).front());
    f.object_travel_m = travel;
    return judged(s, f);
}

void check_no_stalemate(const Judgement& j) {
    CHECK_FALSE(has_call(j.calls, CallKind::rerack_offer));
    CHECK_FALSE(has_call(j.calls, CallKind::rerack));
    CHECK_FALSE(j.post.restart);
    CHECK(j.post.pending == Pending::none);
    CHECK(j.post.rerack_accepted == -1);
    CHECK_FALSE(j.post.over);
}

FrameState black_only(int score0, int score1) {
    FrameState s = colours_left({Ball::black});
    s.scores = {score0, score1};
    s.seed = 2026;
    s.strokes = 60;
    return s;
}

MatchConfig solo_config() {
    MatchConfig c;
    c.best_of = 1;
    c.first_breaker = 0;
    c.seed = 147;
    c.solo = true;
    return c;
}

// Positions where a match would offer player 0 or 1 a choice of some kind, marked solo.
std::vector<std::pair<std::string, FrameState>> solo_positions() {
    std::vector<std::pair<std::string, FrameState>> out;
    // Marked here as well, so this holds apart from start_match (solo 1).
    out.emplace_back("the break-off", solo(start_match(solo_config(), kParams).frame));

    FrameState open = solo(open_table(10));
    open.concede_any_time = {true, true};
    out.emplace_back("an open table, conceding allowed at any time", open);

    out.emplace_back("only the black left, sixty ahead", solo(black_only(60, 0)));

    FrameState far_behind = solo(open_table(3));
    far_behind.scores = {10, 70};
    out.emplace_back("player 0 needing penalty points", far_behind);

    const FrameState reds = solo(open_table(15));
    ShotFacts f = hit(reds, Ball::red, 0);
    in_off(f);
    out.emplace_back("after an in-off", judged(reds, f).post);
    out.emplace_back("after a stroke that hit nothing", judged(reds, scenario::quiet_facts(reds)).post);

    FrameState quiet = solo(open_table(6));
    quiet.quiet_strokes = 12;
    out.emplace_back("twelve quiet strokes on the count", quiet);
    return out;
}

}  // namespace

TEST_CASE("solo 6: the final black potted to level the scores is the end, never a re-spotted black") {
    // black_only(40, 47) is the match's re-spotted black: 47 all after the pot.
    const FrameState s = solo(black_only(40, 47));
    const Judgement j = judged(s, potting(s, Ball::black));
    CHECK_FALSE(j.post.respotted_black);
    CHECK_FALSE(has_call(j.calls, CallKind::respotted_black));
    CHECK(j.post.pending == Pending::none);
    CHECK(j.post.over);
    CHECK(j.post.winner == 0);
    CHECK(j.post.end_reason == EndReason::black);
}

TEST_CASE("solo 6: a foul on the final black that would level a match brings no re-spotted black") {
    const FrameState s = solo(black_only(47, 40));
    ShotFacts f = scenario::quiet_facts(s);
    f.rest[1] = {0.7, 0.3};
    Judgement j = judged(s, f);
    CHECK(j.penalty == 7);
    CHECK_FALSE(j.post.respotted_black);
    CHECK_FALSE(has_call(j.calls, CallKind::respotted_black));
    CHECK_FALSE(j.post.over);
    CHECK(j.post.scores == std::array<int, 2>{47, 40});
    CHECK(j.post.balls[1].pos.x == 0.7);
    check_nothing_pending(j.post);

    ShotFacts g = hit(s, Ball::black);
    pot(g, at(s, Ball::black));
    in_off(g);
    j = judged(s, g);
    CHECK_FALSE(j.post.respotted_black);
    CHECK_FALSE(has_call(j.calls, CallKind::respotted_black));
    CHECK_FALSE(j.post.over);
    CHECK(on_spot(j.post, Ball::black));
    check_nothing_pending(j.post);
}

TEST_CASE("solo 6: quiet strokes are not counted and bring no re-rack offer, however many") {
    FrameState s = solo(open_table(6));
    for (int i = 0; i < 30; ++i) {
        CAPTURE(i);
        const Judgement j = safety(s);
        REQUIRE(j.fouls.empty());
        check_no_stalemate(j);
        CHECK(j.post.quiet_strokes == 0);
        CHECK(j.post.striker == 0);
        s = j.post;
    }
    CHECK(s.strokes == 30);
}

TEST_CASE("solo 6: a frame already at the match's offer, or past an objection, offers and restarts nothing") {
    FrameState s = solo(open_table(6));
    s.quiet_strokes = 11;
    check_no_stalemate(safety(s));

    s.quiet_strokes = 12;
    check_no_stalemate(safety(s));

    // In a match a refusal leaves six strokes for the position to change; the last quiet one restarts.
    s.quiet_strokes = 17;
    s.rerack_deadline = 1;
    check_no_stalemate(safety(s));

    // The anti-goal: the match still offers.
    FrameState match = open_table(6);
    match.quiet_strokes = 11;
    const Judgement offered = safety(match);
    CHECK(offered.post.pending == Pending::rerack);
    CHECK(has_call(offered.calls, CallKind::rerack_offer));
}

TEST_CASE("solo 6: missing the reds again and again brings no miss, no warning and never loses the frame") {
    FrameState s = solo(open_table(6));
    s.scores = {30, 0};
    for (int i = 0; i < 6; ++i) {
        CAPTURE(i);
        const Judgement j = judged(s, scenario::quiet_facts(s));
        CHECK(j.penalty == 4);
        CHECK_FALSE(j.miss);
        CHECK_FALSE(has_call(j.calls, CallKind::miss));
        CHECK_FALSE(has_call(j.calls, CallKind::warning));
        CHECK_FALSE(has_call(j.calls, CallKind::frame_over));
        CHECK_FALSE(j.post.over);
        CHECK(j.post.scores == std::array<int, 2>{30, 0});
        check_nothing_pending(j.post);
        s = j.post;
    }
    CHECK(s.stats[0].fouls == 6);
    CHECK(s.stats[0].misses == 0);
}

TEST_CASE("solo 6: a frame carrying a warned miss run is not lost by a further miss, and the run is cleared") {
    // In a match this is the third miss after the warning: the frame to player 1 (S3.14(d)(ii)).
    FrameState s = solo(open_table(6));
    s.scores = {50, 0};
    s.miss_run = 2;
    s.miss_streak = 2;
    s.miss_warned = true;
    s.last_miss = true;
    s.last_penalty = 7;
    const Judgement j = judged(s, scenario::quiet_facts(s));
    CHECK(j.penalty == 4);
    CHECK_FALSE(j.miss);
    CHECK_FALSE(j.post.over);
    CHECK(j.post.end_reason == EndReason::none);
    CHECK_FALSE(has_call(j.calls, CallKind::frame_over));
    CHECK(j.post.last_penalty == 4);
    check_nothing_pending(j.post);

    // The anti-goal: the match loses it.
    FrameState match = s;
    match.solo = false;
    CHECK(judged(match, scenario::quiet_facts(match)).post.end_reason == EndReason::three_misses);
}

TEST_CASE("solo 7: decide refuses every kind for either player, and the frame is as it was") {
    FakeOracle oracle;
    for (const auto& [name, position] : solo_positions()) {
        CAPTURE(name);
        REQUIRE(position.solo);
        for (int kind = 0; kind <= int(DecisionKind::concede_match); ++kind) {
            for (int player = 0; player < 2; ++player) {
                CAPTURE(decision_name(DecisionKind(kind)));
                CAPTURE(player);
                FrameState s = position;
                std::vector<Call> calls;
                std::string error;
                CHECK_FALSE(decide(s, {DecisionKind(kind), player}, oracle, RefParams{}, calls, error));
                CHECK_FALSE(error.empty());
                CHECK(unchanged(s, position));
                CHECK_FALSE(has_call(calls, CallKind::frame_over));
            }
        }
    }
}

TEST_CASE("solo 7: nothing is offered to either player, so the frame view shows no choices") {
    for (const auto& [name, position] : solo_positions()) {
        CAPTURE(name);
        CHECK(options(position, 0).empty());
        CHECK(options(position, 1).empty());
        const json view = frame_view_json(position)["view"];
        CHECK(view["options"] == json::array({json::array(), json::array()}));
    }
}

TEST_CASE("solo 7: match_decide refuses too, and the match is as it was") {
    MatchConfig c = solo_config();
    c.concede_any_time = {true, true};
    const MatchState started = start_match(c, kParams);
    const json before = match_json(started);
    const scenario::Rig& rig = scenario::rig();
    for (const DecisionKind kind : {DecisionKind::concede_frame, DecisionKind::concede_match, DecisionKind::claim_frame,
                                    DecisionKind::play}) {
        CAPTURE(decision_name(kind));
        MatchState m = started;
        std::vector<Call> calls;
        MatchEvent event = MatchEvent::frame_ended;
        std::string error;
        CHECK_FALSE(match_decide(m, {kind, 0}, *rig.oracle, rig.ref, rig.params, calls, event, error));
        CHECK(event == MatchEvent::none);
        CHECK_FALSE(error.empty());
        CHECK(match_json(m) == before);
        CHECK_FALSE(m.over);
    }
}

TEST_CASE("solo 7: the anti-goal, in a match the same positions still offer their choices") {
    FrameState open = open_table(10);
    open.concede_any_time = {true, true};
    CHECK(listed(options(open, 0), DecisionKind::concede_frame));

    CHECK(listed(options(black_only(60, 0), 0), DecisionKind::claim_frame));

    const FrameState reds = open_table(15);
    ShotFacts f = hit(reds, Ball::red, 0);
    in_off(f);
    CHECK(options(judged(reds, f).post, 1) == std::vector<DecisionKind>{DecisionKind::play, DecisionKind::play_again});
}
