#pragma once
// Synthetic process scenarios. Parsing and reports come from the shared AIVERSE
// Simulation SDK (scenario schema 1) over the engine solver aiverse::lib::process;
// this file keeps only the Hospital host rules: roles, demo source and the envelope.
#include "engine/data/Json.h"
#include <aiverse/simulation/json_aiverse.hpp>
#include <aiverselib/process/ProcessSimulation.h>
#include <initializer_list>
#include <string>
#include <vector>

namespace ward::process_scenario {
using J = aiverse::Json;
namespace P = aiverse::lib::process;
namespace sim = aiverse::simulation;
using Format = sim::AiverseJson;
using sim::scenario::require;
inline std::int64_t number(const J& obj, const char* key, std::int64_t lo, std::int64_t hi) {
    return sim::scenario::number<Format>(obj, key, lo, hi);
}
inline J n(std::int64_t value) { return J::number(value); }
inline void keys(const J& obj, std::initializer_list<const char*> allowed) {
    sim::scenario::keys<Format>(obj, allowed);
}
inline std::vector<P::Id> poolList(const J& obj, const char* field) {
    return sim::scenario::pool_list<Format>(obj, field);
}
inline P::Scenario parse(const J& doc) { return sim::scenario::parse<Format>(doc); }
inline J summary(const P::Result& r, P::Time horizon) { return sim::scenario::summary<Format>(r, horizon); }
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
        sim::scenario::write_run<Format>(out, parse(args["scenario"]), seed);
        return out;
    }
    const auto b = parse(args["baselineScenario"]), v = parse(args["variantScenario"]);
    const auto repeats = std::uint32_t(number(args, "repeats", 1, 100));
    sim::scenario::write_compare<Format>(out, b, v, repeats, seed);
    return out;
}
} // namespace ward::process_scenario
