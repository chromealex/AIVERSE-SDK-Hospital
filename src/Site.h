#pragma once
#include "VerticalTravel.h"
// Campus site: placed buildings, typed connections between them, helipads, the
// engine's spline road network, ambulance drop-offs, gates and parking lots.
// Site coordinates are integer centimetres, x to the east and y to the south
// (the plan's screen axes). Every clearance, speed and size below is a
// configurable project parameter of a synthetic model, not a regulation.
// Included at the end of Plan.h: Floor calls siteIssues() and shape() calls
// siteShape(). Plans without site data produce no extra issues, so links and
// replays of earlier runs stay identical.
#include "engine/roads/RoadNet.h"
#include <cmath>
#include <functional>
#include <queue>
#include <memory>

namespace ward {
namespace site {
inline int opt(const J &j, const S &key, int def, int lo, int hi) { return j.has(key) ? integer(j, key, lo, hi) : def; }
struct Profiles {
    int walk = 130, trolley = 90, stairsPerLevel = 20, liftWait = 30, liftPerLevel = 8, levelHeight = 360;
    int vehicleLength = 700, vehicleWidth = 240, turnRadius = 600, vehicleSpeed = 500, ambulanceHandover = 180;
    int safetyMargin = 300, approachLength = 4000, approachSlope = 12, helipadHandover = 120;
    int stallW = 250, stallD = 500, aisle = 600, accessibleW = 360, minAccessiblePct = 0, dropoffMax = 2000;
    explicit Profiles(const J &plan) {
        const J &p = plan["site"]["profiles"];
        if (!p.isObject()) return;
        walk = opt(p, "walkCmS", walk, 30, 400);
        trolley = opt(p, "trolleyCmS", trolley, 20, 400);
        stairsPerLevel = opt(p, "stairsSPerLevel", stairsPerLevel, 1, 600);
        liftWait = opt(p, "liftWaitS", liftWait, 0, 1800);
        liftPerLevel = opt(p, "liftSPerLevel", liftPerLevel, 1, 600);
        levelHeight = opt(p, "levelHeightCm", levelHeight, 200, 1000);
        dropoffMax = opt(p, "dropoffMaxCm", dropoffMax, 100, 20000);
        const J &v = p["vehicle"];
        if (v.isObject()) {
            vehicleLength = opt(v, "lengthCm", vehicleLength, 200, 2000);
            vehicleWidth = opt(v, "widthCm", vehicleWidth, 100, 400);
            turnRadius = opt(v, "turnRadiusCm", turnRadius, 100, 3000);
            vehicleSpeed = opt(v, "speedCmS", vehicleSpeed, 50, 3000);
            ambulanceHandover = opt(v, "handoverS", ambulanceHandover, 0, 3600);
        }
        const J &h = p["helipad"];
        if (h.isObject()) {
            safetyMargin = opt(h, "safetyMarginCm", safetyMargin, 0, 5000);
            approachLength = opt(h, "approachLengthCm", approachLength, 0, 100000);
            approachSlope = opt(h, "approachSlopePct", approachSlope, 1, 100);
            helipadHandover = opt(h, "handoverS", helipadHandover, 0, 3600);
        }
        const J &k = p["parking"];
        if (k.isObject()) {
            stallW = opt(k, "stallWcm", stallW, 150, 600);
            stallD = opt(k, "stallDcm", stallD, 300, 1500);
            aisle = opt(k, "aisleCm", aisle, 300, 1500);
            accessibleW = opt(k, "accessibleWcm", accessibleW, 150, 800);
            minAccessiblePct = opt(k, "minAccessiblePct", minAccessiblePct, 0, 100);
        }
    }
};
// Approach directions in 15 degree steps, clockwise from north (screen up).
// Integer table keeps every platform on the same numbers.
inline std::pair<int, int> heading(int degrees) {
    static const int s[7] = {0, 2588, 5000, 7071, 8660, 9659, 10000};
    const int step = degrees / 15;
    auto sine = [&](int k) {
        k = ((k % 24) + 24) % 24;
        return k <= 6 ? s[k] : k <= 12 ? s[12 - k] : k <= 18 ? -s[k - 12] : -s[24 - k];
    };
    return {sine(step), -sine(step + 6)}; // (east, south) per 10000
}
struct Rect {
    int64_t x0 = 0, y0 = 0, x1 = 0, y1 = 0;
    bool overlaps(const Rect &o) const { return x0 < o.x1 && o.x0 < x1 && y0 < o.y1 && o.y0 < y1; }
    bool inside(int64_t x, int64_t y) const { return x > x0 && x < x1 && y > y0 && y < y1; }
    bool contains(const Rect &o) const { return o.x0 >= x0 && o.y0 >= y0 && o.x1 <= x1 && o.y1 <= y1; }
    J json() const { return put(J::object(), "x", n(x0), "y", n(y0), "w", n(x1 - x0), "d", n(y1 - y0)); }
};
// A room on the site: four corners in drawing order (a rotated rectangle for free building angles).
struct Quad {
    std::array<std::pair<double, double>, 4> p{};
    Rect box() const {
        double x0 = p[0].first, y0 = p[0].second, x1 = x0, y1 = y0;
        for (auto &[x, y] : p) x0 = std::min(x0, x), y0 = std::min(y0, y), x1 = std::max(x1, x), y1 = std::max(y1, y);
        return {int64_t(std::floor(x0)), int64_t(std::floor(y0)), int64_t(std::ceil(x1)), int64_t(std::ceil(y1))};
    }
    // Separating axis test on the quads' own edge normals; touching edges (within 1 cm) do not overlap.
    bool overlaps(const Quad &o) const {
        for (const Quad *q : {this, &o})
            for (int i = 0; i < 2; ++i) {
                const double ax = q->p[i + 1].second - q->p[i].second, ay = q->p[i].first - q->p[i + 1].first;
                const double len = std::sqrt(ax * ax + ay * ay);
                if (len == 0) continue;
                auto span = [&](const Quad &k) {
                    double lo = 1e300, hi = -1e300;
                    for (auto &[x, y] : k.p) lo = std::min(lo, (x * ax + y * ay) / len), hi = std::max(hi, (x * ax + y * ay) / len);
                    return std::make_pair(lo, hi);
                };
                auto [a0, a1] = span(*this);
                auto [b0, b1] = span(o);
                if (a1 <= b0 + 1 || b1 <= a0 + 1) return false;
            }
        return true;
    }
    static Quad of(const Rect &r) {
        Quad q;
        q.p = {{{double(r.x0), double(r.y0)}, {double(r.x1), double(r.y0)}, {double(r.x1), double(r.y1)}, {double(r.x0), double(r.y1)}}};
        return q;
    }
    bool inside(double x, double y) const {
        bool in = false;
        for (int i = 0, j = 3; i < 4; j = i++)
            if ((p[i].second > y) != (p[j].second > y) &&
                x < (p[j].first - p[i].first) * (y - p[i].second) / (p[j].second - p[i].second) + p[i].first)
                in = !in;
        return in;
    }
};
struct Placement {
    int64_t x = 0, y = 0;
    int angle = 0;
    int deg = -1; // optional free rotation in whole degrees (0..359); when set it replaces the quarter turns
    // Clockwise about the building's local origin (x east, y south), then translate.
    std::pair<int64_t, int64_t> map(int64_t lx, int64_t ly) const {
        if (deg >= 0 && deg % 90) {
            const double a = deg * 3.14159265358979323846 / 180.0, c = std::cos(a), s = std::sin(a);
            return {std::llround(lx * c - ly * s) + x, std::llround(lx * s + ly * c) + y};
        }
        const int turns = deg >= 0 ? deg / 90 : angle;
        for (int i = 0; i < turns; ++i) std::tie(lx, ly) = std::make_pair(-ly, lx);
        return {lx + x, ly + y};
    }
    Quad quad(const Rect &r) const {
        Quad q;
        int i = 0;
        for (auto [px, py] : {std::make_pair(r.x0, r.y0), std::make_pair(r.x1, r.y0), std::make_pair(r.x1, r.y1), std::make_pair(r.x0, r.y1)}) {
            auto [qx, qy] = map(px, py);
            q.p[size_t(i++)] = {double(qx), double(qy)};
        }
        return q;
    }
    // Site bounding rectangle of a local rectangle (exact for quarter turns, enclosing for free angles).
    Rect map(const Rect &r) const {
        int64_t x0 = INT64_MAX, y0 = INT64_MAX, x1 = INT64_MIN, y1 = INT64_MIN;
        for (auto [px, py] : {std::make_pair(r.x0, r.y0), std::make_pair(r.x1, r.y0), std::make_pair(r.x1, r.y1), std::make_pair(r.x0, r.y1)}) {
            auto [qx, qy] = map(px, py);
            x0 = std::min(x0, qx), y0 = std::min(y0, qy), x1 = std::max(x1, qx), y1 = std::max(y1, qy);
        }
        return {x0, y0, x1, y1};
    }
};
inline double dist(double ax, double ay, double bx, double by) { return std::sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by)); }
inline int seconds(double cm, int speed) { return int(std::ceil(cm / speed - 1e-9)); }

