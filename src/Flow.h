#pragma once
// H05 · routes, reserves, flow separation and issue (acceptance C4–C6).
//
// Document `flow`: closures of connectors (lift shafts, stairs, doors, campus passages), flow rules (which flows may
// use a connector: patient, staff, visitor, infectious, clean, dirty …), and reservations of movable items
// (wheelchairs, trolleys, any plan item) with issue and return. Routes use the campus router with a filter, so a
// closed lift changes the time (C4) and a trolley never takes stairs (C5); two competing reservations give one item
// and an available alternative (C6). The device side of C6 (packets of an old owner, demo events in a pilot) lives in
// src/Devices.h.
#include "Site.h"
#include "Registry.h"

namespace ward::flow {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "nextReservation", n(1), "closures", J::object(),
               "rules", J::object(), "reservations", J::object(), "commands", J::object(), "journal", J::array(),
               "journalSeq", n(0));
}
inline void bump(J &f) { f.set("revision", n(f.getInt("revision") + 1)); }
inline void journal(J &f, J e) {
    const auto seq = f.getInt("journalSeq") + 1;
    f.set("journalSeq", n(seq));
    e.set("seq", n(seq));
    f.member("journal").push(std::move(e));
    while (f["journal"].size() > 5000) f.member("journal").eraseAt(0);
}
inline const std::set<S> &flows() {
    static const std::set<S> k{"patient", "staff", "visitor", "infectious", "clean", "dirty", "supply"};
    return k;
}

// Guest path: the visitor flow, never through patient wards or rooms the coordinator restricted.
inline std::set<S> guestAvoid(const J &plan, const J &f) {
    std::set<S> out;
    for (auto &o : plan["items"].items())
        if (o.getStr("kind") == "room" && o.getStr("use") == "ward") out.insert(o.getStr("code"));
    for (auto &r : f["guestRestricted"].items()) out.insert(r.str());
    return out;
}
// Route with closures and flow rules. A connector with rules admits only the listed flows; without rules, all.
// `avoid`: rooms a route may not pass through (it may still start or end there) — the guest path (H07).
inline J route(const J &plan, const J &links, const J &f, const S &from, const S &to, bool trolley, const S &flowName,
               const std::set<S> &avoid = {}) {
    check(flowName.empty() || flows().count(flowName), "Unknown flow");
    site::Site campus(plan);
    std::set<S> closedNow;
    for (auto &[k, v] : f["closures"].members()) closedNow.insert(k);
    auto allow = [&](const S &, const S &via, const S &a, const S &b) {
        if (closedNow.count(via)) return false;
        for (const S *room : {&a, &b})
            if (avoid.count(*room) && *room != from && *room != to) return false;
        if (flowName.empty() || !f["rules"].has(via)) return true;
        for (auto &x : f["rules"][via].items())
            if (x.str() == flowName) return true;
        return false;
    };
    site::Router router(plan, campus, links, trolley, allow);
    auto r = router.route(from, to);
    r.set("mode", str(trolley ? "trolley" : "walk"));
    if (!flowName.empty()) r.set("flow", str(flowName));
    auto closed = J::array();
    for (auto &c : closedNow) closed.push(str(c));
    r.set("closed", closed);
    return r;
}

inline bool overlaps(const J &r, int64_t from, int64_t to) {
    const auto st = r.getStr("status");
    return (st == "reserved" || st == "issued") && r.getInt("fromMs") < to && from < r.getInt("toMs");
}
inline const J *planItem(const J &plan, const S &id) {
    for (auto &o : plan["items"].items())
        if (o.getStr("id") == id) return &o;
    return nullptr;
}
// D02: items overdue for inspection are listed in the transient "_blocked" key by the caller and never offered.
inline bool blocked(const J &f, const S &item) {
    for (auto &b : f["_blocked"].items()) if (b.str() == item) return true;
    return false;
}
inline bool freeFor(const J &f, const S &item, int64_t from, int64_t to) {
    if (blocked(f, item)) return false;
    for (auto &[id, r] : f["reservations"].members())
        if (r.getStr("item") == item && overlaps(r, from, to)) return false;
    return true;
}
// Free items of the same kind, nearest first: same building and floor, then planar distance, then ID.
inline std::vector<S> alternatives(const J &plan, const J &f, const J &wanted, int64_t from, int64_t to) {
    std::vector<std::tuple<int, int64_t, S>> list;
    const Box w(wanted);
    for (auto &o : plan["items"].items()) {
        if (o.getStr("kind") != wanted.getStr("kind") || o.getStr("id") == wanted.getStr("id")) continue;
        if (!freeFor(f, o.getStr("id"), from, to)) continue;
        const Box b(o);
        const int other = (b.building != w.building) * 2 + (b.level != w.level);
        const int64_t dx = (b.x + b.w / 2) - (w.x + w.w / 2), dy = (b.y + b.d / 2) - (w.y + w.d / 2);
        list.emplace_back(other, dx * dx + dy * dy, o.getStr("id"));
    }
    std::sort(list.begin(), list.end());
    std::vector<S> out;
    for (auto &[o, d, id] : list) out.push_back(id);
    return out;
}

inline bool repeated(J &f, const J &args) {
    const auto command = label(args, "commandId");
    J body = args;
    for (auto k : {"role", "staffId", "source"}) body.erase(k);
    if (f["commands"].has(command)) {
        check(f["commands"][command] == body, "Command ID conflict");
        return true;
    }
    auto &c = f.member("commands");
    if (c.size() >= 5000) c.membersMut().erase(c.membersMut().begin());
    c.set(command, body);
    return false;
}

