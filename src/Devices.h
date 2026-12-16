#pragma once
// Device registry on top of the engine's DeviceLink (vendor-neutral decoding, JSON profiles, room zones).
//
// One synthetic project document `devices`: installed profiles, registered devices (receiver, badge, band, tag,
// sensor, watch), devices heard but not registered, the persisted zone tracker, alerts and a journal of IDs.
// Gateways and apps reach it through `device_ingest` (tools/device_bridge.py forwards HTTP/MQTT bodies). A
// receiver bound to a plan room makes that room a zone; a badge or band then has a current room. Vital values are
// shown only to roles that see the assignee (H03 access); the journal never stores names or vitals.
#include "Registry.h"
#include "HospitalRecords.h"
#include "aiverselib/devices/DeviceLink.h"

namespace ward::devices {
namespace dl = aiverse::lib::devices;

inline const std::set<S> &kinds() {
    static const std::set<S> k{"receiver", "badge", "band", "tag", "sensor", "watch", "dispenser"};
    return k;
}
// Which assignee types each device kind accepts.
inline bool assignable(const S &kind, const S &type) {
    if (kind == "badge") return type == "staff";
    if (kind == "band") return type == "episode";
    if (kind == "watch") return type == "staff" || type == "episode";
    if (kind == "tag") return type == "asset";
    if (kind == "sensor" || kind == "dispenser") return type == "room";
    return false; // receivers are placed with `room`, not assigned
}

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "nextId", n(1), "alertSeq", n(0), "journalSeq", n(0),
               "profiles", J::array(), "devices", J::object(), "discovered", J::object(), "zones", J::array(),
               "alerts", J::array(), "journal", J::array(),
               "config", put(J::object(), "minRssi", n(-95), "hysteresisDb", n(6), "dwellMs", n(3000), "staleMs", n(15000),
                             "lowBatteryPercent", n(15), "acceptDemo", flag(true)));
}

struct Registered {};
struct Discovery {};
struct Ledger { J fields; };
// DeviceLink measurement timestamps are observations, never a second
// simulation clock. A late packet cannot move this watermark backwards.
struct Watermark { int64_t lastIngestMs; };
struct State {
    Entity root;
    J &data;
    Watermark &seen;
    records::Table<Registered> devices;
    records::Table<Discovery> discovered;
    State(World &world, J input)
        : root(world.create()), data(world.add<Ledger>(root, Ledger{std::move(input)}).fields),
          seen(world.add<Watermark>(root, Watermark{data.getInt("lastIngestMs")})),
          devices(world, root, data.member("devices")), discovered(world, root, data.member("discovered")) {
        if (data.has("lastIngestMs")) data.set("lastIngestMs", J{});
    }
    J snapshot() const {
        J out = data;
        if (seen.lastIngestMs || data.has("lastIngestMs")) out.set("lastIngestMs", n(seen.lastIngestMs));
        out.set("devices", devices.save());
        out.set("discovered", discovered.save());
        return out;
    }
};

inline dl::ProfileSet profileSet(const State &doc) {
    dl::ProfileSet set;
    for (auto &p : doc.data["profiles"].items()) set.load(p);
    return set;
}

inline void journal(State &doc, J entry) {
    const auto seq = doc.data.getInt("journalSeq") + 1;
    doc.data.set("journalSeq", n(seq));
    entry.set("seq", n(seq));
    entry.set("revision", n(doc.data.getInt("revision")));
    doc.data.member("journal").push(std::move(entry));
    while (doc.data["journal"].size() > 2000) doc.data.member("journal").eraseAt(0);
}
inline void bump(State &doc) { doc.data.set("revision", n(doc.data.getInt("revision") + 1)); }

inline S activeByIdentity(const State &doc, const S &identity) {
    for (auto [id, d] : doc.devices.rows())
        if (d.getStr("status") == "active" && d.getStr("identity") == identity) return id;
    return {};
}
inline S receiverRoom(const State &doc, const S &receiver) {
    for (auto [id, d] : doc.devices.rows())
        if (d.getStr("status") == "active" && d.getStr("kind") == "receiver" && d.getStr("receiverId") == receiver)
            return d.getStr("room");
    return {};
}

