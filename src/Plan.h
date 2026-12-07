#pragma once
#include "apps/editor/core/StudioPlugin.h"
#include "FloorElevation.h"
#include "PortalGeometry.h"
#include "engine/core/ECS.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <map>
#include <set>
#include <string_view>
#include <tuple>

namespace ward {
using namespace aiverse;
using J = Json;
using S = std::string;
template <class... Args> inline J &put(J &dst, const S &key, J value, Args &&...rest) {
    dst.set(key, std::move(value));
    if constexpr (sizeof...(rest))
        put(dst, std::forward<Args>(rest)...);
    return dst;
}
template <class... Args> inline J put(J &&dst, Args &&...args) {
    put(dst, std::forward<Args>(args)...);
    return std::move(dst);
}
inline auto str = J::string;
inline auto flag = J::fromBool;
inline J n(int64_t i) { return J::number(i); }
inline void check(bool condition, const S &why) {
    if (!condition)
        throw std::invalid_argument(why);
}
inline int integer(const J &j, const S &key, int lo, int hi) {
    auto v = j.getInt(key, INT64_MIN);
    check(v >= lo && v <= hi && std::to_string(v) == j[key].numberLiteral(), "Invalid " + key);
    return int(v);
}
inline S label(const J &j, const S &key) {
    auto s = j.getStr(key);
    check(!s.empty() && s.size() <= 96 && s.find_first_of("\r\n\t") == S::npos && s.find('\0') == S::npos,
          "Invalid " + key);
    return s;
}
inline editor::PluginRequest medical = nullptr;
inline bool route(const J &a, const J &b, const J &door, const S &project) {
    check(medical, "Medical SDK 1.5.3 required");
    auto doc = J::parse(R"({
        "version":1,"layout":{"name":"Foundation","rooms":[],"edges":[],"resources":[]},
        "flow":{"seed":204,"count":1,"horizon":180,"interval":4,"peakStart":20,"peakEnd":44,
        "service":8,"evacuate":-1,"appointments":[]},
        "camera":{"width":320,"height":240,"eye":[6,3,8],"target":[6,1,2],"fov":56,"variation":0,"floor":0,"occluders":[]}
    })");
    // Project one physical threshold into two neighbouring Hospital Lab cells.
    // This preserves arbitrary room dimensions and branching floor plans.
    auto &layout = doc.member("layout");
    for (const auto *p : {&a, &b}) {
        auto room = J::object();
        put(room, "id", (*p)["code"], "name", (*p)["name"], "floor", n(0), "x", n(p == &a ? 0 : 1), "z", n(0),
            "clearance", n(160));
        layout.member("rooms").push(room);
    }
    auto edge = J::object();
    put(edge, "kind", str("door"), "id", door["code"], "from", a["code"], "to", b["code"], "width",
        n(std::max(door.getInt("w"), door.getInt("d"))));
    layout.member("edges").push(edge);
    put(doc.member("flow"), "exit", a["code"], "origin", a["code"], "destination", b["code"]);
    doc.set("journey", put(J::object(), "from", a["code"], "to", b["code"], "mode", str("walk")));
    auto params = put(J::object(), "hospital", put(J::object(), "document", doc));
    struct Reply {
        int error = 1;
        S result;
    } reply;
    medical("anatomy_atlas_preview", project.c_str(), params.dump(-1).c_str(), &reply,
            [](void *ctx, int error, const char *s) { *static_cast<Reply *>(ctx) = {error, s}; });
    check(!reply.error, "Medical SDK: " + reply.result);
    return J::parse(reply.result)["route"].getBool("reachable");
}