inline const std::set<S> &connectionKinds() {
    static const std::set<S> k{"path", "corridor", "skybridge", "tunnel"};
    return k;
}
// Structural checks: malformed site data cannot be saved.
inline void shapeSite(const J &plan, const std::set<S> &buildings) {
    if (plan.has("buildings"))
        for (auto &b : plan["buildings"].items()) {
            if (b.has("site")) {
                const J &p = b["site"];
                check(p.isObject(), "Invalid building site");
                integer(p, "x", -500000, 500000);
                integer(p, "y", -500000, 500000);
                opt(p, "angle", 0, 0, 3);
                opt(p, "deg", 0, 0, 359);
            }
            if (b.has("roofLoadT")) integer(b, "roofLoadT", 0, 100);
        }
    if (!plan.has("site")) return;
    const J &s = plan["site"];
    check(s.isObject(), "Invalid site");
    Profiles profiles(plan);
    std::set<S> ids;
    auto unique = [&](const J &o) {
        auto id = label(o, "id");
        check(ids.insert(id).second, "Repeated site ID");
        return id;
    };
    auto list = [&](const char *key, size_t limit) -> const std::vector<J> & {
        static const std::vector<J> none;
        if (!s.has(key)) return none;
        check(s[key].isArray() && s[key].size() <= limit, S("Invalid site ") + key);
        return s[key].items();
    };
    for (auto &c : list("connections", 64)) {
        unique(c);
        check(connectionKinds().count(label(c, "kind")), "Invalid connection kind");
        opt(c, "widthCm", 240, 90, 2000);
        if (c.has("via")) {
            check(c["via"].isArray() && c["via"].size() <= 16, "Invalid connection path");
            for (auto &p : c["via"].items()) {
                check(p.isObject(), "Invalid connection point");
                integer(p, "x", -500000, 500000);
                integer(p, "y", -500000, 500000);
            }
        }
    }
    for (auto &h : list("helipads", 8)) {
        unique(h);
        label(h, "code");
        label(h, "name");
        auto placement = label(h, "placement");
        check(placement == "ground" || placement == "roof", "Invalid helipad placement");
        if (placement == "roof") check(buildings.count(label(h, "building")), "Unknown building");
        integer(h, "x", -500000, 500000);
        integer(h, "y", -500000, 500000);
        integer(h, "sizeCm", 600, 5000);
        integer(h, "loadT", 1, 40);
        check(integer(h, "approachDeg", 0, 345) % 15 == 0, "Approach heading uses 15 degree steps");
        label(h, "room");
    }
    if (s.has("roads")) {
        const J &r = s["roads"];
        check(r.isObject() && r["network"].isObject(), "Invalid site roads");
        check(!r.has("types") || r["types"].isObject(), "Invalid road types");
        check(r["network"]["nodes"].size() <= 512 && r["network"]["edges"].size() <= 512, "Too many roads");
    }
    for (auto &g : list("gates", 16)) {
        unique(g);
        label(g, "name");
        integer(g, "node", 1, 1000000000);
    }
    for (auto &d : list("dropoffs", 32)) {
        unique(d);
        label(d, "code");
        auto kind = label(d, "kind");
        check(kind == "ambulance" || kind == "visitor", "Invalid drop-off kind");
        integer(d, "edge", 1, 1000000000);
        integer(d, "at", 0, 1000);
        const int side = integer(d, "side", -1, 1);
        check(side != 0, "Invalid drop-off side");
        check(!d.has("canopy") || d["canopy"].type() == J::Type::Bool, "Invalid canopy flag");
        label(d, "room");
    }
    for (auto &p : list("parking", 64)) {
        unique(p);
        label(p, "code");
        label(p, "name");
        auto kind = label(p, "kind");
        check(kind == "staff" || kind == "visitor" || kind == "ambulance", "Invalid parking kind");
        integer(p, "x", -500000, 500000);
        integer(p, "y", -500000, 500000);
        integer(p, "w", 200, 50000);
        integer(p, "d", 200, 50000);
        opt(p, "angle", 0, 0, 1);
        integer(p, "spaces", 0, 5000);
        opt(p, "accessible", 0, 0, 5000);
        integer(p, "access", 1, 1000000000);
    }
}

