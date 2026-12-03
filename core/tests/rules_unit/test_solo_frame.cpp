#include <doctest/doctest.h>

#include <string>
#include <vector>

#include "ofs/rules/match.hpp"
#include "test_solo_support.hpp"

using namespace ofs::rules;
using namespace ofs::rules::engine_test;
using namespace ofs::rules::solo_test;
namespace table = ofs::table;

namespace {

const ofs::phys::PhysicsParams kParams{};

MatchConfig solo_config(std::uint64_t seed = 147, int first_breaker = -1) {
    MatchConfig c;
    c.best_of = 1;
    c.first_breaker = first_breaker;
    c.seed = seed;
    c.solo = true;
    return c;
}

FrameState black_only(int score0, int score1 = 0) {
    FrameState s = colours_left({Ball::black});
    s.scores = {score0, score1};
    s.stats[0].highest_break = 30;
    s.strokes = 60;
    return s;
}

void place(FrameState& s) {
    FakeOracle oracle;
    std::string error;
    REQUIRE_MESSAGE(place_cue_ball(s, in_the_d(), oracle, error), error);
}

// A legal pot of that ball, declared when a colour of choice is on; checks the stroke scored it and
// kept player 0 at the table.
FrameState potted(const FrameState& s, Ball b, int index = 0) {
    CAPTURE(table::ball_name(b));
    CAPTURE(index);
    const ShotInput input = s.on.kind == OnKind::any_colour ? scenario::nominate(b) : ShotInput{};
    const Judgement j = judged(s, potting(s, b, index), input);
    CHECK(j.fouls.empty());
    CHECK(j.points == table::ball_value(b));
    CHECK(j.post.striker == 0);
    CHECK(j.post.pending == Pending::none);
    CHECK(j.post.break_points == s.break_points + table::ball_value(b));
    return j.post;
}

}  // namespace

TEST_CASE("solo 1: valid_config takes a solo frame only as a best of 1") {
    std::string error;
    for (const int first_breaker : {-1, 0}) {
        CAPTURE(first_breaker);
        error.clear();
        CHECK_MESSAGE(valid_config(solo_config(147, first_breaker), error), error);
    }
    for (const int best_of : {3, 5, 7, 11, 35}) {
        CAPTURE(best_of);
        MatchConfig c = solo_config();
        c.best_of = best_of;
        error.clear();
        CHECK_FALSE(valid_config(c, error));
        CHECK_FALSE(error.empty());

        c.solo = false;
        error.clear();
        CHECK_MESSAGE(valid_config(c, error), error);
    }
    // What a match refuses, a solo frame refuses too.
    MatchConfig even = solo_config();
    even.best_of = 2;
    CHECK_FALSE(valid_config(even, error));
}

TEST_CASE("solo 1: start_match racks frame 1 for player 0, marked solo, nothing scored") {
    const MatchConfig c = solo_config(20261203);
    std::string error;
    REQUIRE_MESSAGE(valid_config(c, error), error);
    const MatchState m = start_match(c, kParams);

    CHECK(m.config.solo);
    CHECK(m.frame.solo);
    CHECK(m.frame_number == 1);
    CHECK(m.breaker == 0);
    CHECK(m.frame.striker == 0);
    CHECK(m.frames == std::array<int, 2>{0, 0});
    CHECK_FALSE(m.over);
    CHECK(m.history.empty());

    CHECK(m.frame.scores == std::array<int, 2>{0, 0});
    CHECK(m.frame.break_points == 0);
    CHECK(same(m.frame.stats[0], PlayerStats{}));
    CHECK(same(m.frame.stats[1], PlayerStats{}));
    CHECK(m.frame.strokes == 0);
    CHECK(m.frame.pending == Pending::none);
    CHECK_FALSE(m.frame.over);
    CHECK(m.frame.cue_in_hand);
    CHECK(m.frame.on.kind == OnKind::red);

    // The rack is the one a match with the same seed breaks from.
    MatchConfig match = c;
    match.solo = false;
    match.first_breaker = 0;
    const MatchState twin = start_match(match, kParams);
    CHECK(m.frame.seed == twin.frame.seed);
    CHECK(m.frame.seed == frame_seed(c, 1, 0));
    REQUIRE(m.frame.balls.size() == 22);
    CHECK(same(static_cast<const Position&>(m.frame), static_cast<const Position&>(twin.frame)));
}

