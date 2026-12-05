#pragma once
// H07 · stock, queue, guest path and voice actions (acceptance C11; microphone failure; repeated write-off).
//
// Document `stock`:
//  - items with quantity and minimum; a write-off is idempotent by command ID (a repeated write-off changes nothing);
//    falling below the minimum opens exactly one replenishment request until it is received (C11);
//  - service-point queues with ticket codes only, so the public board is anonymized (C11);
//  - voice actions are two-phase: an intent recognized on the device is proposed, then confirmed or cancelled; a
//    cancelled action or an unavailable microphone leaves the state unchanged.
// The guest path (C11) is a flow route with the visitor flow that avoids restricted rooms (src/Flow.h).
#include "Registry.h"

namespace ward::stock {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "items", J::object(), "requests", J::object(), "nextRequest", n(1),
               "queues", J::object(), "voice", J::object(), "nextVoice", n(1), "commands", J::object(), "journal", J::array(),
               "journalSeq", n(0));
}
inline void bump(J &s) { s.set("revision", n(s.getInt("revision") + 1)); }
inline void journal(J &s, J e) {
    const auto seq = s.getInt("journalSeq") + 1;
    s.set("journalSeq", n(seq));
    e.set("seq", n(seq));
    s.member("journal").push(std::move(e));
    while (s["journal"].size() > 5000) s.member("journal").eraseAt(0);
}
inline bool repeated(J &s, const J &args) {
    const auto command = label(args, "commandId");
    J body = args;
    for (auto k : {"role", "staffId", "source"}) body.erase(k);
    if (s["commands"].has(command)) {
        check(s["commands"][command] == body, "Command ID conflict");
        return true;
    }
    auto &c = s.member("commands");
    if (c.size() >= 5000) c.membersMut().erase(c.membersMut().begin());
    c.set(command, body);
    return false;
}
inline S openRequest(const J &s, const S &sku) {
    for (auto &[id, r] : s["requests"].members())
        if (r.getStr("sku") == sku && r.getStr("status") == "open") return id;
    return {};
}

// Write-off shared by direct commands and confirmed voice actions.
inline void use(J &s, const S &sku, int qty) {
    check(s["items"].has(sku), "Unknown item");
    auto &it = s.member("items").member(sku);
    check(qty > 0 && qty <= it.getInt("qty"), "Not enough in stock");
    it.set("qty", n(it.getInt("qty") - qty));
    journal(s, put(J::object(), "kind", str("use"), "sku", str(sku), "qty", n(qty)));
    if (it.getInt("qty") < it.getInt("min") && openRequest(s, sku).empty()) {
        const auto id = "RQ" + std::to_string(s.getInt("nextRequest"));
        s.set("nextRequest", n(s.getInt("nextRequest") + 1));
        s.member("requests").set(id, put(J::object(), "id", str(id), "sku", str(sku), "qty", n(it.getInt("min") * 2 - it.getInt("qty")),
                                          "status", str("open")));
        journal(s, put(J::object(), "kind", str("request"), "requestId", str(id), "sku", str(sku)));
    }
}