struct Building {
    S id, name;
    bool placed = false;
    Placement at;
    Rect local, footprint, roof;
    std::vector<Quad> parts; // every room on every level as placed on the site: the real outline, not the bounding box
    int top = 1, roofLoad = -1;
    int64_t height = 0;
    bool hits(const Quad &r) const {
        if (!r.box().overlaps(footprint)) return false;
        for (auto &q : parts)
            if (q.overlaps(r)) return true;
        return false;
    }
    bool hits(const Rect &r) const { return hits(Quad::of(r)); }
    bool covers(int64_t x, int64_t y) const {
        if (!footprint.inside(x, y)) return false;
        for (auto &q : parts)
            if (q.inside(double(x), double(y))) return true;
        return false;
    }
};
struct Road {
    int32_t id = 0;
    int32_t a = 0, b = 0;
    bool forward = false, backward = false, drivable = false;
    double length = 0, half = 0, lane = 0;
    std::vector<std::array<double, 4>> pts; // x, y (cm), elevation metres, along (cm)
};
struct Junction { double x, y; };
struct SiteReport {
    J issues = J::array(), summary = J::object();
    bool any = false;
};
struct Site {
    std::unique_ptr<Layout> owned;
    Layout &layout;
    const J &plan;
    World &world;
    const std::map<S, Entity> &buildings;
    const Profiles &prof;
    SiteReport &report;
    J &issues = report.issues, &summary = report.summary;
    bool &any = report.any;
    std::map<S, const J *> rooms; // transient code index into the read-only PlanItem pool
    std::map<int32_t, Entity> nodes;
    std::vector<Entity> roads;
    std::vector<std::pair<S, Rect>> pads, lots; // derived clearance rectangles
    std::vector<std::string> roadTypesNames;

    const Building &building(const S &id) const {
        return *world.tryGetConst<Building>(buildings.at(id));
    }
    auto structures() const {
        return buildings | std::views::transform([this](const auto &entry) {
            return std::pair<const S &, const Building &>{entry.first, *world.tryGetConst<Building>(entry.second)};
        });
    }
    auto edges() const {
        return roads | std::views::transform([this](Entity e) -> const Road & {
            return *world.tryGetConst<Road>(e);
        });
    }
    void issue(const S &id, const S &message, const S &tool = {}) {
        auto e = put(J::object(), "id", str(id), "message", str(message), "site", flag(true));
        if (!tool.empty()) e.set("tool", str(tool));
        issues.push(e);
    }
    std::pair<double, double> centre(const J &room) const {
        Box b(room);
        const auto &bd = building(b.building);
        auto [x, y] = bd.at.map(2 * int64_t(b.x) + b.w, 2 * int64_t(b.y) + b.d);
        return {(x + bd.at.x) / 2.0, (y + bd.at.y) / 2.0};
    }
    // Midpoint of the room's entrance on the ground floor, in site centimetres.
    const J *entranceOf(const J &room) const {
        Box r(room);
        for (auto &o : layout.objects())
            if (o.getStr("kind") == "entrance" && r.touches(Box(o))) return &o;
        return nullptr;
    }
    std::pair<double, double> point(const S &building, double lx, double ly) const {
        const auto &bd = this->building(building);
        auto [x, y] = bd.at.map(int64_t(std::llround(lx * 2)), int64_t(std::llround(ly * 2)));
        return {(x + bd.at.x) / 2.0, (y + bd.at.y) / 2.0};
    }
    std::pair<double, double> entrancePoint(const J &room) const {
        const J *e = entranceOf(room);
        Box b(*e);
        return point(b.building, b.x + b.w / 2.0, b.y + b.d / 2.0);
    }
    bool placed(const J &room) const {
        auto it = buildings.find(buildingOf(room));
        return it != buildings.end() && world.tryGetConst<Building>(it->second)->placed;
    }