TEST_CASE("solo 1: player 0 breaks whatever the lots would have drawn") {
    int match_breaks[2] = {0, 0};
    for (std::uint64_t seed = 0; seed < 64; ++seed) {
        CAPTURE(seed);
        const MatchState m = start_match(solo_config(seed, -1), kParams);
        CHECK(m.breaker == 0);
        CHECK(m.frame.striker == 0);
        CHECK(m.frame.solo);

        MatchConfig match = solo_config(seed, -1);
        match.solo = false;
        ++match_breaks[start_match(match, kParams).breaker];
    }
    // The anti-goal: a match still draws lots.
    CHECK(match_breaks[1] > 0);

    // A breaker named as player 1 is either refused or overruled.
    const MatchConfig named = solo_config(147, 1);
    std::string error;
    if (valid_config(named, error)) {
        const MatchState m = start_match(named, kParams);
        CHECK(m.breaker == 0);
        CHECK(m.frame.striker == 0);
    } else {
        CHECK_FALSE(error.empty());
    }
}

TEST_CASE("solo 2: a red then a colour score, count in the break, and the colour goes back on its spot") {
    const FrameState s = solo(open_table(15));
    Judgement j = judged(s, potting(s, Ball::red, 4));
    CHECK(j.fouls.empty());
    CHECK(j.calls.empty());
    CHECK(j.points == 1);
    CHECK(j.post.scores == std::array<int, 2>{1, 0});
    CHECK(j.post.break_points == 1);
    CHECK(j.post.on.kind == OnKind::any_colour);
    CHECK(at(j.post, Ball::red, 4) == -1);
    CHECK(j.post.stats[0].shots == 1);
    CHECK(j.post.stats[0].pots == 1);
    CHECK(j.post.stats[0].pot_attempts == 1);
    CHECK(j.post.stats[0].highest_break == 1);
    CHECK(j.post.strokes == 1);
    check_nothing_pending(j.post);
    check_nobody_else(j.post);

    const FrameState after_red = j.post;
    j = judged(after_red, potting(after_red, Ball::blue), scenario::nominate(Ball::blue));
    CHECK(j.fouls.empty());
    CHECK(j.points == 5);
    CHECK(j.post.scores == std::array<int, 2>{6, 0});
    CHECK(j.post.break_points == 6);
    CHECK(j.post.on.kind == OnKind::red);
    CHECK(on_spot(j.post, Ball::blue));
    REQUIRE(j.spotted.size() == 1);
    CHECK(j.spotted[0].ball == Ball::blue);
    CHECK(j.post.balls.size() == after_red.balls.size());
    CHECK(j.post.stats[0].shots == 2);
    CHECK(j.post.stats[0].pots == 2);
    CHECK(j.post.stats[0].highest_break == 6);
    check_nothing_pending(j.post);
    check_nobody_else(j.post);
}

TEST_CASE("solo 2: two reds in one stroke both score") {
    const FrameState s = solo(open_table(15));
    ShotFacts f = potting(s, Ball::red, 0);
    pot(f, at(s, Ball::red, 7));
    const Judgement j = judged(s, f);
    CHECK(j.fouls.empty());
    CHECK(j.points == 2);
    CHECK(j.post.scores == std::array<int, 2>{2, 0});
    CHECK(j.post.break_points == 2);
    CHECK(j.post.striker == 0);
}

TEST_CASE("solo 3: a red hit and nothing potted ends the break, keeps the highest and leaves him a red") {
    FrameState s = solo(open_table(15));
    s.scores = {12, 0};
    s.break_points = 12;
    s.stats[0].highest_break = 12;
    s.stats[0].shots = 4;
    s.strokes = 4;
    const Judgement j = judged(s, hit(s, Ball::red, 3));
    CHECK(j.fouls.empty());
    CHECK(j.calls.empty());
    CHECK(j.points == 0);
    CHECK(j.post.break_points == 0);
    CHECK(j.post.stats[0].highest_break == 12);
    CHECK(j.post.scores == std::array<int, 2>{12, 0});
    CHECK(j.post.on.kind == OnKind::red);
    CHECK(j.post.stats[0].shots == 5);
    CHECK(j.post.stats[0].pots == 0);
    CHECK(j.post.strokes == 5);
    CHECK_FALSE(j.post.over);
    check_nothing_pending(j.post);
    check_nobody_else(j.post);
}

