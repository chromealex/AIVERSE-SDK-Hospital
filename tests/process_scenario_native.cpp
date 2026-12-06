#include "src/ProcessScenario.h"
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
    args.member("scenario").set("patientName", J::string("not allowed"));
    CHECK(rejected(args));
    std::cout << "Hospital synthetic scenario JSON adapter PASS\n";
}
