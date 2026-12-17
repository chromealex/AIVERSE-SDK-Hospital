// Run from the SDK root. This uses the engine's project reader and actual
// component pools. The plugin and Medical SDK are exercised by the Python suites.
#include "src/Work.h"
#include "src/Devices.h"
#include "apps/editor/core/ProjectFile.h"
#include "tools/migrate/ProjectMigrate.h"
#include <iostream>
#include <fstream>

using namespace ward;

static void project(const std::filesystem::path &scratch) {
    static_assert(editor::kProjectFormat == 5);
    editor::ProjectFile file;
    S error;
    check(editor::readProjectFile("examples/Foundation/Foundation.aiverse", file, &error), "Project reader failed");
    check(file.format == editor::kProjectFormat && file.engine == "5.0.0" && file.manifest == "game.json",
          "Unexpected project format");
    auto game = J::parseFile("examples/Foundation/" + file.manifest);
    check(game.getStr("name") == file.name, "Project and manifest disagree");
    const auto plan = migrate::migrateProject("examples/Foundation", true, "5.0.0");
    check(plan.errors.empty() && plan.changes.empty() && plan.fromFormat == 5 && plan.toFormat == 5,
          "Foundation still needs migration");

    // Exercise the real dry-run, migration and refusal paths on disposable data only.
    namespace fs = std::filesystem;
    const auto old = scratch / "legacy";
    check(fs::create_directory(old), "Use a fresh scratch directory");
    const auto marker = old / "Hospital.aiverse";
    std::ofstream(old / "game.json") << R"({"name":"Synthetic"})";
    std::ofstream(marker) << R"({"name":"Synthetic","format":1,"manifest":"game.json","custom":17})";
    auto preview = migrate::migrateProject(old, true, "5.0.0");
    check(preview.errors.empty() && !preview.changes.empty() && migrate::projectFormat(old) == 4,
          "Legacy dry-run mutated the project or failed");
    auto applied = migrate::migrateProject(old, false, "5.0.0");
    check(applied.applied && applied.errors.empty() && migrate::projectFormat(old) == 5 &&
          J::parseFile(marker.string()).getInt("custom") == 17, "Legacy migration failed");
    check(editor::readProjectFile(marker.string(), file, &error) && file.format == 5, "Cannot reopen migration");
    auto repeat = migrate::migrateProject(old, true, "5.0.0");
    check(repeat.errors.empty() && repeat.changes.empty(), "Migration is not idempotent");
    std::ofstream(marker) << R"({"name":"Future","format":6})";
    check(!editor::readProjectFile(marker.string(), file, &error) &&
          !migrate::migrateProject(old, true, "5.0.0").errors.empty(), "Unexpected future format acceptance");
}

static void campus() {
    const auto plan = J::parseFile("examples/campus.json");
    Layout layout(plan);
    site::Site scene(layout);
    auto &world = layout.world;
    check(world.has<Campus>(layout.root) && world.has<site::SiteReport>(layout.root), "Missing campus");
    check(layout.items.size() == plan["items"].size() && !layout.items.empty(), "Missing plan items");
    check(scene.buildings.size() >= 2 && !scene.roads.empty(), "Bad campus fixture");
    for (auto e : layout.items) {
        const auto &item = world.get<PlanItem>(e);
        const auto &level = world.get<Storey>(item.storey);
        const auto &building = world.get<site::Building>(level.building);
        check(world.get<BuildingKey>(level.building).campus == layout.root, "Wrong campus");
        check(building.id == buildingOf(item.fields) && level.level == Box(item.fields).level, "Wrong floor");
    }
    for (auto e : scene.roads) {
        const auto &road = world.get<site::Road>(e);
        check(scene.road(road.id) == &road, "Road lookup bypassed ECS");
        check(world.has<site::Junction>(scene.nodes.at(road.a)) && world.has<site::Junction>(scene.nodes.at(road.b)),
              "Missing road endpoint");
    }
    check(ward::medical == nullptr, "Unexpected provider");
    bool refused = false;
    try { Floor floor(plan, "synthetic"); }
    catch (const std::invalid_argument &e) { refused = S(e.what()).find("Medical SDK") != S::npos; }
    check(refused, "A missing provider must not produce an accepted route");
}