inline S buildingOf(const J &o) { return o.has("building") ? label(o, "building") : "main"; }
inline std::vector<floor_elevation::Anchor> floorAnchors(const J& plan,const S& building) {
    std::vector<floor_elevation::Anchor> anchors;
    for(const auto& entry:plan["levels"].items())
        if(buildingOf(entry)==building && entry.has("elevationCm"))
            anchors.push_back({integer(entry,"level",0,31),integer(entry,"elevationCm",0,100000)});
    floor_elevation::validate(anchors);
    return anchors;
}
struct Box {
    int x, y, w, d, level;
    S building;
    explicit Box(const J &o)
        : x(integer(o, "x", -50000, 50000)), y(integer(o, "y", -50000, 50000)), w(integer(o, "w", 0, 5000)),
          d(integer(o, "d", 0, 5000)), level(o.has("level") ? integer(o, "level", 0, 31) : 1), building(buildingOf(o)) {
        // Keep the model pivot from the saved plan. Match panel/plan.js placementBox.
        const auto kind = o.getStr("kind");
        if (w && d && (kind == "desk" || kind == "reception")) {
            const int turn = integer(o, "angle", 0, 3);
            const int width = turn % 2 ? 230 : 512, depth = turn % 2 ? 512 : 230;
            x += w / 2 - width / 2 + (turn == 1 ? 14 : turn == 3 ? -14 : 0);
            y += d / 2 - depth / 2 + (turn == 2 ? 14 : turn == 0 ? -14 : 0);
            w = width + w % 2;
            d = depth + d % 2;
        }
    }
    bool contains(Box b) const { return building == b.building && level == b.level && b.x >= x && b.y >= y && b.x + b.w <= x + w && b.y + b.d <= y + d; }
    bool touches(Box b) const {
        return contains(b) && ((!b.w && (b.x == x || b.x == x + w)) || (!b.d && (b.y == y || b.y == y + d)));
    }
    bool overlaps(Box b) const { return building == b.building && level == b.level && x < b.x + b.w && b.x < x + w && y < b.y + b.d && b.y < y + d; }
};
inline S underlayId(const J &o) {
    auto id = label(o, "assetId");
    check(id.size() == 32 && id.find_first_not_of("0123456789abcdef") == S::npos, "Invalid underlay ID");
    return id;
}
inline void siteShape(const J &plan, const std::set<S> &buildings);
inline void siteIssues(const J &plan, J &issues);
inline portal_geometry::Rect portalRect(const Box& b) {return {b.x,b.y,b.w,b.d};}
inline bool hasPortal(const J& p) {return p.has("portalDepthCm")||p.has("portalRooms")||p.has("portalHeightCm")||p.has("portalWallHeightCm");}
inline int portalDepth(const J& p) {return hasPortal(p)?integer(p,"portalDepthCm",1,portal_geometry::maxDepthCm):0;}
inline std::vector<const J*> portalPair(const J& p,const std::vector<const J*>& rooms) {
    check(p.getStr("kind")=="door" && p["portalRooms"].isArray() && p["portalRooms"].size()==2,"Invalid portal room references");
    const auto& ids=p["portalRooms"].items();
    check(ids[0].isString()&&ids[1].isString()&&ids[0].str()!=ids[1].str(),"Invalid portal room references");
    const J *lower=nullptr,*upper=nullptr;
    Box face(p);
    for(auto r:rooms) {
        if(r->getStr("id")==ids[0].str()) lower=r;
        if(r->getStr("id")==ids[1].str()) upper=r;
    }
    check(lower&&upper,"Missing portal room");
    const Box a(*lower),b(*upper);
    check(a.building==face.building&&b.building==face.building&&a.level==face.level&&b.level==face.level,"Portal crosses floor or building");
    const auto depth=portalDepth(p);
    if(p.has("portalHeightCm")||p.has("portalWallHeightCm")) {
        const int opening=integer(p,"portalHeightCm",1,999),wall=integer(p,"portalWallHeightCm",2,1000);
        check(opening<wall,"Invalid portal height");
    }
    check(portal_geometry::fits(portalRect(face),depth,portalRect(a),portalRect(b)),"Portal does not fit opposing room faces");
    const auto throat=portal_geometry::strip(portalRect(face),depth);
    for(auto r:rooms) {
        if(r==lower||r==upper)continue;
        const Box other(*r);
        if(other.building==face.building&&other.level==face.level)
            check(!portal_geometry::overlap(throat,portalRect(other)),"Portal intersects another room");
    }
    return {lower,upper};
}
inline bool importedConnector(const J& p) {
    return p.has("ifcConnectorId")||p.has("ifcLandingCount")||p.getStr("connectorId").starts_with("ifc-vertical-");
}
inline void shape(const J &plan) {
    integer(plan, "schema", 1, 1);
    integer(plan, "seed", 1, 999999);
    check(plan["items"].isArray() && plan["items"].size() <= 8192, "Invalid floor");
    std::set<S> buildings{"main"}, explicitBuildings;
    if (plan.has("buildings")) {
        check(plan["buildings"].isArray() && plan["buildings"].size() <= 16, "Invalid buildings");
        for (auto &entry : plan["buildings"].items()) {
            auto id = label(entry, "id");
            label(entry, "name");
            check(explicitBuildings.insert(id).second, "Repeated building");
            buildings.insert(id);
        }
        check(buildings.size() <= 16, "Too many buildings");
    }
    std::map<S,S> departments;
    if (plan.has("departments")) {
        check(plan["departments"].isArray() && plan["departments"].size() <= 128, "Invalid departments");
        for (auto &entry : plan["departments"].items()) {
            auto id = label(entry, "id"), building = label(entry, "building");
            label(entry, "name");
            check(buildings.count(building) && departments.emplace(id, building).second, "Invalid department reference");
        }
    }
    if (plan.has("levels")) {
        check(plan["levels"].isArray() && plan["levels"].size() <= 512, "Invalid levels");
        std::set<std::pair<S,int>> levels;
        for (auto &entry : plan["levels"].items()) {
            auto building = buildingOf(entry);
            check(buildings.count(building), "Unknown building");
            check(levels.emplace(building, integer(entry, "level", 0, 31)).second, "Repeated level");
        }
    }
    for(const auto& building:buildings) (void)floorAnchors(plan,building);
    if (plan.has("underlays")) {
        check(plan["underlays"].isArray() && plan["underlays"].size() <= 512, "Invalid underlays");
        std::set<std::pair<S,int>> seen;
        for (auto &ref : plan["underlays"].items()) {
            auto building = buildingOf(ref);
            check(buildings.count(building) && seen.emplace(building, integer(ref, "level", 0, 31)).second,
                  "Invalid underlay floor");
            underlayId(ref);
            const auto width = integer(ref, "pixelWidth", 1, 4096), height = integer(ref, "pixelHeight", 1, 4096);
            const auto cm = integer(ref, "widthCm", 1, 100000);
            check(int64_t(cm) * height <= int64_t(100000) * width, "Invalid underlay size");
            integer(ref, "x", -100000, 100000);
            integer(ref, "y", -100000, 100000);
            integer(ref, "opacity", 0, 100);
            check(ref["calibrated"].type() == J::Type::Bool, "Invalid calibration flag");
        }
    }
    std::set<S> ids;
    std::map<S,std::tuple<S,S,int>> importedGroups;
    for (auto &p : plan["items"].items()) {
        check(ids.insert(label(p, "id")).second, "Repeated entity ID");
        static const std::set<S> kinds{"room",  "wall", "door",       "window",  "bed", "chair", "desk",
                                       "table", "hub",  "wheelchair", "cabinet", "iv",  "plant", "stand", "sanitary", "entrance", "scanner", "therapy", "reception",
                                       "mri", "xray", "couch", "labbench", "dispensary",
                                       "treadmill", "galley", "utility", "sofa", "visitor",
                                       "berry", "dining", "coffee", "stool", "swivel",
                                       "workdesk", "meeting", "cafe", "car"};
        auto k = label(p, "kind");
        check(kinds.count(k), "Unknown item");
        Box b(p);
        check(buildings.count(b.building), "Unknown building");
        if (p.has("departmentId")) {
            auto department = departments.find(label(p, "departmentId"));
            check(k == "room" && department != departments.end() && department->second == b.building, "Invalid room department");
        }
        if (p.has("passageId")) {
            check(k == "room", "Passage requires a room");
            label(p, "passageId");
        }
        if(importedConnector(p)) {
            const auto gid=label(p,"ifcConnectorId"),kind=label(p,"connector");
            check(k=="room"&&(kind=="stairs"||kind=="lift")&&gid.size()==22&&gid[0]>='0'&&gid[0]<='3'&&
                  std::all_of(gid.begin(),gid.end(),[](char c){return (c>='0'&&c<='9')||(c>='A'&&c<='Z')||
                      (c>='a'&&c<='z')||c=='_'||c=='
        bool line = k == "door" || k == "entrance" || k == "window" || k == "wall";
        check(line ? ((b.w == 0) != (b.d == 0)) : (b.w && b.d), "Invalid footprint");
        if (k == "room")
            check(p.getStr("use") == "ward" || p.getStr("use") == "hall" || p.getStr("use") == "other",
                  "Invalid room purpose");
    }
    std::vector<const J*> rooms,openings;
    for(const auto& p:plan["items"].items()) {
        const auto kind=p.getStr("kind");
        if(kind=="room")rooms.push_back(&p);
        if(kind=="door"||kind=="window"||kind=="entrance")openings.push_back(&p);
        if(hasPortal(p))check(kind=="door","Portal metadata requires a door");
    }
    for(auto p:openings) if(hasPortal(*p)) {
        (void)portalPair(*p,rooms);
        const Box face(*p);
        for(auto q:openings) {
            if(p==q)continue;
            const Box other(*q);
            if(face.building==other.building&&face.level==other.level)
                check(!portal_geometry::conflicts(portalRect(face),portalDepth(*p),portalRect(other),portalDepth(*q)),"Portal overlaps an opening");
        }
    }
    siteShape(plan, buildings);
}
struct Floor {
    J issues = J::array(), links = J::array(), zones = J::object(), hubs = J::object();
    S ward, hall, seat;
    explicit Floor(const J &plan, const S &project) {
        shape(plan);
        auto error = [&](const J &p, S msg, const S &tool = {}) {
            auto issue = put(J::object(), "id", p["id"], "message", str(msg));
            if (!tool.empty())
                issue.set("tool", str(tool));
            issues.push(issue);
        };
        std::vector<const J *> rooms, solids, openings;
        std::set<S> codes;
        for (auto &p : plan["items"].items()) {
            auto k = p.getStr("kind"), c = p.getStr("code");
            if (c.empty() || c.size() > 48 || !codes.insert(c).second)
                error(p, "Нужен уникальный код");
            if (k == "hub" && (c == "Band" || c == "Badge" || c == "Tag"))
                error(p, "Код зарезервирован для устройства");
            if (k == "room") {
                if (std::min(Box(p).w, Box(p).d) < 80)
                    error(p, "Минимальный размер — 0,8 м");
                if (p.getStr("name").empty() || p.getStr("name").size() > 96)
                    error(p, "Укажите название");
                if (p.getStr("use") == "hall" && hall.empty())
                    hall = c;
                if (p.getStr("use") == "ward" && (ward.empty() || c == "R204"))
                    ward = c;
                for (auto r : rooms)
                    if (Box(*r).overlaps(Box(p)))
                        error(p, "Комнаты пересекаются");
                rooms.push_back(&p);
            } else if (k == "wall")
                error(p, "Замкните контур стены");
            else if (k == "door" || k == "entrance" || k == "window")
                openings.push_back(&p);
            else
                solids.push_back(&p);
        }
        if (hall.empty() || ward.empty())
            error(plan, "Нужны палата и коридор", "room");
        std::set<S> covered, beds;
        for (auto p : solids) {
            auto k = p->getStr("kind");
            for (auto q : solids) {
                if (q == p)
                    break;
                if (Box(*p).overlaps(Box(*q)))
                    error(*p, "Место занято");
            }
            S zone;
            for (auto r : rooms)
                if (Box(*r).contains(Box(*p))) {
                    zone = r->getStr("code");
                    if (k == "bed" && r->getStr("use") != "ward")
                        error(*p, "Кровать должна стоять в палате");
                    break;
                }
            if (zone.empty())
                error(*p, "Предмет пересекает стену или вне помещения");
            zones.set(p->getStr("id"), str(zone));
            if (k == "hub") {
                covered.insert(zone);
                hubs.set(p->getStr("code"), str(zone));
            }
            if (k == "bed")
                beds.insert(zone);
            if (k == "wheelchair" || (seat.empty() && (k == "chair" || k == "visitor" || k == "berry")))
                seat = p->getStr("id");
        }
        if (!beds.count(ward)) {
            const auto primary = std::find_if(rooms.begin(), rooms.end(), [&](const J *r) {
                return r->getStr("use") == "ward" && r->getStr("code") == ward;
            });
            error(primary == rooms.end() ? plan : **primary, "Добавьте кровать в основную палату",
                  primary == rooms.end() ? "room" : "bed");
        }
        if (seat.empty()) {
            const auto corridor = std::find_if(rooms.begin(), rooms.end(), [&](const J *r) {
                return r->getStr("use") == "hall" && r->getStr("code") == hall;
            });
            error(corridor == rooms.end() ? plan : **corridor, "Добавьте кресло для метки",
                  rooms.empty() ? "room" : "chair");
        }
        for (auto r : rooms)
            if (!covered.count(r->getStr("code")))
                error(*r, "В зоне нужен шлюз", "hub");
        std::set<S> seen{hall};
        for (auto p : openings) {
            Box b(*p);
            for (auto q : openings) {
                if (q == p)
                    break;
                Box a(*q);
                if (a.building != b.building || a.level != b.level) continue;
                if ((b.w && a.w && a.y == b.y && a.x < b.x + b.w && b.x < a.x + a.w) ||
                    (b.d && a.d && a.x == b.x && a.y < b.y + b.d && b.y < a.y + a.d))
                    error(*p, "Проёмы пересекаются");
            }
            std::vector<const J *> pair;
            if(hasPortal(*p)) pair=portalPair(*p,rooms);
            else for (auto r : rooms)
                if (Box(*r).touches(b))
                    pair.push_back(r);
            if (p->getStr("kind") == "entrance") {
                if (pair.size() != 1)
                    error(*p, "Вход ставится на внешнюю стену");
                continue;
            }
            if (p->getStr("kind") == "window") {
                if (pair.size() != 1)
                    error(*p, "Окно ставится на внешнюю стену");
                continue;
            }
            if (pair.size() != 2) {
                error(*p, "Дверь должна соединять две комнаты");
                continue;
            }
            auto &a = *pair[0];
            auto &c = *pair[1];
            if (!project.empty() && !issues.size() && !route(a, c, *p, project)) {
                error(*p, "Medical SDK · проход недоступен");
                continue;
            }
            auto link=put(J::object(), "from", a["code"], "to", c["code"], "door", (*p)["code"]);
            if(hasPortal(*p))link.set("portalDepthCm",n(portalDepth(*p)));
            links.push(std::move(link));
        }
        // A named shaft has one landing per served level. Legacy unnamed pairs
        // retain their original ordering and link representation for replay.
        std::map<S, std::map<std::pair<S, S>, std::vector<const J *>>> shafts;
        for (auto r : rooms) {
            if (!r->has("connector")) {
                if (r->has("connectorId"))
                    error(*r, "Укажите тип связи между уровнями");
                continue;
            }
            const auto kind = label(*r, "connector");
            const auto id = r->has("connectorId") ? label(*r, "connectorId") : S{};
            shafts[buildingOf(*r)][{kind, id}].push_back(r);
        }
        for (auto &[building, landings] : shafts)
        for (auto &[key, ends] : landings) {
            const auto &[kind, id] = key;
            if ((kind != "lift" && kind != "stairs") || ends.size() < 2 ||
                (id.empty() && ends.size() != 2)) {
                error(*ends.front(), "Проверьте связь между уровнями");
                continue;
            }
            if (!id.empty())
                std::sort(ends.begin(), ends.end(), [](const J *a, const J *b) {
                    return Box(*a).level < Box(*b).level;
                });
            const bool imported=importedConnector(*ends.front());
            if(imported && (ends.size()!=std::size_t(ends.front()->getInt("ifcLandingCount")) ||
                std::any_of(ends.begin(),ends.end(),[](const J* r){return !importedConnector(*r); }))) {
                error(*ends.front(),"Неполная группа импортированных площадок IFC");
                continue;
            }
            bool valid = true;
            for (size_t i = 1; i < ends.size(); ++i) {
                const int gap = Box(*ends[i]).level - Box(*ends[i - 1]).level;
                if (gap == 0 || (!id.empty() && kind == "stairs" && gap != 1)) {
                    error(*ends[i], "Проверьте связь между уровнями");
                    valid = false;
                }
            }
            if (!valid)
                continue;
            for (size_t i = 1; i < ends.size(); ++i) {
                auto link = put(J::object(), "from", (*ends[i - 1])["code"], "to", (*ends[i])["code"], "kind", str(kind));
                if (!id.empty())
                    link.set("connectorId", str(id));
                if(imported) link.set("ifcConnectorId",(*ends.front())["ifcConnectorId"]);
                if (building != "main")
                    link.set("building", str(building));
                links.push(link);
            }
        }
        // Campus connections are explicit: one named endpoint in each of two
        // different buildings. Coincident coordinates never imply a passage.
        std::map<S, std::vector<const J *>> passages;
        for (auto r : rooms)
            if (r->has("passageId"))
                passages[label(*r, "passageId")].push_back(r);
        for (auto &[id, ends] : passages) {
            if (ends.size() != 2 || buildingOf(*ends[0]) == buildingOf(*ends[1])) {
                error(*ends.front(), "Проверьте переход между корпусами");
                continue;
            }
            links.push(put(J::object(), "from", (*ends[0])["code"], "to", (*ends[1])["code"],
                           "kind", str("passage"), "passageId", str(id)));
        }
        for (size_t step = 0; step < rooms.size(); ++step)
            for (auto &e : links.items()) {
                auto a = e.getStr("from"), b = e.getStr("to");
                if (seen.count(a))
                    seen.insert(b);
                if (seen.count(b))
                    seen.insert(a);
            }
        for (auto r : rooms)
            if (!seen.count(r->getStr("code")))
                error(*r, "Нет прохода из коридора");
        siteIssues(plan, issues);
    }
};
} // namespace ward
#include "Site.h"
;})&&label(p,"connectorId")=="ifc-vertical-"+gid,
                  "Invalid imported vertical connector");
            const auto count=integer(p,"ifcLandingCount",2,31);
            const auto value=std::make_tuple(b.building,kind,count);
            auto [it,inserted]=importedGroups.emplace(gid,value);
            check(inserted||it->second==value,"Conflicting imported vertical connector");
        }
        integer(p, "angle", 0, 3);
        bool line = k == "door" || k == "entrance" || k == "window" || k == "wall";
        check(line ? ((b.w == 0) != (b.d == 0)) : (b.w && b.d), "Invalid footprint");
        if (k == "room")
            check(p.getStr("use") == "ward" || p.getStr("use") == "hall" || p.getStr("use") == "other",
                  "Invalid room purpose");
    }
    std::vector<const J*> rooms,openings;
    for(const auto& p:plan["items"].items()) {
        const auto kind=p.getStr("kind");
        if(kind=="room")rooms.push_back(&p);
        if(kind=="door"||kind=="window"||kind=="entrance")openings.push_back(&p);
        if(hasPortal(p))check(kind=="door","Portal metadata requires a door");
    }
    for(auto p:openings) if(hasPortal(*p)) {
        (void)portalPair(*p,rooms);
        const Box face(*p);
        for(auto q:openings) {
            if(p==q)continue;
            const Box other(*q);
            if(face.building==other.building&&face.level==other.level)
                check(!portal_geometry::conflicts(portalRect(face),portalDepth(*p),portalRect(other),portalDepth(*q)),"Portal overlaps an opening");
        }
    }
    siteShape(plan, buildings);
}
struct Floor {
    J issues = J::array(), links = J::array(), zones = J::object(), hubs = J::object();
    S ward, hall, seat;
    explicit Floor(const J &plan, const S &project) {
        shape(plan);
        auto error = [&](const J &p, S msg, const S &tool = {}) {
            auto issue = put(J::object(), "id", p["id"], "message", str(msg));
            if (!tool.empty())
                issue.set("tool", str(tool));
            issues.push(issue);
        };
        std::vector<const J *> rooms, solids, openings;
        std::set<S> codes;
        for (auto &p : plan["items"].items()) {
            auto k = p.getStr("kind"), c = p.getStr("code");
            if (c.empty() || c.size() > 48 || !codes.insert(c).second)
                error(p, "Нужен уникальный код");
            if (k == "hub" && (c == "Band" || c == "Badge" || c == "Tag"))
                error(p, "Код зарезервирован для устройства");
            if (k == "room") {
                if (std::min(Box(p).w, Box(p).d) < 80)
                    error(p, "Минимальный размер — 0,8 м");
                if (p.getStr("name").empty() || p.getStr("name").size() > 96)
                    error(p, "Укажите название");
                if (p.getStr("use") == "hall" && hall.empty())
                    hall = c;
                if (p.getStr("use") == "ward" && (ward.empty() || c == "R204"))
                    ward = c;
                for (auto r : rooms)
                    if (Box(*r).overlaps(Box(p)))
                        error(p, "Комнаты пересекаются");
                rooms.push_back(&p);
            } else if (k == "wall")
                error(p, "Замкните контур стены");
            else if (k == "door" || k == "entrance" || k == "window")
                openings.push_back(&p);
            else
                solids.push_back(&p);
        }
        if (hall.empty() || ward.empty())
            error(plan, "Нужны палата и коридор", "room");
        std::set<S> covered, beds;
        for (auto p : solids) {
            auto k = p->getStr("kind");
            for (auto q : solids) {
                if (q == p)
                    break;
                if (Box(*p).overlaps(Box(*q)))
                    error(*p, "Место занято");
            }
            S zone;
            for (auto r : rooms)
                if (Box(*r).contains(Box(*p))) {
                    zone = r->getStr("code");
                    if (k == "bed" && r->getStr("use") != "ward")
                        error(*p, "Кровать должна стоять в палате");
                    break;
                }
            if (zone.empty())
                error(*p, "Предмет пересекает стену или вне помещения");
            zones.set(p->getStr("id"), str(zone));
            if (k == "hub") {
                covered.insert(zone);
                hubs.set(p->getStr("code"), str(zone));
            }
            if (k == "bed")
                beds.insert(zone);
            if (k == "wheelchair" || (seat.empty() && (k == "chair" || k == "visitor" || k == "berry")))
                seat = p->getStr("id");
        }
        if (!beds.count(ward)) {
            const auto primary = std::find_if(rooms.begin(), rooms.end(), [&](const J *r) {
                return r->getStr("use") == "ward" && r->getStr("code") == ward;
            });
            error(primary == rooms.end() ? plan : **primary, "Добавьте кровать в основную палату",
                  primary == rooms.end() ? "room" : "bed");
        }
        if (seat.empty()) {
            const auto corridor = std::find_if(rooms.begin(), rooms.end(), [&](const J *r) {
                return r->getStr("use") == "hall" && r->getStr("code") == hall;
            });
            error(corridor == rooms.end() ? plan : **corridor, "Добавьте кресло для метки",
                  rooms.empty() ? "room" : "chair");
        }
        for (auto r : rooms)
            if (!covered.count(r->getStr("code")))
                error(*r, "В зоне нужен шлюз", "hub");
        std::set<S> seen{hall};
        for (auto p : openings) {
            Box b(*p);
            for (auto q : openings) {
                if (q == p)
                    break;
                Box a(*q);
                if (a.building != b.building || a.level != b.level) continue;
                if ((b.w && a.w && a.y == b.y && a.x < b.x + b.w && b.x < a.x + a.w) ||
                    (b.d && a.d && a.x == b.x && a.y < b.y + b.d && b.y < a.y + a.d))
                    error(*p, "Проёмы пересекаются");
            }
            std::vector<const J *> pair;
            if(hasPortal(*p)) pair=portalPair(*p,rooms);
            else for (auto r : rooms)
                if (Box(*r).touches(b))
                    pair.push_back(r);
            if (p->getStr("kind") == "entrance") {
                if (pair.size() != 1)
                    error(*p, "Вход ставится на внешнюю стену");
                continue;
            }
            if (p->getStr("kind") == "window") {
                if (pair.size() != 1)
                    error(*p, "Окно ставится на внешнюю стену");
                continue;
            }
            if (pair.size() != 2) {
                error(*p, "Дверь должна соединять две комнаты");
                continue;
            }
            auto &a = *pair[0];
            auto &c = *pair[1];
            if (!project.empty() && !issues.size() && !route(a, c, *p, project)) {
                error(*p, "Medical SDK · проход недоступен");
                continue;
            }
            auto link=put(J::object(), "from", a["code"], "to", c["code"], "door", (*p)["code"]);
            if(hasPortal(*p))link.set("portalDepthCm",n(portalDepth(*p)));
            links.push(std::move(link));
        }
        // A named shaft has one landing per served level. Legacy unnamed pairs
        // retain their original ordering and link representation for replay.
        std::map<S, std::map<std::pair<S, S>, std::vector<const J *>>> shafts;
        for (auto r : rooms) {
            if (!r->has("connector")) {
                if (r->has("connectorId"))
                    error(*r, "Укажите тип связи между уровнями");
                continue;
            }
            const auto kind = label(*r, "connector");
            const auto id = r->has("connectorId") ? label(*r, "connectorId") : S{};
            shafts[buildingOf(*r)][{kind, id}].push_back(r);
        }
        for (auto &[building, landings] : shafts)
        for (auto &[key, ends] : landings) {
            const auto &[kind, id] = key;
            if ((kind != "lift" && kind != "stairs") || ends.size() < 2 ||
                (id.empty() && ends.size() != 2)) {
                error(*ends.front(), "Проверьте связь между уровнями");
                continue;
            }
            if (!id.empty())
                std::sort(ends.begin(), ends.end(), [](const J *a, const J *b) {
                    return Box(*a).level < Box(*b).level;
                });
            bool valid = true;
            for (size_t i = 1; i < ends.size(); ++i) {
                const int gap = Box(*ends[i]).level - Box(*ends[i - 1]).level;
                if (gap == 0 || (!id.empty() && kind == "stairs" && gap != 1)) {
                    error(*ends[i], "Проверьте связь между уровнями");
                    valid = false;
                }
            }
            if (!valid)
                continue;
            for (size_t i = 1; i < ends.size(); ++i) {
                auto link = put(J::object(), "from", (*ends[i - 1])["code"], "to", (*ends[i])["code"], "kind", str(kind));
                if (!id.empty())
                    link.set("connectorId", str(id));
                if (building != "main")
                    link.set("building", str(building));
                links.push(link);
            }
        }
        // Campus connections are explicit: one named endpoint in each of two
        // different buildings. Coincident coordinates never imply a passage.
        std::map<S, std::vector<const J *>> passages;
        for (auto r : rooms)
            if (r->has("passageId"))
                passages[label(*r, "passageId")].push_back(r);
        for (auto &[id, ends] : passages) {
            if (ends.size() != 2 || buildingOf(*ends[0]) == buildingOf(*ends[1])) {
                error(*ends.front(), "Проверьте переход между корпусами");
                continue;
            }
            links.push(put(J::object(), "from", (*ends[0])["code"], "to", (*ends[1])["code"],
                           "kind", str("passage"), "passageId", str(id)));
        }
        for (size_t step = 0; step < rooms.size(); ++step)
            for (auto &e : links.items()) {
                auto a = e.getStr("from"), b = e.getStr("to");
                if (seen.count(a))
                    seen.insert(b);
                if (seen.count(b))
                    seen.insert(a);
            }
        for (auto r : rooms)
            if (!seen.count(r->getStr("code")))
                error(*r, "Нет прохода из коридора");
        siteIssues(plan, issues);
    }
};
} // namespace ward
#include "Site.h"
