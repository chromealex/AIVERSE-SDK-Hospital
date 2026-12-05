#pragma once
// D02 equipment passport, maintenance and costs · D03 kitchen and delivery from confirmed placements ·
// D05 laundry batches and linen turnover · D09 verifiable department cost model. Synthetic data only.
// One document `services` with a section per module; every write is idempotent by command ID.
#include "Work.h"

namespace ward::services {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "commands", J::object(),
               "equipment", put(J::object(), "items", J::object(), "imports", J::object(), "repairs", J::array()),
               "kitchen", put(J::object(), "diets", J::object(), "orders", J::object(), "reconciled", J::object()),
               "laundry", put(J::object(), "clean", n(0), "inUse", n(0), "atLaundry", n(0), "reconcile", n(0), "batches", J::object()),
               "finance", put(J::object(), "rates", J::object()));
}
inline bool repeated(J &d, const J &args) {
    const auto command = label(args, "commandId");
    J body = args;
    for (auto k : {"role", "staffId", "source"}) body.erase(k);
    if (d["commands"].has(command)) { check(d["commands"][command] == body, "Command ID conflict"); return true; }
    auto &c = d.member("commands");
    if (c.size() >= 5000) c.membersMut().erase(c.membersMut().begin());
    c.set(command, body);
    return false;
}

// ---- D02 ------------------------------------------------------------------------------------------------------------
// Items overdue for inspection at `nowMs` (work clock) cannot be reserved (see flow reservations).
inline std::set<S> overdue(const J &d, int64_t nowMs) {
    std::set<S> out;
    for (auto &[id, it] : d["equipment"]["items"].members())
        if (it.has("itemId") && it.getInt("nextCheckMs", INT64_MAX) <= nowMs) out.insert(it.getStr("itemId"));
    return out;
}
inline void equipmentImport(J &d, const J &args) {
    const auto importId = label(args, "importId");
    const auto digest = args["items"].dump(-1);
    auto &eq = d.member("equipment");
    if (eq["imports"].has(importId)) { check(eq["imports"].getStr(importId) == digest, "Import ID conflict"); return; }
    check(args["items"].isArray() && args["items"].size() <= 5000, "Invalid equipment list");
    for (auto &x : args["items"].items()) {
        const auto ext = label(x, "externalId");
        auto it = eq["items"].has(ext) ? eq["items"][ext] : put(J::object(), "id", str(ext));
        // A repeated import with a new tag replaces the label; the passport and repair history stay.
        put(it, "name", str(label(x, "name")), "tag", str(label(x, "tag")), "nextCheckMs", n(x.getInt("nextCheckMs", INT64_MAX)));
        if (x.has("itemId")) it.set("itemId", str(label(x, "itemId")));
        eq.member("items").set(ext, it);
    }
    eq.member("imports").set(importId, str(digest));
}
inline void equipmentRepair(J &d, const J &args, int64_t nowMs) {
    const auto id = label(args, "equipmentId");
    check(d["equipment"]["items"].has(id), "Unknown equipment");
    d.member("equipment").member("repairs").push(put(J::object(), "equipmentId", str(id), "commandId", args["commandId"],
        "costCents", n(integer(args, "costCents", 0, 100000000)), "atMs", n(nowMs)));
    if (args.has("nextCheckMs")) d.member("equipment").member("items").member(id).set("nextCheckMs", n(args.getInt("nextCheckMs")));
}

