#pragma once
// D01 · shift schedule and approval; W3 · automatic draft from staff characteristics and past task speed;
// W8 · fatigue hints. Synthetic data only.
//
// Document `schedule`: staff profiles (qualifications, shift limit, vacations, consent to use vitals), demand per
// department/day/slot, the current draft (revision, assignments with explanations, deficits) and the approved plan.
// Rules: no one on vacation; at most one slot per day; no day slot the day after a night slot; per-person limit;
// qualification required by the demand. Ranking: fewest shifts so far, then faster median task time (from H04),
// then staff ID. The task speed is only a tie-breaker inside the rules and is never shown as a score of a person.
#include "Work.h"

namespace ward::schedule {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "inputRevision", n(0), "staff", J::object(), "demand", J::array(),
               "draft", J::object(), "approved", J::object(), "commands", J::object());
}
inline bool repeated(J &d, const J &args) {
    const auto command = label(args, "commandId");
    J body = args;
    for (auto k : {"role", "staffId", "source"}) body.erase(k);
    if (d["commands"].has(command)) { check(d["commands"][command] == body, "Command ID conflict"); return true; }
    auto &c = d.member("commands");
    if (c.size() >= 2000) c.membersMut().erase(c.membersMut().begin());
    c.set(command, body);
    return false;
}
// Median minutes from acceptance to done per staff member, from H04 tasks.
inline std::map<S, int64_t> speed(const J &work) {
    std::map<S, std::vector<int64_t>> d;
    for (auto &[id, t] : work["tasks"].members())
        if (t.getStr("status") == "done" && t.has("acceptedMs") && t.has("doneMs") && !t.getStr("assignee").empty())
            d[t.getStr("assignee")].push_back(t.getInt("doneMs") - t.getInt("acceptedMs"));
    std::map<S, int64_t> out;
    for (auto &[s, v] : d) { std::sort(v.begin(), v.end()); out[s] = v[v.size() / 2]; }
    return out;
}

inline J generate(const J &d, const J &reg, const J &work, int fromDay, int days) {
    struct Load { int shifts = 0; std::map<int, S> slotOf; };
    std::map<S, Load> load;
    const auto fast = speed(work);
    auto onVacation = [&](const J &p, int day) {
        for (auto &v : p["vacations"].items())
            if (day >= v.getInt("fromDay") && day <= v.getInt("toDay")) return true;
        return false;
    };
    auto assignments = J::array(), deficits = J::array();
    // Demand in a stable order: day, night after day, department, then qualification.
    std::vector<const J *> demand;
    for (auto &x : d["demand"].items())
        if (x.getInt("day") >= fromDay && x.getInt("day") < fromDay + days) demand.push_back(&x);
    std::sort(demand.begin(), demand.end(), [](const J *a, const J *b) {
        return std::make_tuple(a->getInt("day"), a->getStr("slot") == "night", a->getStr("departmentId"), a->getStr("qualification")) <
               std::make_tuple(b->getInt("day"), b->getStr("slot") == "night", b->getStr("departmentId"), b->getStr("qualification"));
    });
    for (auto *x : demand) {
        const int day = int(x->getInt("day"));
        const auto slot = x->getStr("slot"), dept = x->getStr("departmentId"), qual = x->getStr("qualification");
        for (int k = 0; k < int(x->getInt("need")); ++k) {
            std::vector<std::tuple<int, int64_t, S>> eligible;
            for (auto &[sid, s] : reg["staff"].members()) {
                if (s.getBool("revoked") || s.getStr("departmentId") != dept) continue;
                const auto &p = d["staff"][sid];
                if (!qual.empty()) {
                    bool has = false;
                    for (auto &q : p["qualifications"].items()) has |= q.str() == qual;
                    if (!has) continue;
                }
                if (onVacation(p, day)) continue;
                auto &l = load[sid];
                if (l.shifts >= p.getInt("maxShifts", 5)) continue;
                if (l.slotOf.count(day)) continue;
                if (slot == "day" && l.slotOf.count(day - 1) && l.slotOf[day - 1] == "night") continue; // rest after night
                if (slot == "night" && l.slotOf.count(day + 1) && l.slotOf[day + 1] == "day") continue;
                eligible.emplace_back(l.shifts, fast.count(sid) ? fast.at(sid) : INT64_MAX / 4, sid);
            }
            if (eligible.empty()) {
                deficits.push(put(J::object(), "day", n(day), "slot", str(slot), "departmentId", str(dept), "qualification", str(qual),
                                  "missing", n(int64_t(x->getInt("need")) - k)));
                break;
            }
            std::sort(eligible.begin(), eligible.end());
            const auto chosen = std::get<2>(eligible.front());
            auto &l = load[chosen];
            ++l.shifts;
            l.slotOf[day] = slot;
            S why = "eligible (department" + S(qual.empty() ? "" : ", qualification " + qual) + ", not on vacation, rest after night respected)";
            why += "; fewest shifts so far (" + std::to_string(l.shifts - 1) + ")";
            if (eligible.size() > 1 && std::get<0>(eligible[0]) == std::get<0>(eligible[1]) && fast.count(chosen))
                why += "; tie broken by shorter median task time";
            assignments.push(put(J::object(), "day", n(day), "slot", str(slot), "departmentId", str(dept), "staffId", str(chosen),
                                 "qualification", str(qual), "why", str(why)));
        }
    }
    return put(J::object(), "fromDay", n(fromDay), "days", n(days), "assignments", assignments, "deficits", deficits);
}