// Department of an assignee for access checks: staff/episode from the H03 registry, a room from the plan.
inline S assigneeDepartment(const J &device, const J &reg, const J &plan) {
    const auto &a = device["assignedTo"];
    const auto type = a.getStr("type"), id = a.getStr("id");
    if (type == "staff") return reg["staff"][id].getStr("departmentId");
    if (type == "episode") return reg["episodes"][id].getStr("departmentId");
    if (type == "room" || device.getStr("kind") == "receiver") {
        const auto room = type == "room" ? id : device.getStr("room");
        for (auto &o : plan["items"].items())
            if (o.getStr("id") == room) return o.getStr("departmentId");
    }
    return {};
}
inline bool personal(const J &device) {
    const auto type = device["assignedTo"].getStr("type");
    return type == "staff" || type == "episode";
}

inline J deviceView(const J &d, const registry::Access &a, const J &reg, const J &plan) {
    auto out = J::object();
    for (auto key : {"id", "label", "kind", "vendor", "model", "status", "receiverId", "room", "last", "battery", "presence", "environment"})
        if (d.has(key)) out.set(key, d[key]);
    if (a.full()) out.set("identity", d["identity"]);
    if (d.has("assignedTo")) {
        auto as = d["assignedTo"];
        const auto type = as.getStr("type"), id = as.getStr("id");
        if (type == "staff" && reg["staff"].has(id)) as.set("person", registry::staffView(reg["staff"][id], a));
        if (type == "episode" && reg["episodes"].has(id)) as.set("person", registry::episodeView(reg["episodes"][id], a));
        out.set("assignedTo", as);
        // Vital values follow the person's visibility; an observer never sees them.
        if (d.has("vitals") && !a.masked() && a.sees(assigneeDepartment(d, reg, plan))) out.set("vitals", d["vitals"]);
    }
    return out;
}
// Devices bound to a person are visible to roles that see that person; room devices and free devices to all.
inline bool visible(const J &d, const registry::Access &a, const J &reg, const J &plan) {
    if (a.full() || a.masked() || !personal(d)) return true;
    return a.sees(assigneeDepartment(d, reg, plan));
}

inline J view(const State &doc, const registry::Access &a, const J &reg, const J &plan) {
    auto list = J::array(), alerts = J::array(), found = J::array();
    std::set<S> shown;
    for (auto [id, d] : doc.devices.rows())
        if (visible(d, a, reg, plan)) { list.push(deviceView(d, a, reg, plan)); shown.insert(id); }
    for (auto &al : doc.data["alerts"].items())
        if (shown.count(al.getStr("deviceId"))) alerts.push(al);
    if (a.full())
        for (auto [k, v] : doc.discovered.rows()) found.push(v);
    auto profiles = J::array();
    for (auto &p : doc.data["profiles"].items())
        profiles.push(put(J::object(), "id", p["id"], "kind", p["kind"], "vendor", p["vendor"], "model", p["model"], "notes", p["notes"]));
    return put(J::object(), "devicesRevision", doc.data["revision"], "role", str(a.role), "devices", list, "alerts", alerts,
               "discovered", found, "profiles", profiles, "config", doc.data["config"]);
}

inline dl::ZoneTracker tracker(const State &doc) {
    const auto &c = doc.data["config"];
    dl::ZoneTracker z({int(c.getInt("minRssi", -95)), 300, int(c.getInt("hysteresisDb", 6)), c.getInt("dwellMs", 3000),
                       c.getInt("staleMs", 15000)});
    for (auto [id, d] : doc.devices.rows())
        if (d.getStr("status") == "active" && d.getStr("kind") == "receiver" && !d.getStr("room").empty())
            z.setReceiverZone(d.getStr("receiverId"), d.getStr("room"));
    std::vector<dl::ZoneDeviceState> states;
    for (auto &s : doc.data["zones"].items()) {
        dl::ZoneDeviceState st{s.getStr("device"), s.getStr("zone"), s.getStr("candidate"), s.getInt("candidateSince"), {}};
        for (auto &r : s["receivers"].items()) st.receivers.push_back({r.getStr("receiver"), r.getInt("smoothed"), r.getInt("lastMs")});
        states.push_back(std::move(st));
    }
    z.restore(states);
    return z;
}
inline void storeTracker(State &doc, const dl::ZoneTracker &z) {
    auto list = J::array();
    for (auto &s : z.snapshot()) {
        auto rx = J::array();
        for (auto &r : s.receivers)
            rx.push(put(J::object(), "receiver", str(r.receiver), "smoothed", n(r.smoothed), "lastMs", n(r.lastMs)));
        list.push(put(J::object(), "device", str(s.device), "zone", str(s.zone), "candidate", str(s.candidate),
                      "candidateSince", n(s.candidateSince), "receivers", rx));
    }
    doc.data.set("zones", list);
}

