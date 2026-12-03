#pragma once

#include <memory>
#include <string>
#include <vector>

#include <nlohmann/json.hpp>

#include <godot_cpp/classes/ref.hpp>
#include <godot_cpp/classes/ref_counted.hpp>
#include <godot_cpp/variant/array.hpp>
#include <godot_cpp/variant/dictionary.hpp>
#include <godot_cpp/variant/packed_string_array.hpp>
#include <godot_cpp/variant/string.hpp>

#include "ofs/opponent/exhibition.hpp"
#include "ofs/opponent/level.hpp"
#include "ofs/opponent/pots.hpp"
#include "ofs/opponent/standin.hpp"
#include "ofs/physics/params.hpp"
#include "ofs/physics/table_shape.hpp"
#include "ofs/rules/match.hpp"
#include "ofs/rules/oracle.hpp"
#include "ofs/rules/referee_params.hpp"

#include "ofs_physics.h"

// One match for the game (spec 9.2, 11): the rules engine, the match around it and the stand-in
// opponent, as Dictionaries in the JSON forms of ofs/rules/serialize.hpp. Players are 0 and 1; the
// game decides which is the person.
//
// Every method that can fail returns a Dictionary with "ok": false and "error", or an empty value
// as noted, logs why (rules.invalid, or app.error for an exception) and leaves the match as it
// was. Nothing throws into Godot.
class OfsMatch : public godot::RefCounted {
    GDCLASS(OfsMatch, godot::RefCounted)

protected:
    static void _bind_methods();

public:
    // Out of line, where OpponentJob is whole. The destructor stops any thinking first: the
    // worker never outlives the engine.
    OfsMatch();
    ~OfsMatch() override;

    // Takes the physics (it must be configured) and its table, and the texts of
    // referee_params.json and standin_params.json. False when anything is refused, keeping the
    // previous configuration; either way logs rules.configured. Not allowed while a match is in
    // progress (false). The physics' values are read again at every call that racks, judges or
    // asks the stand-in, so values changed live reach the match at its next stroke.
    bool configure(const godot::Ref<OfsPhysics> &physics, const godot::String &referee_json,
                   const godot::String &standin_json);
    bool is_ready() const;

    // config: {best_of: int, first_breaker: int (-1 lots, 0, 1), seed: an int from 0 or a decimal
    // String (as match_state() gives it back), concede_any_time: [bool, bool], person: 0 or 1
    // (optional, copied onto match.started)}. A match in progress is abandoned first (match.ended
    // "abandoned"). Starts frame 1 and logs match.started and frame.started with match_id on them.
    // Returns {ok, error, match: match_state()}.
    //
    // "solo": true (absent is false) is a frame played alone (docs/rules/README.md): best of 1,
    // player 0 at the table whatever first_breaker says, no "level" and no "exhibition". "layout"
    // (a name from exhibitions(); absent or "" racks, player 0 to break) starts it from that open
    // table with the cue ball where it lies, and is refused without "solo".
    godot::Dictionary start(const godot::Dictionary &config, const godot::String &match_id);
    // Why start() would refuse `config`, "" when it would take it; nothing is changed or logged,
    // so a refused start can leave the match in progress as it was.
    godot::String start_refusal(const godot::Dictionary &config) const;
    // A match was started and neither finished nor abandoned.
    bool in_progress() const;
    // Ends the match in progress with no winner (the player quit) and logs match.ended with
    // reason "abandoned"; match_state() then shows it over with winner -1. Nothing happens
    // without one.
    void abandon();

    // Keeps the match as it stands, for restore_frame: its id, counted from 1 in a match, or -1
    // with the refusal logged when there is no stroke to play (no match in progress, the frame
    // over or a decision pending) or a stroke is being thought about (opponent_thinking or
    // reader_thinking). start() and abandon() forget every saved frame.
    int64_t save_frame();
    // Puts saved frame `id` back: the whole match state (balls, scores, break, ball on, stats,
    // strokes, anything pending) and the 147's watch on its maximum. {"ok": true, "frame":
    // frame()}, or a refusal for an id not saved in this match, no match in progress or a stroke
    // being thought about. Later saves are kept, so a restore can itself be undone. The game logs
    // the rewind (solo.rewind); the next rules.decision carries the frame it was judged from.
    godot::Dictionary restore_frame(int64_t id);

