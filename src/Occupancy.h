#pragma once
#include "Plan.h"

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
inline bool reconcileOccupancy(const J &oldPlan, const J &nextPlan, J &store) {
    auto old=bedRooms(oldPlan), next=bedRooms(nextPlan);
    auto states=J::object();
    bool changed=false;
    for (auto &[id,value] : store["states"].members()) {
        auto a=old.find(id), b=next.find(id);
        bool same=a!=old.end() && b!=next.end() && a->second && b->second &&
                  a->second->getStr("id")==b->second->getStr("id") &&
                  buildingOf(*a->second)==buildingOf(*b->second) &&
                  Box(*a->second).level==Box(*b->second).level;
        if (!same) {
            check(value.str()!="occupied", "Occupied bed cannot be removed or relocated: "+id);
            changed=true;
        } else states.set(id,value);
    }
    if (changed) {
        store.set("states",states);
        store.set("revision",n(store.getInt("revision")+1));
    }
    return changed;
}
} // namespace ward
