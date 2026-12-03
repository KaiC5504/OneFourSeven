#include <doctest/doctest.h>

#include <algorithm>
#include <string>
#include <vector>

#include "test_solo_support.hpp"

using namespace ofs::rules;
using namespace ofs::rules::engine_test;
using namespace ofs::rules::solo_test;
namespace table = ofs::table;

TEST_CASE("solo 4: every foul is called with its penalty, nobody scores, and he plays on with nothing pending") {
    for (const FoulCase& c : foul_cases()) {
        CAPTURE(c.name);
        check_solo_foul(c, judged(solo(c.pre), c.facts, c.input));
    }
}

TEST_CASE("solo 4: a foul is called as in a match: the same fouls, the same balls, the same ball on") {
    for (const FoulCase& c : foul_cases()) {
        CAPTURE(c.name);
        const Judgement alone = judged(solo(c.pre), c.facts, c.input);
        const Judgement match = judged(c.pre, c.facts, c.input);
        REQUIRE(alone.fouls.size() == match.fouls.size());
        for (std::size_t i = 0; i < alone.fouls.size(); ++i) {
            CAPTURE(i);
            CHECK(alone.fouls[i].kind == match.fouls[i].kind);
            CHECK(alone.fouls[i].value == match.fouls[i].value);
            CHECK(alone.fouls[i].ball == match.fouls[i].ball);
        }
        CHECK(alone.penalty == match.penalty);
        CHECK(alone.nominated.has_nomination == match.nominated.has_nomination);
        CHECK(alone.spotted.size() == match.spotted.size());
        CHECK(same(static_cast<const Position&>(alone.post), static_cast<const Position&>(match.post)));
        CHECK(alone.post.stats[0].fouls == match.post.stats[0].fouls);
        CHECK(alone.post.stats[0].shots == match.post.stats[0].shots);
        CHECK(alone.post.strokes == match.post.strokes);
        CHECK(alone.post.last_penalty == match.post.last_penalty);
    }
}

TEST_CASE("solo 4: the stroke after any foul is judged as any other: a pot scores and starts a break") {
    for (const FoulCase& c : foul_cases()) {
        CAPTURE(c.name);
        FrameState s = judged(solo(c.pre), c.facts, c.input).post;
        if (s.cue_in_hand) {
            FakeOracle oracle;
            std::string error;
            REQUIRE_MESSAGE(place_cue_ball(s, in_the_d(), oracle, error), error);
            CHECK_FALSE(s.cue_in_hand);
            CHECK(s.balls[std::size_t(s.cue_ball)].pos.x == in_the_d().x);
        }
        REQUIRE(s.on.kind != OnKind::any_colour);
        const Ball target = s.on.kind == OnKind::red ? Ball::red : s.on.colour;
        int index = 0;
        if (target == Ball::red) {
            while (at(s, Ball::red, index) < 0) ++index;
        }
        const Judgement j = judged(s, potting(s, target, index));
        CHECK(j.fouls.empty());
        CHECK(j.points == table::ball_value(target));
        CHECK(j.post.scores[0] == c.pre.scores[0] + table::ball_value(target));
        CHECK(j.post.break_points == table::ball_value(target));
        CHECK(j.post.stats[0].highest_break == std::max(c.pre.stats[0].highest_break, table::ball_value(target)));
        check_nothing_pending(j.post);
        check_nobody_else(j.post);
    }
}

TEST_CASE("solo 4: no ball hit with a clear path to a red is a foul, not FOUL AND A MISS") {
    // In a match this is the television standard's miss (S3.14(c)), with replace offered and the run started.
    FrameState s = solo(open_table(6));
    s.scores = {33, 0};
    s.break_points = 9;
    const Judgement j = judged(s, scenario::quiet_facts(s));
    CHECK(j.penalty == 4);
    CHECK_FALSE(j.miss);
    CHECK(kinds(j.calls) == std::vector<CallKind>{CallKind::foul});
    CHECK(j.post.stats[0].misses == 0);
    CHECK(j.post.scores == std::array<int, 2>{33, 0});
    check_nothing_pending(j.post);
    CHECK(options(j.post, 0).empty());
    CHECK(options(j.post, 1).empty());
}