TEST_CASE("solo 3: the colour of choice missed leaves a red on, not the colour") {
    FrameState s = solo(colour_of_choice(14));
    s.scores = {1, 0};
    s.stats[0].highest_break = 1;
    const Judgement j = judged(s, hit(s, Ball::green), scenario::nominate(Ball::green));
    CHECK(j.fouls.empty());
    CHECK(j.post.break_points == 0);
    CHECK(j.post.on.kind == OnKind::red);
    CHECK(j.post.stats[0].highest_break == 1);
    check_nothing_pending(j.post);
}

TEST_CASE("solo 3: with no reds left the lowest colour is on after a stroke that scores nothing") {
    // The colour after the last red, missed: yellow, as for an incoming player.
    FrameState s = solo(open_table(0));
    s.on = {OnKind::any_colour, Ball::yellow};
    s.break_points = 1;
    Judgement j = judged(s, hit(s, Ball::black), scenario::nominate(Ball::black));
    CHECK(j.fouls.empty());
    CHECK(j.post.on.kind == OnKind::colour);
    CHECK(j.post.on.colour == Ball::yellow);
    CHECK(j.post.break_points == 0);
    check_nothing_pending(j.post);

    // In the colours, a missed brown leaves the brown on.
    s = solo(colours_left({Ball::brown, Ball::blue, Ball::pink, Ball::black}));
    s.break_points = 9;
    j = judged(s, hit(s, Ball::brown));
    CHECK(j.fouls.empty());
    CHECK(j.post.on.kind == OnKind::colour);
    CHECK(j.post.on.colour == Ball::brown);
    CHECK(j.post.break_points == 0);
    check_nothing_pending(j.post);
}

TEST_CASE("solo 3: a stroke that scores nothing leaves the balls where the facts say") {
    const FrameState s = solo(open_table(15));
    ShotFacts f = hit(s, Ball::red, 0);
    f.rest[std::size_t(s.cue_ball)] = {0.1, -0.2};
    f.rest[std::size_t(at(s, Ball::red, 0))] = {0.9, 0.4};
    const Judgement j = judged(s, f);
    CHECK(j.post.balls[std::size_t(j.post.cue_ball)].pos.x == 0.1);
    CHECK(j.post.balls[std::size_t(at(j.post, Ball::red, 0))].pos.y == 0.4);
    CHECK_FALSE(j.post.cue_in_hand);
    CHECK(j.post.striker == 0);
}

TEST_CASE("solo 3: the highest break is the best visit, kept across the visits after it") {
    FrameState s = solo(open_table(15));
    s = potted(s, Ball::red, 0);
    s = potted(s, Ball::black);
    CHECK(s.break_points == 8);
    s = judged(s, hit(s, Ball::red, 1)).post;
    CHECK(s.break_points == 0);
    CHECK(s.stats[0].highest_break == 8);

    s = potted(s, Ball::red, 1);
    s = potted(s, Ball::pink);
    CHECK(s.break_points == 7);
    CHECK(s.stats[0].highest_break == 8);
    s = potted(s, Ball::red, 2);
    s = potted(s, Ball::black);
    CHECK(s.break_points == 15);
    CHECK(s.stats[0].highest_break == 15);
    CHECK(s.scores == std::array<int, 2>{23, 0});
    check_nobody_else(s);
}