    explicit Site(const J &p) : Site(std::make_unique<Layout>(p), nullptr) {}
    explicit Site(Layout &input) : Site(nullptr, &input) {}
private:
    Site(std::unique_ptr<Layout> storage, Layout *external)
        : owned(std::move(storage)), layout(external ? *external : *owned), plan(layout.plan),
          world(layout.world), buildings(layout.buildings), prof(world.add<Profiles>(layout.root, plan)),
          report(world.add<SiteReport>(layout.root)) {
        for (const auto &[id, e] : buildings) world.add<Building>(e).id = id;
        world.get<Building>(buildings.at("main")).name = "Основной корпус";
        if (plan.has("buildings"))
            for (auto &b : plan["buildings"].items()) {
                auto &bd = world.get<Building>(buildings.at(b.getStr("id")));
                bd.id = b.getStr("id");
                bd.name = b.getStr("name");
                if (b.has("site")) {
                    bd.placed = any = true;
                    bd.at = {b["site"].getInt("x"), b["site"].getInt("y"), int(b["site"].getInt("angle")),
                             b["site"].has("deg") ? int(b["site"].getInt("deg")) : -1};
                }
                if (b.has("roofLoadT")) bd.roofLoad = int(b.getInt("roofLoadT"));
            }
        any = any || plan.has("site");
        std::map<S, bool> seen;
        for (auto &o : layout.objects()) {
            if (o.getStr("kind") != "room") continue;
            rooms.emplace(o.getStr("code"), &o);
            Box b(o);
            auto &bd = world.get<Building>(buildings.at(b.building));
            Rect r{b.x, b.y, int64_t(b.x) + b.w, int64_t(b.y) + b.d};
            if (!seen[b.building]) bd.local = r, bd.top = b.level;
            else {
                bd.local = {std::min(bd.local.x0, r.x0), std::min(bd.local.y0, r.y0), std::max(bd.local.x1, r.x1),
                            std::max(bd.local.y1, r.y1)};
                bd.top = std::max(bd.top, b.level);
            }
            seen[b.building] = true;
        }
        for (auto &[id, e] : buildings) {
            auto &bd = world.get<Building>(e);
            if (!seen[id]) continue;
            for (auto &o : layout.objects()) {
                if (o.getStr("kind") != "room") continue;
                Box b(o);
                if (b.building != id || b.level != bd.top) continue;
                Rect r{b.x, b.y, int64_t(b.x) + b.w, int64_t(b.y) + b.d};
                bd.roof = bd.roof.x1 == bd.roof.x0 ? r : Rect{std::min(bd.roof.x0, r.x0), std::min(bd.roof.y0, r.y0), std::max(bd.roof.x1, r.x1), std::max(bd.roof.y1, r.y1)};
            }
            bd.footprint = bd.at.map(bd.local);
            bd.height = floor_elevation::base(floorAnchors(plan,id),bd.top+1,prof.levelHeight);
            for (auto &o : layout.objects()) {
                if (o.getStr("kind") != "room") continue;
                Box b(o);
                if (b.building == id) bd.parts.push_back(bd.at.quad(Rect{b.x, b.y, int64_t(b.x) + b.w, int64_t(b.y) + b.d}));
            }
        }
        if (!any) return;
        checkBuildings();
        const J &s = plan["site"];
        loadRoads(s["roads"]);
        checkHelipads(s["helipads"]);
        checkParking(s["parking"]);
        checkRoads();
        checkConnections(s["connections"]);
        checkGatesAndDropoffs(s);
        auto list = J::array();
        for (auto [id, bd] : structures()) {
            if (!seen[id] && id == "main" && !bd.placed) continue;
            auto e = put(J::object(), "id", str(id), "placed", flag(bd.placed), "top", n(bd.top), "heightCm", n(bd.height));
            if (bd.placed) e.set("footprint", bd.footprint.json());
            list.push(e);
        }
        summary.set("buildings", list);
    }
public:
    void checkBuildings() {
        std::vector<const Building *> placedList;
        for (auto [id, bd] : structures())
            if (bd.placed && bd.footprint.x1 > bd.footprint.x0) {
                // Both buildings carry the conflict, so each one points at it in the list.
                for (auto other : placedList)
                    if (other->footprint.overlaps(bd.footprint) &&
                        std::any_of(bd.parts.begin(), bd.parts.end(), [&](const Quad &q) { return other->hits(q); })) {
                        const S text = "Корпуса пересекаются на территории: " + other->name + " и " + bd.name;
                        issue(other->id, text, "site");
                        issue(id, text, "site");
                    }
                placedList.push_back(&bd);
            }
    }
    // Footprint of a building, unless it is the excluded host.
    template <class F> void obstacles(const S &except, F &&visit) const {
        for (auto [id, bd] : structures())
            if (bd.placed && id != except && bd.footprint.x1 > bd.footprint.x0) visit(bd);
    }
    void loadRoads(const J &r) {
        if (!r.isObject()) return;
        try {
            J types = r.has("types") ? r["types"] : J::object();
            types.set("cellMeters", n(1));
            auto defs = roads::loadRoadTypes(types);
            auto net = roads::parseRoadNetwork(r["network"], defs);
            auto geom = roads::buildRoadGeometry(net, defs, {}, Fixed::fromRatio(1, 2), Fixed::fromInt(1));
            for (auto &m : geom.issues) issue("roads", "Дороги: " + m, "road");
            for (auto &node : net.nodes) {
                auto entity = world.create();
                world.add<Junction>(entity, Junction{node.p.x.toDouble() * 100, node.p.y.toDouble() * 100});
                nodes[node.id] = entity;
            }
            auto edges = J::array();
            for (size_t i = 0; i < net.edges.size(); ++i) {
                const auto &e = net.edges[i];
                const auto &t = defs[size_t(e.typeIndex)];
                Road road;
                road.id = e.id, road.a = e.a, road.b = e.b;
                road.drivable = t.drivable();
                const bool f = t.lanes(1) > 0, b = t.lanes(-1) > 0;
                road.forward = road.drivable && (e.reversed ? b : f);
                road.backward = road.drivable && (e.reversed ? f : b);
                road.half = t.halfWidth().toDouble() * 100;
                double lane = 0;
                for (int dir : {1, -1})
                    for (auto &l : t.lanesOf(dir))
                        if (l.use == roads::RoadLaneUse::Car || l.use == roads::RoadLaneUse::Bus)
                            lane = lane == 0 ? l.width.toDouble() * 100 : std::min(lane, l.width.toDouble() * 100);
                road.lane = lane;
                road.length = geom.edges[i].length.toDouble() * 100;
                for (auto &s : geom.edges[i].pts)
                    road.pts.push_back({s.p.x.toDouble() * 100, s.p.y.toDouble() * 100, s.e.toDouble(), s.s.toDouble() * 100});
                auto line = J::array();
                for (size_t k = 0; k < road.pts.size(); k += std::max<size_t>(1, road.pts.size() / 48))
                    line.push(put(J::object(), "x", n(std::llround(road.pts[k][0])), "y", n(std::llround(road.pts[k][1]))));
                if (!road.pts.empty())
                    line.push(put(J::object(), "x", n(std::llround(road.pts.back()[0])), "y", n(std::llround(road.pts.back()[1]))));
                edges.push(put(J::object(), "id", n(e.id), "type", str(e.type), "halfWidthCm", n(std::llround(road.half)),
                               "lengthCm", n(std::llround(road.length)), "forward", flag(road.forward), "backward",
                               flag(road.backward), "drivable", flag(road.drivable), "line", line));
                auto entity = world.create();
                world.add<Road>(entity, std::move(road));
                roads.push_back(entity);
            }
            summary.set("roads", edges);
        } catch (const std::exception &e) {
            issue("roads", S("Дороги: ") + e.what(), "road");
        }
    }
    Rect padSquare(const J &h, bool withMargin) const {
        const int64_t half = h.getInt("sizeCm") / 2 + (withMargin ? prof.safetyMargin : 0);
        return {h.getInt("x") - half, h.getInt("y") - half, h.getInt("x") + half, h.getInt("y") + half};
    }
    void checkHelipads(const J &list) {
        if (!list.isArray()) return;
        auto out = J::array();
        for (auto &h : list.items()) {
            const S id = h.getStr("id");
            const bool roof = h.getStr("placement") == "roof";
            const int load = int(h.getInt("loadT"));
            double cx = double(h.getInt("x")), cy = double(h.getInt("y")), elevation = 0;
            S host;
            bool ok = true;
            if (roof) {
                host = h.getStr("building");
                const auto &bd = building(host);
                if (!bd.placed) {
                    issue(id, "Разместите корпус площадки на территории", "site");
                    ok = false;
                } else {
                    auto [x, y] = bd.at.map(h.getInt("x"), h.getInt("y"));
                    cx = double(x), cy = double(y);
                    elevation = double(bd.height);
                }
                if (!bd.roof.contains(padSquare(h, true)))
                    issue(id, "Площадка с зоной безопасности не помещается на кровле верхнего этажа");
                if (bd.roofLoad < 0)
                    issue(id, "Укажите несущую способность кровли корпуса (параметр проекта)");
                else if (bd.roofLoad < load)
                    issue(id, "Несущая способность кровли " + std::to_string(bd.roofLoad) + " т меньше класса площадки " + std::to_string(load) + " т");
                auto core = rooms.find(h.getStr("room"));
                if (core == rooms.end() || buildingOf(*core->second) != host || Box(*core->second).level != bd.top ||
                    core->second->getStr("connector") != "lift")
                    issue(id, "Нужен лифт на верхнем этаже корпуса: укажите его площадку");
            } else {
                Rect safety = padSquare(h, true);
                obstacles({}, [&](const Building &bd) {
                    if (bd.hits(safety)) issue(id, "Зона безопасности площадки задевает корпус " + bd.name);
                });
                for (auto &[other, r] : pads)
                    if (r.overlaps(safety)) issue(id, "Зоны безопасности площадок пересекаются: " + other);
                pads.emplace_back(id, safety);
                auto room = rooms.find(h.getStr("room"));
                if (room == rooms.end() || Box(*room->second).level != 1 || !entranceOf(*room->second))
                    issue(id, "Укажите помещение приёма с входом на первом этаже");
                else if (!placed(*room->second))
                    issue(id, "Разместите корпус помещения приёма на территории", "site");
            }
            // Approach and departure sector: obstacles must stay under the
            // configured slope that rises from the pad along the heading.
            const auto [ex, ey] = heading(int(h.getInt("approachDeg")));
            const double half = h.getInt("sizeCm") / 2.0 + prof.safetyMargin;
            if (ok)
                obstacles(host, [&](const Building &bd) {
                    const auto &f = bd.footprint;
                    const int64_t step = std::max<int64_t>(100, std::max(f.x1 - f.x0, f.y1 - f.y0) / 64);
                    bool hit = false;
                    for (int64_t x = f.x0; x <= f.x1 && !hit; x += step)
                        for (int64_t y = f.y0; y <= f.y1 && !hit; y += step) {
                            if (!bd.covers(x, y) && !bd.parts.empty()) continue;
                            const double dx = x - cx, dy = y - cy;
                            const double t = (dx * ex + dy * ey) / 10000.0, s = std::fabs(dx * ey - dy * ex) / 10000.0;
                            if (t < 0 || t > prof.approachLength || s > half) continue;
                            if (double(bd.height) > elevation + t * prof.approachSlope / 100.0) hit = true;
                        }
                    if (hit) issue(id, "Корпус " + bd.name + " выше профиля захода и взлёта площадки");
                });
            auto e = put(J::object(), "id", str(id), "x", n(std::llround(cx)), "y", n(std::llround(cy)), "elevationCm",
                         n(std::llround(elevation)), "safetyHalfCm", n(std::llround(half)), "approachLengthCm",
                         n(prof.approachLength), "approachSlopePct", n(prof.approachSlope));
            out.push(e);
        }
        summary.set("helipads", out);
    }
    struct Capacity {
        int rows = 0, perRow = 0, capacity = 0, accessibleMax = 0;
    };
    Capacity capacity(const J &p) const {
        const bool ambulance = p.getStr("kind") == "ambulance";
        const int64_t along = p.getInt("angle") ? p.getInt("d") : p.getInt("w");
        const int64_t across = p.getInt("angle") ? p.getInt("w") : p.getInt("d");
        const int sw = ambulance ? prof.vehicleWidth + 100 : prof.stallW;
        const int sd = ambulance ? prof.vehicleLength + 150 : prof.stallD;
        const int64_t module = 2 * int64_t(sd) + prof.aisle;
        Capacity c;
        c.rows = int(2 * (across / module) + (across % module >= sd + prof.aisle ? 1 : 0));
        c.perRow = int(along / sw);
        const int slots = int((prof.accessibleW + sw - 1) / sw);
        const int accessible = ambulance ? 0 : int(p.getInt("accessible"));
        c.capacity = c.rows * c.perRow - accessible * (slots - 1);
        c.accessibleMax = ambulance ? 0 : c.rows * (c.perRow / slots);
        return c;
    }
    void checkParking(const J &list) {
        if (!list.isArray()) return;
        auto out = J::array();
        for (auto &p : list.items()) {
            const S id = p.getStr("id");
            Rect r{p.getInt("x"), p.getInt("y"), p.getInt("x") + p.getInt("w"), p.getInt("y") + p.getInt("d")};
            const auto c = capacity(p);
            const int spaces = int(p.getInt("spaces")), accessible = int(p.getInt("accessible"));
            if (c.rows == 0 || c.perRow == 0) issue(id, "Площадка меньше одного места с проездом (параметры проекта)");
            else if (spaces > c.capacity)
                issue(id, "Вместимость " + std::to_string(std::max(0, c.capacity)) + " мест меньше заданных " + std::to_string(spaces));
            if (accessible > spaces || accessible > c.accessibleMax) issue(id, "Доступных мест больше, чем помещается");
            if (p.getStr("kind") != "ambulance" && spaces > 0 &&
                int64_t(accessible) * 100 < int64_t(spaces) * prof.minAccessiblePct)
                issue(id, "Доступных мест меньше минимума проекта " + std::to_string(prof.minAccessiblePct) + " %");
            obstacles({}, [&](const Building &bd) {
                if (bd.hits(r)) issue(id, "Парковка пересекает корпус " + bd.name);
            });
            for (auto &[other, q] : pads)
                if (q.overlaps(r)) issue(id, "Парковка в зоне безопасности вертолётной площадки " + other);
            for (auto &[other, q] : lots)
                if (q.overlaps(r)) issue(id, "Парковки пересекаются: " + other);
            lots.emplace_back(id, r);
            out.push(put(J::object(), "id", str(id), "capacity", n(std::max(0, c.capacity)), "rows", n(c.rows), "perRow",
                         n(c.perRow), "accessibleMax", n(c.accessibleMax)));
        }
        summary.set("parking", out);
    }
    void checkRoads() {
        for (auto &road : edges()) {
            const S id = "road:" + std::to_string(road.id);
            if (road.drivable && road.lane > 0 && road.lane < prof.vehicleWidth + 20)
                issue(id, "Полоса уже профиля машины (параметр проекта)", "road");
            // Turning radius over chords of about two metres.
            if (road.drivable && road.pts.size() >= 9) {
                double worst = 1e18;
                for (size_t i = 4; i + 4 < road.pts.size(); i += 2) {
                    const auto &a = road.pts[i - 4], &b = road.pts[i], &c = road.pts[i + 4];
                    const double ab = dist(a[0], a[1], b[0], b[1]), bc = dist(b[0], b[1], c[0], c[1]), ca = dist(c[0], c[1], a[0], a[1]);
                    const double cross = std::fabs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]));
                    if (cross > 1e-6) worst = std::min(worst, ab * bc * ca / (2 * cross));
                }
                if (worst < prof.turnRadius)
                    issue(id, "Радиус поворота " + std::to_string(int(worst / 100)) + " м меньше профиля машины", "road");
            }
            bool building = false, pad = false, lot = false;
            for (auto &q : road.pts) {
                if (q[2] > 1.5 || q[2] < -2.5) continue; // bridge deck or tunnel
                obstacles({}, [&](const Building &bd) {
                    const int64_t h = int64_t(road.half), qx = int64_t(q[0]), qy = int64_t(q[1]);
                    if (!building && bd.hits(Rect{qx - h, qy - h, qx + h, qy + h})) {
                        building = true;
                        issue(id, "Дорога пересекает корпус " + bd.name, "road");
                    }
                });
                for (auto &[other, r] : pads)
                    if (!pad && Rect{r.x0 - int64_t(road.half), r.y0 - int64_t(road.half), r.x1 + int64_t(road.half), r.y1 + int64_t(road.half)}
                                    .inside(int64_t(q[0]), int64_t(q[1]))) {
                        pad = true;
                        issue(id, "Дорога в зоне безопасности вертолётной площадки " + other, "road");
                    }
                for (auto &[other, r] : lots)
                    if (!lot && Rect{r.x0 - int64_t(road.half) + 1, r.y0 - int64_t(road.half) + 1, r.x1 + int64_t(road.half) - 1, r.y1 + int64_t(road.half) - 1}
                                    .inside(int64_t(q[0]), int64_t(q[1]))) {
                        lot = true;
                        issue(id, "Дорога проходит через парковку " + other, "road");
                    }
            }
        }
    }
    // Shortest drive in centimetres over the directed network.
    std::map<int32_t, double> drive(const std::vector<int32_t> &from, bool reverse) const {
        std::map<int32_t, double> best;
        using Q = std::pair<double, int32_t>;
        std::priority_queue<Q, std::vector<Q>, std::greater<Q>> q;
        for (auto f : from) q.push({0, f}), best[f] = 0;
        while (!q.empty()) {
            auto [d, node] = q.top();
            q.pop();
            if (d > best[node]) continue;
            for (auto &r : edges()) {
                const bool ab = reverse ? r.backward : r.forward, ba = reverse ? r.forward : r.backward;
                int32_t next = 0;
                if (r.a == node && ab) next = r.b;
                else if (r.b == node && ba) next = r.a;
                else continue;
                if (!best.count(next) || d + r.length < best[next]) best[next] = d + r.length, q.push({d + r.length, next});
            }
        }
        return best;
    }
    std::vector<int32_t> gateNodes() const {
        std::vector<int32_t> g;
        for (auto &x : plan["site"]["gates"].items()) g.push_back(int32_t(x.getInt("node")));
        return g;
    }
    const Road *road(int32_t id) const {
        for (auto &r : edges())
            if (r.id == id) return &r;
        return nullptr;
    }
    // Seconds from the nearest gate to the bay, and back to a gate, or -1.
    std::pair<int, int> dropoffDrive(const J &d) const {
        const Road *r = road(int32_t(d.getInt("edge")));
        if (!r) return {-1, -1};
        const double at = r->length * d.getInt("at") / 1000.0;
        auto in = drive(gateNodes(), false), out = drive(gateNodes(), true);
        double arrive = 1e18, leave = 1e18;
        if (r->forward && in.count(r->a)) arrive = std::min(arrive, in[r->a] + at);
        if (r->backward && in.count(r->b)) arrive = std::min(arrive, in[r->b] + r->length - at);
        if (r->forward && out.count(r->b)) leave = std::min(leave, out[r->b] + r->length - at);
        if (r->backward && out.count(r->a)) leave = std::min(leave, out[r->a] + at);
        auto sec = [&](double cm) { return cm >= 1e17 ? -1 : seconds(cm, prof.vehicleSpeed); };
        return {sec(arrive), sec(leave)};
    }
    std::pair<double, double> bayPoint(const J &d) const {
        const Road *r = road(int32_t(d.getInt("edge")));
        if (!r || r->pts.empty()) return {0, 0};
        const double at = r->length * d.getInt("at") / 1000.0;
        size_t k = 0;
        while (k + 1 < r->pts.size() && r->pts[k + 1][3] < at) ++k;
        const auto &a = r->pts[k], &b = r->pts[std::min(k + 1, r->pts.size() - 1)];
        double tx = b[0] - a[0], ty = b[1] - a[1], len = std::max(1e-9, dist(0, 0, tx, ty));
        // Interpolate inside the sampled segment: a straight edge has only its two end points.
        const double span = b[3] - a[3], t = span > 1e-9 ? std::clamp((at - a[3]) / span, 0.0, 1.0) : 0.0;
        const double px = a[0] + tx * t, py = a[1] + ty * t;
        // Right of the forward direction on screen axes (y down): (-ty, tx).
        const int side = int(d.getInt("side"));
        return {px - ty / len * r->half * side, py + tx / len * r->half * side};
    }
    void checkGatesAndDropoffs(const J &s) {
        for (auto &g : s["gates"].items())
            if (!nodes.count(int32_t(g.getInt("node")))) issue(g.getStr("id"), "Ворота должны стоять на узле дороги", "road");
        auto out = J::array();
        for (auto &d : s["dropoffs"].items()) {
            const S id = d.getStr("id");
            const Road *r = road(int32_t(d.getInt("edge")));
            if (!r || !r->drivable) {
                issue(id, "Высадка должна стоять на проезжей дороге", "road");
                continue;
            }
            auto room = rooms.find(d.getStr("room"));
            if (room == rooms.end() || Box(*room->second).level != 1 || !entranceOf(*room->second)) {
                issue(id, "Укажите помещение приёма с входом на первом этаже");
                continue;
            }
            if (!placed(*room->second)) {
                issue(id, "Разместите корпус помещения приёма на территории", "site");
                continue;
            }
            auto [bx, by] = bayPoint(d);
            auto [ex, ey] = entrancePoint(*room->second);
            const double walk = dist(bx, by, ex, ey);
            if (walk > prof.dropoffMax)
                issue(id, "Высадка далеко от входа: " + std::to_string(int(walk / 100)) + " м, предел проекта " +
                              std::to_string(prof.dropoffMax / 100) + " м");
            auto [in, outS] = dropoffDrive(d);
            if (in < 0) issue(id, "Нет въезда от ворот к высадке", "road");
            if (outS < 0) issue(id, "Нет выезда от высадки к воротам", "road");
            out.push(put(J::object(), "id", str(id), "x", n(std::llround(bx)), "y", n(std::llround(by)), "walkCm",
                         n(std::llround(walk)), "driveInS", n(in), "driveOutS", n(outS)));
        }
        summary.set("dropoffs", out);
        auto reach = drive(gateNodes(), false);
        for (auto &p : s["parking"].items()) {
            const auto node = int32_t(p.getInt("access"));
            auto it = nodes.find(node);
            if (it == nodes.end()) {
                issue(p.getStr("id"), "Въезд парковки должен быть узлом дороги", "road");
                continue;
            }
            const auto [nx, ny] = *world.tryGetConst<Junction>(it->second);
            const double gx = std::clamp(nx, double(p.getInt("x")), double(p.getInt("x") + p.getInt("w")));
            const double gy = std::clamp(ny, double(p.getInt("y")), double(p.getInt("y") + p.getInt("d")));
            if (dist(nx, ny, gx, gy) > 1500) issue(p.getStr("id"), "Въезд дальше 15 м от парковки");
            if (!reach.count(node)) issue(p.getStr("id"), "Нет въезда от ворот к парковке", "road");
        }
    }
    void checkConnections(const J &list) {
        std::map<S, std::vector<const J *>> landings;
        for (auto &[code, r] : rooms)
            if (r->has("passageId")) landings[r->getStr("passageId")].push_back(r);
        auto out = J::array();
        for (auto &c : list.items()) {
            const S id = c.getStr("id"), kind = c.getStr("kind");
            auto it = landings.find(id);
            if (it == landings.end() || it->second.size() != 2 || buildingOf(*it->second[0]) == buildingOf(*it->second[1])) {
                issue(id, "Укажите код перехода в помещениях двух корпусов");
                continue;
            }
            const J &a = *it->second[0], &b = *it->second[1];
            if (!placed(a) || !placed(b)) {
                issue(id, "Разместите оба корпуса на территории", "site");
                continue;
            }
            const int la = Box(a).level, lb = Box(b).level;
            if (kind == "path") {
                if (la != 1 || lb != 1 || !entranceOf(a) || !entranceOf(b))
                    issue(id, "Наружный путь соединяет помещения первого этажа со входом");
            } else if (kind == "corridor") {
                if (la != lb || la > 1) issue(id, "Галерея соединяет одинаковые этажи не выше первого");
            } else if (kind == "skybridge") {
                if (la != lb || la < 2) issue(id, "Надземный переход соединяет одинаковые этажи выше первого");
            } else if (la != 0 || lb != 0)
                issue(id, "Тоннель соединяет нижние этажи");
            auto pa = kind == "path" && entranceOf(a) ? entrancePoint(a) : centre(a);
            auto pb = kind == "path" && entranceOf(b) ? entrancePoint(b) : centre(b);
            std::vector<std::pair<double, double>> line{pa};
            for (auto &v : c["via"].items()) line.push_back({double(v.getInt("x")), double(v.getInt("y"))});
            line.push_back(pb);
            double length = 0;
            bool blocked = false;
            for (size_t i = 1; i < line.size(); ++i) {
                const auto [x0, y0] = line[i - 1];
                const auto [x1, y1] = line[i];
                const double l = dist(x0, y0, x1, y1);
                length += l;
                if (kind == "skybridge" || kind == "tunnel") continue;
                for (double t = 0; t <= l && !blocked; t += 50) {
                    const double x = x0 + (x1 - x0) * t / std::max(l, 1e-9), y = y0 + (y1 - y0) * t / std::max(l, 1e-9);
                    obstacles({}, [&](const Building &bd) {
                        if (blocked || bd.id == buildingOf(a) || bd.id == buildingOf(b)) return;
                        if (bd.covers(int64_t(x), int64_t(y))) {
                            blocked = true;
                            issue(id, "Переход проходит через корпус " + bd.name);
                        }
                    });
                    for (auto &[pad, r] : pads)
                        if (!blocked && r.inside(int64_t(x), int64_t(y))) {
                            blocked = true;
                            issue(id, "Переход в зоне безопасности вертолётной площадки " + pad);
                        }
                }
            }
            out.push(put(J::object(), "id", str(id), "kind", str(kind), "lengthCm", n(std::llround(length)), "from",
                         a["code"], "to", b["code"]));
        }
        summary.set("connections", out);
    }
};