inline void alert(State &doc, const S &deviceId, const char *kind, int64_t value, int64_t timeMs, J &out) {
    const auto seq = doc.data.getInt("alertSeq") + 1;
    doc.data.set("alertSeq", n(seq));
    auto a = put(J::object(), "seq", n(seq), "deviceId", str(deviceId), "kind", str(kind), "value", n(value), "timeMs", n(timeMs),
                 "acknowledged", flag(false));
    doc.data.member("alerts").push(a);
    while (doc.data["alerts"].size() > 500) doc.data.member("alerts").eraseAt(0);
    out.push(a);
}

// W7/W6: room stays per person (assignee), closed when the person leaves; bounded.
inline void logPresence(State &doc, const J &d, const dl::ZoneChange &c) {
    if (!d.has("assignedTo")) return;
    const auto type = d["assignedTo"].getStr("type"), who = d["assignedTo"].getStr("id");
    if (type != "staff" && type != "episode") return;
    auto &log = doc.data.member("presenceLog");
    if (!log.isArray()) doc.data.set("presenceLog", J::array());
    for (auto &p : doc.data.member("presenceLog").itemsMut())
        if (p.getStr("type") == type && p.getStr("id") == who && !p.has("toMs")) p.set("toMs", n(c.timeMs));
    if (!c.to.empty())
        doc.data.member("presenceLog").push(put(J::object(), "type", str(type), "id", str(who), "room", str(c.to), "fromMs", n(c.timeMs)));
    while (doc.data["presenceLog"].size() > 20000) doc.data.member("presenceLog").eraseAt(0);
}
inline void applyZone(State &doc, const dl::ZoneChange &c, J &changes) {
    for (auto [id, d] : doc.devices.writable())
        if (d.getStr("identity") == c.device && d.getStr("status") == "active") {
            if (c.to.empty()) d.erase("presence");
            else d.set("presence", put(J::object(), "zone", str(c.to), "sinceMs", n(c.timeMs)));
            changes.push(put(J::object(), "deviceId", str(id), "from", str(c.from), "to", str(c.to), "timeMs", n(c.timeMs)));
            logPresence(doc, d, c);
        }
}

// D04: room climate from sensors assigned to a room. Humidity above 100 % is an invalid reading (counted, not stored);
// a value beyond the room rule for 2 minutes raises nothing, from the 3rd minute exactly one request per episode of
// exceedance. History keeps the room the sensor served at measurement time.
inline void climate(State &doc, const S &deviceId, const S &room, dl::Kind kind, int64_t value, int64_t at, J &requests) {
    auto &c = doc.data.member("climate");
    if (kind == dl::Kind::HumidityCenti && (value > 10000 || value < 0)) {
        c.set("invalid", n(c.getInt("invalid") + 1));
        return;
    }
    c.member("history").push(put(J::object(), "room", str(room), "deviceId", str(deviceId), "kind", str(dl::kindName(kind)),
                                 "value", n(value), "atMs", n(at)));
    while (c["history"].size() > 20000) c.member("history").eraseAt(0);
    c.member("last").set(room, n(at));
    const auto &rule = c["rules"][room];
    if (!rule.isObject()) return;
    const S key = room + ":" + dl::kindName(kind);
    const char *maxKey = kind == dl::Kind::TemperatureCenti ? "maxTemperatureCenti" : "maxHumidityCenti";
    if (!rule.has(maxKey)) return;
    auto &ex = c.member("exceed");
    if (value <= rule.getInt(maxKey)) { ex.erase(key); return; }
    if (!ex.has(key)) ex.set(key, put(J::object(), "sinceMs", n(at), "requested", flag(false)));
    auto &e = ex.member(key);
    // Nothing while the excess lasts up to (minutes − 1) whole minutes; the first reading after that raises one request.
    if (!e.getBool("requested") && at - e.getInt("sinceMs") > (rule.getInt("minutes", 3) - 1) * 60000) {
        e.set("requested", flag(true));
        const auto id = "CR" + std::to_string(c.getInt("nextRequest", 1));
        c.set("nextRequest", n(c.getInt("nextRequest", 1) + 1));
        auto r = put(J::object(), "id", str(id), "room", str(room), "kind", str(dl::kindName(kind)), "value", n(value),
                     "sinceMs", e["sinceMs"], "atMs", n(at), "status", str("open"));
        c.member("requests").push(r);
        requests.push(r);
    }
}

