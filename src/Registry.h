#pragma once
// H03 · roles, isolation, directories and placement.
//
// One synthetic registry document holds staff and patient episodes imported by external ID, the bed placement of
// each active episode and an append-only journal. Placement shares the transaction of the H02 occupancy store, so
// a bed and its episode never disagree. Every read path (direct read, conditional polling, history, export and the
// occupancy view) goes through one Access filter: coordinator and tester see everything, a nurse sees only her
// department, an observer sees every department with masked names. The journal stores IDs, never names, so a
// filtered journal cannot leak a name through an older entry.
#include "Occupancy.h"

namespace ward::registry {

inline J one(J v) {
    auto a = J::array();
    a.push(std::move(v));
    return a;
}

inline J empty() {
    return put(J::object(), "schema", n(1), "revision", n(0), "nextStaff", n(1), "nextEpisode", n(1),
               "staff", J::object(), "episodes", J::object(), "imports", J::object(), "commands", J::object(),
               "journal", J::array(), "journalSeq", n(0));
}

// First UTF-8 code point of a surname followed by a period; no given name.
inline S mask(const S &surname) {
    if (surname.empty()) return "*";
    size_t len = 1;
    const auto c = static_cast<unsigned char>(surname[0]);
    if (c >= 0xF0) len = 4;
    else if (c >= 0xE0) len = 3;
    else if (c >= 0xC0) len = 2;
    return surname.substr(0, std::min(len, surname.size())) + ".";
}

// Department of every bed: the departmentId of its ward room, or "" when the room has none.
inline std::map<S, S> bedDepartments(const J &plan) {
    std::map<S, S> out;
    for (auto &[bed, room] : bedRooms(plan))
        if (room) out[bed] = room->getStr("departmentId");
    return out;
}
inline std::set<S> planDepartments(const J &plan) {
    std::set<S> out;
    for (auto &d : plan["departments"].items()) out.insert(d.getStr("id"));
    return out;
}

struct Access {
    S role, staffId, department;
    bool full() const { return role == "coordinator" || role == "tester"; }
    bool masked() const { return role == "observer"; }
    bool sees(const S &dept) const { return full() || masked() || (role == "nurse" && !dept.empty() && dept == department); }
    bool canWrite(const S &dept) const { return full() || (role == "nurse" && !dept.empty() && dept == department); }
};

// A nurse is a staff record with role nurse; requests name her by internal staff ID.
inline Access access(const J &args, const J &reg) {
    Access a;
    a.role = args.getStr("role", "coordinator");
    if (a.role == "nurse") {
        a.staffId = label(args, "staffId");
        const auto &s = reg["staff"][a.staffId];
        check(s.isObject() && s.getStr("role") == "nurse" && !s.getBool("revoked"), "Access denied");
        a.department = s.getStr("departmentId");
        check(!a.department.empty(), "Access denied");
    }
    return a;
}

inline J person(const J &record, const Access &a, const char *idKey) {
    auto out = put(J::object(), "id", record[idKey], "departmentId", record["departmentId"]);
    if (a.masked()) {
        out.set("name", str(mask(record.getStr("surname"))));
        out.set("masked", flag(true));
    } else {
        put(out, "externalId", record["externalId"], "surname", record["surname"], "givenName", record["givenName"]);
    }
    return out;
}

inline J staffView(const J &s, const Access &a) {
    auto out = person(s, a, "id");
    out.set("role", s["role"]);
    if (s.getBool("revoked")) out.set("revoked", flag(true));
    return out;
}
inline J episodeView(const J &e, const Access &a) {
    auto out = person(e, a, "id");
    out.set("status", e["status"]);
    if (e.has("bed")) out.set("bed", e["bed"]);
    return out;
}

// Journal entries carry the departments they touch; an entry is visible when any of them is visible.
inline bool visible(const J &entry, const Access &a) {
    if (a.full() || a.masked()) return true;
    for (auto &d : entry["departments"].items())
        if (a.sees(d.str())) return true;
    return false;
}

inline J view(const J &reg, const Access &a) {
    auto staff = J::array(), episodes = J::array();
    for (auto &[id, s] : reg["staff"].members())
        if (a.sees(s.getStr("departmentId"))) staff.push(staffView(s, a));
    for (auto &[id, e] : reg["episodes"].members())
        if (a.sees(e.getStr("departmentId"))) episodes.push(episodeView(e, a));
    auto out = put(J::object(), "registryRevision", reg["revision"], "role", str(a.role), "staff", staff,
                   "episodes", episodes);
    if (!a.department.empty()) out.set("departmentId", str(a.department));
    return out;
}

inline J history(const J &reg, const Access &a, int before, int limit) {
    auto entries = J::array();
    const auto &journal = reg["journal"].items();
    for (auto it = journal.rbegin(); it != journal.rend() && int(entries.size()) < limit; ++it) {
        if (before && it->getInt("seq") >= before) continue;
        if (!visible(*it, a)) continue;
        auto e = *it;
        if (!a.full() && !a.masked()) {
            // A transfer out of the nurse's department keeps the bed she can see, not the target.
            auto depts = J::array();
            for (auto &d : (*it)["departments"].items())
                if (a.sees(d.str())) depts.push(d);
            e.set("departments", depts);
            if (e.has("toDepartment") && !a.sees(e.getStr("toDepartment"))) e.erase("bed");
            if (e.has("fromDepartment") && !a.sees(e.getStr("fromDepartment"))) e.erase("fromBed");
        }
        entries.push(e);
    }
    return put(J::object(), "registryRevision", reg["revision"], "role", str(a.role), "entries", entries);
}

inline void journal(J &reg, J entry) {
    const auto seq = reg.getInt("journalSeq") + 1;
    reg.set("journalSeq", n(seq));
    entry.set("seq", n(seq));
    entry.set("registryRevision", n(reg.getInt("revision")));
    reg.member("journal").push(std::move(entry));
    while (reg["journal"].size() > 5000) reg.member("journal").eraseAt(0);
}

inline S nextId(J &reg, const char *counter, const char *prefix) {
    const auto i = reg.getInt(counter);
    reg.set(counter, n(i + 1));
    return S(prefix) + std::to_string(i);
}

// Import synthetic staff and episodes. Records are keyed by external ID, so two people with the same surname and
// different external IDs stay distinct. A repeated import ID with the same content is a no-op; with other content
// it is a conflict. Returns true when the registry changed.
inline bool importRecords(J &reg, const J &args, const std::set<S> &departments) {
    const auto importId = label(args, "importId");
    auto body = J::object();
    for (auto key : {"staff", "episodes"}) {
        const auto &list = args[key];
        check(!args.has(key) || (list.isArray() && list.size() <= 5000), S("Invalid ") + key);
        body.set(key, args.has(key) ? list : J::array());
    }
    check(body["staff"].size() + body["episodes"].size() > 0, "Empty import");
    const auto digest = body.dump(-1);
    if (reg["imports"].has(importId)) {
        check(reg["imports"].getStr(importId) == digest, "Import ID conflict");
        return false;
    }
    bool changed = false;
    int added = 0, updated = 0;
    J touched = J::array();
    std::set<S> seenDepts;
    for (auto kind : {"staff", "episodes"}) {
        const bool isStaff = S(kind) == "staff";
        auto &table = reg.member(kind);
        std::set<S> seen;
        for (auto &r : body[kind].items()) {
            check(r.isObject(), "Invalid record");
            const auto ext = label(r, "externalId"), surname = label(r, "surname"), given = label(r, "givenName"),
                       dept = label(r, "departmentId");
            check(seen.insert(ext).second, "Repeated externalId in import: " + ext);
            check(departments.empty() || departments.count(dept), "Unknown department: " + dept);
            S role;
            if (isStaff) {
                role = label(r, "role");
                check(role == "nurse" || role == "coordinator", "Invalid staff role");
            }
            S id;
            for (auto &[key, rec] : table.members())
                if (rec.getStr("externalId") == ext) id = key;
            auto record = put(J::object(), "externalId", str(ext), "surname", str(surname), "givenName", str(given),
                              "departmentId", str(dept));
            if (isStaff) record.set("role", str(role));
            if (id.empty()) {
                id = nextId(reg, isStaff ? "nextStaff" : "nextEpisode", isStaff ? "S" : "E");
                record.set("id", str(id));
                if (!isStaff) record.set("status", str("active"));
                reg.member(kind).set(id, record);
                ++added;
            } else {
                auto &cur = reg.member(kind).member(id);
                bool same = true;
                for (auto &[k, v] : record.members())
                    if (!(cur[k] == v)) same = false;
                if (same) continue;
                // A placed episode keeps its bed; its department follows the bed, not the import.
                check(isStaff || !cur.has("bed") || cur.getStr("departmentId") == dept,
                      "Transfer the placed episode instead of re-importing it into another department: " + id);
                seenDepts.insert(cur.getStr("departmentId"));
                for (auto &[k, v] : record.members()) cur.set(k, v);
                ++updated;
            }
            seenDepts.insert(dept);
            touched.push(str(id));
            changed = true;
        }
    }
    reg.member("imports").set(importId, str(digest));
    if (changed) {
        reg.set("revision", n(reg.getInt("revision") + 1));
        auto depts = J::array();
        for (auto &d : seenDepts) depts.push(str(d));
        journal(reg, put(J::object(), "kind", str("import"), "importId", str(importId), "added", n(added),
                         "updated", n(updated), "ids", touched, "departments", depts));
    }
    return changed;
}

// Revoking a staff member closes her access on the next request; her journal entries stay.
inline void revoke(J &reg, const S &staffId) {
    check(reg["staff"].has(staffId), "Unknown staff");
    auto &s = reg.member("staff").member(staffId);
    check(!s.getBool("revoked"), "Access already revoked");
    s.set("revoked", flag(true));
    reg.set("revision", n(reg.getInt("revision") + 1));
    journal(reg, put(J::object(), "kind", str("revoke"), "targetStaffId", str(staffId), "departments",
                     one(s["departmentId"])));
}

inline S occupant(const J &reg, const S &bed) {
    for (auto &[id, e] : reg["episodes"].members())
        if (e.getStr("status") == "active" && e.getStr("bed") == bed) return id;
    return {};
}

// admit | transfer | release in one transaction with the occupancy store. Leaving the room (an RTLS band move) never
// reaches this function, so it never frees a bed; only an explicit release (discharge) or transfer does.
inline void place(J &reg, J &occupancy, const J &plan, const Access &a, const J &args) {
    const auto kind = label(args, "placement"), episodeId = label(args, "episodeId");
    check(kind == "admit" || kind == "transfer" || kind == "release", "Invalid placement");
    check(reg["episodes"].has(episodeId), "Unknown episode");
    auto &episode = reg.member("episodes").member(episodeId);
    // Access first, so a nurse learns nothing about another department's episodes from the error.
    check(a.canWrite(episode.getStr("departmentId")), "Access denied");
    check(episode.getStr("status") == "active", "Episode is discharged");
    const auto beds = bedDepartments(plan);
    auto bedDept = [&](const S &bed) {
        auto it = beds.find(bed);
        check(it != beds.end(), "Bed must be inside one ward");
        return it->second;
    };
    auto setBed = [&](const S &bed, const char *status) {
        occupancy.member("states").set(bed, str(status));
    };
    J entry = put(J::object(), "kind", str(kind), "episodeId", str(episodeId));
    if (!a.staffId.empty()) entry.set("staffId", str(a.staffId));
    if (kind == "admit") {
        check(!episode.has("bed"), "Episode already has a bed");
        const auto bed = label(args, "bed"), dept = bedDept(bed);
        check(a.canWrite(dept) && a.canWrite(episode.getStr("departmentId")), "Access denied");
        check(dept.empty() || dept == episode.getStr("departmentId"), "Bed belongs to another department. Transfer instead.");
        const auto status = occupancy["states"].getStr(bed, "unknown");
        check(status == "free" || status == "unknown", status == "closed" ? "Bed is closed" : "Bed is occupied");
        check(occupant(reg, bed).empty(), "Bed is occupied");
        episode.set("bed", str(bed));
        setBed(bed, "occupied");
        put(entry, "bed", str(bed), "departments", one(str(dept)));
    } else if (kind == "transfer") {
        const auto from = label(args, "fromBed"), to = label(args, "bed");
        check(from != to, "Choose another bed");
        // The caller must name the episode that is in the source bed.
        check(occupant(reg, from) == episodeId && episode.getStr("bed") == from, "Transfer names another episode");
        const auto fromDept = bedDept(from), toDept = bedDept(to);
        check(a.canWrite(fromDept) && a.canWrite(toDept), "Access denied");
        const auto status = occupancy["states"].getStr(to, "unknown");
        check(status == "free" || status == "unknown", status == "closed" ? "Bed is closed" : "Bed is occupied");
        check(occupant(reg, to).empty(), "Bed is occupied");
        episode.set("bed", str(to));
        if (!toDept.empty()) episode.set("departmentId", str(toDept));
        setBed(from, "free");
        setBed(to, "occupied");
        auto depts = J::array();
        depts.push(str(fromDept));
        if (toDept != fromDept) depts.push(str(toDept));
        put(entry, "fromBed", str(from), "bed", str(to), "fromDepartment", str(fromDept), "toDepartment", str(toDept),
            "departments", depts);
    } else {
        const auto bed = label(args, "bed");
        check(episode.getStr("bed") == bed && occupant(reg, bed) == episodeId, "Release names another episode");
        const auto dept = bedDept(bed);
        check(a.canWrite(dept), "Access denied");
        episode.erase("bed");
        episode.set("status", str("discharged"));
        setBed(bed, "free");
        put(entry, "bed", str(bed), "departments", one(str(dept)));
    }
    reg.set("revision", n(reg.getInt("revision") + 1));
    occupancy.set("revision", n(occupancy.getInt("revision") + 1));
    journal(reg, entry);
}

// Occupancy view for one role: an occupied bed shows its episode only to roles that see the bed's department.
inline void decorateOccupancy(J &view, const J &plan, const J &reg, const Access &a) {
    const auto beds = bedDepartments(plan);
    std::map<S, const J *> placed;
    for (auto &[id, e] : reg["episodes"].members())
        if (e.getStr("status") == "active" && e.has("bed")) placed[e.getStr("bed")] = &e;
    auto &out = view.member("beds");
    for (auto &[bed, entry] : out.membersMut()) {
        auto d = beds.find(bed);
        const S dept = d == beds.end() ? S() : d->second;
        if (!dept.empty()) entry.set("departmentId", str(dept));
        auto p = placed.find(bed);
        if (p != placed.end() && a.sees(dept)) entry.set("episode", episodeView(*p->second, a));
    }
    view.set("registryRevision", reg["revision"]);
}

} // namespace ward::registry