    // match_json with "frame" as frame(); empty before start.
    godot::Dictionary match_state() const;
    // frame_view_json of the frame in play; empty before start.
    godot::Dictionary frame() const;
    // The frame's balls as the game's ball list ({ball, index, x, y}), and the cue ball's place.
    godot::Array balls() const;
    int64_t cue_ball() const;

    // Puts the in-hand cue ball at (x, y); logs rules.cue_placed. {ok, error, x, y}.
    godot::Dictionary place_cue(double x, double y);
    // The legal placement nearest (x, y) for the in-hand cue ball: {x, y}. Empty when not ready,
    // no match is in progress or the point is not finite; each distinct refusal is logged once, 64
    // at most a session, as this is asked on every drag.
    godot::Dictionary nearest_cue_placement(double x, double y) const;

    // The referee's decision on the stroke `record` holds, which must have been simulated from
    // balls() and cue_ball(): a record that wasn't is refused, one a simulator guard stopped is
    // still judged. input: {nominated: String, "" for none}; context: {shot_id}. Logs
    // rules.decision, and frame.ended, match.ended or frame.started when the stroke brings them.
    // Returns {ok, error, judgement: judgement_json with "post" left out, event:
    // match_event_name, frame: frame()}.
    godot::Dictionary judge(const godot::Ref<OfsShotRecord> &record, const godot::Dictionary &input,
                            const godot::Dictionary &context);
    // Applies one of the frame view's options for `player`; logs rules.choice and the frame and
    // match lines it brings. {ok, error, calls: [call], event, frame}.
    godot::Dictionary decide(const godot::String &kind, int64_t player);
    // Racks the next frame after one has ended; logs frame.started. {ok, error, frame}.
    godot::Dictionary next_frame();

    // The stand-in's stroke for the striker; logs opponent.decision with `context` ({shot_id}) and
    // the seed, so the choice can be made again from the log. {ok, error, places_cue, cue: [x,
    // y], nominated, strike: {aim_rad, tip_x, tip_y, elevation_rad, speed_m_s}, why, us}. The cue
    // ball is not placed and nothing is judged: the game calls place_cue, simulates and calls
    // judge as for a person's stroke. When the stand-in would rather claim or concede, the answer
    // is {ok, error, decision: <decision name>, why, us} with no strike, and the line no shot_id:
    // the game calls decide with it.
    godot::Dictionary standin_shot(int64_t seed, const godot::Dictionary &context);
    // The stand-in's choice among the options for `player`, as a decision name; "" when there are
    // none or the call is refused. A choice not offered is replaced by the first option and logged
    // as a warning. Logs opponent.decision with the seed and what it weighed (`why`).
    godot::String standin_choice(int64_t player, int64_t seed);

    // The computer opponent's levels (spec 10.1) and the exhibition tables. `levels` maps a level's
    // id to the text of its file (core/data/opponent_<id>.json); exhibitions_json is
    // exhibitions.json. False, keeping what was configured, when anything is refused; either way
    // logs rules.configured with "levels" (each level_json) and "exhibitions" (their names).
    // Needs configure() first and is not allowed while a match is in progress.
    bool configure_opponent(const godot::Dictionary &levels, const godot::String &exhibitions_json);
    // [{id, name, tier, maximum}], by tier with the 147 last; empty before configure_opponent.
    godot::Array levels() const;
    // The exhibition tables' names, in the file's order.
    godot::PackedStringArray exhibitions() const;

    // start()'s config also takes "level" (a level id, copied onto match.started; absent or ""
    // for none) and "exhibition" (an index into exhibitions(), best_of 1 only): the frame then
    // starts from that table with the player who is not "person" at the table (player 1 without
    // one), red on, and exhibition.started is logged.

