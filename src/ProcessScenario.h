#pragma once
#include "engine/data/Json.h"
#include <aiverselib/process/ProcessSimulation.h>
#include <charconv>
#include <string>

namespace ward::process_scenario {
using J = aiverse::Json;
namespace P = aiverse::lib::process;
inline void require(bool valid, const char* message) {
    if (!valid) throw std::invalid_argument(message);
}
inline std::int64_t number(const J& obj, const char* key, std::int64_t lo, std::int64_t hi) {
    const auto& v = obj[key];
    require(v.isNumber(), "Expected an integer");
    const auto& s = v.numberLiteral();
    std::int64_t n = 0;
    const auto result = std::from_chars(s.data(), s.data() + s.size(), n);
    require(result.ec == std::errc{} && result.ptr == s.data() + s.size() && n >= lo && n <= hi,
            "Integer outside scenario limits");
    return n;
}
inline J n(std::int64_t value) { return J::number(value); }
inline void keys(const J& obj, std::initializer_list<const char*> allowed) {
    require(obj.isObject(), "Expected scenario object");
    for (const auto& member : obj.members()) {
        bool known = false;
        for (auto k : allowed) if (member.first == k) known = true;
        require(known, "Unknown scenario field; only synthetic numeric inputs are accepted");
    }
}
inline P::Scenario parse(const J& doc) {
    keys(doc, {"horizonMs", "pools", "jobs"});
    P::Scenario out{number(doc, "horizonMs", 1, P::maxTime), {}, {}};
    require(doc["pools"].isArray() && doc["pools"].size() <= 128, "Expected up to 128 resource pools");
    require(doc["jobs"].isArray() && doc["jobs"].size() <= 5000, "Expected up to 5000 synthetic jobs");
    for (const auto& pool : doc["pools"].items()) {
        keys(pool, {"id", "capacity"});
        out.pools.push_back({P::Id(number(pool, "id", 1, 2147483647)),
                             std::uint32_t(number(pool, "capacity", 1, 4096))});
    }
    std::size_t steps = 0;
    for (const auto& job : doc["jobs"].items()) {
        keys(job, {"id", "arrivalMs", "steps"});
        P::Job j{P::Id(number(job, "id", 1, 2147483647)),
                 number(job, "arrivalMs", 0, out.horizon - 1), {}};
        require(job["steps"].isArray() && job["steps"].size() <= 128, "Expected up to 128 steps per job");
        steps += job["steps"].size();
        require(steps <= 100000, "Scenario step budget");
        for (const auto& step : job["steps"].items()) {
            keys(step, {"pool", "durationMs", "jitterMs"});
            j.steps.push_back({P::Id(number(step, "pool", 1, 2147483647)),
                               number(step, "durationMs", 1, P::maxTime),
                               step.has("jitterMs") ? number(step, "jitterMs", 0, P::maxTime) : 0});
        }
        out.jobs.push_back(std::move(j));
    }
    P::validate(out);
    return out;
}
inline J summary(const P::Result& r, P::Time horizon) {
    auto pools = J::array();
    for (const auto& p : r.pools) {
        auto row = J::object();
        row.set("id", n(p.id)).set("capacity", n(p.capacity)).set("busyMs", n(p.busyTime))
           .set("utilizationPermille", n(p.busyTime * 1000 / (horizon * p.capacity)))
           .set("maxQueue", n(p.maxQueue)).set("queuedAtEnd", n(p.queuedAtEnd))
           .set("inServiceAtEnd", n(p.inServiceAtEnd));
        pools.push(std::move(row));
    }
    auto out = J::object();
    out.set("completed", n(r.completed)).set("queued", n(r.queued)).set("inService", n(r.inService))
       .set("meanObservedWaitMs", n(r.meanObservedWait)).set("pools", std::move(pools));
    return out;
}
inline J execute(const J& args) {
    const auto role = args.getStr("role", "coordinator");
    require(role == "coordinator" || role == "tester", "Coordinator required");
    require(args.getStr("source", "demo") == "demo", "Only synthetic demo is enabled");
    const auto seed = std::uint64_t(args.has("seed") ? number(args, "seed", 0, 2147483647) : 1);
    auto out = J::object();
    out.set("schema", n(1)).set("synthetic", J::fromBool(true)).set("writesToWorkingJournal", n(0));
    if (args.getStr("action") == "process_scenario_run") {
        const auto s = parse(args["scenario"]);
        out.set("horizonMs", n(s.horizon)).set("result", summary(P::run(s, seed), s.horizon));
        return out;
    }
    require(args.getStr("action") == "process_scenario_compare", "Unknown process scenario operation");
    const auto b = parse(args["baselineScenario"]), v = parse(args["variantScenario"]);
    const auto repeats = std::uint32_t(number(args, "repeats", 1, 100));
    const auto c = P::compare(b, v, repeats, seed);
    auto runs = J::array();
    for (const auto& r : c.runs) {
        auto row = J::object();
        row.set("seed", J::string(std::to_string(r.seed)))
           .set("baselineWaitMs", n(r.baselineWait)).set("variantWaitMs", n(r.variantWait))
           .set("baselineCompleted", n(r.baselineCompleted)).set("variantCompleted", n(r.variantCompleted));
        runs.push(std::move(row));
    }
    const auto first = c.runs.front().seed;
    out.set("horizonMs", n(b.horizon)).set("repeats", n(repeats))
       .set("meanWaitDeltaMs", n(c.meanWaitDelta)).set("p05WaitDeltaMs", n(c.p05WaitDelta))
       .set("p95WaitDeltaMs", n(c.p95WaitDelta)).set("meanCompletedDelta", n(c.meanCompletedDelta))
       .set("runs", std::move(runs)).set("sampleSeed", J::string(std::to_string(first)))
       .set("sampleBaseline", summary(P::run(b, first), b.horizon))
       .set("sampleVariant", summary(P::run(v, first), v.horizon));
    return out;
}
} // namespace ward::process_scenario
