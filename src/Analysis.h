#pragma once
// D07 · compare the published (or saved) plan with a redesign variant by walked distance of recorded trips ·
// D08 · training on recorded shifts with versioned scenarios, never touching working journals ·
// W7 · contact trace for infection isolation from room presence history. Synthetic data only.
#include "Flow.h"

namespace ward::analysis {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "variants", J::object(), "scenarios", J::object(), "attempts", J::array());
}

// D07: sum of walked distance over trips (from, to, count) in both plans. Unreachable trips are counted apart and never
// enter the distance totals; comparing writes nothing to the plans.
inline J compare(const J &base, const J &variant, const J &trips, const J &flowDoc) {
    auto distance = [&](const J &plan, const S &from, const S &to) -> std::optional<int64_t> {
        Floor floor(plan, {});
        auto r = flow::route(plan, floor.graph.links, flowDoc, from, to, false, "");
        if (!r.getBool("reachable")) return std::nullopt;
        return r.getInt("distanceCm");
    };
    int64_t a = 0, b = 0;
    int unreachableBase = 0, unreachableVariant = 0, compared = 0;
    auto rows = J::array();
    for (auto &t : trips.items()) {
        const auto from = label(t, "from"), to = label(t, "to");
        const int count = integer(t, "count", 1, 100000);
        const auto x = distance(base, from, to), y = distance(variant, from, to);
        if (!x) unreachableBase += count;
        if (!y) unreachableVariant += count;
        auto row = put(J::object(), "from", str(from), "to", str(to), "count", n(count));
        if (x) row.set("baseCm", n(*x));
        if (y) row.set("variantCm", n(*y));
        if (x && y) { a += *x * count; b += *y * count; compared += count; }
        rows.push(row);
    }
    auto out = put(J::object(), "trips", rows, "comparedTrips", n(compared), "baseTotalCm", n(a), "variantTotalCm", n(b),
                   "deltaCm", n(b - a), "unreachableBase", n(unreachableBase), "unreachableVariant", n(unreachableVariant));
    if (a > 0) out.set("deltaPercentTenths", n(((b - a) * 1000) / a));
    return out;
}

// D08: a scenario is a list of offers with an acceptance limit; an attempt records, per step, the trainee's response
// time or null. Missed acceptances are reported; a failed training gateway ends the attempt with no effect outside
// this document. Every save creates a new scenario version; attempts keep the version they used.
inline J saveScenario(J &d, const J &args) {
    const auto name = label(args, "name");
    check(args["steps"].isArray() && args["steps"].size() > 0 && args["steps"].size() <= 200, "Give 1..200 steps");
    for (auto &s : args["steps"].items()) { label(s, "title"); integer(s, "limitMs", 1000, 3600000); }
    auto &sc = d.member("scenarios").member(name);
    const auto version = sc["versions"].size() + 1;
    sc.member("versions").push(put(J::object(), "version", n(int64_t(version)), "steps", args["steps"]));
    return put(J::object(), "name", str(name), "version", n(int64_t(version)));
}
inline J attempt(J &d, const J &args) {
    const auto name = label(args, "name");
    check(d["scenarios"].has(name), "Unknown scenario");
    const auto &versions = d["scenarios"][name]["versions"];
    const int version = args.has("version") ? integer(args, "version", 1, int(versions.size())) : int(versions.size());
    const auto &steps = versions[size_t(version - 1)]["steps"];
    auto report = J::array();
    int missed = 0;
    const bool gatewayFailed = args.getBool("gatewayFail");
    for (size_t i = 0; i < steps.size() && !gatewayFailed; ++i) {
        const auto &resp = args["responses"][i];
        const bool ok = resp.isNumber() && resp.integer(-1) >= 0 && resp.integer(-1) <= steps[i].getInt("limitMs");
        if (!ok) ++missed;
        report.push(put(J::object(), "step", n(int64_t(i)), "title", steps[i]["title"], "accepted", flag(ok),
                        "responseMs", resp.isNumber() ? n(resp.integer(0)) : J()));
    }
    auto a = put(J::object(), "attempt", n(int64_t(d["attempts"].size() + 1)), "name", str(name), "version", n(version),
                 "status", str(gatewayFailed ? "gateway-failed" : "completed"), "missedAcceptances", n(missed), "steps", report);
    d.member("attempts").push(a);
    while (d["attempts"].size() > 1000) d.member("attempts").eraseAt(0);
    return a;
}

// W7: people and rooms that shared a room with the index person in a time window, with overlap minutes.
inline J trace(const J &devices, const S &type, const S &id, int64_t from, int64_t to) {
    struct Span { S room; int64_t a, b; };
    std::vector<Span> index;
    std::map<S, std::vector<std::pair<S, Span>>> others; // room -> (person key, span)
    for (auto &p : devices["presenceLog"].items()) {
        const int64_t a = std::max(from, p.getInt("fromMs")), b = std::min(to, p.has("toMs") ? p.getInt("toMs") : to);
        if (b <= a) continue;
        const Span s{p.getStr("room"), a, b};
        const auto key = p.getStr("type") + ":" + p.getStr("id");
        if (p.getStr("type") == type && p.getStr("id") == id) index.push_back(s);
        else others[s.room].push_back({key, s});
    }
    std::map<S, int64_t> overlap;
    std::set<S> rooms;
    for (auto &s : index) {
        rooms.insert(s.room);
        for (auto &[key, o] : others[s.room]) {
            const int64_t a = std::max(s.a, o.a), b = std::min(s.b, o.b);
            if (b > a) overlap[key] += b - a;
        }
    }
    auto people = J::array(), roomList = J::array();
    for (auto &[key, ms] : overlap) {
        const auto colon = key.find(':');
        people.push(put(J::object(), "type", str(key.substr(0, colon)), "id", str(key.substr(colon + 1)), "overlapMs", n(ms)));
    }
    for (auto &r : rooms) roomList.push(str(r));
    return put(J::object(), "rooms", roomList, "contacts", people);
}

} // namespace ward::analysis