// Weighted campus graph over room codes. Times use the project profiles.
struct Router {
    const J &plan;
    const Site &site;
    struct Edge {
        S to, kind, via;
        int seconds;
        int64_t cm = 0; // walked distance on the floor plan (lifts and stairs count 0)
        int64_t riseCm = 0; // separate vertical displacement
    };
    std::map<S, std::vector<Edge>> graph;
    // H05: an optional filter drops closed connectors and connectors reserved for another flow.
    using Allow = std::function<bool(const S &kind, const S &via, const S &from, const S &to)>;
    Router(const J &p, const Site &s, const J &links, bool trolley, Allow allow = {}) : plan(p), site(s) {
        const int speed = trolley ? s.prof.trolley : s.prof.walk;
        std::map<S, const J *> byCode;
        for (auto &o : s.layout.objects()) byCode.emplace(o.getStr("code"), &o);
        auto centre = [&](const S &code) {
            Box b(*byCode.at(code));
            return std::make_pair(b.x + b.w / 2.0, b.y + b.d / 2.0);
        };
        std::map<S, std::pair<int, S>> typed;
        for (auto &c : plan["site"]["connections"].items()) typed[c.getStr("id")] = {0, c.getStr("kind")};
        std::map<S,std::vector<floor_elevation::Anchor>> anchors;
        std::map<S, int64_t> lengths;
        for (auto &c : site.summary["connections"].items()) lengths[c.getStr("id")] = c.getInt("lengthCm");
        for (auto &e : links.items()) {
            const S a = e.getStr("from"), b = e.getStr("to");
            if (!byCode.count(a) || !byCode.count(b)) continue;
            int t = 0;
            int64_t cm = 0, riseCm = 0;
            S kind, via;
            if (e.has("door")) {
                kind = "door", via = e.getStr("door");
                auto [ax, ay] = centre(a);
                auto [bx, by] = centre(b);
                auto [dx, dy] = centre(via);
                const auto depth=e.getInt("portalDepthCm");
                const Box face(*byCode.at(via));
                // Portal endpoints are ordered lower -> upper by Floor.
                const double fx=dx+(face.d?depth:0),fy=dy+(face.w?depth:0);
                const double walked = dist(ax, ay, dx, dy) + depth + dist(fx, fy, bx, by);
                cm = std::llround(walked);
                t = seconds(walked, speed);
            } else if (e.getStr("kind") == "lift" || e.getStr("kind") == "stairs") {
                kind = e.getStr("kind"), via = e.getStr("connectorId");
                const Box start(*byCode.at(a)),end(*byCode.at(b));
                if(start.building!=end.building||start.level==end.level)continue;
                const bool stairs=kind=="stairs";
                if(!vertical_travel::allowed(stairs,e.has("ifcConnectorId"),trolley))continue;
                if(!anchors.count(start.building))anchors.emplace(start.building,floorAnchors(plan,start.building));
                const auto& marks=anchors.at(start.building);
                const auto estimate=vertical_travel::estimate(marks,start.level,end.level,s.prof.levelHeight,
                    stairs?s.prof.stairsPerLevel:s.prof.liftPerLevel,stairs?0:s.prof.liftWait);
                t=estimate.seconds;
                // Keep legacy route JSON unchanged when no explicit elevations.
                if(!marks.empty())riseCm=estimate.riseCm;
            } else if (e.getStr("kind") == "passage") {
                via = e.getStr("passageId");
                auto c = typed.find(via);
                kind = c == typed.end() ? "passage" : c->second.second;
                t = lengths.count(via) ? seconds(double(lengths[via]), speed) : 0;
                cm = lengths.count(via) ? lengths[via] : 0;
            } else
                continue;
            if (allow && !allow(kind, via, a, b)) continue;
            graph[a].push_back({b, kind, via, t, cm, riseCm});
            graph[b].push_back({a, kind, via, t, cm, riseCm});
        }
    }
    J route(const S &from, const S &to) const {
        std::map<S, int64_t> best;
        std::map<S, std::pair<S, const Edge *>> prev;
        using Q = std::pair<int64_t, S>;
        std::priority_queue<Q, std::vector<Q>, std::greater<Q>> q;
        best[from] = 0;
        q.push({0, from});
        while (!q.empty()) {
            auto [d, node] = q.top();
            q.pop();
            if (d > best[node]) continue;
            auto it = graph.find(node);
            if (it == graph.end()) continue;
            for (auto &e : it->second)
                if (!best.count(e.to) || d + e.seconds < best[e.to] ||
                    (d + e.seconds == best[e.to] && node < prev[e.to].first)) {
                    best[e.to] = d + e.seconds;
                    prev[e.to] = {node, &e};
                    q.push({d + e.seconds, e.to});
                }
        }
        if (!best.count(to)) return put(J::object(), "reachable", flag(false));
        auto steps = J::array();
        int64_t distance = 0, rise=0;
        std::vector<J> rev;
        for (S at = to; at != from; at = prev[at].first) {
            const Edge *e = prev[at].second;
            distance += e->cm;
            auto row=put(J::object(), "from", str(prev[at].first), "to", str(at), "kind", str(e->kind), "via",
                              str(e->via), "seconds", n(e->seconds));
            if(e->riseCm) {row.set("verticalRiseCm",n(e->riseCm));rise+=e->riseCm;}
            rev.push_back(std::move(row));
        }
        for (auto i = rev.rbegin(); i != rev.rend(); ++i) steps.push(*i);
        auto out=put(J::object(), "reachable", flag(true), "seconds", n(best[to]), "distanceCm", n(distance), "steps", steps);
        if(rise)out.set("verticalRiseCm",n(rise));
        return out;
    }
};
inline const J *findCode(const J &list, const S &code) {
    for (auto &o : list.items())
        if (o.getStr("code") == code) return &o;
    return nullptr;
}
// Arrival scenario: helicopter or ambulance to a room. Every duration comes
// from the project profiles and the validated site geometry.
inline J arrival(const Site &s, const J &links, const S &source, const S &code, const S &to, bool trolley) {
    const J &plan = s.plan;
    Router router(plan, s, links, trolley);
    const int speed = trolley ? s.prof.trolley : s.prof.walk;
    auto steps = J::array();
    S room;
    auto step = [&](const S &kind, int seconds, J extra = J::object()) {
        extra.set("step", str(kind));
        extra.set("seconds", n(seconds));
        steps.push(extra);
    };
    if (source == "helipad") {
        const J *h = findCode(plan["site"]["helipads"], code);
        check(h, "Unknown helipad");
        room = h->getStr("room");
        auto r = s.rooms.find(room);
        check(r != s.rooms.end(), "Unknown arrival room");
        step("landing", 0, put(J::object(), "helipad", str(code)));
        step("handover", s.prof.helipadHandover);
        double cm;
        if (h->getStr("placement") == "roof") {
            Box b(*r->second);
            cm = dist(double(h->getInt("x")), double(h->getInt("y")), b.x + b.w / 2.0, b.y + b.d / 2.0);
        } else {
            check(s.placed(*r->second) && s.entranceOf(*r->second), "Arrival room needs a placed ground entrance");
            auto [ex, ey] = s.entrancePoint(*r->second);
            cm = dist(double(h->getInt("x")), double(h->getInt("y")), ex, ey);
        }
        step("transfer", seconds(cm, speed), put(J::object(), "to", str(room), "distanceCm", n(std::llround(cm))));
    } else {
        check(source == "ambulance", "Unknown arrival source");
        const J *d = findCode(plan["site"]["dropoffs"], code);
        check(d && d->getStr("kind") == "ambulance", "Unknown ambulance drop-off");
        room = d->getStr("room");
        auto r = s.rooms.find(room);
        check(r != s.rooms.end() && s.placed(*r->second) && s.entranceOf(*r->second), "Arrival room needs a placed ground entrance");
        auto [in, out] = s.dropoffDrive(*d);
        check(in >= 0, "No drive from a gate to the drop-off");
        step("drive", in, put(J::object(), "dropoff", str(code)));
        step("handover", s.prof.ambulanceHandover);
        auto [bx, by] = s.bayPoint(*d);
        auto [ex, ey] = s.entrancePoint(*r->second);
        const double cm = dist(bx, by, ex, ey);
        step("transfer", seconds(cm, speed), put(J::object(), "to", str(room), "distanceCm", n(std::llround(cm))));
    }
    auto inside = router.route(room, to);
    check(inside.getBool("reachable"), "Destination is not reachable from the arrival room");
    step("route", int(inside.getInt("seconds")), put(J::object(), "steps", inside["steps"]));
    int total = 0;
    for (auto &x : steps.items()) total += int(x.getInt("seconds"));
    return put(J::object(), "source", str(source), "code", str(code), "to", str(to), "mode",
               str(trolley ? "trolley" : "walk"), "steps", steps, "seconds", n(total));
}
} // namespace site

inline void siteShape(const J &plan, const std::set<S> &buildings) { site::shapeSite(plan, buildings); }
inline std::unique_ptr<site::Site> siteIssues(Layout &layout, J &issues) {
    auto s = std::make_unique<site::Site>(layout);
    for (auto &e : s->issues.items()) issues.push(e);
    return s;
}
} // namespace ward