TEST_CASE("solo 3: the cue ball left against a red is TOUCHING BALL, and played away hitting nothing is no foul") {
    const FrameState s = solo(open_table(15));
    const int red = at(s, Ball::red, 5);
    ShotFacts f = hit(s, red);
    const Vec2 pos = f.rest[std::size_t(red)];
    f.rest[std::size_t(s.cue_ball)] = {pos.x, pos.y - table::kBallDiameter};
    const Judgement j = judged(s, f);
    CHECK(j.fouls.empty());
    CHECK(j.points == 0);
    CHECK(j.post.on.kind == OnKind::red);
    CHECK(j.post.touching == std::vector<int>{at(j.post, Ball::red, 5)});
    REQUIRE(kinds(j.calls) == std::vector<CallKind>{CallKind::touching_ball});
    CHECK(j.calls[0].detail == "red");
    check_nothing_pending(j.post);

    // S3.8(c)(i): the touching red counts as hit.
    ShotFacts away = scenario::quiet_facts(j.post);
    away.rest[std::size_t(j.post.cue_ball)] = {pos.x, pos.y - 0.3};
    const Judgement next = judged(j.post, away);
    CHECK(next.fouls.empty());
    CHECK(next.penalty == 0);
    CHECK(next.calls.empty());
    CHECK(next.post.touching.empty());
    CHECK(next.post.on.kind == OnKind::red);
    CHECK(next.post.last_penalty == 0);
    CHECK(next.post.stats[0].fouls == 0);
    CHECK(next.post.stats[0].shots == 2);
    CHECK(next.post.strokes == 2);
    check_nothing_pending(next.post);
    check_nobody_else(next.post);

    // Without the touch the same stroke is a foul.
    ShotFacts clear = scenario::quiet_facts(s);
    clear.rest[std::size_t(s.cue_ball)] = away.rest[std::size_t(j.post.cue_ball)];
    CHECK(has_foul(judged(s, clear), FoulKind::no_hit));

    // The match's judgement of the two strokes is the same but for the turn passing each time.
    FrameState match = s;
    match.solo = false;
    const Judgement first = judged(match, f);
    CHECK(first.fouls.empty());
    CHECK(first.post.striker == 1);
    CHECK(first.post.touching == j.post.touching);
    CHECK(kinds(first.calls) == kinds(j.calls));
    const Judgement second = judged(first.post, away);
    CHECK(second.fouls.empty());
    CHECK(second.post.striker == 0);
    CHECK(second.post.scores == std::array<int, 2>{0, 0});
}

TEST_CASE("solo 5: the black potted legally with nothing else left ends the frame for player 0") {
    const FrameState s = solo(black_only(50));
    const Judgement j = judged(s, potting(s, Ball::black));
    CHECK(j.fouls.empty());
    CHECK(j.points == 7);
    CHECK(j.post.scores == std::array<int, 2>{57, 0});
    CHECK(j.post.over);
    CHECK(j.post.winner == 0);
    CHECK(j.post.end_reason == EndReason::black);
    CHECK(j.post.pending == Pending::none);
    CHECK_FALSE(j.post.respotted_black);
    CHECK(j.post.balls.size() == 1);
    REQUIRE(j.calls.size() == 1);
    CHECK(j.calls[0].kind == CallKind::frame_over);
    CHECK(j.calls[0].value == 0);
    CHECK(j.calls[0].detail == "black");
    check_nobody_else(j.post);
}

TEST_CASE("solo 5: the black potted from nothing on the board still ends the frame for player 0") {
    const FrameState s = solo(black_only(0));
    const Judgement j = judged(s, potting(s, Ball::black));
    CHECK(j.post.over);
    CHECK(j.post.winner == 0);
    CHECK(j.post.end_reason == EndReason::black);
    CHECK(j.post.scores == std::array<int, 2>{7, 0});
}

TEST_CASE("solo 5: a legal miss on the final black goes on, the black on and where it stopped") {
    const FrameState s = solo(black_only(50));
    ShotFacts f = hit(s, Ball::black);
    f.rest[std::size_t(at(s, Ball::black))] = {1.0, -0.3};
    const Judgement j = judged(s, f);
    CHECK(j.fouls.empty());
    CHECK_FALSE(j.post.over);
    CHECK(j.post.winner == -1);
    CHECK(j.post.end_reason == EndReason::none);
    CHECK(j.post.on.kind == OnKind::colour);
    CHECK(j.post.on.colour == Ball::black);
    CHECK(j.post.break_points == 0);
    CHECK(j.post.scores == std::array<int, 2>{50, 0});
    const int black = at(j.post, Ball::black);
    REQUIRE(black >= 0);
    CHECK(j.post.balls[std::size_t(black)].pos.x == 1.0);
    CHECK(j.post.balls[std::size_t(black)].pos.y == -0.3);
    CHECK_FALSE(has_call(j.calls, CallKind::frame_over));
    check_nothing_pending(j.post);
}

TEST_CASE("solo 5: a foul on the final black that leaves it up goes on, no points to anybody") {
    const FrameState s = solo(black_only(50));
    const Judgement j = judged(s, scenario::quiet_facts(s));
    REQUIRE(has_foul(j, FoulKind::no_hit));
    CHECK(j.penalty == 7);
    CHECK_FALSE(j.post.over);
    CHECK(j.post.winner == -1);
    CHECK(j.post.end_reason == EndReason::none);
    CHECK(j.post.scores == std::array<int, 2>{50, 0});
    CHECK(j.post.on.colour == Ball::black);
    CHECK(on_spot(j.post, Ball::black));
    CHECK(kinds(j.calls) == std::vector<CallKind>{CallKind::foul});
    check_nothing_pending(j.post);
    check_nobody_else(j.post);
}

