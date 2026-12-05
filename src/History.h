#pragma once
// H06 · history, branching, metrics and synthetic shift forecast (acceptance A4–A5, C8, C12).
//
// - History: anonymized snapshots of the working state (bed statuses, task counts, room headcounts — no names, no
//   episode or staff IDs) every 5 minutes of the work clock and on demand before a window (A4). Reading a point
//   returns the snapshot at or before it (A5).
// - Metrics: response to offered tasks — median minutes to acceptance over answered offers and the share without an
//   answer (C12 «1, 3, 8 minutes and one miss → median 3, 25 % unanswered»).
// - Forecast: a branch of the current state run as a deterministic discrete-event model for N repeats with seeded
//   arrival jitter, a baseline against a variant (for example cleaning 30 → 15 minutes). It never writes to the
//   working documents or journals (C8).
#include "Work.h"

namespace ward::history {

inline J empty() { return put(J::object(), "schema", n(1), "snapshots", J::array(), "lastBoundaryMs", n(-1)); }

// Anonymized picture of now: no person appears, only counts per room and statuses per bed.
inline J capture(const J &w, const J &occupancy, const J &plan, const J &devices, int64_t atMs, const S &reason) {
    auto beds = J::object();
    for (auto &[bed, room] : bedRooms(plan))
        if (room) beds.set(bed, str(occupancy["states"].getStr(bed, "unknown")));
    auto tasks = J::object();
    for (auto &[id, t] : w["tasks"].members()) {
        const auto key = t.getStr("kind") + ":" + t.getStr("status");
        tasks.set(key, n(tasks.getInt(key) + 1));
    }
    auto rooms = J::object();
    for (auto &[id, d] : devices["devices"].members())
        if (d.getStr("status") == "active" && d.has("presence") && d.has("assignedTo")) {
            const auto key = d["presence"].getStr("zone");
            rooms.set(key, n(rooms.getInt(key) + 1));
        }
    return put(J::object(), "atMs", n(atMs), "reason", str(reason), "beds", beds, "tasks", tasks, "rooms", rooms);
}
inline void add(J &h, J snap) {
    h.member("snapshots").push(std::move(snap));
    while (h["snapshots"].size() > 600) h.member("snapshots").eraseAt(0); // > 24 h at 5 min plus window marks
}
// Called after the work clock moved from `before` to `after`: one snapshot per 5-minute boundary crossed.
inline void onStep(J &h, const J &w, const J &occupancy, const J &plan, const J &devices, int64_t before, int64_t after) {
    constexpr int64_t every = 5 * 60000;
    for (int64_t b = (before / every + 1) * every; b <= after; b += every)
        if (b > h.getInt("lastBoundaryMs")) {
            add(h, capture(w, occupancy, plan, devices, b, "interval"));
            h.set("lastBoundaryMs", n(b));
        }
}
inline J at(const J &h, int64_t atMs) {
    const J *best = nullptr;
    for (auto &s : h["snapshots"].items())
        if (s.getInt("atMs") <= atMs && (!best || s.getInt("atMs") >= best->getInt("atMs"))) best = &s;
    check(best != nullptr, "No snapshot at or before this time");
    return *best;
}

// C12: minutes from offer to acceptance for tasks offered in [from, to); offers never accepted count as unanswered.
inline J metrics(const J &w, int64_t from, int64_t to) {
    std::vector<int64_t> waits;
    int unanswered = 0;
    for (auto &[id, t] : w["tasks"].members()) {
        if (!t.has("offeredMs") || t.getInt("offeredMs") < from || t.getInt("offeredMs") >= to) continue;
        if (t.has("acceptedMs")) waits.push_back(t.getInt("acceptedMs") - t.getInt("offeredMs"));
        else ++unanswered;
    }
    std::sort(waits.begin(), waits.end());
    const auto total = int64_t(waits.size()) + unanswered;
    auto out = put(J::object(), "offers", n(total), "answered", n(int64_t(waits.size())), "unanswered", n(unanswered));
    if (!waits.empty()) {
        const auto m = waits.size() % 2 ? waits[waits.size() / 2] : (waits[waits.size() / 2 - 1] + waits[waits.size() / 2]) / 2;
        out.set("medianMs", n(m));
    }
    if (total) out.set("unansweredPercentTenths", n((unanswered * 1000 + total / 2) / total));
    return out;
}

// ---- forecast -------------------------------------------------------------------------------------------------------
// Synthetic model of bed flow: discharges free a bed after cleaning; each arrival takes the bed that becomes ready
// first; its wait is max(0, ready − arrival). Seeded jitter moves arrivals within ±jitter; the same seeds are used for
// baseline and variant so the difference is the scenario change only.
struct Event { int64_t atMs; S bed; };
inline uint64_t mix(uint64_t x) {
    x += 0x9e3779b97f4a7c15ull;
    x = (x ^ (x >> 30)) * 0xbf58476d1ce4e5b9ull;
    x = (x ^ (x >> 27)) * 0x94d049bb133111ebull;
    return x ^ (x >> 31);
}
inline std::vector<int64_t> simulate(const std::vector<Event> &discharges, std::vector<int64_t> arrivals, int64_t cleaningMs,
                                     int64_t jitterMs, uint64_t seed) {
    std::vector<int64_t> ready;
    for (auto &d : discharges) ready.push_back(d.atMs + cleaningMs);
    std::sort(ready.begin(), ready.end());
    for (size_t i = 0; i < arrivals.size(); ++i)
        if (jitterMs) arrivals[i] -= int64_t(mix(seed * 1000003 + i) % uint64_t(jitterMs + 1)); // earlier, never later
    std::sort(arrivals.begin(), arrivals.end());
    std::vector<int64_t> waits;
    for (size_t i = 0; i < arrivals.size(); ++i)
        waits.push_back(i < ready.size() ? std::max<int64_t>(0, ready[i] - arrivals[i]) : -1); // -1: no bed in horizon
    return waits;
}
inline J forecast(const J &w, const J &args) {
    const auto repeats = integer(args, "repeats", 1, 100);
    const int64_t base = w["config"].getInt("cleaningMs"), variant = args.has("cleaningMs") ? args.getInt("cleaningMs") : base;
    check(variant >= 0 && variant <= 86400000, "Invalid cleaningMs");
    const int64_t jitter = args.getInt("jitterMs", 0);
    check(jitter >= 0 && jitter <= 3600000, "Invalid jitterMs");
    std::vector<Event> discharges;
    for (auto &d : args["discharges"].items()) discharges.push_back({d.getInt("atMs"), d.getStr("bed")});
    std::vector<int64_t> arrivals;
    for (auto &a : args["arrivals"].items()) arrivals.push_back(a.getInt("atMs"));
    check(!arrivals.empty() && arrivals.size() <= 500 && discharges.size() <= 500, "Give 1..500 arrivals and up to 500 discharges");
    auto runs = J::array();
    for (int r = 0; r < repeats; ++r) {
        const uint64_t seed = uint64_t(args.getInt("seed", 1)) + uint64_t(r);
        auto summarize = [&](const std::vector<int64_t> &waits) {
            int64_t sum = 0, missed = 0;
            for (auto x : waits) { if (x < 0) ++missed; else sum += x; }
            const auto served = int64_t(waits.size()) - missed;
            return put(J::object(), "meanWaitMs", n(served ? sum / served : 0), "missed", n(missed));
        };
        auto b = summarize(simulate(discharges, arrivals, base, jitter, seed));
        auto v = summarize(simulate(discharges, arrivals, variant, jitter, seed));
        runs.push(put(J::object(), "seed", n(int64_t(seed)), "baseline", b, "variant", v,
                      "deltaMeanWaitMs", n(v.getInt("meanWaitMs") - b.getInt("meanWaitMs"))));
    }
    return put(J::object(), "baselineCleaningMs", n(base), "variantCleaningMs", n(variant), "repeats", n(repeats), "runs", runs,
               "writesToWorkingJournal", n(0));
}

} // namespace ward::history
