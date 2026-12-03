#pragma once

// For the solo frame's tests, written from docs/practice-progress.md ("The solo frame, exactly")
// without sight of the engine's change: the engine tests' hand-made facts and fake oracle, frames
// marked solo, the checks every solo stroke shares, and the fouls the engine knows as cases that
// can be judged both alone and in a match.

#include <doctest/doctest.h>

#include <string>
#include <vector>

#include "ofs/rules/serialize.hpp"
#include "test_engine_support.hpp"

namespace ofs::rules::solo_test {

using engine_test::FakeOracle;

inline FrameState solo(FrameState s) {
    s.solo = true;
    return s;
}

inline Judgement judged(const FrameState& s, const ShotFacts& f, ShotInput input = {},
                        const FakeOracle& oracle = FakeOracle{}) {
    return judge(s, input, f, oracle, RefParams{});
}

// That ball hit first and potted, an attempt as observe marks one that drops.
inline ShotFacts potting(const Position& p, Ball b, int index = 0) {
    ShotFacts f = engine_test::hit(p, b, index);
    f.pot_attempt = true;
    engine_test::pot(f, engine_test::at(p, b, index));
    return f;
}

// What an incoming player would have on: a red while one remains, else the lowest colour.
inline BallOn incoming_on(const Position& p) {
    Ball lowest = Ball::black;
    for (const BallOnTable& b : p.balls) {
        if (b.ball == Ball::red) return {OnKind::red, Ball::yellow};
        if (b.ball != Ball::cue && table::ball_value(b.ball) < table::ball_value(lowest)) lowest = b.ball;
    }
    return {OnKind::colour, lowest};
}

inline bool on_spot(const Position& p, Ball colour) {
    const int place = engine_test::at(p, colour);
    if (place < 0) return false;
    const Vec2 pos = p.balls[std::size_t(place)].pos;
    return pos.x == table::spot(colour).x && pos.y == table::spot(colour).y;
}

inline bool cue_at_default(const Position& p) {
    const Vec2 cue = p.balls[std::size_t(p.cue_ball)].pos;
    return cue.x == table::default_cue_ball_position().x && cue.y == table::default_cue_ball_position().y;
}

// A legal place in the D for the fake oracle, clear of the baulk colours on their spots.
inline Vec2 in_the_d() { return {table::baulk_line_x() - 0.1, 0.05}; }

// solo 1, 4: player 0 still at the table, nothing for anybody to choose, no miss counted towards a
// warning, no position kept for a replace.
inline void check_nothing_pending(const FrameState& post) {
    CHECK(post.solo);
    CHECK(post.striker == 0);
    CHECK(post.pending == Pending::none);
    CHECK_FALSE(post.free_ball);
    CHECK_FALSE(post.last_miss);
    CHECK(post.miss_run == 0);
    CHECK(post.miss_streak == 0);
    CHECK_FALSE(post.miss_warned);
    CHECK(post.original.balls.empty());
}

// solo 1: player 1 has nothing and is given nothing.
inline void check_nobody_else(const FrameState& post) {
    CHECK(post.scores[1] == 0);
    CHECK(engine_test::same(post.stats[1], PlayerStats{}));
}

// Every member the same, the two the engine tests' same() leaves out included.
inline bool unchanged(const FrameState& a, const FrameState& b) {
    return engine_test::same(a, b) && a.solo == b.solo && a.miss_streak == b.miss_streak &&
           frame_json(a) == frame_json(b);
}

inline FrameState colour_of_choice(int reds = 14) {
    FrameState s = engine_test::open_table(reds);
    s.on = {OnKind::any_colour, Ball::yellow};
    s.break_points = 1;
    return s;
}

// The cue ball moved up against that ball, beside it and clear of the others.
inline FrameState touching(FrameState s, int place) {
    const Vec2 pos = s.balls[std::size_t(place)].pos;
    s.balls[std::size_t(s.cue_ball)].pos = {pos.x, pos.y - table::kBallDiameter};
    return s;
}

// A foul stroke as the engine's fouls tests make it. `pre` is not solo: a test marks it, or not.
struct FoulCase {
    std::string name;
    FrameState pre;
    ShotInput input;
    ShotFacts facts;
    FoulKind kind;  // the foul the penalty is for, listed first
    int penalty;
};

// Every foul the engine can see in a frame where no free ball is ever called. Player 0 is mid-break
// with points on the board, so a score that moves shows.
inline std::vector<FoulCase> foul_cases() {
    using engine_test::at;
    using engine_test::colours_left;
    using engine_test::hit;
    using engine_test::in_off;
    using engine_test::open_table;
    using engine_test::pot;
    using scenario::nominate;
    using scenario::quiet_facts;

    const auto scoring = [](FrameState s, int score, int run) {
        s.scores = {score, 0};
        s.break_points = run;
        s.stats[0].highest_break = run;
        s.stats[0].shots = 9;
        s.strokes = 9;
        return s;
    };
    const FrameState reds = scoring(open_table(15), 20, 20);
    FrameState choice = scoring(colour_of_choice(), 21, 21);
    choice.on = {OnKind::any_colour, Ball::yellow};
    const FrameState blue_on = scoring(colours_left({Ball::blue, Ball::pink, Ball::black}), 60, 12);
    const FrameState all_colours = scoring(
        colours_left({Ball::yellow, Ball::green, Ball::brown, Ball::blue, Ball::pink, Ball::black}), 40, 0);
    const FrameState last_red = scoring(open_table(1), 70, 14);

    std::vector<FoulCase> out;
    out.push_back({"no ball hit, red on", reds, {}, quiet_facts(reds), FoulKind::no_hit, 4});
    out.push_back({"no ball hit, the blue on", blue_on, {}, quiet_facts(blue_on), FoulKind::no_hit, 5});
    out.push_back({"the blue hit first, red on", reds, {}, hit(reds, Ball::blue), FoulKind::first_hit_not_on, 5});
    out.push_back({"blue declared, the pink hit first", choice, nominate(Ball::blue), hit(choice, Ball::pink),
                   FoulKind::first_hit_not_on, 6});
    {
        ShotFacts f = hit(reds, Ball::red, 2);
        pot(f, at(reds, Ball::red, 2));
        pot(f, at(reds, Ball::pink));
        out.push_back({"a red and the pink potted, red on", reds, {}, f, FoulKind::pot_not_on, 6});
    }
    {
        ShotFacts f = hit(last_red, Ball::red, 0);
        pot(f, at(last_red, Ball::red, 0));
        pot(f, at(last_red, Ball::pink));
        out.push_back({"the last red and the pink potted, red on", last_red, {}, f, FoulKind::pot_not_on, 6});
    }
    {
        ShotFacts f = hit(reds, Ball::red, 0);
        in_off(f);
        out.push_back({"in-off from a red", reds, {}, f, FoulKind::in_off, 4});
    }
    {
        ShotFacts f = hit(choice, Ball::black);
        pot(f, at(choice, Ball::black));
        in_off(f);
        out.push_back({"the declared black and the cue ball potted", choice, nominate(Ball::black), f,
                       FoulKind::in_off, 7});
    }
    {
        ShotFacts f = hit(reds, Ball::red, 0);
        f.first_hit.push_back(at(reds, Ball::black));
        out.push_back({"a red and the black hit at once", reds, {}, f, FoulKind::simultaneous_hit, 7});
    }
    {
        ShotFacts f = hit(reds, Ball::red, 0);
        f.push = true;
        pot(f, at(reds, Ball::red, 0));
        out.push_back({"a push on a red that drops", reds, {}, f, FoulKind::push_stroke, 4});
    }
    {
        const FrameState against = touching(reds, 3);
        ShotFacts f = hit(against, 3);
        f.touching_moved = {3};
        out.push_back({"a touching red moved as the cue ball left", against, {}, f, FoulKind::push_stroke, 4});
    }
    out.push_back({"a red played at with a colour of choice on, none declared", choice, {},
                   hit(choice, Ball::red, 0), FoulKind::reds_in_succession, 7});
    out.push_back({"a colour of choice on, nothing declared, nothing hit", choice, {}, quiet_facts(choice),
                   FoulKind::before_nominating, 7});
    {
        ShotFacts f = hit(all_colours, Ball::yellow);
        pot(f, at(all_colours, Ball::yellow));
        in_off(f);
        out.push_back({"the yellow and the cue ball potted, colours in order", all_colours, {}, f, FoulKind::in_off,
                       4});
    }
    {
        ShotFacts f = hit(reds, Ball::blue);
        pot(f, at(reds, Ball::black));
        in_off(f);
        out.push_back({"the blue hit, the black and the cue ball potted", reds, {}, f, FoulKind::pot_not_on, 7});
    }
    return out;
}

// solo 4: everything a foul in a solo frame must leave, the case being `c` judged with solo set.
inline void check_solo_foul(const FoulCase& c, const Judgement& j) {
    CAPTURE(c.name);
    REQUIRE_FALSE(j.fouls.empty());
    CHECK(j.fouls[0].kind == c.kind);
    CHECK(j.penalty == c.penalty);
    REQUIRE_FALSE(j.calls.empty());
    CHECK(j.calls[0].kind == CallKind::foul);
    CHECK(j.calls[0].value == c.penalty);
    CHECK(j.calls[0].detail == std::string(foul_name(c.kind)));
    CHECK_FALSE(j.miss);
    for (const CallKind never : {CallKind::miss, CallKind::free_ball, CallKind::warning, CallKind::respotted_black,
                                 CallKind::rerack_offer, CallKind::rerack, CallKind::frame_over}) {
        CAPTURE(call_name(never));
        CHECK_FALSE(scenario::has_call(j.calls, never));
    }

    const FrameState& post = j.post;
    check_nothing_pending(post);
    check_nobody_else(post);
    CHECK(j.points == 0);
    CHECK(post.scores == c.pre.scores);
    CHECK(post.break_points == 0);
    CHECK(post.last_penalty == c.penalty);
    CHECK_FALSE(post.over);
    CHECK(post.end_reason == EndReason::none);
    CHECK(post.stats[0].fouls == c.pre.stats[0].fouls + 1);
    CHECK(post.stats[0].misses == 0);
    CHECK(post.stats[0].shots == c.pre.stats[0].shots + 1);
    CHECK(post.stats[0].points_from_fouls == 0);
    CHECK(post.stats[0].highest_break == c.pre.stats[0].highest_break);
    CHECK(post.strokes == c.pre.strokes + 1);
    CHECK(engine_test::same(post.on, incoming_on(post)));

    for (const Pot& p : c.facts.pots) {
        const BallOnTable& b = c.pre.balls[std::size_t(p.ball)];
        CAPTURE(table::ball_name(b.ball));
        if (b.ball == Ball::red) {
            CHECK(engine_test::at(post, Ball::red, b.index) == -1);
        } else {
            CHECK(on_spot(post, b.ball));
        }
    }
    CHECK(post.cue_in_hand == c.facts.cue_potted);
    if (c.facts.cue_potted) {
        CHECK(cue_at_default(post));
        CHECK(post.touching.empty());
    }
}

// The anti-goal: the same stroke in a match passes the turn, gives the penalty to player 1 and
// leaves player 1 the choice, the position before it kept.
inline void check_match_foul(const FoulCase& c, const Judgement& j) {
    CAPTURE(c.name);
    CHECK_FALSE(j.post.solo);
    REQUIRE_FALSE(j.fouls.empty());
    CHECK(j.fouls[0].kind == c.kind);
    CHECK(j.penalty == c.penalty);
    CHECK(j.post.pending == Pending::after_foul);
    CHECK(j.post.striker == 1);
    CHECK(j.post.decider == 1);
    CHECK(j.post.offender == 0);
    CHECK(j.post.scores[0] == c.pre.scores[0]);
    CHECK(j.post.scores[1] == c.pre.scores[1] + c.penalty);
    CHECK(j.post.stats[1].points_from_fouls == c.penalty);
    CHECK(j.post.break_points == 0);
    CHECK(engine_test::same(j.post.original, c.pre));
    CHECK(engine_test::listed(options(j.post, 1), DecisionKind::play));
    CHECK(engine_test::listed(options(j.post, 1), DecisionKind::play_again));
}

}  // namespace ofs::rules::solo_test