TEST_CASE("solo 5: the black potted in a foul is re-spotted and the frame goes on, the cue ball in hand") {
    const FrameState s = solo(black_only(50));
    ShotFacts f = hit(s, Ball::black);
    pot(f, at(s, Ball::black));
    in_off(f);
    const Judgement j = judged(s, f);
    REQUIRE(has_foul(j, FoulKind::in_off));
    CHECK(j.penalty == 7);
    CHECK(j.points == 0);
    CHECK_FALSE(j.post.over);
    CHECK(j.post.end_reason == EndReason::none);
    CHECK_FALSE(j.post.respotted_black);
    CHECK(j.post.scores == std::array<int, 2>{50, 0});
    REQUIRE(j.post.balls.size() == 2);
    CHECK(on_spot(j.post, Ball::black));
    CHECK(j.post.on.colour == Ball::black);
    CHECK(j.post.cue_in_hand);
    CHECK(cue_at_default(j.post));
    REQUIRE(j.spotted.size() == 1);
    CHECK(j.spotted[0].ball == Ball::black);
    CHECK_FALSE(has_call(j.calls, CallKind::frame_over));
    CHECK_FALSE(has_call(j.calls, CallKind::respotted_black));
    check_nothing_pending(j.post);

    // He places the cue ball and pots it: now it is over.
    FrameState next = j.post;
    place(next);
    const Judgement last = judged(next, potting(next, Ball::black));
    CHECK(last.post.over);
    CHECK(last.post.winner == 0);
    CHECK(last.post.end_reason == EndReason::black);
    CHECK(last.post.scores == std::array<int, 2>{57, 0});
}

TEST_CASE("solo 5: a pot on the pink when only pink and black are left does not end the frame") {
    FrameState s = solo(colours_left({Ball::pink, Ball::black}));
    s.scores = {30, 0};
    const Judgement j = judged(s, potting(s, Ball::pink));
    CHECK(j.points == 6);
    CHECK_FALSE(j.post.over);
    CHECK(j.post.on.colour == Ball::black);
    CHECK(j.post.striker == 0);
}

TEST_CASE("solo 5: the black potted while the pink is on is a foul, not the end") {
    const FrameState s = solo(colours_left({Ball::pink, Ball::black}));
    ShotFacts f = hit(s, Ball::pink);
    pot(f, at(s, Ball::black));
    const Judgement j = judged(s, f);
    REQUIRE(has_foul(j, FoulKind::pot_not_on));
    CHECK_FALSE(j.post.over);
    CHECK(on_spot(j.post, Ball::black));
    CHECK(j.post.on.colour == Ball::pink);
    check_nothing_pending(j.post);
}

TEST_CASE("solo 5: with only the black left no frame is awarded or claimed, whatever the scores read") {
    // In a match: coming to the black more than seven behind loses it (S2.1(c)), and potting the
    // pink still that far behind does too. Alone nobody is behind or ahead.
    FrameState s = solo(black_only(0));
    s.scores = {40, 60};
    Judgement j = judged(s, hit(s, Ball::black));
    CHECK_FALSE(j.post.over);
    CHECK(j.post.end_reason == EndReason::none);
    CHECK(j.post.striker == 0);

    s = solo(colours_left({Ball::pink, Ball::black}));
    s.scores = {30, 45};
    j = judged(s, potting(s, Ball::pink));
    CHECK(j.points == 6);
    CHECK_FALSE(j.post.over);
    CHECK(j.post.end_reason == EndReason::none);

    s = solo(black_only(60));
    j = judged(s, hit(s, Ball::black));
    CHECK_FALSE(j.post.over);
    CHECK(j.post.end_reason == EndReason::none);
}