static void transactions() {
    auto input = work::empty();
    input.set("extension", str("preserve"));
    input.member("tasks").set("T9", put(J::object(), "id", str("T9"), "status", str("offered"),
                                       "offeredMs", n(0), "departmentId", str("D1")));
    input.member("tasks").set("T10", put(J::object(), "id", str("T10"), "status", str("done")));
    input.member("clients").set("A", J::object());
    input.member("shifts").set("SH1", put(J::object(), "status", str("closed")));
    World world;
    work::State w(world, input);
    check(w.snapshot().dump(-1) == input.dump(-1), "Work ordering or metadata changed");
    check(world.has<records::Row<work::Duty>>(w.shifts.entity("SH1")) &&
          world.has<records::Row<work::MobileClient>>(w.clients.entity("A")), "Missing work component");
    auto &task = world.get<records::Row<work::Task>>(w.tasks.entity("T9"));
    check(task.owner == w.root, "Wrong work owner");
    task.fields.set("title", str("from component"));
    check(w.snapshot()["tasks"]["T9"].getStr("title") == "from component", "Stale task mirror");
    auto &clock = world.get<work::Clock>(w.root);
    w.advance(300);
    work::timers(w);
    check(clock.nowMs == 300000 && w.data["notices"].size() == 1, "Escalation clock");
    auto saved = w.snapshot();
    World replay;
    work::State restored(replay, J::parse(saved.dump(-1)));
    work::timers(restored);
    check(restored.snapshot() == saved, "Escalation repeated on restore");

    auto stored = initialOccupancy();
    stored.set("extension", str("preserve"));
    stored.member("states").set("B1", str("free"));
    stored.member("states").set("B2", str("occupied"));
    Occupancy occupancy(world, stored);
    check(occupancy.snapshot().dump(-1) == stored.dump(-1), "Bed state order or extension changed");
    auto &bed = world.get<records::Row<BedStatus>>(occupancy.beds.entity("B1"));
    check(bed.owner == occupancy.root, "Wrong occupancy owner");
    bed.fields = str("closed");
    check(occupancy.status("B1") == "closed", "Stale occupancy mirror");
    const auto emptyPlan = J::parse(R"({"items":[]})");
    const auto before = occupancy.snapshot();
    bool refused = false;
    try { reconcileOccupancy(emptyPlan, emptyPlan, occupancy); }
    catch (const std::invalid_argument &) { refused = true; }
    check(refused && before == occupancy.snapshot(), "Removing an occupied bed partially mutated state");
    const auto handle = occupancy.beds.entity("B2");
    occupancy.set("B2", "free");
    check(reconcileOccupancy(emptyPlan, emptyPlan, occupancy) && !world.alive(handle) &&
          occupancy.beds.size() == 0 && occupancy.revision() == 1, "Bed reconciliation failed");
    check(w.clock.nowMs == 300000 && w.snapshot() == saved, "Bed reconciliation changed work");

    devices::State d(world, devices::empty());
    check(d.snapshot() == devices::empty(), "Empty device snapshot changed");
    d.devices.set("DEV1", put(J::object(), "identity", str("demo"), "status", str("active")));
    auto e = d.devices.entity("DEV1");
    world.get<records::Row<devices::Registered>>(e).fields.set("identity", str("demo2"));
    check(devices::activeByIdentity(d, "demo2") == "DEV1", "Stale device mirror");
    d.discovered.set("A", J::object());
    d.discovered.set("B", J::object());
    auto gone = d.discovered.entity("A");
    d.discovered.eraseFirst();
    d.discovered.set("C", J::object());
    check(!world.alive(gone) && d.discovered.has("B") && d.discovered.has("C"), "Discovery eviction");
    d.seen.lastIngestMs = 789;
    devices::State other(replay, d.snapshot());
    check(other.snapshot() == d.snapshot() && other.seen.lastIngestMs == 789, "Device restore");
    check(clock.nowMs == 300000 && restored.snapshot() == saved, "Device update advanced work");
}

int main(int argc, char **argv) {
    check(argc == 2, "Expected a temporary directory");
    project(argv[1]);
    campus();
    transactions();
    std::cout << "Hospital E9.1 project 5, site, ECS transactions and restore PASS\n";
}