// ---- D03 ------------------------------------------------------------------------------------------------------------
// One order per active, placed episode with a diet other than nil by mouth, keyed by (episode, day, slot). Regenerating
// after a transfer updates the bed without a duplicate; orders of discharged or unplaced episodes are withdrawn. The
// kitchen list carries bed, diet and slot only — no names.
inline J kitchenGenerate(J &d, const J &reg, int day, const S &slot) {
    check(slot == "breakfast" || slot == "lunch" || slot == "dinner", "Invalid meal slot");
    auto &k = d.member("kitchen");
    std::set<S> keep;
    for (auto &[id, e] : reg["episodes"].members()) {
        if (e.getStr("status") != "active" || !e.has("bed")) continue;
        const auto diet = k["diets"].getStr(id, "standard");
        if (diet == "npo") continue;
        const auto key = id + ":" + std::to_string(day) + ":" + slot;
        keep.insert(key);
        auto o = k["orders"].has(key) ? k["orders"][key] : put(J::object(), "key", str(key), "status", str("open"));
        put(o, "episodeId", str(id), "bed", e["bed"], "diet", str(diet), "day", n(day), "slot", str(slot));
        k.member("orders").set(key, o);
    }
    auto &orders = k.member("orders");
    for (auto it = orders.membersMut().begin(); it != orders.membersMut().end();) {
        const auto &o = it->second;
        if (o.getInt("day") == day && o.getStr("slot") == slot && !keep.count(it->first)) it = orders.membersMut().erase(it);
        else ++it;
    }
    auto list = J::array();
    for (auto &[key, o] : k["orders"].members())
        if (o.getInt("day") == day && o.getStr("slot") == slot)
            list.push(put(J::object(), "bed", o["bed"], "diet", o["diet"], "slot", o["slot"]));
    return list;
}

// ---- D05 ------------------------------------------------------------------------------------------------------------
inline void laundry(J &d, const S &op, const J &args) {
    auto &l = d.member("laundry");
    auto add = [&](const char *k, int64_t v) { l.set(k, n(l.getInt(k) + v)); check(l.getInt(k) >= 0, "Linen count below zero"); };
    if (op == "laundry_receive") { // a new delivery: counted pieces go into use, missing ones to reconciliation
        const int expected = integer(args, "expected", 1, 100000), counted = integer(args, "counted", 0, expected);
        add("inUse", counted);
        add("reconcile", expected - counted);
    } else if (op == "laundry_send") { // used linen leaves for washing
        const int qty = integer(args, "qty", 1, 100000);
        check(qty <= l.getInt("inUse"), "More than in use");
        add("inUse", -qty);
        add("atLaundry", qty);
        l.member("batches").set(label(args, "batchId"), put(J::object(), "sent", n(qty), "status", str("at-laundry")));
    } else if (op == "laundry_return") { // a washed batch comes back: counted pieces are clean, the rest to reconciliation
        const auto id = label(args, "batchId");
        check(l["batches"].has(id) && l["batches"][id].getStr("status") == "at-laundry", "Unknown or returned batch");
        const int sent = int(l["batches"][id].getInt("sent")), counted = integer(args, "counted", 0, sent);
        add("atLaundry", -sent);
        add("clean", counted);
        add("reconcile", sent - counted);
        put(l.member("batches").member(id), "status", str("returned"), "returned", n(counted));
    } else if (op == "laundry_issue") { // clean linen to a ward; the last piece goes to exactly one request
        const int qty = integer(args, "qty", 1, 100000);
        check(qty <= l.getInt("clean"), "Not enough clean linen");
        add("clean", -qty);
        add("inUse", qty);
    } else {
        throw std::invalid_argument("Unknown laundry operation");
    }
}