// Writes. Closures and rules need coordinator/tester; reservations also a nurse for her department's holders.
inline J command(J &f, const S &op, const J &args, const registry::Access &a, const J &reg, const J &plan) {
    auto result = J::object();
    if (repeated(f, args)) return put(std::move(result), "duplicate", flag(true));
    if (op == "flow_close" || op == "flow_open") {
        check(a.full(), "Coordinator required");
        const auto via = label(args, "connector");
        if (op == "flow_close") {
            check(!f["closures"].has(via), "Already closed");
            f.member("closures").set(via, put(J::object(), "reason", str(args.has("reason") ? label(args, "reason") : S("closed"))));
        } else {
            check(f["closures"].has(via), "Not closed");
            f.member("closures").erase(via);
        }
        journal(f, put(J::object(), "kind", str(op == "flow_close" ? "close" : "open"), "connector", str(via)));
    } else if (op == "flow_rule_set") {
        check(a.full(), "Coordinator required");
        const auto via = label(args, "connector");
        if (!args.has("flows") || !args["flows"].size()) f.member("rules").erase(via);
        else {
            auto list = J::array();
            for (auto &x : args["flows"].items()) {
                check(flows().count(x.str()), "Unknown flow");
                list.push(x);
            }
            f.member("rules").set(via, list);
        }
        journal(f, put(J::object(), "kind", str("rule"), "connector", str(via)));
    } else if (op == "flow_guest_restrict") {
        check(a.full(), "Coordinator required");
        auto list = J::array();
        for (auto &r : args["rooms"].items()) {
            check(r.isString() && !r.str().empty() && r.str().size() <= 96, "Invalid room");
            list.push(r);
        }
        check(list.size() <= 512, "Too many rooms");
        f.set("guestRestricted", list);
        journal(f, put(J::object(), "kind", str("guest-restrict"), "count", n(int64_t(list.size()))));
    } else if (op == "flow_reserve") {
        const auto itemId = label(args, "itemId");
        const auto *item = planItem(plan, itemId);
        check(item && item->getStr("kind") != "room" && item->getStr("kind") != "door", "Reserve a movable plan item");
        const auto holderType = label(args, "holderType"), holderId = label(args, "holderId");
        S dept;
        if (holderType == "episode") dept = reg["episodes"][holderId].getStr("departmentId");
        else if (holderType == "task") dept = args.getStr("departmentId");
        else check(false, "Holder must be an episode or a task");
        check(holderType != "episode" || reg["episodes"][holderId].getStr("status") == "active", "Unknown or discharged episode");
        check(a.canWrite(dept), "Access denied");
        const int64_t from = args.getInt("fromMs", -1), to = args.getInt("toMs", -1);
        check(from >= 0 && to > from && to - from <= int64_t(7) * 86400000, "Invalid reservation window");
        S chosen = itemId;
        if (!freeFor(f, itemId, from, to)) {
            // C6: the second of two competing requests gets an available alternative, never the same item.
            const auto alt = alternatives(plan, f, *item, from, to);
            check(!alt.empty(), "Item is reserved and no alternative is free");
            check(args.getBool("acceptAlternative"), "Item is reserved; alternative " + alt.front());
            chosen = alt.front();
            result.set("alternativeFor", str(itemId));
        }
        const auto id = "RS" + std::to_string(f.getInt("nextReservation"));
        f.set("nextReservation", n(f.getInt("nextReservation") + 1));
        f.member("reservations").set(id, put(J::object(), "id", str(id), "item", str(chosen), "kind", (*planItem(plan, chosen))["kind"],
                                             "holderType", str(holderType), "holderId", str(holderId), "departmentId", str(dept),
                                             "fromMs", n(from), "toMs", n(to), "status", str("reserved")));
        result.set("reservation", f["reservations"][id]);
        journal(f, put(J::object(), "kind", str("reserve"), "reservationId", str(id), "item", str(chosen)));
    } else if (op == "flow_issue" || op == "flow_return" || op == "flow_cancel") {
        const auto id = label(args, "reservationId");
        check(f["reservations"].has(id), "Unknown reservation");
        auto &r = f.member("reservations").member(id);
        check(a.canWrite(r.getStr("departmentId")), "Access denied");
        const auto st = r.getStr("status");
        if (op == "flow_issue") check(st == "reserved", "Reservation is not waiting for issue");
        if (op == "flow_return") check(st == "issued", "Item is not issued");
        if (op == "flow_cancel") check(st == "reserved", "Only a reservation not yet issued can be cancelled");
        r.set("status", str(op == "flow_issue" ? "issued" : op == "flow_return" ? "returned" : "cancelled"));
        result.set("reservation", r);
        journal(f, put(J::object(), "kind", str(op.substr(5)), "reservationId", str(id)));
    } else {
        throw std::invalid_argument("Unknown flow operation");
    }
    bump(f);
    return result;
}

inline J view(const J &f, const registry::Access &a) {
    auto res = J::array();
    for (auto &[id, r] : f["reservations"].members())
        if (a.full() || a.masked() || a.sees(r.getStr("departmentId"))) {
            auto x = r;
            if (a.masked()) x.erase("holderId");
            res.push(x);
        }
    return put(J::object(), "flowRevision", f["revision"], "closures", f["closures"], "rules", f["rules"], "reservations", res,
               "guestRestricted", f["guestRestricted"].isArray() ? f["guestRestricted"] : J::array());
}

} // namespace ward::flow
