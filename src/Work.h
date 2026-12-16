#pragma once
// H04 · assignments, mobile actions, shift handover, transfers and cleaning (acceptance B5–B6, B8, C2, C7).
//
// Transaction-local ECS state restored from `work` with a deterministic clock (advanced by `work_step`, so timers replay exactly):
//  - tasks offered to candidates; the first accept wins, a second gets a refusal (B5);
//  - an offered task without acceptance for `escalateMs` (5 min) raises one coordinator notice (B6);
//  - `handoverMs` (15 min) before a shift ends, open tasks of each leaving nurse are proposed for handover (B8);
//  - a mobile client that lost its connection may not write until it reconciles (C2);
//  - a transfer request becomes a placement transfer only when the receiving department confirms, and then creates
//    exactly one cleaning task for the source bed, which stays closed until cleaning is done (C7).
// People and placement come from the H03 registry; the journal stores IDs only.
#include "Registry.h"
#include "HospitalRecords.h"
#include <tuple>

namespace ward::work {

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "nowMs", n(0), "nextTask", n(1), "nextNotice", n(1),
               "tasks", J::object(), "shifts", J::object(), "clients", J::object(), "notices", J::array(),
               "commands", J::object(), "journal", J::array(), "journalSeq", n(0),
               "config", put(J::object(), "escalateMs", n(5 * 60000), "handoverMs", n(15 * 60000),
                             "cleaningMs", n(30 * 60000), "clientTimeoutMs", n(60000)));
}
struct Task {};
struct Duty {};
struct MobileClient {};
struct Ledger { J fields; };
struct Clock { int64_t nowMs; };

// A fresh transaction reconstructs the world from the committed snapshot.
// The database never receives handles, and failed commands discard this world.
struct State {
    Entity root;
    J &data;
    Clock &clock;
    records::Table<Task> tasks;
    records::Table<Duty> shifts;
    records::Table<MobileClient> clients;

    State(World &world, J input)
        : root(world.create()), data(world.add<Ledger>(root, Ledger{std::move(input)}).fields),
          clock(world.add<Clock>(root, Clock{data.getInt("nowMs")})),
          tasks(world, root, data.member("tasks")), shifts(world, root, data.member("shifts")),
          clients(world, root, data.member("clients")) {
        check(clock.nowMs >= 0, "Invalid work clock");
        data.set("nowMs", J{});
    }
    void advance(int seconds) {
        const int64_t delta = int64_t(seconds) * 1000;
        check(seconds > 0 && clock.nowMs <= INT64_MAX - delta, "Invalid work clock advance");
        clock.nowMs += delta;
    }
    J snapshot() const {
        J out = data;
        out.set("nowMs", n(clock.nowMs));
        out.set("tasks", tasks.save());
        out.set("shifts", shifts.save());
        out.set("clients", clients.save());
        return out;
    }
};

inline void bump(State &w) { w.data.set("revision", n(w.data.getInt("revision") + 1)); }
inline void journal(State &w, J e) {
    const auto seq = w.data.getInt("journalSeq") + 1;
    w.data.set("journalSeq", n(seq));
    e.set("seq", n(seq));
    e.set("atMs", n(w.clock.nowMs));
    w.data.member("journal").push(std::move(e));
    while (w.data["journal"].size() > 5000) w.data.member("journal").eraseAt(0);
}
inline void notice(State &w, const S &kind, const S &taskId, const S &dept, J extra = J::object()) {
    const auto id = "N" + std::to_string(w.data.getInt("nextNotice"));
    w.data.set("nextNotice", n(w.data.getInt("nextNotice") + 1));
    auto e = put(std::move(extra), "id", str(id), "kind", str(kind), "taskId", str(taskId), "departmentId", str(dept),
                 "atMs", n(w.clock.nowMs), "acknowledged", flag(false));
    w.data.member("notices").push(std::move(e));
    while (w.data["notices"].size() > 1000) w.data.member("notices").eraseAt(0);
}
inline bool openStatus(const S &s) { return s == "open" || s == "offered" || s == "accepted" || s == "started"; }

