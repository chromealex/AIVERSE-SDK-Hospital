#include "src/ProcessSpatialOptimization.h"
#include <iostream>
using J=aiverse::Json;
#define CHECK(x) do { if(!(x)) {std::cerr << "check failed at " << __LINE__ << '\n';return 1;} } while(false)
int main() {
    const auto plan=J::parse(R"({"items":[{"kind":"room","id":"A","code":"A"},{"kind":"room","id":"B","code":"B"},{"kind":"room","id":"C","code":"C"}]})");
    auto req=J::parse(R"({"action":"process_layout_optimize","role":"tester","publishedRevision":1,"flowRevision":4,"mode":"trolley","scenario":{"horizonMs":20000,"pools":[{"id":1,"capacity":1},{"id":2,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":200,"jitterMs":50},{"pool":2,"durationMs":500,"jitterMs":100}]},{"id":2,"arrivalMs":5000,"steps":[{"pool":1,"durationMs":200,"jitterMs":50},{"pool":2,"durationMs":500,"jitterMs":100}]}]},"choices":[{"pool":2,"options":[{"id":1,"capacity":1,"cost":0},{"id":2,"capacity":2,"cost":1}]}],"limits":{"budget":10,"fixedCost":0,"minCompleted":2,"maxMeanWaitMs":0,"maxGroupMeanWaitMs":0,"maxMeanElapsedMs":5000,"repeats":20,"top":5,"seed":7,"objective":"lowestElapsed"},"placements":[{"id":3,"cost":0,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"C"}]},{"id":2,"cost":0,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"B"}]},{"id":1,"cost":4,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"A"}]}]})");
    int calls=0;
    auto route=[&](const std::string& from,const std::string& to,bool trolley) {
        ++calls;
        if(from!="A" || !trolley) throw std::invalid_argument("Unexpected route");
        if(to=="C") return J::parse(R"({"reachable":false})");
        return J::parse(R"({"reachable":true,"seconds":2,"steps":[]})");
    };
    auto run=[&](const J& j){return ward::process_spatial_optimization::execute(j,plan,1,4,route);};
    const auto r=run(req);
    CHECK(calls==2 && r.getInt("combinations")==6 && r.getInt("evaluated")==4);
    CHECK(r.getInt("routeRejected")==2 && r.getInt("feasible")==4 && r.getInt("writesToWorkingJournal",-1)==0);
    const auto& ranked=r["ranked"];
    CHECK(ranked.size()==4 && ranked[std::size_t(0)].getInt("placementId")==1);
    CHECK(ranked[std::size_t(0)].getInt("cost")==4 && ranked[std::size_t(2)].getInt("cost")==0);
    CHECK(ranked[std::size_t(2)].getInt("meanElapsedMs")-ranked[std::size_t(0)].getInt("meanElapsedMs")==2000);
    CHECK(r["placements"][std::size_t(1)].getInt("meanPlannedTravelMs")==2000);
    CHECK(!r["placements"][std::size_t(2)].getBool("reachable",true));
    std::reverse(req.member("placements").itemsMut().begin(),req.member("placements").itemsMut().end());
    CHECK(run(req)==r);
    req.member("limits").set("objective",J::string("lowestCost"));
    CHECK(run(req)["ranked"][std::size_t(0)].getInt("placementId")==2);
    req.member("limits").set("maxMeanElapsedMs",J::number(std::int64_t(1000)));
    CHECK(run(req).getInt("infeasible")==2 && run(req).getInt("feasible")==2);
    auto rejected=[&](const J& j){try{(void)run(j);}catch(const std::invalid_argument&){return true;}return false;};
    auto bad=req;bad.set("flowRevision",J::number(std::int64_t(3)));CHECK(rejected(bad));
    bad=req;bad.set("role",J::string("observer"));CHECK(rejected(bad));
    bad=req;bad.member("placements").at(0).member("poolRooms").at(1).set("roomId",J::string("missing"));CHECK(rejected(bad));
    bad=req;bad.member("placements").at(1).set("id",J::number(std::int64_t(1)));CHECK(rejected(bad));
    // All placements blocked must still validate choice IDs and return explicit no solution.
    auto blocked=req;blocked.set("placements",J::parse(R"([{"id":3,"cost":0,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"C"}]}])"));
    CHECK(run(blocked).getInt("routeRejected")==2 && run(blocked)["ranked"].size()==0);
    blocked.member("choices").at(0).member("options").at(1).set("id",J::number(std::int64_t(1)));CHECK(rejected(blocked));
    std::cout << "Spatial optimizer: stable draws, elapsed, placement cost, route rejection, revision admission PASS\n";
}