TEST_CASE("solo 4: a foul that leaves him snookered brings no free ball") {
    FakeOracle oracle;
    oracle.is_snookered = true;
    const FrameState s = solo(open_table(3));
    Judgement j = judged(s, scenario::quiet_facts(s), {}, oracle);
    CHECK_FALSE(j.post.free_ball);
    CHECK_FALSE(has_call(j.calls, CallKind::free_ball));
    CHECK(nominations(j.post).empty());
    check_nothing_pending(j.post);

    // From in hand too (S2.17(a) in a match).
    ShotFacts f = hit(s, Ball::red, 0);
    in_off(f);
    j = judged(s, f, {}, oracle);
    CHECK_FALSE(j.post.free_ball);
    CHECK_FALSE(has_call(j.calls, CallKind::free_ball));
    CHECK(j.post.cue_in_hand);
    check_nothing_pending(j.post);
}

TEST_CASE("solo 4: after an in-off the cue ball is his to place in the D, and only there") {
    FrameState s = solo(open_table(15));
    ShotFacts f = hit(s, Ball::red, 0);
    in_off(f);
    s = judged(s, f).post;
    REQUIRE(s.cue_in_hand);
    CHECK(cue_at_default(s));

    FakeOracle oracle;
    std::string error;
    FrameState outside = s;
    CHECK_FALSE(place_cue_ball(outside, {0.5, 0.0}, oracle, error));
    CHECK_FALSE(error.empty());
    CHECK(unchanged(outside, s));

    error.clear();
    REQUIRE_MESSAGE(place_cue_ball(s, in_the_d(), oracle, error), error);
    CHECK(s.striker == 0);
    const Judgement j = judged(s, potting(s, Ball::red, 1));
    CHECK(j.points == 1);
    CHECK_FALSE(j.post.cue_in_hand);
}

TEST_CASE("solo 4: a colour of choice fouled leaves a red on, then the lowest colour once the reds are gone") {
    FrameState s = solo(colour_of_choice(3));
    Judgement j = judged(s, scenario::quiet_facts(s), scenario::nominate(Ball::pink));
    CHECK(j.penalty == 6);
    CHECK(j.post.on.kind == OnKind::red);
    check_nothing_pending(j.post);

    s = solo(colour_of_choice(0));
    j = judged(s, scenario::quiet_facts(s), scenario::nominate(Ball::pink));
    CHECK(j.penalty == 6);
    CHECK(j.post.on.kind == OnKind::colour);
    CHECK(j.post.on.colour == Ball::yellow);
    check_nothing_pending(j.post);
}

TEST_CASE("solo 4: the anti-goal, the same fouls in a match pass the turn, award the penalty and leave the choice") {
    for (const FoulCase& c : foul_cases()) {
        CAPTURE(c.name);
        check_match_foul(c, judged(c.pre, c.facts, c.input));
    }
}

TEST_CASE("solo 3, 5: the anti-goal, in a match a stroke that scores nothing passes the turn and a foul on the black ends the frame") {
    FrameState s = open_table(15);
    s.break_points = 12;
    Judgement j = judged(s, hit(s, Ball::red, 3));
    CHECK(j.post.striker == 1);
    CHECK(j.post.break_points == 0);

    s = colours_left({Ball::black});
    s.scores = {50, 46};
    j = judged(s, scenario::quiet_facts(s));
    CHECK(j.post.over);
    CHECK(j.post.winner == 1);
    CHECK(j.post.scores[1] == 53);

    // And the miss still is one.
    s = open_table(6);
    j = judged(s, scenario::quiet_facts(s));
    CHECK(j.miss);
    CHECK(j.post.last_miss);
    CHECK(j.post.miss_run == 1);
    CHECK(j.post.miss_streak == 1);
    CHECK(listed(options(j.post, 1), DecisionKind::replace));
}
