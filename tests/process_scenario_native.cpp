#include "src/ProcessScenario.h"
#include "src/ProcessLayout.h"
#include <iostream>

using ward::process_scenario::execute;
using J = aiverse::Json;
#define CHECK(x) do { if (!(x)) { std::cerr << "check failed at " << __LINE__ << '\n'; return 1; } } while (false)

int main() {
    const auto scenario = J::parse(R"({"horizonMs":20,"pools":[{"id":1,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]},{"id":2,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]},{"id":3,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]}]})");
    auto args = J::parse(R"({"action":"process_scenario_run","role":"coordinator"})");
    args.set("scenario", scenario);
    const auto r = execute(args);
    CHECK(r.getBool("synthetic") && r.getInt("writesToWorkingJournal", -1) == 0);
    CHECK(r["result"].getInt("completed", -1) == 3 && r["result"].getInt("meanObservedWaitMs", -1) == 5);
    CHECK(r["result"]["pools"][std::size_t(0)].getInt("busyMs", -1) == 15);
    CHECK(r["result"]["pools"][std::size_t(0)].getInt("utilizationPermille", -1) == 750);
    auto v = scenario;
    v.member("pools").at(0).set("capacity", J::number(std::int64_t(3)));
    auto pair = J::parse(R"({"action":"process_scenario_compare","role":"coordinator","seed":7,"repeats":10})");
    pair.set("baselineScenario", scenario);
    pair.set("variantScenario", v);
    const auto c = execute(pair);
    CHECK(c == execute(pair));
    CHECK(c.getInt("meanWaitDeltaMs") == -5 && c.getInt("p05WaitDeltaMs") == -5 && c.getInt("p95WaitDeltaMs") == -5);
    CHECK(c["sampleVariant"].getInt("completed", -1) == 3 && c["sampleVariant"].getInt("meanObservedWaitMs", -1) == 0);
    CHECK(c["runs"].size() == 10 && c["runs"][std::size_t(0)]["seed"].isString());
    const auto multi = J::parse(R"({"action":"process_scenario_run","role":"tester","scenario":{"horizonMs":40,"pools":[{"id":1,"capacity":1},{"id":2,"capacity":1},{"id":3,"capacity":1},{"id":4,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"retainedPools":[4],"steps":[{"pool":1,"durationMs":2},{"pool":2,"durationMs":4,"additionalPools":[3]},{"pool":1,"durationMs":3}]},{"id":2,"arrivalMs":1,"retainedPools":[4],"steps":[{"pool":1,"durationMs":2},{"pool":2,"durationMs":4,"additionalPools":[3]},{"pool":1,"durationMs":3}]},{"id":3,"arrivalMs":0,"steps":[{"pool":2,"durationMs":10}]}]}})");
    const auto held = execute(multi)["result"];
    CHECK(held.getInt("completed") == 3 && held.getInt("meanObservedWaitMs") == 8);
    CHECK(held["pools"][std::size_t(3)].getInt("busyMs") == 26);
    CHECK(held["pools"][std::size_t(3)].getInt("occupiedAtEnd",-1) == 0);
    auto clipped = multi;
    clipped.member("scenario").set("horizonMs",J::number(std::int64_t(5)));
    const auto censored = execute(clipped)["result"];
    CHECK(censored["pools"][std::size_t(3)].getInt("busyMs") == 5);
    CHECK(censored["pools"][std::size_t(3)].getInt("occupiedAtEnd") == 1);
    auto rejected = [](const J& input) {
        try { (void)execute(input); } catch (const std::invalid_argument&) { return true; }
        return false;
    };
    pair.set("role", J::string("nurse"));
    CHECK(rejected(pair));
    pair.set("role", J::string("tester"));
    pair.set("source", J::string("pilot"));
    CHECK(rejected(pair));
    CHECK(rejected(J::parse(R"({"action":"process_scenario_run","role":"tester","role":"coordinator"})")));
    auto invalid = multi;
    invalid.member("scenario").member("jobs").at(0).set("retainedPools",J::parse("[4,4]"));
    CHECK(rejected(invalid));
    invalid = multi;
    invalid.member("scenario").member("jobs").at(0).member("steps").at(0).set("additionalPools",J::parse("[4]"));
    CHECK(rejected(invalid));
    invalid = multi;
    invalid.member("scenario").member("jobs").at(0).set("retainedPools",J::parse("[4.0]"));
    CHECK(rejected(invalid));
    args.member("scenario").set("patientName", J::string("not allowed"));
    CHECK(rejected(args));
    // A linked pathway maps only primary service pools. Retained and auxiliary
    // resources stay held/acquired correctly during inserted travel steps.
    const auto plan = J::parse(R"({"items":[{"kind":"room","id":"W","code":"WARD"},{"kind":"room","id":"O","code":"OR"}]})");
    const auto routeScenario = J::parse(R"({"horizonMs":10000,"pools":[{"id":1,"capacity":1},{"id":2,"capacity":1},{"id":3,"capacity":1},{"id":4,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"retainedPools":[4],"steps":[{"pool":1,"durationMs":100},{"pool":2,"durationMs":200,"additionalPools":[3]},{"pool":1,"durationMs":300}]}]})");
    auto linked = J::parse(R"({"action":"process_layout_compare","role":"tester","publishedRevision":1,"flowRevision":0,"repeats":2,"poolRooms":[{"pool":1,"roomId":"W"},{"pool":2,"roomId":"O"}],"mode":"trolley"})");
    linked.set("baselineScenario",routeScenario);
    linked.set("variantScenario",routeScenario);
    int routed = 0;
    auto route = [&](const std::string&,const std::string&,bool trolley) {
        ++routed;
        if (!trolley) throw std::invalid_argument("Wrong mode");
        return J::parse(R"({"reachable":true,"seconds":1,"steps":[]})");
    };
    const auto mapped = ward::process_layout::compare(linked,plan,1,0,route);
    CHECK(routed == 2 && mapped["travelLegs"].size() == 2);
    CHECK(mapped["sampleBaseline"].getInt("completed") == 1);
    CHECK(mapped["sampleBaseline"]["pools"][std::size_t(3)].getInt("busyMs") == 2600);
    CHECK(mapped["sampleBaseline"]["pools"][std::size_t(2)].getInt("busyMs") == 200);
    CHECK(mapped["sampleBaseline"]["pools"][std::size_t(4)].getInt("busyMs") == 2000);
    CHECK(mapped.getInt("meanWaitDeltaMs") == 0);
    linked.member("variantScenario").member("jobs").at(0).member("steps").at(1).set("additionalPools",J::array());
    bool mismatch = false;
    try { (void)ward::process_layout::compare(linked,plan,1,0,route); }
    catch (const std::invalid_argument&) { mismatch = true; }
    CHECK(mismatch);
    const auto schedule = J::parse(R"({"action":"process_scenario_run","role":"tester","scenario":{"horizonMs":20,"pools":[{"id":1,"capacity":1,"calendar":[{"atMs":0,"capacity":0},{"atMs":5,"capacity":1},{"atMs":8,"capacity":0},{"atMs":12,"capacity":1}]}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]},{"id":2,"arrivalMs":1,"steps":[{"pool":1,"durationMs":2}]},{"id":3,"arrivalMs":6,"priority":100,"steps":[{"pool":1,"durationMs":2}]}]}})");
    const auto calendar = execute(schedule)["result"];
    const auto& metric = calendar["pools"][std::size_t(0)];
    CHECK(metric.getInt("busyMs") == 9 && metric.getInt("availableSlotMs") == 11);
    CHECK(metric.getInt("overCapacitySlotMs") == 2 && metric.getInt("scheduledUtilizationPermille") == 636);
    CHECK(metric.getInt("availableAtEnd") == 1 && calendar.getInt("completed") == 3);
    const auto& groups = calendar["priorityGroups"];
    CHECK(groups.size() == 2 && groups[std::size_t(1)].getInt("priority") == 100);
    CHECK(groups[std::size_t(1)].getInt("meanObservedWaitMs") == 6);
    auto malformed = schedule;
    malformed.member("scenario").member("pools").at(0).set("calendar",J::parse("[{\"atMs\":0,\"capacity\":2}]"));
    CHECK(rejected(malformed));
    malformed = schedule;
    malformed.member("scenario").member("jobs").at(0).set("priority",J::number(std::int64_t(101)));
    CHECK(rejected(malformed));
    std::cout << "Hospital synthetic scenario JSON adapter, linked bundle and calendar PASS\n";
}
