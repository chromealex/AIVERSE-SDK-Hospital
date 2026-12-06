#pragma once
#include "engine/data/Json.h"
#include <aiverselib/process/ProcessSimulation.h>
#include <charconv>
#include <initializer_list>
#include <map>
#include <set>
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
    std::set<std::string> seen;
    for (const auto& member : obj.members()) {
        require(seen.insert(member.first).second, "Duplicate scenario field");
        bool known = false;
        for (auto k : allowed) if (member.first == k) known = true;
        require(known, "Unknown scenario field; only synthetic numeric inputs are accepted");
    }
}
inline std::vector<P::Id> poolList(const J& obj, const char* field) {
    std::vector<P::Id> out;
    if (!obj.has(field)) return out;
    const auto& list = obj[field];
    require(list.isArray() && list.size() <= 16, "Expected up to 16 pool IDs");
    for (const auto& value : list.items()) {
        require(value.isNumber(), "Expected an integer pool ID");
        const auto& text = value.numberLiteral();
        std::int64_t id = 0;
        const auto parsed = std::from_chars(text.data(), text.data()+text.size(), id);
        require(parsed.ec == std::errc{} && parsed.ptr == text.data()+text.size() &&
                id >= 1 && id <= 2147483647, "Invalid pool ID");
        out.push_back(P::Id(id));
    }
    std::sort(out.begin(),out.end());
    require(std::adjacent_find(out.begin(),out.end()) == out.end(), "Duplicate pool ID");
    return out;
}
inline P::Scenario parse(const J& doc) {
    keys(doc, {"horizonMs", "pools", "jobs"});
    P::Scenario out{number(doc, "horizonMs", 1, P::maxTime), {}, {}};
    require(doc["pools"].isArray() && doc["pools"].size() <= 128, "Expected up to 128 resource pools");
    require(doc["jobs"].isArray() && doc["jobs"].size() <= 5000, "Expected up to 5000 synthetic jobs");
    std::size_t steps = 0;
    for (const auto& pool : doc["pools"].items()) {
        keys(pool, {"id", "capacity", "calendar"});
        P::Pool p{P::Id(number(pool, "id", 1, 2147483647)),
                  std::uint32_t(number(pool, "capacity", 1, 4096)), {}};
        if (pool.has("calendar")) {
            const auto& changes = pool["calendar"];
            require(changes.isArray() && changes.size() <= 1024, "Invalid resource calendar");
            steps += changes.size();
            require(steps <= 100000, "Scenario calendar budget");
            for (const auto& change : changes.items()) {
                keys(change, {"atMs", "capacity"});
                p.calendar.push_back({number(change, "atMs", 0, out.horizon - 1),
                                      std::uint32_t(number(change, "capacity", 0, p.capacity))});
            }
        }
        out.pools.push_back(std::move(p));
    }
    for (const auto& job : doc["jobs"].items()) {
        keys(job, {"id", "arrivalMs", "steps", "retainedPools", "priority"});
        P::Job j{P::Id(number(job, "id", 1, 2147483647)),
                 number(job, "arrivalMs", 0, out.horizon - 1), {}, poolList(job,"retainedPools"),
                 std::uint32_t(job.has("priority") ? number(job,"priority",0,100) : 0)};
        require(job["steps"].isArray() && job["steps"].size() <= 128, "Expected up to 128 steps per job");
        steps += job["steps"].size() + j.retainedPools.size();
        require(steps <= 100000, "Scenario step budget");
        for (const auto& step : job["steps"].items()) {
            keys(step, {"pool", "durationMs", "jitterMs", "additionalPools", "sampleKey"});
            auto extra = poolList(step,"additionalPools");
            steps += extra.size();
            require(steps <= 100000, "Scenario claim budget");
            j.steps.push_back({P::Id(number(step, "pool", 1, 2147483647)),
                               number(step, "durationMs", 1, P::maxTime),
                               step.has("jitterMs") ? number(step, "jitterMs", 0, P::maxTime) : 0, std::move(extra),
                               std::uint32_t(step.has("sampleKey") ? number(step,"sampleKey",1,2147483647) : 0)});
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
        row.set("id", n(p.id));
        row.set("capacity", n(p.capacity));
        row.set("busyMs", n(p.busyTime));
        row.set("utilizationPermille", n(p.busyTime * 1000 / (horizon * p.capacity)));
        row.set("maxQueue", n(p.maxQueue));
        row.set("queuedAtEnd", n(p.queuedAtEnd));
        row.set("inServiceAtEnd", n(p.inServiceAtEnd));
        row.set("occupiedAtEnd", n(p.inServiceAtEnd));
        row.set("availableSlotMs", n(p.availableSlotTime));
        row.set("overCapacitySlotMs", n(p.overCapacitySlotTime));
        row.set("availableAtEnd", n(p.availableAtEnd));
        if (p.availableSlotTime)
            row.set("scheduledUtilizationPermille", n((p.busyTime-p.overCapacitySlotTime)*1000/p.availableSlotTime));
        pools.push(std::move(row));
    }
    auto out = J::object();
    out.set("completed", n(r.completed));
    out.set("queued", n(r.queued));
    out.set("inService", n(r.inService));
    out.set("meanObservedWaitMs", n(r.meanObservedWait));
    out.set("pools", std::move(pools));
    struct Group { std::int64_t count=0, completed=0, queued=0, inService=0; P::Time wait=0; };
    std::map<std::uint32_t,Group> groups;
    for (const auto& job : r.jobs) {
        auto& g = groups[job.priority];
        ++g.count;
        g.wait += job.observedWait;
        if (job.state == P::State::completed) ++g.completed;
        else if (job.state == P::State::queued) ++g.queued;
        else ++g.inService;
    }
    auto priorities = J::array();
    for (const auto& [priority,g] : groups) {
        auto row = J::object();
        row.set("priority",n(priority));
        row.set("count",n(g.count));
        row.set("completed",n(g.completed));
        row.set("queued",n(g.queued));
        row.set("inService",n(g.inService));
        row.set("meanObservedWaitMs",n(g.wait/g.count));
        priorities.push(std::move(row));
    }
    out.set("priorityGroups",std::move(priorities));
    return out;
}
inline J execute(const J& args) {
    const auto action = args.getStr("action");
    if (action == "process_scenario_run") keys(args, {"action", "role", "source", "seed", "scenario"});
    else if (action == "process_scenario_compare") keys(args, {"action", "role", "source", "seed", "repeats", "baselineScenario", "variantScenario"});
    else require(false, "Unknown process scenario operation");
    require(!args.has("role") || args["role"].isString(), "Invalid role");
    require(!args.has("source") || args["source"].isString(), "Invalid source");
    const auto role = args.getStr("role", "coordinator");
    require(role == "coordinator" || role == "tester", "Coordinator required");
    require(args.getStr("source", "demo") == "demo", "Only synthetic demo is enabled");
    const auto seed = std::uint64_t(args.has("seed") ? number(args, "seed", 0, 2147483647) : 1);
    auto out = J::object();
    out.set("schema", n(1));
    out.set("synthetic", J::fromBool(true));
    out.set("writesToWorkingJournal", n(0));
    if (action == "process_scenario_run") {
        const auto s = parse(args["scenario"]);
        out.set("horizonMs", n(s.horizon));
        out.set("result", summary(P::run(s, seed), s.horizon));
        return out;
    }
    const auto b = parse(args["baselineScenario"]), v = parse(args["variantScenario"]);
    const auto repeats = std::uint32_t(number(args, "repeats", 1, 100));
    const auto c = P::compare(b, v, repeats, seed);
    auto runs = J::array();
    for (const auto& r : c.runs) {
        auto row = J::object();
        row.set("seed", J::string(std::to_string(r.seed)));
        row.set("baselineWaitMs", n(r.baselineWait));
        row.set("variantWaitMs", n(r.variantWait));
        row.set("baselineCompleted", n(r.baselineCompleted));
        row.set("variantCompleted", n(r.variantCompleted));
        runs.push(std::move(row));
    }
    const auto first = c.runs.front().seed;
    out.set("horizonMs", n(b.horizon));
    out.set("repeats", n(repeats));
    out.set("meanWaitDeltaMs", n(c.meanWaitDelta));
    out.set("p05WaitDeltaMs", n(c.p05WaitDelta));
    out.set("p95WaitDeltaMs", n(c.p95WaitDelta));
    out.set("meanCompletedDelta", n(c.meanCompletedDelta));
    out.set("runs", std::move(runs));
    out.set("sampleSeed", J::string(std::to_string(first)));
    out.set("sampleBaseline", summary(P::run(b, first), b.horizon));
    out.set("sampleVariant", summary(P::run(v, first), v.horizon));
    return out;
}
} // namespace ward::process_scenario