    // Starts `level` thinking about the striker's stroke on a worker thread and returns at once:
    // true when it started (opponent.think is logged with `context`'s shot_id, the seed and the
    // physics values' hash). False, with last_error, for an unknown level or budget, or when no
    // stroke can be played now; an earlier request still thinking or waiting to be taken is then
    // left as it was. Accepted, it replaces any earlier one (opponent.cancelled, why "replaced").
    // budget: {max_sims, max_steps, max_ms}, each optional. max_sims and max_steps: 0 or absent
    // leave the level's own and no limit; max_ms: absent is 1500 (spec 10.6), 0 or negative no
    // clock stop.
    bool opponent_think(const godot::String &level, int64_t seed, const godot::Dictionary &context,
                        const godot::Dictionary &budget);
    // Thinking was started and its answer has not been taken or cancelled.
    bool opponent_thinking() const;
    // The answer once it is ready, in standin_shot's form plus "level", "meant" (the strike as
    // planned) and "think" ({candidates, sims, steps, depth, stopped, ms}), and "params_changed":
    // true when the physics values changed while it thought (the stroke is still given: it was
    // planned on the old ones and plays on the new). Empty while it is still thinking or when
    // nothing was asked, and never waits. Taking it logs opponent.decision, and opponent.maximum
    // and opponent.fallback when they apply. {ok: false, error} when the frame is no longer the
    // one it was asked about, the thinking threw, or the stroke could not be played; the answer
    // is spent either way.
    godot::Dictionary opponent_take();
    // Stops the thinking and drops its answer; logs opponent.cancelled when there was any.
    // abandon(), start() and freeing the engine do this too.
    void opponent_cancel(const godot::String &why);
    // A level's choice among the options for `player`, as standin_choice (it is quick: the main
    // thread).
    godot::String opponent_choice(const godot::String &level, int64_t player, int64_t seed);

    // The reader (docs/opponent/README.md, "The game, stage 2"): a level the game asks what a
    // position is worth to the person, never an opponent and never in levels(). The text of its
    // file (core/data/opponent_person.json). Needs configure() first; refused, it logs
    // rules.configured with the problems and keeps the reader it had.
    bool configure_reader(const godot::String &level_json);
    // What the position is worth to the player about to play it, read at once with nothing
    // simulated: balls is the game's ball list (entries with "pocket" 0 or more are off the table
    // and left out), cue_ball the cue ball's place in it, on the rules' form ({kind: "red"} ...).
    // Works with or without a match and never touches its frame. {ok, error, worth, pots, chance,
    // ball ("red 3", "" with no pot), pocket (-1 with none)}.
    godot::Dictionary read_position(const godot::Array &balls, int64_t cue_ball, const godot::Dictionary &on);
    // The stroke the reader would play from that position, on a worker thread of its own (never
    // the opponent's), with a 400 ms clock. True when it started; an earlier one is replaced. No
    // opponent.* line is logged for it.
    bool reader_think(const godot::Array &balls, int64_t cue_ball, const godot::Dictionary &on, int64_t seed);
    bool reader_thinking() const;
    // Never waits: {ok: false} while it thinks or with nothing asked; once done {ok, ball, pocket,
    // chance, worth, leave} for the pot it would play, or {ok: true, ball: ""} when it would not
    // pot; either way with "stopped" (what ended the thinking: done, sims, steps, time) and
    // "fallback" (why it could not work a stroke out and took the plainest, "" when it could).
    // A failure is {ok: false, error}, logged as app.error. The answer is spent once taken.
    godot::Dictionary reader_take();
    void reader_cancel();
    // What the referee would make of the stroke `record` holds, as judge() would, with nothing
    // applied or logged: {ok, error, frame} with the frame as the stroke leaves it (before a frame
    // that ends is settled). The game asks it at the strike, to know who plays next and the ball
    // on.
    godot::Dictionary judge_preview(const godot::Ref<OfsShotRecord> &record, const godot::Dictionary &input) const;