// One upload. Registered devices update their last signal, battery, environment, vitals and room; button and fall
// readings raise alerts; unknown identities are listed as discovered. Returns counts, zone changes and alerts.
inline J ingest(State &doc, const J &args, int64_t now) {
    const auto envelope = label(args, "envelope");
    const auto receiver = args.getStr("receiver", "bridge");
    check(receiver.size() <= 96, "Invalid receiver");
    // H05/C6: a pilot project refuses demo events; bench hardware declares origin "bench".
    const auto origin = args.getStr("origin", "demo");
    check(origin == "demo" || origin == "bench", "Invalid origin");
    check(origin != "demo" || doc.data["config"].getBool("acceptDemo", true), "Demo events are not accepted in pilot mode");
    const auto set = profileSet(doc);
    int rejected = 0;
    std::vector<dl::Reading> readings;
    try {
        readings = set.ingest(envelope, args["body"], receiver, now, &rejected);
    } catch (const dl::ProfileError &e) {
        throw std::invalid_argument(e.what());
    }
    auto z = tracker(doc);
    auto changes = J::array(), alerts = J::array(), climateRequests = J::array();
    int matched = 0, discovered = 0, blocked = 0;
    const auto low = doc.data["config"].getInt("lowBatteryPercent", 15);
    for (auto &r : readings) {
        const auto id = activeByIdentity(doc, r.device);
        if (id.empty()) {
            auto &found = doc.discovered;
            auto entry = put(J::object(), "identity", str(r.device), "format", str(r.format), "profile", str(r.profile),
                             "receiver", str(r.receiver), "rssi", n(r.rssi), "timeMs", n(r.timeMs));
            found.set(r.device, entry);
            while (found.size() > 200) found.eraseFirst();
            ++discovered;
            continue;
        }
        auto &d = doc.devices.edit(id);
        // H05/C6: packets measured before the current assignment belong to the previous owner and are not applied.
        if (d.has("assignedTo") && r.timeMs < d["assignedTo"].getInt("sinceMs")) { ++blocked; continue; }
        ++matched;
        doc.seen.lastIngestMs = std::max<int64_t>(doc.seen.lastIngestMs, r.timeMs);
        d.set("last", put(J::object(), "timeMs", n(r.timeMs), "receiver", str(r.receiver), "rssi", n(r.rssi), "format", str(r.format)));
        for (auto &v : r.values) {
            switch (v.kind) {
            case dl::Kind::Presence:
                if (d.getStr("kind") != "receiver" && d.getStr("kind") != "sensor")
                    if (auto c = z.observe(r.device, r.receiver, r.rssi, r.timeMs)) applyZone(doc, *c, changes);
                break;
            case dl::Kind::BatteryPercent: {
                const auto before = d["battery"].getInt("percent", 100);
                d.set("battery", put(J::object(), "percent", n(v.value), "timeMs", n(r.timeMs)));
                if (v.value <= low && before > low) alert(doc, id, "battery", v.value, r.timeMs, alerts);
                break;
            }
            case dl::Kind::BatteryMillivolts:
                d.set("battery", put(J::object(), "millivolts", n(v.value), "timeMs", n(r.timeMs)));
                break;
            case dl::Kind::TemperatureCenti:
            case dl::Kind::HumidityCenti:
                if (v.kind == dl::Kind::HumidityCenti && (v.value > 10000 || v.value < 0)) {
                    if (d["assignedTo"].getStr("type") == "room") climate(doc, id, d["assignedTo"].getStr("id"), v.kind, v.value, r.timeMs, climateRequests);
                    break; // impossible humidity is never shown as the room value
                }
                d.member("environment").set(dl::kindName(v.kind), n(v.value));
                d.member("environment").set("timeMs", n(r.timeMs));
                if (d["assignedTo"].getStr("type") == "room") climate(doc, id, d["assignedTo"].getStr("id"), v.kind, v.value, r.timeMs, climateRequests);
                break;
            case dl::Kind::HeartRate:
                d.member("vitals").set("heartRate", n(v.value));
                d.member("vitals").set("timeMs", n(r.timeMs));
                break;
            case dl::Kind::Button:
                if (!v.value) break;
                if (d.getStr("kind") == "dispenser") { // W6: a press is a hand-hygiene use in the dispenser's room
                    if (d["assignedTo"].getStr("type") == "room") {
                        doc.data.member("dispenserUses").push(put(J::object(), "room", d["assignedTo"]["id"], "atMs", n(r.timeMs)));
                        while (doc.data["dispenserUses"].size() > 20000) doc.data.member("dispenserUses").eraseAt(0);
                    }
                    break;
                }
                alert(doc, id, "button", v.value, r.timeMs, alerts);
                break;
            case dl::Kind::Fall:
                if (v.value) alert(doc, id, "fall", v.value, r.timeMs, alerts);
                break;
            case dl::Kind::Motion:
            case dl::Kind::Counter:
                break;
            }
        }
    }
    // Silent devices drop out of their room after the configured stale time.
    for (auto [id, d] : doc.devices.rows())
        if (d.has("presence"))
            if (auto c = z.expire(d.getStr("identity"), now)) applyZone(doc, *c, changes);
    storeTracker(doc, z);
    bump(doc);
    return put(J::object(), "readings", n(int64_t(readings.size())), "matched", n(matched), "discovered", n(discovered),
               "rejected", n(rejected), "blockedOldOwner", n(blocked), "climateRequests", climateRequests, "zoneChanges", changes, "alerts", alerts, "devicesRevision", doc.data["revision"]);
}

