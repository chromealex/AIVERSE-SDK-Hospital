#pragma once
#include "ProcessScenario.h"
#include <map>
#include <utility>

// Hospital-specific mapping of an immutable published layout to the shared
// analytical engine. Route resolution is injected by the existing Flow owner.
namespace ward::process_layout {
using process_scenario::J;
using process_scenario::n;
using process_scenario::keys;
using process_scenario::require;
using process_scenario::number;
using process_scenario::parse;
namespace P = process_scenario::P;
using process_scenario::execute;
using S = std::string;
inline constexpr P::Id travelPool = 2147483647;
inline void admission(const J& args) {
    const auto action = args.getStr("action");
    if (action == "process_layout_context") keys(args, {"action","role","source"});
    else if (action == "process_layout_compare")
        keys(args, {"action","role","source","seed","repeats","baselineScenario","variantScenario",
                    "publishedRevision","flowRevision","poolRooms","mode"});
    else if (action == "process_layout_optimize")
        keys(args, {"action","role","source","scenario","choices","limits",
                    "publishedRevision","flowRevision","placements","mode"});
    else require(false, "Unknown layout scenario operation");
    require(!args.has("role") || args["role"].isString(), "Invalid role");
    require(!args.has("source") || args["source"].isString(), "Invalid source");
    const auto role = args.getStr("role","coordinator");
    require(role == "coordinator" || role == "tester", "Coordinator required");
    require(args.getStr("source","demo") == "demo", "Only synthetic demo is enabled");
}
inline std::map<S,const J*> rooms(const J& plan) {
    std::map<S,const J*> out;
    for (const auto& item : plan["items"].items())
        if (item.getStr("kind") == "room")
            require(out.emplace(item.getStr("id"), &item).second, "Duplicate room ID");
    return out;
}
inline J context(const J& plan, std::int64_t published, std::int64_t flowRevision) {
    J list = J::array();
    for (const auto& [id, item] : rooms(plan)) {
        auto row = J::object();
        row.set("id", J::string(id));
        row.set("code", (*item)["code"]);
        row.set("name", (*item)["name"]);
        row.set("building", J::string(item->getStr("building","main")));
        row.set("level", n(item->getInt("level",1)));
        list.push(std::move(row));
    }
    auto out = J::object();
    out.set("publishedRevision", n(published));
    out.set("flowRevision", n(flowRevision));
    out.set("rooms", std::move(list));
    return out;
}
struct RouteUnavailable : std::invalid_argument { using std::invalid_argument::invalid_argument; };
struct PreparedComparison { J request; J metadata; };
template<class Route>
inline PreparedComparison prepareComparison(const J& args, const J& plan, std::int64_t published, std::int64_t flowRevision, Route&& route) {
    admission(args);
    require(published > 0, "Publish the layout before linking scenarios");
    require(number(args,"publishedRevision",1,10000000) == published, "Published layout changed. Refresh.");
    require(number(args,"flowRevision",0,2147483647) == flowRevision, "Flow rules changed. Refresh.");
    const auto mode = args.getStr("mode","walk");
    require(!args.has("mode") || args["mode"].isString(), "Invalid mode");
    require(mode == "walk" || mode == "trolley", "Invalid mode");
    const auto b = parse(args["baselineScenario"]), v = parse(args["variantScenario"]);
    require(!b.jobs.empty() && b.jobs.size() <= 4096 && v.jobs.size() == b.jobs.size(),
            "Layout comparison requires 1..4096 matching jobs");
    std::set<P::Id> poolIds, variantIds;
    for (const auto& p : b.pools) poolIds.insert(p.id);
    for (const auto& p : v.pools) variantIds.insert(p.id);
    require(poolIds == variantIds && !poolIds.contains(travelPool), "Pool sets must match; reserved travel pool ID");
    require(poolIds.size() < 128, "Leave one pool for travel");
    std::map<P::Id,const P::Job*> baselineJobs;
    std::set<P::Id> primaryPools;
    for (const auto& j : b.jobs) {
        baselineJobs.emplace(j.id, &j);
        for (const auto& step : j.steps) primaryPools.insert(step.pool);
    }
    for (const auto& j : v.jobs) {
        const auto it = baselineJobs.find(j.id);
        require(it != baselineJobs.end(), "Job sets must match");
        const auto& other = *it->second;
        require(j.arrival == other.arrival && j.steps.size() == other.steps.size() &&
                j.retainedPools == other.retainedPools && j.priority == other.priority, "Job paths, priority and retained claims must match");
        for (std::size_t k=0;k<j.steps.size();++k)
            require(j.steps[k].pool == other.steps[k].pool &&
                    j.steps[k].additionalPools == other.steps[k].additionalPools, "Job paths and step claims must match");
    }
    const auto available = rooms(plan);
    std::map<P::Id,S> codes;
    require(args["poolRooms"].isArray() && args["poolRooms"].size() >= primaryPools.size() &&
            args["poolRooms"].size() <= poolIds.size(), "Assign one room per primary pool");
    for (const auto& item : args["poolRooms"].items()) {
        keys(item, {"pool","roomId"});
        const auto pool = P::Id(number(item,"pool",1,2147483647));
        const auto room = item.getStr("roomId");
        const auto it = available.find(room);
        require(item["roomId"].isString() && it != available.end(), "Unknown published room");
        require(poolIds.contains(pool) && codes.emplace(pool,it->second->getStr("code")).second,
                "Invalid or duplicate pool mapping");
    }
    for (auto id : primaryPools) require(codes.contains(id), "Missing primary pool room");
    std::map<std::pair<S,S>,P::Time> cache;
    auto legs = J::array();
    auto travel = [&](P::Id from, P::Id to) -> P::Time {
        const auto& a = codes.at(from);
        const auto& bcode = codes.at(to);
        if (a == bcode) return 0;
        const auto key = std::make_pair(a,bcode);
        if (const auto it = cache.find(key); it != cache.end()) return it->second;
        require(cache.size() < 64, "Too many distinct travel legs");
        const auto result = route(a,bcode,mode == "trolley");
        if (!result.getBool("reachable")) throw RouteUnavailable("No permitted route: " + a + " -> " + bcode);
        const auto seconds = result.getInt("seconds",-1);
        require(seconds >= 0 && seconds <= P::maxTime/1000, "Invalid route duration");
        const auto ms = seconds * 1000;
        cache.emplace(key,ms);
        auto leg = J::object();
        leg.set("from", J::string(a));
        leg.set("to", J::string(bcode));
        leg.set("durationMs", n(ms));
        leg.set("steps", result["steps"]);
        legs.push(std::move(leg));
        return ms;
    };
    auto expand = [&](J doc) {
        bool used = false;
        for (auto& job : doc.member("jobs").itemsMut()) {
            auto steps = J::array();
            P::Id previous = 0;
            std::int64_t sampleKey = 0;
            for (const auto& step : job["steps"].items()) {
                const auto pool = P::Id(step.getInt("pool"));
                if (previous) {
                    const auto duration = travel(previous,pool);
                    if (duration) {
                        auto leg = J::object();
                        leg.set("pool", n(travelPool));
                        leg.set("durationMs", n(duration));
                        steps.push(std::move(leg));
                        used = true;
                    }
                }
                auto service = step;
                ++sampleKey;
                if (!service.has("sampleKey")) service.set("sampleKey",n(sampleKey));
                steps.push(std::move(service));
                previous = pool;
            }
            job.set("steps",std::move(steps));
        }
        // Every job can travel simultaneously. This is latency, not a second
        // physical resource/traffic solver; no queue is introduced by this pool.
        if (used) {
            auto p = J::object();
            p.set("id", n(travelPool));
            p.set("capacity",n(std::int64_t(b.jobs.size())));
            doc.member("pools").push(std::move(p));
        }
        return doc;
    };
    J normalized = J::object();
    normalized.set("action", J::string("process_scenario_compare"));
    normalized.set("role", J::string(args.getStr("role","coordinator")));
    normalized.set("repeats",args["repeats"]);
    if (args.has("seed")) normalized.set("seed",args["seed"]);
    normalized.set("baselineScenario", expand(args["baselineScenario"]));
    normalized.set("variantScenario", expand(args["variantScenario"]));
    auto result = J::object();
    result.set("publishedRevision",n(published));
    result.set("flowRevision",n(flowRevision));
    result.set("mode",J::string(mode));
    result.set("poolRooms",args["poolRooms"]);
    result.set("travelPoolId",n(travelPool));
    result.set("travelLegs",std::move(legs));
    return {std::move(normalized),std::move(result)};
}
template<class Route>
inline J compare(const J& args,const J& plan,std::int64_t published,std::int64_t flowRevision,Route&& route) {
    auto prepared=prepareComparison(args,plan,published,flowRevision,std::forward<Route>(route));
    auto result=execute(prepared.request);
    for (const auto& [key,value]:prepared.metadata.members()) result.set(key,value);
    return result;
}
} // namespace ward::process_layout