inline J command(J &s, const S &op, const J &args, const registry::Access &a) {
    auto result = J::object();
    if (repeated(s, args)) return put(std::move(result), "duplicate", flag(true));
    if (op == "stock_set") {
        check(a.full(), "Coordinator required");
        const auto sku = label(args, "sku");
        auto it = s["items"].has(sku) ? s["items"][sku] : J::object();
        put(it, "sku", str(sku), "name", str(label(args, "name")), "unit", str(args.has("unit") ? label(args, "unit") : S("pcs")),
            "qty", n(integer(args, "qty", 0, 1000000)), "min", n(integer(args, "min", 0, 1000000)));
        if (args.has("room")) it.set("room", str(label(args, "room")));
        s.member("items").set(sku, it);
        journal(s, put(J::object(), "kind", str("set"), "sku", str(sku)));
    } else if (op == "stock_use") {
        check(a.full() || a.role == "nurse", "Access denied");
        use(s, label(args, "sku"), integer(args, "qty", 1, 1000000));
    } else if (op == "stock_receive") {
        check(a.full(), "Coordinator required");
        const auto id = label(args, "requestId");
        check(s["requests"].has(id) && s["requests"][id].getStr("status") == "open", "No open request");
        auto &r = s.member("requests").member(id);
        const int qty = integer(args, "qty", 1, 1000000);
        auto &it = s.member("items").member(r.getStr("sku"));
        it.set("qty", n(it.getInt("qty") + qty));
        put(r, "status", str("received"), "receivedQty", n(qty));
        journal(s, put(J::object(), "kind", str("receive"), "requestId", str(id)));
    } else if (op == "queue_join") {
        // A ticket is a code; the board never shows who holds it.
        const auto point = label(args, "point");
        auto &q = s.member("queues").member(point);
        const auto next = q.getInt("next", 1);
        q.set("next", n(next + 1));
        const auto ticket = point.substr(0, 1) + std::to_string(100 + next);
        q.member("waiting").push(str(ticket));
        result.set("ticket", str(ticket));
        journal(s, put(J::object(), "kind", str("join"), "point", str(point), "ticket", str(ticket)));
    } else if (op == "queue_call") {
        check(a.full() || a.role == "nurse", "Access denied");
        const auto point = label(args, "point");
        check(s["queues"].has(point) && s["queues"][point]["waiting"].size() > 0, "Queue is empty");
        auto &q = s.member("queues").member(point);
        const auto ticket = q["waiting"][size_t(0)].str();
        q.member("waiting").eraseAt(0);
        put(q, "calling", str(ticket), "desk", str(args.has("desk") ? label(args, "desk") : S("1")));
        result.set("ticket", str(ticket));
        journal(s, put(J::object(), "kind", str("call"), "point", str(point), "ticket", str(ticket)));
    } else if (op == "voice_propose") {
        // The device recognized an intent. No microphone means nothing happens and nothing is stored.
        check(args.getBool("micAvailable", true), "Microphone unavailable; nothing was changed");
        check(a.full() || a.role == "nurse", "Access denied");
        const auto intent = label(args, "intent");
        check(intent == "stock_use", "Unsupported voice intent");
        const auto sku = label(args, "sku");
        const int qty = integer(args, "qty", 1, 1000);
        check(s["items"].has(sku), "Unknown item");
        const auto id = "V" + std::to_string(s.getInt("nextVoice"));
        s.set("nextVoice", n(s.getInt("nextVoice") + 1));
        s.member("voice").set(id, put(J::object(), "id", str(id), "intent", str(intent), "sku", str(sku), "qty", n(qty),
                                      "status", str("proposed"), "by", str(a.staffId.empty() ? a.role : a.staffId)));
        result.set("proposal", s["voice"][id]);
    } else if (op == "voice_confirm" || op == "voice_cancel") {
        const auto id = label(args, "voiceId");
        check(s["voice"].has(id), "Unknown voice action");
        auto &v = s.member("voice").member(id);
        check(v.getStr("status") == "proposed", "Voice action already " + v.getStr("status"));
        check(a.full() || v.getStr("by") == a.staffId, "Only the speaker confirms");
        if (op == "voice_confirm") use(s, v.getStr("sku"), int(v.getInt("qty")));
        v.set("status", str(op == "voice_confirm" ? "confirmed" : "cancelled"));
        result.set("proposal", v);
    } else {
        throw std::invalid_argument("Unknown stock operation");
    }
    bump(s);
    return result;
}

inline J view(const J &s) {
    auto items = J::array(), requests = J::array();
    for (auto &[id, it] : s["items"].members()) items.push(it);
    for (auto &[id, r] : s["requests"].members()) requests.push(r);
    return put(J::object(), "stockRevision", s["revision"], "items", items, "requests", requests);
}
// Public board: called ticket and waiting count per point — codes only.
inline J board(const J &s) {
    auto points = J::array();
    for (auto &[id, q] : s["queues"].members())
        points.push(put(J::object(), "point", str(id), "calling", str(q.getStr("calling")), "desk", str(q.getStr("desk")),
                        "waiting", n(int64_t(q["waiting"].size()))));
    return put(J::object(), "points", points);
}

} // namespace ward::stock