// The staff member a request acts as: a nurse names herself; coordinator/tester may act for anyone they name.
inline S actor(const registry::Access &a, const J &args) {
    if (a.role == "nurse") return a.staffId;
    return args.getStr("staffId");
}

// ---- C2: mobile clients ------------------------------------------------------------------------------------------
// A client reports `online:false` (or stops sending heartbeats for clientTimeoutMs). Until it calls work_sync, every
// write it makes is refused, so an action queued offline cannot overwrite state it has not seen.
inline void checkClient(State &w, const J &args) {
    if (!args.has("clientId")) return;
    const auto id = label(args, "clientId");
    auto &c = w.clients.ensure(id);
    const auto now = w.clock.nowMs;
    if (c.has("lastSeenMs") && now - c.getInt("lastSeenMs") > w.data["config"].getInt("clientTimeoutMs")) c.set("needsSync", flag(true));
    check(!c.getBool("needsSync"), "Connection was lost. Reconcile with work_sync before writing.");
    c.set("lastSeenMs", n(now));
}

// ---- tasks ---------------------------------------------------------------------------------------------------------
inline J &task(State &w, const S &id) {
    check(w.tasks.has(id), "Unknown task");
    return w.tasks.edit(id);
}
inline S newTask(State &w, J t) {
    const auto id = "T" + std::to_string(w.data.getInt("nextTask"));
    w.data.set("nextTask", n(w.data.getInt("nextTask") + 1));
    t.set("id", str(id));
    t.set("createdMs", n(w.clock.nowMs));
    if (!t.has("status")) t.set("status", str("open"));
    w.tasks.set(id, std::move(t));
    return id;
}

// Timers: escalation of unaccepted offers (once), handover proposals before shift end (once per shift), cleaning
// completion is manual. Called after every step.
inline void timers(State &w) {
    const auto now = w.clock.nowMs;
    const auto &cfg = w.data["config"];
    for (auto [id, t] : w.tasks.writable()) {
        if (t.getStr("status") == "offered" && !t.has("escalatedMs") && now - t.getInt("offeredMs") >= cfg.getInt("escalateMs")) {
            t.set("escalatedMs", n(now));
            notice(w, "unaccepted", id, t.getStr("departmentId"));
            journal(w, put(J::object(), "kind", str("escalate"), "taskId", str(id)));
        }
    }
    for (auto [sid, s] : w.shifts.writable()) {
        if (s.getStr("status") != "open" || now < s.getInt("endMs") - cfg.getInt("handoverMs")) continue;
        s.set("status", str("handover"));
        // One proposal per leaving nurse with her open tasks; the incoming nurse accepts it.
        for (auto &m : s["staff"].items()) {
            auto list = J::array();
            for (auto [id, t] : w.tasks.rows())
                if (t.getStr("assignee") == m.str() && openStatus(t.getStr("status"))) list.push(str(id));
            if (!list.size()) continue;
            notice(w, "handover", "", s.getStr("departmentId"), put(J::object(), "shiftId", str(sid), "from", m, "tasks", list));
            journal(w, put(J::object(), "kind", str("handover-proposed"), "shiftId", str(sid), "staffId", m, "tasks", list));
        }
    }
}

// ---- view -----------------------------------------------------------------------------------------------------------
inline J taskView(const J &t, const registry::Access &a, const J &reg) {
    auto out = t;
    out.erase("commands");
    if (t.has("episodeId") && reg["episodes"].has(t.getStr("episodeId")))
        out.set("episode", registry::episodeView(reg["episodes"][t.getStr("episodeId")], a));
    if (t.has("assignee") && reg["staff"].has(t.getStr("assignee")))
        out.set("assigneePerson", registry::staffView(reg["staff"][t.getStr("assignee")], a));
    return out;
}
inline bool visibleTask(const J &t, const registry::Access &a) {
    if (a.full() || a.masked()) return true;
    if (a.sees(t.getStr("departmentId")) || a.sees(t.getStr("toDepartment"))) return true;
    return t.getStr("assignee") == a.staffId;
}
inline J view(const State &w, const registry::Access &a, const J &reg) {
    auto tasks = J::array(), notices = J::array(), shifts = J::array();
    for (auto [id, t] : w.tasks.rows())
        if (visibleTask(t, a)) tasks.push(taskView(t, a, reg));
    for (auto &x : w.data["notices"].items())
        if (a.full() || (!a.masked() && a.sees(x.getStr("departmentId")))) notices.push(x);
    for (auto [id, s] : w.shifts.rows())
        if (a.full() || a.masked() || a.sees(s.getStr("departmentId"))) shifts.push(s);
    return put(J::object(), "workRevision", w.data["revision"], "nowMs", n(w.clock.nowMs), "role", str(a.role), "tasks", tasks,
               "notices", notices, "shifts", shifts, "config", w.data["config"]);
}

