#pragma once
#include "Plan.h"
#include "PortalCrossing.h"

namespace ward {
// A scripted walk across one validated portal, in plan centimetres. It does
// not compute routes or estimate positions. Only telemetry can confirm a zone.
inline J crossing(const J &info, const S &from, const S &to, const S &door) {
    bool linked = false;
    int depth=0;
    bool reverse=false;
    for (auto &link : info["links"].items()) {
        auto a = link.getStr("from"), b = link.getStr("to");
        if (link.getStr("door") == door && ((a == from && b == to) || (a == to && b == from))) {
            check(!linked,"Ambiguous crossing link");
            depth=link.has("portalDepthCm")?integer(link,"portalDepthCm",1,portal_geometry::maxDepthCm):0;
            reverse=a!=from;
            linked = true;
        }
    }
    check(linked, "Door does not connect these zones");
    auto &items = info["plan"]["items"].items();
    auto itemByCode = [&](const S &code)->const J& {
        for (auto &item : items)
            if (item.getStr("code") == code)
                return item;
        throw std::invalid_argument("Missing crossing object");
    };
    const auto& doorItem=itemByCode(door);
    Box gate(doorItem);
    check(portalDepth(doorItem)==depth,"Crossing portal depth mismatch");
    if(depth) {
        std::vector<const J*> rooms;
        for(const auto& item:items) if(item.getStr("kind")=="room") rooms.push_back(&item);
        const auto pair=portalPair(doorItem,rooms);
        check(pair[reverse?1:0]->getStr("code")==from&&pair[reverse?0:1]->getStr("code")==to,
              "Crossing portal endpoints mismatch");
    }
    const auto faces=portal_crossing::ends(portalRect(gate),depth,reverse);
    auto point = [&](const S &code,portal_crossing::Point face) {
        Box room(itemByCode(code));
        const int x=face.x,y=face.y;
        const auto direction=portal_crossing::inward(portalRect(gate),portalRect(room),face);
        const int dx=direction.x,dy=direction.y;
        int distance = std::min(160, (gate.w ? room.d : room.w) - 20);
        // Trim the straight approach at the first furnishing. Never draw
        // through a bed or a desk, even with a customised floor.
        for (auto &item : items) {
            auto kind = item.getStr("kind");
            if (kind == "room" || kind == "hub" || kind == "wall" || kind == "door" ||
                kind == "window" || kind == "entrance")
                continue;
            Box q(item);
            if (!room.contains(q))
                continue;
            if (dx && y >= q.y - 18 && y <= q.y + q.d + 18)
                distance = std::min(distance, (dx > 0 ? q.x - x : x - q.x - q.w) - 18);
            if (dy && x >= q.x - 18 && x <= q.x + q.w + 18)
                distance = std::min(distance, (dy > 0 ? q.y - y : y - q.y - q.d) - 18);
        }
        check(distance >= 20, "У двери недостаточно места для прохода");
        return put(J::object(), "x", n(x + distance * dx), "y", n(y + distance * dy), "zone", str(code));
    };
    auto xy=[](portal_crossing::Point p){return put(J::object(),"x",n(p.x),"y",n(p.y));};
    auto walk = put(J::object(), "door", str(door), "level", n(gate.level), "start", point(from,faces.fromFace), "end",
                    point(to,faces.toFace), "gate", xy(faces.mid), "elapsed", n(0));
    if(depth) {
        walk.set("portalDepthCm",n(depth));
        walk.set("fromFace",xy(faces.fromFace));
        walk.set("toFace",xy(faces.toFace));
    }
    if (gate.building != "main")
        walk.set("building", str(gate.building));
    return walk;
}

inline void positionCrossing(J &device, int elapsed) {
    auto &walk = device.member("walk");
    // The virtual badge crosses the threshold at seconds 5 and 15. The
    // independent five-second observations continue on the shift clock.
    const int t = elapsed <= 10 ? elapsed : 20 - elapsed;
    const auto &a = walk[t < 5 ? "start" : "gate"];
    const auto &b = walk[t < 5 ? "gate" : "end"];
    const int part = t < 5 ? t : t - 5;
    auto coord = [&](const S &key) { return n((a.getInt(key) * (5 - part) + b.getInt(key) * part) / 5); };
    auto pos = put(J::object(), "x", coord("x"), "y", coord("y"));
    auto zone = walk[elapsed >= 5 && elapsed < 15 ? "end" : "start"]["zone"];
    put(walk, "elapsed", n(elapsed), "point", pos);
    device.set("truth", zone);
}
} // namespace ward
