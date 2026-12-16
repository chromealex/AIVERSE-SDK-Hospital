#pragma once
#include "Crossing.h"
#include <cstdio>
#include <ctime>

namespace ward {
inline S utc(int64_t seconds) {
    std::time_t t = seconds;
    std::tm tm{};
#ifdef _WIN32
    gmtime_s(&tm, &t);
#else
    gmtime_r(&t, &tm);
#endif
    char s[32];
    std::strftime(s, sizeof s, "%Y-%m-%dT%H:%M:%SZ", &tm);
    return s;
}
constexpr int64_t epoch = 1767225600; // reproducible synthetic clock
inline int eventTick(const S &time) {
    int y, m, d, h, i, s;
    check(time.size() == 20 &&
              std::sscanf(time.c_str(), "%4d-%2d-%2dT%2d:%2d:%2dZ", &y, &m, &d, &h, &i, &s) == 6,
          "Expected UTC timestamp");
    using namespace std::chrono;
    check(y == 2026 && m >= 1 && m <= 12 && d >= 1 && d <= 31 && h >= 0 && h < 24 && i >= 0 && i < 60 &&
              s >= 0 && s < 60,
          "Invalid UTC");
    auto tick =
        duration_cast<seconds>(sys_days{year{y} / month{unsigned(m)} / day{unsigned(d)}}.time_since_epoch())
            .count() +
        3600 * h + 60 * i + s - epoch;
    check(tick >= 0 && utc(epoch + tick) == time, "Invalid calendar date");
    return int(tick);
}
struct Body {
    J data;
};
struct Shift {
    World world;
    std::map<S, Entity> devices, tasks;
    J info;
    explicit Shift(J state) : info(std::move(state)) {
        for (auto &item : info["plan"]["items"].items())
            spawn(item);
        for (auto &[id, v] : info["devices"].members())
            devices[id] = spawn(v);
        for (auto &[id, v] : info["tasks"].members())
            tasks[id] = spawn(v);
        info.erase("devices");
        info.erase("tasks");
    }
    Entity spawn(const J &value) {
        auto e = world.create();
        world.add<Body>(e, Body{value});
        return e;
    }
    J &get(Entity e) { return world.get<Body>(e).data; }
    J &device(const S &id) {
        check(devices.count(id), "Unknown device");
        return get(devices.at(id));
    }
    int now() const { return int(info.getInt("tick")); }
    static J start(const J &plan, const S &project) {
        Floor f(plan, project);
        check(!f.graph.issues.size(), f.graph.issues.size() ? f.graph.issues[0].getStr("message") : "");
        J s = J::object(), ds = J::object();
        auto add = [&](S id, S kind, S owner, S room) {
            check(!ds.has(id), "Device code reserved");
            ds.set(id, put(J::object(), "kind", str(kind), "owner", str(owner), "truth", str(room), "zone",
                           str(room), "last", n(0), "battery", n(100), "online", flag(true), "sent", n(0),
                           "bound", n(0), "expires", n(86400)));
        };
        for (auto &[id, z] : f.graph.hubs.members())
            add(id, "Hub", z.str(), z.str());
        add("Band", "Band", "episode-204", f.graph.ward);
        add("Badge", "Badge", "staff-01", f.graph.hall);
        add("Tag", "Tag", f.graph.seat, f.graph.zones.getStr(f.graph.seat));
        return put(s, "plan", plan, "devices", ds, "tasks", J::object(), "tick", n(0), "ward", str(f.graph.ward),
                   "hall", str(f.graph.hall), "links", f.graph.links, "onDuty", flag(true), "versions", J::object(),
                   "gaps", J::object(), "presses", J::object(), "serial", n(0));
    }
    bool available(const J &d) const {
        return d.getBool("online") && d.getInt("battery") > 0 && !d.getStr("owner").empty() &&
               now() < d.getInt("expires");
    }
    S hubFor(const S &zone) {
        for (auto &[id, e] : devices)
            if (get(e).getStr("kind") == "Hub" && get(e).getStr("owner") == zone && available(get(e)))
                return id;
        return "";
    }
    void observe(J &d, S z, int time) {
        if (time < d.getInt("last") || time <= d.getInt("candidateAt", -1) || now() - time >= 20)
            return;
        const auto previous = d.getStr("candidate");
        if (!previous.empty() && previous != z)
            d.set("uncertain", flag(true));
        if ((d.getStr("zone") == z && now() - d.getInt("last") < 20 && previous.empty()) ||
            (previous == z && time - d.getInt("candidateAt") >= 5 && time - d.getInt("candidateAt") < 20)) {
            put(d, "zone", str(z), "last", n(time), "uncertain", flag(false));
            d.erase("candidate");
            d.erase("candidateAt");
            if (d.getStr("kind") == "Badge" && info.getBool("onDuty"))
                for (auto &[id, e] : tasks) {
                    auto &t = get(e);
                    if (t.getStr("stage") == "accepted" && t.getStr("staff") == d.getStr("owner") &&
                        t.getStr("zone") == z)
                        put(t, "stage", str("arrived"), "arrived", n(now()));
                }
        } else if (previous != z || time - d.getInt("candidateAt") >= 20) {
            put(d, "candidate", str(z), "candidateAt", n(time));
        }
    }
    void receive(const J &ev) {
        integer(ev, "schema", 1, 1);
        label(ev, "eventId");
        check(ev.getStr("siteId") == "demo" && ev.getStr("source") == "demo" &&
                  ev.getStr("entity") == "device",
              "Wrong site, source or entity");
        const auto id = label(ev, "id"), type = label(ev, "type"), channel = id + "/" + type;
        auto &d = device(id);
        auto kind = d.getStr("kind");
        auto &v = ev["value"];
        const int time = eventTick(label(ev, "occurredAt")), version = integer(ev, "version", 1, 100000000);
        check(!ev.has("seq") && !ev.has("receivedAt") && v.isObject() && time <= now(),
              "Invalid envelope or future event");
        check(time >= d.getInt("bound") && time < d.getInt("expires") && now() < d.getInt("expires") &&
                  !d.getStr("owner").empty(),
              "Binding expired or revoked");
        check(kind != "Badge" || info.getBool("onDuty"), "Outside shift");
        check(type == "device.health" || type == "device.receipt" || type == "device.button" ||
                  type == "rtls.zone",
              "Unsupported stream");
        auto &versions = info.member("versions");
        auto prev = versions.getInt(channel);
        if (version < prev)
            return;
        check(version != prev, "Version conflict");
        if (version > prev + 1)
            info.member("gaps").set(channel, n(prev + 1));
        if (ev.getBool("snapshot"))
            info.member("gaps").erase(channel);
        versions.set(channel, n(version));
        if (type == "rtls.zone" &&
            (info["gaps"].has(channel) || now() - time >= 20 || time < d.getInt("last")))
            return;
        if (type != "rtls.zone" && time < d.getInt("bound"))
            return;
        if (type == "device.health") {
            check(v["online"].type() == J::Type::Bool, "Missing connection status");
            if (time < d.getInt("healthAt"))
                return;
            put(d, "healthAt", n(time), "online", v["online"], "battery", n(integer(v, "battery", 0, 100)));
        } else {
            check(available(d), "Device offline");
            if (type == "rtls.zone") {
                auto &hub = device(label(v, "hub"));
                check(kind != "Hub" && hub.getStr("kind") == "Hub" && available(hub) &&
                          hub.getStr("owner") == label(v, "zone"),
                      "Unconfirmed hub");
                observe(d, v.getStr("zone"), time);
            } else if (type == "device.button" && kind == "Band") {
                const auto press = label(v, "pressId");
                auto &seen = info.member("presses");
                if (seen.has(press))
                    return;
                S task;
                for (auto &[key, e] : tasks)
                    if (get(e).getStr("stage") != "closed" && get(e).getStr("episode") == d.getStr("owner"))
                        task = key;
                if (task.empty()) {
                    task = "T" + std::to_string(tasks.size() + 1);
                    tasks[task] =
                        spawn(put(J::object(), "id", str(task), "zone", info["ward"], "episode", d["owner"],
                                  "stage", str("registered"), "created", n(now()), "count", n(0)));
                }
                auto &t = get(tasks.at(task));
                t.set("count", n(t.getInt("count") + 1));
                seen.set(press, str(task));
            } else {
                check(kind == "Badge" && (type == "device.receipt" || type == "device.button"),
                      "Unauthorized device");
                auto tid = label(v, "taskId");
                check(tasks.count(tid), "Unknown task");
                auto &t = get(tasks.at(tid));
                if (type == "device.receipt") {
                    if (t.getStr("stage") == "registered")
                        put(t, "stage", str("delivered"), "delivered", n(now()));
                } else {
                    check(v.getStr("action") == "accept" && t.getStr("stage") == "delivered",
                          "Task unavailable");
                    put(t, "stage", str("accepted"), "staff", d["owner"], "accepted", n(now()));
                }
            }
        }
        d.set("sent", n(std::max<int64_t>(time, d.getInt("sent"))));
    }
    void sample(const S &id) {
        auto &d = device(id);
        if (d.getStr("kind") == "Hub" || !available(d) || (id == "Badge" && !info.getBool("onDuty")))
            return;
        auto zone = d.getStr("truth"), hub = hubFor(zone);
        if (hub.empty())
            return;
        auto serial = info.getInt("serial") + 1;
        info.set("serial", n(serial));
        auto channel = id + "/rtls.zone";
        receive(put(J::object(), "schema", n(1), "source", str("demo"), "siteId", str("demo"), "eventId",
                    str("tick-" + std::to_string(serial)), "entity", str("device"), "id", str(id), "version",
                    n(info["versions"].getInt(channel) + 1), "occurredAt", str(utc(epoch + now())), "type",
                    str("rtls.zone"), "value", put(J::object(), "zone", str(zone), "hub", str(hub))));
    }
    bool connected(const S &from, const S &to) const {
        for (const auto &edge : info["links"].items()) {
            auto a = edge.getStr("from"), b = edge.getStr("to");
            if ((a == from && b == to) || (a == to && b == from))
                return true;
        }
        return false;
    }
    void advance(const S &id, Entity entity) {
        auto &d = get(entity);
        if (!available(d) || (id == "Badge" && !info.getBool("onDuty")))
            return;
        if (d.getStr("kind") == "Hub") {
            put(d, "sent", n(now()), "last", n(now()));
            return;
        }
        // Two five-second observations per stop on an explicit, validated walk.
        if (d["route"].size() && now() >= d.getInt("due")) {
            auto next = d["route"][0];
            d.member("route").eraseAt(0);
            put(d, "truth", next, "due", n(now() + 10));
            if (!d["route"].size()) {
                d.erase("route");
                d.erase("due");
            }
        }
        sample(id);
    }
    void command(const J &c) {
        const S op = c.getStr("action");
        if (op == "event")
            receive(c["event"]);
        else if (op == "step") {
            int steps = integer(c, "seconds", 1, 3600);
            check(now() + steps <= 86400, "End of demo day");
            for (int i = 0; i < steps; i++) {
                info.set("tick", n(now() + 1));
                auto &badge = device("Badge");
                if (badge.has("walk")) {
                    auto elapsed = badge["walk"].getInt("elapsed");
                    if (now() >= badge.getInt("expires") || !info.getBool("onDuty"))
                        badge.erase("walk");
                    else if (elapsed < 20)
                        positionCrossing(badge, int(elapsed + 1));
                }
                if (now() % 5 == 0)
                    for (auto &[id, e] : devices)
                        advance(id, e);
            }
        } else if (op == "duty") {
            check(c["enabled"].type() == J::Type::Bool, "Expected duty state");
            info.set("onDuty", c["enabled"]);
            if (!info.getBool("onDuty"))
                device("Badge").erase("walk");
        } else if (op == "close" || op == "meeting") {
            auto task = label(c, "taskId");
            check(tasks.count(task), "Unknown task");
            auto &t = get(tasks.at(task));
            if (op == "meeting") {
                auto z = label(c, "zone");
                check(z == info.getStr("hall") || z == info.getStr("ward"), "Invalid meeting point");
                t.set("meeting", str(z));
            } else {
                check(t.getStr("stage") == "arrived" && info.getBool("onDuty"), "Arrival required");
                put(t, "stage", str("closed"), "closed", n(now()));
            }
        } else {
            auto id = label(c, "id");
            auto &d = device(id);
            check(d.getStr("kind") != "Hub", "Fixed receiver");
            if (op == "route") {
                check(available(d) && (id != "Badge" || info.getBool("onDuty")), "No active device");
                const auto &path = c["path"];
                check(path.isArray() && path.size() && path.size() <= 128, "Invalid route");
                S from = d.getStr("truth");
                for (auto &next : path.items()) {
                    check(connected(from, next.str()), "No direct route");
                    from = next.str();
                }
                if (c.has("door")) {
                    check(id == "Badge" && path.size() == 2 && path[1].str() == d.getStr("truth"),
                          "Expected a round trip for Badge");
                    d.set("walk", crossing(info, d.getStr("truth"), path[0].str(), label(c, "door")));
                    d.erase("route");
                    d.erase("due");
                    positionCrossing(d, 0);
                } else {
                    d.erase("walk");
                    put(d, "route", path, "due", n(now() + 1));
                }
            } else if (op == "move") {
                check(available(d) && (id != "Badge" || info.getBool("onDuty")), "No active device");
                S z = label(c, "zone");
                check(connected(d.getStr("truth"), z), "No direct route");
                d.erase("route");
                d.erase("due");
                d.erase("walk");
                d.set("truth", str(z));
                sample(id);
            } else if (op == "sample")
                sample(id);
            else if (op == "bind" || op == "revoke") {
                S owner = op == "bind" ? label(c, "owner") : "";
                if (op == "bind")
                    check(owner.starts_with(id == "Badge"  ? "staff-"
                                            : id == "Band" ? "episode-"
                                                           : "item-") ||
                              id == "Tag",
                          "Wrong binding kind");
                put(d, "owner", str(owner), "bound", n(now()), "expires",
                    n(op == "bind" ? now() + integer(c, "ttl", 1, 86400) : now()));
                d.erase("zone");
                d.erase("walk");
                d.erase("route");
                d.erase("due");
                d.erase("candidate");
                d.erase("candidateAt");
                d.set("last", n(-20));
            } else
                throw std::invalid_argument("Unknown command");
        }
    }
    J snapshot(bool internal, bool tester = false) {
        auto out = info;
        auto ds = J::object(), ts = J::object();
        for (auto &[id, e] : devices) {
            auto d = get(e);
            if (!internal) {
                auto age = now() - d.getInt("last");

                bool hidden = d.getStr("owner").empty() || now() >= d.getInt("expires") ||
                              (id == "Badge" && !info.getBool("onDuty"));
                if (!tester || hidden) {
                    d.erase("truth");
                    d.erase("walk");
                    d.erase("route");
                    d.erase("due");
                }
                if (hidden) {
                    d.erase("zone");
                    d.erase("last");
                    d.erase("owner");
                }
                auto status = hidden               ? "hidden"
                              : age >= 20          ? "unknown"
                              : d.has("candidate") ? "uncertain"
                              : age > 5            ? "aging"
                                                   : "confirmed";
                d.set("status", str(status));
                if (!hidden && age < 20 && !d.has("candidate"))
                    d.set("current", d["zone"]);
                auto lag = now() - d.getInt("sent");
                d.set("stream", str(lag >= 60 ? "lost" : lag >= 15 ? "late" : "ok"));
                d.erase("candidate");
                d.erase("candidateAt");
            }
            ds.set(id, d);
        }
        for (auto &[id, e] : tasks)
            ts.set(id, get(e));
        if (!internal)
            out.erase("presses");
        return put(out, "devices", ds, "tasks", ts);
    }
};
} // namespace ward
