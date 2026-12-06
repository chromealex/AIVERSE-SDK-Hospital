#include "src/ProcessOptimization.h"
#include <iostream>
using J=aiverse::Json;
using ward::process_optimization::execute;
#define CHECK(x) do { if(!(x)) {std::cerr << "check failed at " << __LINE__ << '\n';return 1;} } while(false)
int main() {
    auto req=J::parse(R"({"action":"process_optimize","role":"tester","scenario":{"horizonMs":20,"pools":[{"id":1,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]},{"id":2,"arrivalMs":0,"steps":[{"pool":1,"durationMs":5}]}]},"choices":[{"pool":1,"options":[{"id":1,"capacity":1,"cost":10},{"id":2,"capacity":2,"cost":20},{"id":3,"capacity":1,"calendar":[{"atMs":0,"capacity":0}],"cost":0}]}],"limits":{"budget":20,"fixedCost":0,"minCompleted":2,"maxMeanWaitMs":0,"maxGroupMeanWaitMs":0,"repeats":3,"top":5,"seed":7,"objective":"lowestCost"}})");
    const auto r=execute(req);
    CHECK(r==execute(req) && r.getInt("combinations")==3 && r.getInt("evaluated")==3 && r.getInt("feasible")==1);
    CHECK(r.getInt("infeasible")==2 && r.getInt("writesToWorkingJournal",-1)==0);
    const auto& top=r["ranked"][std::size_t(0)];
    CHECK(top.getInt("cost")==20 && top.getInt("worstCompleted")==2 && top.getInt("completedAcrossRuns")==6);
    CHECK(top["selection"][std::size_t(0)].getInt("capacity")==2);
    req.member("limits").set("budget",J::number(std::int64_t(5)));
    CHECK(execute(req)["ranked"].size()==0 && execute(req).getInt("overBudget")==2);
    auto reject=[](const J& j){try{(void)execute(j);}catch(const std::invalid_argument&){return true;}return false;};
    auto bad=req; bad.set("role",J::string("observer")); CHECK(reject(bad));
    bad=req; bad.set("source",J::string("pilot")); CHECK(reject(bad));
    bad=req; bad.member("choices").at(0).member("options").at(0).set("cost",J::numberText("1.5")); CHECK(reject(bad));
    bad=req; bad.member("choices").at(0).member("options").at(0).set("calendar",J::parse(R"([{"atMs":20,"capacity":0}])")); CHECK(reject(bad));
    std::cout << "Hospital optimizer JSON adapter PASS\n";
}