inline J command(J &d, const S &op, const J &args, const registry::Access &a, const J &reg, const J &work) {
    check(a.full(), "Coordinator required");
    if (repeated(d, args)) return put(J::object(), "duplicate", flag(true));
    if (op == "schedule_staff_set") {
        const auto sid = label(args, "targetStaffId");
        check(reg["staff"].has(sid), "Unknown staff");
        auto p = put(J::object(), "qualifications", args["qualifications"].isArray() ? args["qualifications"] : J::array(),
                     "maxShifts", n(integer(args, "maxShifts", 0, 31)), "vacations", args["vacations"].isArray() ? args["vacations"] : J::array(),
                     "vitalsConsent", flag(args.getBool("vitalsConsent")));
        d.member("staff").set(sid, p);
        d.set("inputRevision", n(d.getInt("inputRevision") + 1));
    } else if (op == "schedule_demand_set") {
        check(args["demand"].isArray() && args["demand"].size() <= 2000, "Invalid demand");
        for (auto &x : args["demand"].items()) {
            check(x.getStr("slot") == "day" || x.getStr("slot") == "night", "Slot must be day or night");
            check(x.getInt("need", -1) >= 0 && x.getInt("need") <= 50, "Invalid need");
        }
        d.set("demand", args["demand"]);
        d.set("inputRevision", n(d.getInt("inputRevision") + 1));
    } else if (op == "schedule_generate") {
        auto draft = generate(d, reg, work, integer(args, "fromDay", 0, 100000), integer(args, "days", 1, 62));
        draft.set("revision", n(d["draft"].getInt("revision") + 1));
        draft.set("inputRevision", d["inputRevision"]);
        d.set("draft", draft);
    } else if (op == "schedule_approve") {
        // A stale draft (inputs changed after generation, or another draft generated) is refused.
        check(d["draft"].isObject() && d["draft"].has("revision"), "Generate a draft first");
        check(integer(args, "draftRevision", 1, 1000000) == d["draft"].getInt("revision"), "Draft changed. Review the current draft.");
        check(d["draft"].getInt("inputRevision") == d.getInt("inputRevision"), "Staff or demand changed after the draft. Generate again.");
        auto approved = d["draft"];
        approved.set("approvedBy", str(a.role));
        d.set("approved", approved);
    } else {
        throw std::invalid_argument("Unknown schedule operation");
    }
    d.set("revision", n(d.getInt("revision") + 1));
    return put(J::object(), "scheduleRevision", d["revision"], "draft", d["draft"], "approved", d["approved"]);
}

// W8: continuous time on an open shift and accepted/started tasks in a row; resting heart rate only with consent.
inline J fatigue(const J &w, const J &d, const J &devices, int64_t continuousLimitMs, int taskLimit) {
    const auto now = w.getInt("nowMs");
    auto out = J::array();
    for (auto &[sid, sh] : w["shifts"].members()) {
        if (sh.getStr("status") == "closed") continue;
        for (auto &m : sh["staff"].items()) {
            const auto staff = m.str();
            int open = 0;
            for (auto &[tid, t] : w["tasks"].members())
                if (t.getStr("assignee") == staff && (t.getStr("status") == "accepted" || t.getStr("status") == "started")) ++open;
            const auto onShift = now - sh.getInt("startMs");
            auto row = put(J::object(), "staffId", str(staff), "shiftId", str(sid), "onShiftMs", n(onShift), "openTasks", n(open));
            if (d["staff"][staff].getBool("vitalsConsent"))
                for (auto &[id, dev] : devices["devices"].members())
                    if (dev["assignedTo"].getStr("type") == "staff" && dev["assignedTo"].getStr("id") == staff && dev.has("vitals"))
                        row.set("heartRate", dev["vitals"]["heartRate"]);
            auto hints = J::array();
            if (onShift > continuousLimitMs) hints.push(str("long time on shift without a break"));
            if (open > taskLimit) hints.push(str("many open tasks"));
            if (hints.size()) { row.set("hints", hints); out.push(row); }
        }
    }
    return put(J::object(), "nowMs", n(now), "staff", out);
}

} // namespace ward::schedule