    // Why the last call failed; "" when it didn't.
    godot::String last_error() const;

private:
    // Why the match can't be acted on: not configured, none started, or it is over. "" when it can.
    std::string not_in_progress() const;
    // The same, and why no stroke can be played or chosen: the frame is over or a decision is pending.
    std::string no_stroke_now() const;
    // Why the match may not be saved or put back now: a level's or the reader's stroke is being
    // thought about, or waits to be taken. "" when neither is.
    std::string thinking_now() const;
    // {"match_id", "frame"} for `m` and, when there is one, "shot_id": on every line a match logs.
    nlohmann::json log_context(const ofs::rules::MatchState &m, const godot::String &shot_id = godot::String()) const;
    // log_context and "params_hash", the physics values a frame.started's rack was laid with.
    nlohmann::json rack_context(const ofs::rules::MatchState &m, const godot::String &shot_id = godot::String()) const;
    // log_context of the match in play for a ScopedLogContext; empty before a match is started.
    nlohmann::json scope_context(const godot::String &shot_id = godot::String()) const;
    // params_ and params_hash_ from physics_ as it is configured now.
    void refresh_params();
    // Sets last_error and logs rules.invalid: the call, what was wrong, what it was given, the match.
    void refusal(const char *call, const std::string &why, const nlohmann::json &given) const;
    godot::Dictionary refused(const char *call, const std::string &why, const nlohmann::json &given) const;
    // For a caught exception: sets last_error and logs app.error.
    godot::Dictionary thrown(const char *call, const std::string &message) const;
    // The configured level with this id; null when there is none.
    const ofs::opponent::Level *find_level(const std::string &id) const;
    // standin_choice (no level) and opponent_choice, as `call`.
    godot::String choose(const char *call, const std::string *level, int64_t player, int64_t seed);
    // opponent_cancel without its guard.
    void cancel_thinking(const std::string &why);
    // Which frame of which match maximum_state_ is for; a new one starts it afresh.
    std::string maximum_key() const;
    // opponent.maximum as the 147 (`level`) is handed its stroke: "on" or "gone" at the start of
    // a visit. `strikes` arms maximum_judged for the stroke handed over.
    void maximum_visit(const ofs::opponent::Level &level, bool strikes, const nlohmann::json &context);
    // opponent.maximum "gone" when the 147's stroke, judged from `pre` to `post`, lost it.
    void maximum_judged(const ofs::rules::FrameState &pre, const ofs::rules::FrameState &post, bool scored,
                        const godot::String &shot_id);

    // One level's thinking: what the worker was handed, and what it gives back.
    struct OpponentJob;
    // start()'s config read and checked; false with `why`. `layout` is a solo frame's open table.
    bool read_start(const godot::Dictionary &config, ofs::rules::MatchConfig &c, std::string &level,
                    const ofs::opponent::Exhibition *&exhibition, const ofs::opponent::Exhibition *&layout,
                    std::string &why) const;
    // read_position and reader_think's frame from the game's ball list; false with `why`.
    bool reader_frame(const godot::Array &balls, int64_t cue_ball, const godot::Dictionary &on,
                      ofs::rules::FrameState &out, std::string &why) const;
    // The pocket mouths of table_, built once for read_position.
    const ofs::opponent::PocketMouths &reader_mouths();

    bool ready_ = false;
    bool started_ = false;
    godot::Ref<OfsPhysics> physics_;
    ofs::phys::PhysicsParams params_;
    std::string params_hash_;
    std::shared_ptr<const ofs::phys::TableShape> table_;
    ofs::rules::RefParams ref_;
    ofs::opponent::StandinParams standin_;
    std::unique_ptr<ofs::rules::TableOracle> oracle_;
    ofs::rules::MatchState match_;
    godot::String match_id_;
    std::vector<ofs::opponent::Level> levels_;  // by tier, the 147 last
    std::vector<ofs::opponent::Exhibition> exhibitions_;
    std::unique_ptr<OpponentJob> job_;
    bool has_reader_ = false;
    ofs::opponent::Level reader_;
    std::unique_ptr<OpponentJob> reader_job_;
    std::shared_ptr<const ofs::phys::TableShape> mouths_table_;
    std::unique_ptr<ofs::opponent::PocketMouths> mouths_;
    // The last opponent.maximum state logged in maximum_frame_: "" (none yet), "on", "gone".
    std::string maximum_state_;
    std::string maximum_frame_;
    // The 147's stroke handed over and not yet judged: whose, by which level, under which shot_id.
    bool maximum_armed_ = false;
    int maximum_player_ = -1;
    std::string maximum_level_;
    std::string maximum_shot_;
    // save_frame's copies, id k at k - 1. The maximum's watch goes with the match: put back
    // without it, a maximum lost after the save would stay lost and a later loss go unlogged.
    struct SavedFrame {
        ofs::rules::MatchState match;
        std::string maximum_state;
        std::string maximum_frame;
        bool maximum_armed = false;
        int maximum_player = -1;
        std::string maximum_level;
        std::string maximum_shot;
    };
    std::vector<SavedFrame> saved_;
    mutable godot::String last_error_;
};