// ---- D09 ------------------------------------------------------------------------------------------------------------
// Rate per task kind from a benchmark (total cost / tasks). The summary splits the known part (tasks with a rate plus
// repairs, each repair command counted once) from tasks without a rate, which are reported, not guessed.
inline J financeSummary(const J &d, const J &work, int64_t from, int64_t to) {
    std::map<S, int64_t> unknown;
    int64_t known = 0;
    auto byKind = J::object();
    for (auto &[id, t] : work["tasks"].members()) {
        if (t.getStr("status") != "done" || t.getInt("doneMs") < from || t.getInt("doneMs") >= to) continue;
        const auto kind = t.getStr("kind");
        const auto &rate = d["finance"]["rates"][kind];
        if (rate.isObject()) {
            known += rate.getInt("perTaskCents");
            byKind.set(kind, n(byKind.getInt(kind) + rate.getInt("perTaskCents")));
        } else {
            ++unknown[kind];
        }
    }
    int64_t repairs = 0;
    for (auto &r : d["equipment"]["repairs"].items())
        if (r.getInt("atMs") >= from && r.getInt("atMs") < to) repairs += r.getInt("costCents");
    auto missing = J::object();
    for (auto &[k, c] : unknown) missing.set(k, n(c));
    return put(J::object(), "knownCents", n(known + repairs), "tasksCents", n(known), "repairsCents", n(repairs),
               "byKindCents", byKind, "tasksWithoutRate", missing);
}

inline J command(J &d, const S &op, const J &args, const registry::Access &a, const J &reg, int64_t nowMs) {
    const bool finance = op.rfind("finance_", 0) == 0;
    check(finance ? (a.full() || a.role == "finance") : (a.full() || a.role == "nurse"), "Access denied");
    if (repeated(d, args)) return put(J::object(), "duplicate", flag(true));
    auto result = J::object();
    if (op == "equipment_import") { check(a.full(), "Coordinator required"); equipmentImport(d, args); }
    else if (op == "equipment_repair") equipmentRepair(d, args, nowMs);
    else if (op == "kitchen_diet_set") {
        const auto e = label(args, "episodeId"), diet = label(args, "diet");
        check(diet == "standard" || diet == "diabetic" || diet == "soft" || diet == "npo", "Invalid diet");
        check(reg["episodes"].has(e), "Unknown episode");
        check(a.canWrite(reg["episodes"][e].getStr("departmentId")), "Access denied");
        d.member("kitchen").member("diets").set(e, str(diet));
    } else if (op == "kitchen_generate") {
        check(a.full(), "Coordinator required");
        result.set("orders", kitchenGenerate(d, reg, integer(args, "day", 0, 100000), label(args, "slot")));
    } else if (op == "kitchen_reconcile") {
        const auto key = std::to_string(integer(args, "day", 0, 100000)) + ":" + label(args, "slot");
        auto &rec = d.member("kitchen").member("reconciled");
        check(!rec.has(key), "Already reconciled");
        int count = 0;
        for (auto &[k, o] : d["kitchen"]["orders"].members())
            if (std::to_string(o.getInt("day")) + ":" + o.getStr("slot") == key) ++count;
        rec.set(key, put(J::object(), "orders", n(count), "atMs", n(nowMs)));
    } else if (op.rfind("laundry_", 0) == 0) laundry(d, op, args);
    else if (op == "finance_rate_set") {
        const auto kind = label(args, "kind");
        const int64_t total = integer(args, "totalCents", 0, 1000000000), tasks = integer(args, "tasks", 1, 1000000);
        d.member("finance").member("rates").set(kind, put(J::object(), "totalCents", n(total), "tasks", n(tasks), "perTaskCents", n(total / tasks)));
    } else throw std::invalid_argument("Unknown service operation");
    d.set("revision", n(d.getInt("revision") + 1));
    return result;
}

inline J view(const J &d, const S &section, const registry::Access &a) {
    if (section == "finance") check(a.full() || a.role == "finance", "Access denied");
    check(section == "equipment" || section == "kitchen" || section == "laundry" || section == "finance", "Unknown section");
    auto out = d[section];
    if (section == "kitchen") { // the kitchen sees beds and diets only
        auto list = J::array();
        for (auto &[k, o] : d["kitchen"]["orders"].members())
            list.push(put(J::object(), "bed", o["bed"], "diet", o["diet"], "day", o["day"], "slot", o["slot"]));
        out = put(J::object(), "orders", list, "reconciled", d["kitchen"]["reconciled"]);
    }
    out.set("servicesRevision", d["revision"]);
    return out;
}

} // namespace ward::services