TEST_CASE("solo: a whole frame from the rack, every red with the black and then the colours, is 147") {
    MatchState m = start_match(solo_config(20261203), kParams);
    FrameState s = m.frame;
    REQUIRE(s.solo);
    place(s);
    int score = 0;
    for (int red = 0; red < 15; ++red) {
        CAPTURE(red);
        s = potted(s, Ball::red, red);
        score += 1;
        CHECK(s.on.kind == OnKind::any_colour);
        s = potted(s, Ball::black);
        score += 7;
        CHECK(on_spot(s, Ball::black));
        CHECK(s.scores[0] == score);
        CHECK(s.break_points == score);
        CHECK_FALSE(s.over);
    }
    CHECK(balls_count(s, Ball::red) == 0);
    CHECK(s.on.kind == OnKind::colour);
    CHECK(s.on.colour == Ball::yellow);

    const Ball order[] = {Ball::yellow, Ball::green, Ball::brown, Ball::blue, Ball::pink};
    for (const Ball colour : order) {
        s = potted(s, colour);
        score += table::ball_value(colour);
        CHECK(at(s, colour) == -1);
        CHECK_FALSE(s.over);
    }
    const Judgement last = judged(s, potting(s, Ball::black));
    s = last.post;
    CHECK(s.over);
    CHECK(s.winner == 0);
    CHECK(s.end_reason == EndReason::black);
    CHECK(s.scores == std::array<int, 2>{147, 0});
    CHECK(s.break_points == 147);
    CHECK(s.stats[0].highest_break == 147);
    CHECK(s.stats[0].shots == 36);
    CHECK(s.stats[0].pots == 36);
    CHECK(s.stats[0].pot_attempts == 36);
    CHECK(s.stats[0].fouls == 0);
    CHECK(s.strokes == 36);
    CHECK(s.balls.size() == 1);
    REQUIRE_FALSE(last.calls.empty());
    CHECK(last.calls.back().kind == CallKind::frame_over);
    CHECK(last.calls.back().value == 0);
    CHECK(last.calls.back().detail == "black");
    check_nobody_else(s);

    // The match takes it as a best of 1 won by player 0.
    m.frame = s;
    CHECK(settle(m, kParams) == MatchEvent::match_ended);
    CHECK(m.over);
    CHECK(m.winner == 0);
    CHECK(m.frames == std::array<int, 2>{1, 0});
    REQUIRE(m.history.size() == 1);
    CHECK(m.history[0].scores == std::array<int, 2>{147, 0});
    CHECK(m.history[0].stats[0].highest_break == 147);
    CHECK_FALSE(next_frame(m, kParams));
}

TEST_CASE("solo: a frame with misses and fouls ends at the black with his points and his best visit") {
    FrameState s = solo(open_table(2));
    s = potted(s, Ball::red, 0);
    s = potted(s, Ball::black);
    CHECK(s.scores[0] == 8);

    // A miss: the break ends, he plays on.
    s = judged(s, hit(s, Ball::red, 1)).post;
    CHECK(s.break_points == 0);
    CHECK(s.striker == 0);

    // In-off from the last red: called, nothing given, in hand.
    ShotFacts f = hit(s, Ball::red, 1);
    in_off(f);
    Judgement j = judged(s, f);
    CHECK(j.penalty == 4);
    s = j.post;
    CHECK(s.cue_in_hand);
    CHECK(s.scores[0] == 8);
    place(s);

    s = potted(s, Ball::red, 1);
    s = potted(s, Ball::pink);
    CHECK(s.on.colour == Ball::yellow);
    s = potted(s, Ball::yellow);
    s = potted(s, Ball::green);
    s = potted(s, Ball::brown);
    CHECK(s.break_points == 16);
    CHECK(s.scores[0] == 24);

    // On the blue, the pink hit first: six called, the blue still on.
    j = judged(s, hit(s, Ball::pink));
    CHECK(j.penalty == 6);
    s = j.post;
    CHECK(s.on.colour == Ball::blue);
    CHECK(s.break_points == 0);

    s = potted(s, Ball::blue);
    s = potted(s, Ball::pink);
    CHECK(s.scores[0] == 35);

    // The final black and the cue ball both down: called, the black back on its spot.
    f = hit(s, Ball::black);
    pot(f, at(s, Ball::black));
    in_off(f);
    j = judged(s, f);
    CHECK(j.penalty == 7);
    s = j.post;
    CHECK_FALSE(s.over);
    CHECK(on_spot(s, Ball::black));
    place(s);

    // A miss on it, then the pot.
    s = judged(s, hit(s, Ball::black)).post;
    CHECK_FALSE(s.over);
    s = judged(s, potting(s, Ball::black)).post;
    CHECK(s.over);
    CHECK(s.winner == 0);
    CHECK(s.end_reason == EndReason::black);
    CHECK(s.scores == std::array<int, 2>{42, 0});
    CHECK(s.stats[0].highest_break == 16);
    CHECK(s.stats[0].fouls == 3);
    CHECK(s.stats[0].misses == 0);
    CHECK(s.strokes == 15);
    check_nobody_else(s);
}