// Management commands (coordinator or tester), optimistic on devicesRevision.
inline void manage(State &doc, const S &op, const J &args, const J &reg, const J &plan) {
    check(integer(args, "devicesRevision", 0, 1000000000) == doc.data.getInt("revision"), "Devices changed. Refresh.");
    auto roomExists = [&](const S &room) {
        for (auto &o : plan["items"].items())
            if (o.getStr("kind") == "room" && o.getStr("id") == room) return true;
        return false;
    };
    if (op == "device_profiles_set") {
        check(args["profiles"].isArray(), "Invalid profiles");
        // merge (default for Studio uploads): add or replace by ID; replace: the list becomes the whole set.
        const auto mode = args.getStr("profileMode", "replace");
        check(mode == "replace" || mode == "merge", "Invalid profile mode");
        J list = mode == "replace" ? args["profiles"] : doc.data["profiles"];
        if (mode == "merge")
            for (auto &p : args["profiles"].items()) {
                bool replaced = false;
                for (auto &q : list.itemsMut())
                    if (q.getStr("id") == p.getStr("id")) { q = p; replaced = true; }
                if (!replaced) list.push(p);
            }
        check(list.size() <= 64 && list.dump(-1).size() <= 256 * 1024, "Invalid profiles");
        dl::ProfileSet test;
        try {
            for (auto &p : list.items()) test.load(p);
        } catch (const dl::ProfileError &e) {
            throw std::invalid_argument(S("Profile rejected: ") + e.what());
        }
        doc.data.set("profiles", list);
        bump(doc);
        journal(doc, put(J::object(), "kind", str("profiles"), "count", n(int64_t(list.size()))));
        return;
    }
    if (op == "device_config_set") {
        auto &c = doc.data.member("config");
        c.set("minRssi", n(integer(args, "minRssi", -127, -20)));
        c.set("hysteresisDb", n(integer(args, "hysteresisDb", 0, 40)));
        c.set("dwellMs", n(integer(args, "dwellMs", 0, 600000)));
        c.set("staleMs", n(integer(args, "staleMs", 1000, 3600000)));
        c.set("lowBatteryPercent", n(integer(args, "lowBatteryPercent", 0, 100)));
        if (args.has("acceptDemo")) c.set("acceptDemo", flag(args.getBool("acceptDemo")));
        bump(doc);
        journal(doc, put(J::object(), "kind", str("config")));
        return;
    }
    if (op == "device_climate_rule") {
        const auto room = label(args, "room");
        check(roomExists(room), "Unknown room");
        auto r = put(J::object(), "minutes", n(integer(args, "minutes", 1, 1440)));
        if (args.has("maxTemperatureCenti")) r.set("maxTemperatureCenti", n(integer(args, "maxTemperatureCenti", -5000, 10000)));
        if (args.has("maxHumidityCenti")) r.set("maxHumidityCenti", n(integer(args, "maxHumidityCenti", 0, 10000)));
        doc.data.member("climate").member("rules").set(room, r);
        bump(doc);
        journal(doc, put(J::object(), "kind", str("climate-rule"), "room", str(room)));
        return;
    }
    if (op == "device_climate_close") {
        const auto id = label(args, "requestId");
        bool found = false;
        for (auto &r : doc.data.member("climate").member("requests").itemsMut())
            if (r.getStr("id") == id && r.getStr("status") == "open") { r.set("status", str("closed")); found = true; }
        check(found, "Unknown or closed climate request");
        bump(doc);
        journal(doc, put(J::object(), "kind", str("climate-close"), "requestId", str(id)));
        return;
    }
    if (op == "device_alert_ack") {
        const auto seq = integer(args, "alertSeq", 1, 1000000000);
        bool found = false;
        for (auto &a : doc.data.member("alerts").itemsMut())
            if (a.getInt("seq") == seq) { a.set("acknowledged", flag(true)); found = true; }
        check(found, "Unknown alert");
        bump(doc);
        journal(doc, put(J::object(), "kind", str("ack"), "alertSeq", n(seq)));
        return;
    }
    if (op == "device_add") {
        const auto identity = label(args, "identity"), kind = label(args, "kind");
        check(kinds().count(kind), "Invalid device kind");
        check(activeByIdentity(doc, identity).empty(), "Device already registered: " + identity);
        const auto id = "DEV" + std::to_string(doc.data.getInt("nextId"));
        doc.data.set("nextId", n(doc.data.getInt("nextId") + 1));
        auto d = put(J::object(), "id", str(id), "identity", str(identity), "kind", str(kind),
                     "label", str(args.has("label") ? label(args, "label") : id), "status", str("active"));
        for (auto key : {"vendor", "model"})
            if (args.has(key)) d.set(key, str(label(args, key)));
        if (kind == "receiver") {
            d.set("receiverId", str(args.has("receiverId") ? dl::normalizeReceiver(label(args, "receiverId")) : identity));
            if (args.has("room")) {
                check(roomExists(label(args, "room")), "Unknown room");
                d.set("room", str(label(args, "room")));
            }
        }
        doc.devices.set(id, d);
        doc.discovered.erase(identity);
        bump(doc);
        journal(doc, put(J::object(), "kind", str("add"), "deviceId", str(id), "deviceKind", str(kind)));
        return;
    }
    const auto id = label(args, "id");
    check(doc.devices.has(id), "Unknown device");
    auto &d = doc.devices.edit(id);
    check(d.getStr("status") == "active", "Device is retired");
    if (op == "device_update") {
        if (args.has("label")) d.set("label", str(label(args, "label")));
        if (args.has("room")) {
            check(d.getStr("kind") == "receiver", "Only receivers are placed in a room");
            const auto room = args.getStr("room");
            check(room.empty() || roomExists(room), "Unknown room");
            if (room.empty()) d.erase("room");
            else d.set("room", str(room));
        }
        if (args.has("receiverId")) {
            check(d.getStr("kind") == "receiver", "Only receivers have a receiver ID");
            d.set("receiverId", str(dl::normalizeReceiver(label(args, "receiverId"))));
        }
        bump(doc);
        journal(doc, put(J::object(), "kind", str("update"), "deviceId", str(id)));
        return;
    }
    if (op == "device_assign") {
        const auto type = label(args, "type"), target = label(args, "target");
        check(assignable(d.getStr("kind"), type), "This device kind cannot be assigned to " + type);
        if (type == "staff") check(reg["staff"].has(target) && !reg["staff"][target].getBool("revoked"), "Unknown staff");
        if (type == "episode") check(reg["episodes"].has(target) && reg["episodes"][target].getStr("status") == "active", "Unknown or discharged episode");
        if (type == "room") check(roomExists(target), "Unknown room");
        // Readings older than the assignment stay with the previous owner (see ingest).
        const int64_t since = args.has("timeMs") ? args.getInt("timeMs") : doc.seen.lastIngestMs;
        d.set("assignedTo", put(J::object(), "type", str(type), "id", str(target), "sinceMs", n(since)));
        d.erase("vitals");
        bump(doc);
        journal(doc, put(J::object(), "kind", str("assign"), "deviceId", str(id), "type", str(type), "target", str(target)));
        return;
    }
    if (op == "device_unassign" || op == "device_retire") {
        // Vitals belong to the assignment: they are dropped with it.
        d.erase("assignedTo");
        d.erase("vitals");
        if (op == "device_retire") {
            d.set("status", str("retired"));
            d.erase("presence");
        }
        bump(doc);
        journal(doc, put(J::object(), "kind", str(op == "device_retire" ? "retire" : "unassign"), "deviceId", str(id)));
        return;
    }
    throw std::invalid_argument("Unknown device operation");
}