// W2 · who is where doing what: staff on duty with their current room (badge presence) and open tasks; active
// episodes with bed and band room. Filtered by H03 access like every other read.
inline J board(const State &w, const registry::Access &a, const J &reg, const J &devices) {
    std::map<S, S> roomOf; // person -> zone from an assigned badge, band or watch with presence
    for (auto &[id, d] : devices["devices"].members())
        if (d.getStr("status") == "active" && d.has("presence") && d.has("assignedTo"))
            roomOf[d["assignedTo"].getStr("type") + ":" + d["assignedTo"].getStr("id")] = d["presence"].getStr("zone");
    std::set<S> onDuty;
    for (auto [sid, s] : w.shifts.rows())
        if (s.getStr("status") != "closed")
            for (auto &m : s["staff"].items()) onDuty.insert(m.str());
    auto staff = J::array(), patients = J::array();
    for (auto &[id, s] : reg["staff"].members()) {
        if (!a.sees(s.getStr("departmentId")) || s.getBool("revoked")) continue;
        auto row = registry::staffView(s, a);
        row.set("onDuty", flag(onDuty.count(id) > 0));
        if (roomOf.count("staff:" + id)) row.set("room", str(roomOf["staff:" + id]));
        auto current = J::array();
        for (auto [tid, t] : w.tasks.rows())
            if (t.getStr("assignee") == id && openStatus(t.getStr("status")))
                current.push(put(J::object(), "id", str(tid), "kind", t["kind"], "status", t["status"], "title", t["title"]));
        row.set("tasks", current);
        staff.push(row);
    }
    for (auto &[id, e] : reg["episodes"].members()) {
        if (e.getStr("status") != "active" || !a.sees(e.getStr("departmentId"))) continue;
        auto row = registry::episodeView(e, a);
        if (roomOf.count("episode:" + id)) row.set("room", str(roomOf["episode:" + id]));
        patients.push(row);
    }
    return put(J::object(), "workRevision", w.data["revision"], "nowMs", n(w.clock.nowMs), "staff", staff, "patients", patients);
}

// ---- commands -------------------------------------------------------------------------------------------------------
// Every write carries a commandId; a repeat with the same body is a no-op, another body under the same ID a conflict.
inline bool repeated(State &w, const J &args) {
    const auto command = label(args, "commandId");
    J body = args;
    for (auto k : {"role", "staffId", "source", "workRevision"}) body.erase(k);
    if (w.data["commands"].has(command)) {
        check(w.data["commands"][command] == body, "Command ID conflict");
        return true;
    }
    auto &c = w.data.member("commands");
    if (c.size() >= 5000) c.membersMut().erase(c.membersMut().begin());
    c.set(command, body);
    return false;
}

