#pragma once
// H03 · synthetic registry of staff and episodes, episode placements in beds, role scopes.
//
// Included by Plugin.cpp after Db, canonical(), loadOccupancy() and saveOccupancy().
// Placements live inside the occupancy document (member "placements", bed ID -> episode ID),
// so a bed status and the episode in it always change in one write of one SQLite transaction.
// Device positions (Band, Badge, Tag) never touch this store: leaving a room frees no bed.
//
// Roles: coordinator and tester see everything; observer sees everything with names masked;
// nurse is scoped to the department of her staff record (by staffId) and of each bed's room.
// The same filter is applied to registry_read, its conditional polling, registry_history and
// registry_export. Only synthetic records are accepted; nothing is fetched from outside.
#include "Occupancy.h"

namespace ward::registry {

inline J emptyRegistry() {
    return put(J::object(), "revision", n(0), "staff", J::object(), "episodes", J::object());
}
template <class Db> J loadRegistry(Db &db) {
    auto bytes = db.query("SELECT data FROM documents WHERE id='registry'");
    return bytes.empty() ? emptyRegistry() : J::parse(bytes);
}
template <class Db> void saveRegistry(Db &db, const J &registry) {
    db.query("INSERT OR REPLACE INTO documents VALUES('registry',?)", {registry.dump(-1)});
}
template <class Db> J loadJournal(Db &db) {
    auto bytes = db.query("SELECT data FROM documents WHERE id='registry-journal'");
    return bytes.empty() ? J::array() : J::parse(bytes);
}
constexpr size_t journalLimit = 100000;
template <class Db> void appendJournal(Db &db, J entry) {
    auto journal = loadJournal(db);
    check(journal.size() < journalLimit, "Registry journal is full");
    entry.set("seq", n(int64_t(journal.size()) + 1));
    journal.push(std::move(entry));
    db.query("INSERT OR REPLACE INTO documents VALUES('registry-journal',?)", {journal.dump(-1)});
}

// Department of each bed: the departmentId of the single ward room that contains it.
inline std::map<S, S> bedDepartments(const J &plan) {
    std::map<S, S> result;
    for (auto &[bed, room] : bedRooms(plan))
        result[bed] = room ? room->getStr("departmentId") : S{};
    return result;
}
inline std::set<S> planDepartments(const J &plan) {
    std::set<S> result;
    for (auto &d : plan["departments"].items()) result.insert(d.getStr("id"));
    return result;
}

struct Access {
    S role, staffId;
    std::set<S> departments;
    bool all = false, masked = false;
    bool sees(const S &department) const { return all || (!department.empty() && departments.count(department)); }
    bool writes() const { return role != "observer"; }
};
inline Access access(const J &args, const J &registry) {
    Access a;
    a.role = args.getStr("role", "coordinator");
    if (a.role == "coordinator" || a.role == "tester")
        a.all = true;
    else if (a.role == "observer")
        a.all = a.masked = true;
    else if (a.role == "nurse") {
        check(!args.getStr("staffId").empty(), "Access denied");
        a.staffId = label(args, "staffId");
        const J &staff = registry["staff"][a.staffId];
        check(staff.isObject() && staff.getStr("role") == "nurse" && !staff.getStr("departmentId").empty(),
              "Access denied");
        a.departments.insert(staff.getStr("departmentId"));
    } else
        check(false, "Access denied");
    return a;
}

inline const S masked = "•••";
inline J person(const J &record, const Access &a) {
    auto out = put(J::object(), "id", record["id"], "departmentId", record["departmentId"]);
    if (record.has("role")) out.set("role", record["role"]);
    if (a.masked)
        out.set("name", str(masked));
    else
        put(out, "name", record["name"], "externalId", record["externalId"]);
    return out;
}
// Where each placed episode lies, from the occupancy document.
inline std::map<S, S> episodeBeds(const J &store) {
    std::map<S, S> result;
    for (auto &[bed, episode] : store["placements"].members()) result[episode.str()] = bed;
    return result;
}
// An episode belongs to the department of its bed while placed, otherwise to its admitting department.
inline S episodeDepartment(const J &episode, const std::map<S, S> &placedIn, const std::map<S, S> &beds) {
    auto at = placedIn.find(episode.getStr("id"));
    if (at != placedIn.end()) {
        auto d = beds.find(at->second);
        if (d != beds.end()) return d->second;
    }
    return episode.getStr("departmentId");
}

inline J view(const J &registry, const J &store, const J &plan, int draftRevision, const Access &a) {
    const auto beds = bedDepartments(plan);
    const auto placedIn = episodeBeds(store);
    auto staff = J::array(), episodes = J::array(), bedList = J::array();
    for (auto &[id, record] : registry["staff"].members())
        if (a.sees(record.getStr("departmentId"))) staff.push(person(record, a));
    for (auto &[id, record] : registry["episodes"].members()) {
        const auto department = episodeDepartment(record, placedIn, beds);
        if (!a.sees(department)) continue;
        auto entry = person(record, a);
        entry.set("departmentId", str(department));
        if (auto at = placedIn.find(id); at != placedIn.end()) entry.set("bed", str(at->second));
        episodes.push(entry);
    }
    const auto rooms = bedRooms(plan);
    for (auto &[bed, department] : beds) {
        if (!a.sees(department)) continue;
        const J *room = rooms.at(bed);
        auto entry = put(J::object(), "id", str(bed), "departmentId", str(department), "status",
                         str(room ? store["states"].getStr(bed, "unknown") : "unknown"));
        if (room) entry.set("roomId", (*room)["id"]);
        if (store["placements"].has(bed)) entry.set("episodeId", store["placements"][bed]);
        bedList.push(entry);
    }
    auto out = put(J::object(), "role", str(a.role), "revision", registry["revision"], "occupancyRevision",
                   store["revision"], "draftRevision", n(draftRevision), "staff", staff, "episodes", episodes,
                   "beds", bedList);
    if (!a.all) out.set("departments", [&] {
        auto list = J::array();
        for (auto &d : a.departments) list.push(str(d));
        return list;
    }());
    return out;
}
// Journal entries carry IDs and departments only, never names. A nurse sees entries touching
// her departments; import counts are reduced to those departments.
inline J filterJournal(const J &journal, const Access &a, int64_t since) {
    auto out = J::array();
    for (auto &e : journal.items()) {
        if (e.getInt("seq") <= since) continue;
        if (a.all) {
            out.push(e);
            continue;
        }
        bool visible = false;
        for (auto &d : e["departments"].items()) visible = visible || a.sees(d.str());
        if (!visible) continue;
        auto entry = e;
        if (e.has("byDepartment")) {
            auto counts = J::object(), departments = J::array();
            for (auto &[d, count] : e["byDepartment"].members())
                if (a.sees(d)) counts.set(d, count), departments.push(str(d));
            entry.set("byDepartment", counts);
            entry.set("departments", departments);
        } else {
            auto departments = J::array();
            for (auto &d : e["departments"].items())
                if (a.sees(d.str())) departments.push(d);
            entry.set("departments", departments);
        }
        out.push(entry);
    }
    return out;
}

// Import: records are keyed by external ID, so two people with the same surname stay distinct.
// The same importId with the same records is a duplicate; with other records it is a conflict.
template <class Db> J importRecords(Db &db, const J &args, J &registry, const J &plan) {
    const auto importId = label(args, "importId");
    const J &records = args["records"];
    check(records.isArray() && records.size() >= 1 && records.size() <= 5000, "Invalid records");
    const auto key = "registry-import:" + importId;
    const auto body = canonical(records).dump(-1);
    const auto prior = db.query("SELECT data FROM documents WHERE id=?", {key});
    if (!prior.empty()) {
        check(prior == body, "Import ID conflict");
        return put(J::object(), "duplicate", flag(true));
    }
    const auto departments = planDepartments(plan);
    std::set<S> seen;
    auto counts = J::object();
    int added = 0, updated = 0;
    for (auto &r : records.items()) {
        check(r.isObject(), "Invalid record");
        const auto kind = label(r, "kind");
        check(kind == "staff" || kind == "episode", "Invalid record kind");
        const auto external = label(r, "externalId");
        check(external.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.") == S::npos,
              "Invalid externalId");
        const auto id = (kind == "staff" ? "S-" : "E-") + external;
        check(seen.insert(id).second, "Repeated externalId in import: " + external);
        const auto department = label(r, "departmentId");
        check(departments.count(department), "Unknown department: " + department);
        auto record = put(J::object(), "id", str(id), "externalId", str(external), "name", str(label(r, "name")),
                          "departmentId", str(department));
        if (kind == "staff") {
            const auto role = label(r, "role");
            check(role == "nurse" || role == "coordinator", "Invalid staff role");
            record.set("role", str(role));
        } else
            check(!r.has("role"), "Episodes have no role");
        auto &group = registry.member(kind == "staff" ? "staff" : "episodes");
        if (!group.has(id))
            ++added;
        else if (!(canonical(group[id]) == canonical(record)))
            ++updated;
        else
            continue;
        group.set(id, record);
        counts.set(department, n(counts.getInt(department) + 1));
    }
    db.query("INSERT INTO documents VALUES(?,?)", {key, body});
    if (added || updated) {
        registry.set("revision", n(registry.getInt("revision") + 1));
        saveRegistry(db, registry);
        auto list = J::array();
        for (auto &[d, count] : counts.members()) list.push(str(d));
        appendJournal(db, put(J::object(), "action", str("import"), "importId", str(importId), "added", n(added),
                              "updated", n(updated), "byDepartment", counts, "departments", list,
                              "registryRevision", registry["revision"]));
    }
    return put(J::object(), "added", n(added), "updated", n(updated));
}

// Admit, transfer and release change the bed status and the placement together.
template <class Db> J placement(Db &db, const S &op, const J &args, const J &registry, const J &draft, const Access &a) {
    check(a.writes(), "Read-only role");
    J store = loadOccupancy(db);
    const auto &plan = draft["plan"];
    const int rev = int(draft.getInt("revision"));
    const auto episode = label(args, "episodeId"), command = label(args, "commandId");
    const auto expected = integer(args, "occupancyRevision", 0, 1000000000);
    const auto draftExpected = integer(args, "revision", 0, 10000000);
    auto body = put(J::object(), "action", str(op), "episodeId", str(episode), "revision", n(draftExpected),
                    "occupancyRevision", n(expected));
    for (auto k : {"bed", "from", "to"})
        if (args.has(k)) body.set(k, str(label(args, k)));
    if (!a.staffId.empty()) body.set("staffId", str(a.staffId));
    const auto key = "placement-command:" + command;
    const auto prior = db.query("SELECT data FROM documents WHERE id=?", {key});
    if (!prior.empty()) {
        check(prior == canonical(body).dump(-1), "Placement command ID conflict");
        return put(J::object(), "duplicate", flag(true), "occupancyRevision", store["revision"]);
    }
    check(rev > 0 && draftExpected == rev, "Draft changed. Reopen the saved project.");
    check(expected == store.getInt("revision"), "Occupancy changed. Refresh.");
    const J &record = registry["episodes"][episode];
    check(record.isObject(), "Unknown episode");
    const auto beds = bedDepartments(plan);
    const auto rooms = bedRooms(plan);
    const auto placedIn = episodeBeds(store);
    auto eligible = [&](const S &bed) {
        auto r = rooms.find(bed);
        check(r != rooms.end() && r->second, "Bed must be inside one ward: " + bed);
        check(a.sees(beds.at(bed)), "Access denied");
        return bed;
    };
    auto &states = store.member("states");
    auto &placements = store.member("placements");
    auto entry = put(J::object(), "action", str(op), "episodeId", str(episode));
    auto departments = J::array();
    if (op == "placement_admit") {
        const auto bed = eligible(label(args, "bed"));
        check(!placedIn.count(episode), "Episode is already in bed " + (placedIn.count(episode) ? placedIn.at(episode) : S{}));
        check(states.getStr(bed, "unknown") == "free", "Bed is not free: " + bed);
        states.set(bed, str("occupied"));
        placements.set(bed, str(episode));
        entry.set("bed", str(bed));
        departments.push(str(beds.at(bed)));
    } else if (op == "placement_transfer") {
        const auto from = eligible(label(args, "from")), to = eligible(label(args, "to"));
        check(from != to, "Choose another bed");
        check(placements.getStr(from) == episode, "Episode " + episode + " is not in bed " + from);
        check(states.getStr(to, "unknown") == "free", "Bed is not free: " + to);
        placements.erase(from);
        states.set(from, str("free"));
        states.set(to, str("occupied"));
        placements.set(to, str(episode));
        put(entry, "from", str(from), "to", str(to));
        departments.push(str(beds.at(from)));
        if (beds.at(to) != beds.at(from)) departments.push(str(beds.at(to)));
    } else {
        const auto bed = eligible(label(args, "bed"));
        check(placements.getStr(bed) == episode, "Episode " + episode + " is not in bed " + bed);
        placements.erase(bed);
        states.set(bed, str("free"));
        entry.set("bed", str(bed));
        departments.push(str(beds.at(bed)));
    }
    store.set("revision", n(expected + 1));
    saveOccupancy(db, store);
    db.query("INSERT INTO documents VALUES(?,?)", {key, canonical(body).dump(-1)});
    put(entry, "departments", departments, "occupancyRevision", store["revision"]);
    if (!a.staffId.empty()) entry.set("staffId", str(a.staffId));
    appendJournal(db, entry);
    return view(registry, store, plan, rev, a);
}

template <class Db> J operation(Db &db, const S &op, const J &args, const J &draft) {
    J registry = loadRegistry(db);
    const J &plan = draft["plan"];
    const int rev = int(draft.getInt("revision"));
    if (op == "registry_import") {
        const auto role = args.getStr("role", "coordinator");
        check(role == "coordinator" || role == "tester", "Coordinator required");
        check(rev > 0, "Save the plan first");
        auto result = importRecords(db, args, registry, plan);
        result.set("revision", registry["revision"]);
        return result;
    }
    const auto a = access(args, registry);
    if (op == "registry_read") {
        auto store = loadOccupancy(db);
        if (args.has("sinceRegistryRevision") && args.has("sinceOccupancyRevision") && args.has("sinceDraftRevision") &&
            integer(args, "sinceRegistryRevision", 0, 1000000000) == registry.getInt("revision") &&
            integer(args, "sinceOccupancyRevision", 0, 1000000000) == store.getInt("revision") &&
            integer(args, "sinceDraftRevision", 0, 10000000) == rev)
            return put(J::object(), "unchanged", flag(true), "revision", registry["revision"], "occupancyRevision",
                       store["revision"], "draftRevision", n(rev));
        return view(registry, store, plan, rev, a);
    }
    if (op == "registry_history") {
        const auto since = args.has("since") ? integer(args, "since", 0, 1000000000) : 0;
        auto journal = loadJournal(db);
        return put(J::object(), "role", str(a.role), "journal", filterJournal(journal, a, since), "seq",
                   n(int64_t(journal.size())));
    }
    if (op == "registry_export") {
        auto store = loadOccupancy(db);
        auto out = view(registry, store, plan, rev, a);
        put(out, "schema", str("hospital-registry-export-1"), "journal", filterJournal(loadJournal(db), a, 0));
        return out;
    }
    return placement(db, op, args, registry, draft, a);
}
inline bool handles(const S &op) {
    return op == "registry_import" || op == "registry_read" || op == "registry_history" || op == "registry_export" ||
           op == "placement_admit" || op == "placement_transfer" || op == "placement_release";
}
} // namespace ward::registry