// W6: hand hygiene per department, anonymous: a staff entry into a room counts as compliant when the room's dispenser
// was used within `windowMs` before or after the entry.
inline J hygiene(const J &doc, const J &reg, const J &plan, int64_t windowMs) {
    std::map<S, S> roomDept;
    for (auto &o : plan["items"].items())
        if (o.getStr("kind") == "room") roomDept[o.getStr("id")] = o.getStr("departmentId");
    // Rooms with an active dispenser count every staff entry; an entry with no use nearby is non-compliant.
    std::map<S, std::vector<int64_t>> uses;
    for (auto &[id, d] : doc["devices"].members())
        if (d.getStr("kind") == "dispenser" && d.getStr("status") == "active" && d["assignedTo"].getStr("type") == "room")
            uses[d["assignedTo"].getStr("id")];
    for (auto &u : doc["dispenserUses"].items()) uses[u.getStr("room")].push_back(u.getInt("atMs"));
    std::map<S, std::pair<int, int>> byDept; // entries, compliant
    for (auto &p : doc["presenceLog"].items()) {
        if (p.getStr("type") != "staff" || !uses.count(p.getStr("room"))) continue;
        auto &acc = byDept[roomDept[p.getStr("room")]];
        ++acc.first;
        for (auto t : uses[p.getStr("room")])
            if (std::llabs(t - p.getInt("fromMs")) <= windowMs) { ++acc.second; break; }
    }
    auto out = J::array();
    for (auto &[dept, v] : byDept)
        out.push(put(J::object(), "departmentId", str(dept), "entries", n(v.first), "compliant", n(v.second),
                     "percentTenths", n(v.first ? (v.second * 1000 + v.first / 2) / v.first : 0)));
    return put(J::object(), "departments", out, "windowMs", n(windowMs));
}
inline J climateView(const J &doc, int64_t nowMs, int64_t gapMs) {
    auto out = doc["climate"].isObject() ? doc["climate"] : J::object();
    auto gaps = J::array();
    for (auto &[room, at] : doc["climate"]["last"].members())
        if (nowMs - at.integer(0) > gapMs) gaps.push(put(J::object(), "room", str(room), "lastMs", at));
    out.set("gaps", gaps);
    out.erase("history");
    return out;
}

} // namespace ward::devices