inline void command(State &w, const S &op, const J &args, const registry::Access &a, J &reg, J &occupancy, const J &plan) {
    if (op == "work_sync") {
        const auto id = label(args, "clientId");
        auto &c = w.clients.ensure(id);
        c.set("needsSync", flag(false));
        c.set("lastSeenMs", n(w.clock.nowMs));
        c.set("syncedRevision", n(w.data.getInt("revision")));
        journal(w, put(J::object(), "kind", str("sync"), "clientId", str(id)));
        return;
    }
    if (op == "work_client") { // heartbeat or connection report from a mobile client
        const auto id = label(args, "clientId");
        auto &c = w.clients.ensure(id);
        if (!args.getBool("online", true)) c.set("needsSync", flag(true));
        else if (!c.getBool("needsSync")) c.set("lastSeenMs", n(w.clock.nowMs));
        return;
    }
    checkClient(w, args);
    if (repeated(w, args)) return;
    const auto now = w.clock.nowMs;
    if (op == "work_step") {
        check(a.full(), "Coordinator required");
        w.advance(integer(args, "seconds", 1, 86400));
        timers(w);
        bump(w);
        return;
    }
    if (op == "work_config_set") {
        check(a.full(), "Coordinator required");
        auto &c = w.data.member("config");
        for (auto [key, lo, hi] : {std::tuple{"escalateMs", 1000, 86400000}, {"handoverMs", 0, 86400000},
                                   {"cleaningMs", 0, 86400000}, {"clientTimeoutMs", 1000, 86400000}})
            if (args.has(key)) c.set(key, n(integer(args, key, lo, hi)));
        bump(w);
        return;
    }
    if (op == "work_shift_open") {
        check(a.full(), "Coordinator required");
        const auto dept = label(args, "departmentId");
        const int minutes = integer(args, "minutes", 15, 24 * 60);
        auto members = J::array();
        for (auto &m : args["staff"].items()) {
            const auto &s = reg["staff"][m.str()];
            check(s.isObject() && !s.getBool("revoked") && s.getStr("departmentId") == dept, "Staff must belong to the department");
            members.push(m);
        }
        check(members.size() > 0 && members.size() <= 64, "Name the staff on the shift");
        const auto id = "SH" + std::to_string(w.shifts.size() + 1);
        w.shifts.set(id, put(J::object(), "id", str(id), "departmentId", str(dept), "startMs", n(now),
                                       "endMs", n(now + int64_t(minutes) * 60000), "staff", members, "status", str("open")));
        journal(w, put(J::object(), "kind", str("shift-open"), "shiftId", str(id), "departmentId", str(dept)));
        bump(w);
        return;
    }
    if (op == "work_handover_accept") {
        // The incoming nurse takes over the leaving nurse's open tasks of that shift's proposal.
        const auto shiftId = label(args, "shiftId"), from = label(args, "from");
        const auto to = actor(a, args);
        check(!to.empty() && reg["staff"].has(to), "Name the incoming staff member");
        check(w.shifts.has(shiftId), "Unknown shift");
        const auto &s = w.shifts.at(shiftId);
        check(a.full() || a.sees(s.getStr("departmentId")), "Access denied");
        check(reg["staff"][to].getStr("departmentId") == s.getStr("departmentId"), "Staff must belong to the department");
        check(to != from, "Hand over to another staff member");
        bool found = false;
        for (auto &x : w.data.member("notices").itemsMut())
            if (x.getStr("kind") == "handover" && x.getStr("shiftId") == shiftId && x.getStr("from") == from && !x.getBool("acknowledged")) {
                for (auto &tid : x["tasks"].items()) {
                    auto &t = task(w, tid.str());
                    if (openStatus(t.getStr("status")) && t.getStr("assignee") == from) {
                        t.set("assignee", str(to));
                        t.set("handedOverMs", n(now));
                    }
                }
                x.set("acknowledged", flag(true));
                x.set("acceptedBy", str(to));
                found = true;
            }
        check(found, "No open handover for this staff member");
        journal(w, put(J::object(), "kind", str("handover"), "shiftId", str(shiftId), "from", str(from), "to", str(to)));
        bump(w);
        return;
    }
    if (op == "work_shift_close") {
        check(a.full(), "Coordinator required");
        auto &s = w.shifts.ensure(label(args, "shiftId"));
        check(s.isObject() && s.getStr("status") != "closed", "Unknown or closed shift");
        s.set("status", str("closed"));
        journal(w, put(J::object(), "kind", str("shift-close"), "shiftId", s["id"]));
        bump(w);
        return;
    }
    if (op == "work_task_create") {
        check(a.full(), "Coordinator required");
        const auto kind = label(args, "kind");
        check(kind == "care" || kind == "delivery" || kind == "custom", "Use work_transfer_request for transfers");
        const auto dept = label(args, "departmentId");
        auto t = put(J::object(), "kind", str(kind), "title", str(label(args, "title")), "departmentId", str(dept));
        if (args.has("episodeId")) {
            const auto &e = reg["episodes"][label(args, "episodeId")];
            check(e.isObject() && e.getStr("status") == "active", "Unknown or discharged episode");
            t.set("episodeId", args["episodeId"]);
        }
        if (args.has("room")) t.set("room", str(label(args, "room")));
        const auto id = newTask(w, t);
        journal(w, put(J::object(), "kind", str("create"), "taskId", str(id), "taskKind", str(kind)));
        bump(w);
        return;
    }
    if (op == "work_transfer_request") {
        check(a.full() || a.role == "nurse", "Access denied");
        const auto episodeId = label(args, "episodeId"), toBed = label(args, "bed");
        const auto &e = reg["episodes"][episodeId];
        check(e.isObject() && e.getStr("status") == "active" && e.has("bed"), "The episode has no bed");
        const auto beds = registry::bedDepartments(plan);
        check(beds.count(toBed), "Bed must be inside one ward");
        const auto fromDept = e.getStr("departmentId"), toDept = beds.at(toBed);
        check(a.canWrite(fromDept), "Access denied");
        for (auto [id, t] : w.tasks.rows())
            check(!(t.getStr("kind") == "transfer" && t.getStr("episodeId") == episodeId &&
                     (openStatus(t.getStr("status")) || t.getStr("status") == "requested")),
                  "A transfer for this episode is already open: " + id);
        const auto id = newTask(w, put(J::object(), "kind", str("transfer"), "title", str("Transfer"), "episodeId", str(episodeId),
                                       "fromBed", e["bed"], "bed", str(toBed), "departmentId", str(fromDept),
                                       "toDepartment", str(toDept), "status", str("requested")));
        journal(w, put(J::object(), "kind", str("transfer-request"), "taskId", str(id)));
        bump(w);
        return;
    }
    // Task-level actions.
    auto &t = task(w, label(args, "taskId"));
    const auto taskId = t.getStr("id");
    const auto status = t.getStr("status");
    if (op == "work_offer") {
        check(a.full(), "Coordinator required");
        check(status == "open" || status == "offered", "Task is not open");
        auto list = J::array();
        for (auto &c : args["candidates"].items()) {
            const auto &s = reg["staff"][c.str()];
            check(s.isObject() && !s.getBool("revoked") && s.getStr("departmentId") == t.getStr("departmentId"), "Candidate must belong to the task department");
            list.push(c);
        }
        check(list.size() > 0 && list.size() <= 16, "Name the candidates");
        put(t, "candidates", list, "status", str("offered"), "offeredMs", n(now));
        t.erase("escalatedMs");
        journal(w, put(J::object(), "kind", str("offer"), "taskId", str(taskId), "candidates", list));
    } else if (op == "work_accept") {
        const auto who = actor(a, args);
        check(!who.empty(), "Name the staff member");
        // B5: the first accept wins; a later accept from another candidate is refused.
        check(status == "offered" || (status == "accepted" && t.getStr("assignee") == who),
              status == "accepted" ? "Task already taken by another staff member" : "Task is not offered");
        bool candidate = false;
        for (auto &c : t["candidates"].items()) candidate |= c.str() == who;
        check(candidate, "Not a candidate for this task");
        put(t, "status", str("accepted"), "assignee", str(who), "acceptedMs", n(now));
        journal(w, put(J::object(), "kind", str("accept"), "taskId", str(taskId), "staffId", str(who)));
    } else if (op == "work_start" || op == "work_done") {
        const auto who = actor(a, args);
        check(a.full() || t.getStr("assignee") == who, "Only the assignee can do this");
        if (op == "work_start") {
            check(status == "accepted", "Accept the task first");
            put(t, "status", str("started"), "startedMs", n(now));
        } else {
            check(status == "accepted" || status == "started", "Task is not in progress");
            put(t, "status", str("done"), "doneMs", n(now));
            // Cleaning done frees the bed for the next patient.
            if (t.getStr("kind") == "cleaning") {
                occupancy.member("states").set(t.getStr("bed"), str("free"));
                occupancy.set("revision", n(occupancy.getInt("revision") + 1));
            }
        }
        journal(w, put(J::object(), "kind", str(op == "work_start" ? "start" : "done"), "taskId", str(taskId)));
    } else if (op == "work_false_alarm") {
        // W4: a false SOS is withdrawn without an entry in the working journal.
        check(a.full() || t.getStr("assignee") == actor(a, args), "Access denied");
        check(t.getStr("kind") == "sos" && openStatus(status), "Not an open SOS task");
        t.set("status", str("cancelled"));
        t.set("falseAlarm", flag(true));
        bump(w);
        return;
    } else if (op == "work_cancel") {
        check(a.full(), "Coordinator required");
        check(openStatus(status) || status == "requested", "Task is closed");
        t.set("status", str("cancelled"));
        if (t.getStr("kind") == "cleaning") { // a cancelled cleaning returns the bed to service
            occupancy.member("states").set(t.getStr("bed"), str("free"));
            occupancy.set("revision", n(occupancy.getInt("revision") + 1));
        }
        journal(w, put(J::object(), "kind", str("cancel"), "taskId", str(taskId)));
    } else if (op == "work_transfer_confirm") {
        // C7: only the receiving department confirms; the placement transfer and one cleaning task happen together.
        check(t.getStr("kind") == "transfer" && status == "requested", "Transfer is not awaiting confirmation");
        check(a.full() || (a.role == "nurse" && a.department == t.getStr("toDepartment")), "The receiving department confirms");
        const auto from = t.getStr("fromBed"), to = t.getStr("bed");
        auto placement = put(J::object(), "placement", str("transfer"), "episodeId", t["episodeId"], "fromBed", str(from), "bed", str(to));
        registry::Access system{"coordinator", "", ""};
        registry::place(reg, occupancy, plan, system, placement);
        occupancy.member("states").set(from, str("closed"));
        put(t, "status", str("done"), "doneMs", n(now), "confirmedBy", str(actor(a, args)));
        const auto cleaning = newTask(w, put(J::object(), "kind", str("cleaning"), "title", str("Cleaning"), "bed", str(from),
                                             "departmentId", str(t.getStr("departmentId")), "sourceTaskId", str(taskId),
                                             "dueMs", n(now + w.data["config"].getInt("cleaningMs"))));
        journal(w, put(J::object(), "kind", str("transfer-confirm"), "taskId", str(taskId), "cleaningTaskId", str(cleaning)));
    } else {
        throw std::invalid_argument("Unknown work operation");
    }
    bump(w);
}

