#pragma once
#include "Plan.h"
#include "HospitalRecords.h"

namespace ward {
// Status is keyed by immutable item ID, not room/bed display code.
inline std::map<S,const J*> bedRooms(const J &plan) {
    std::map<S,const J*> result;
    // Precompute geometry once; index by physical floor rather than scanning
    // every room in a multi-building hospital for each bed and every event.
    std::map<std::pair<S,int>,std::vector<std::pair<const J*,Box>>> rooms;
    for (auto &o : plan["items"].items()) {
        if (o.getStr("kind") != "room") continue;
        Box box(o);
        rooms[{box.building,box.level}].emplace_back(&o,box);
    }
    for (auto &o : plan["items"].items()) {
        if (o.getStr("kind") != "bed") continue;
        const J *room = nullptr;
        int count = 0;
        Box bed(o);
        const auto group=rooms.find({bed.building,bed.level});
        if(group!=rooms.end())
            for (auto &[r,box] : group->second)
                if (box.contains(bed)) { room = r; ++count; }
        result[o.getStr("id")] = count == 1 && room->getStr("use") == "ward" ? room : nullptr;
    }
    return result;
}
inline bool bedStatus(const S &s) {
    return s == "unknown" || s == "free" || s == "occupied" || s == "closed";
}
inline J initialOccupancy() {
    return put(J::object(), "revision", n(0), "states", J::object());
}
// Only beds with a recorded status have a runtime row. Geometry and eligibility
// belong to the immutable layout. The JSON boundary retains unknown metadata.
struct BedStatus {};
struct OccupancyLedger { J fields; };
struct Occupancy {
    Entity root;
    J &data;
    records::Table<BedStatus> beds;
    Occupancy(World &world, J input)
        : root(world.create()), data(world.add<OccupancyLedger>(root, OccupancyLedger{std::move(input)}).fields),
          beds(world, root, data.member("states")) {}
    S status(const S &id) const {
        return beds.has(id) ? beds.at(id).str("unknown") : "unknown";
    }
    void set(const S &id, const S &status) {
        check(bedStatus(status), "Invalid bed status");
        beds.set(id, str(status));
    }
    int64_t revision() const { return data.getInt("revision"); }
    void bump() {
        const auto current = revision();
        check(current >= 0 && current < INT64_MAX, "Invalid occupancy revision");
        data.set("revision", n(current + 1));
    }
    J snapshot() const {
        J out = data;
        out.set("states", beds.save());
        return out;
    }
};
inline J occupancyView(const J &plan, int draftRevision, const J &store) {
    auto beds = J::object();
    int total=0, free=0, occupied=0, closed=0, unknown=0;
    for (auto &[id, room] : bedRooms(plan)) {
        auto status = room ? store["states"].getStr(id, "unknown") : "unknown";
        if (!bedStatus(status)) status = "unknown";
        ++total;
        if (status=="free") ++free;
        else if (status=="occupied") ++occupied;
        else if (status=="closed") ++closed;
        else ++unknown;
        auto entry=put(J::object(), "status", str(status), "eligible", flag(room!=nullptr));
        if (room) entry.set("roomId", (*room)["id"]);
        beds.set(id,entry);
    }
    auto summary=put(J::object(), "total", n(total), "free", n(free), "occupied", n(occupied),
                     "closed", n(closed), "unknown", n(unknown), "capacity", n(total-closed));
    if (!unknown && total>closed)
        summary.set("percentTenths", n((1000*occupied+(total-closed)/2)/(total-closed)));
    return put(J::object(), "revision", store["revision"], "draftRevision", n(draftRevision),
               "beds", beds, "summary", summary);
}
// Reconcile on draft replacement, atomically in the same DB transaction.
// Known non-occupied statuses are discarded when a bed disappears or changes
// room; occupied beds require explicit discharge before either operation.
inline bool reconcileOccupancy(const J &oldPlan, const J &nextPlan, Occupancy &store) {
    auto old=bedRooms(oldPlan), next=bedRooms(nextPlan);
    std::vector<S> removed;
    for (auto [id,value] : store.beds.rows()) {
        auto a=old.find(id), b=next.find(id);
        bool same=a!=old.end() && b!=next.end() && a->second && b->second &&
                  a->second->getStr("id")==b->second->getStr("id") &&
                  buildingOf(*a->second)==buildingOf(*b->second) &&
                  Box(*a->second).level==Box(*b->second).level;
        if (!same) {
            check(value.str()!="occupied", "Occupied bed cannot be removed or relocated: "+id);
            removed.push_back(id);
        }
    }
    if (removed.empty()) return false;
    store.bump();
    for (const auto &id : removed) store.beds.erase(id);
    return true;
}
} // namespace ward