// W4: an SOS from a device in `room` is offered to the nearest free on-duty staff (by walking time from the room their
// badge is in); unanswered offers escalate like any task (B6).
inline S dispatchSos(State &w, const S &deviceId, const S &room, const S &dept, const std::vector<std::pair<int, S>> &nearest) {
    auto candidates = J::array();
    for (size_t i = 0; i < nearest.size() && i < 2; ++i) candidates.push(str(nearest[i].second));
    auto t = put(J::object(), "kind", str("sos"), "title", str("SOS"), "departmentId", str(dept), "room", str(room),
                 "deviceId", str(deviceId));
    if (candidates.size()) put(t, "candidates", candidates, "status", str("offered"), "offeredMs", n(w.clock.nowMs));
    const auto id = newTask(w, t);
    if (!candidates.size()) notice(w, "unaccepted", id, dept); // nobody free: straight to the coordinator
    journal(w, put(J::object(), "kind", str("sos"), "taskId", str(id), "deviceId", str(deviceId)));
    bump(w);
    return id;
}

// The open cleaning task holding a bed, if any (occupancy_set must not reopen a bed that is being cleaned).
inline S cleaningOf(const J &w, const S &bed) {
    for (auto &[id, t] : w["tasks"].members())
        if (t.getStr("kind") == "cleaning" && t.getStr("bed") == bed && openStatus(t.getStr("status"))) return id;
    return {};
}

} // namespace ward::work
