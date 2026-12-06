#include "src/ProcessSpatialOptimization.h"
#include <iostream>
using J=aiverse::Json;
#define CHECK(x) do { if(!(x)) {std::cerr<<"check failed at "<<__LINE__<<'\n';return 1;} } while(false)
int main() {
    auto req=J::parse(R"({"action":"process_optimize","role":"tester","scenario":{"horizonMs":40,"pools":[{"id":1,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":8}]},{"id":2,"arrivalMs":10,"steps":[{"pool":1,"durationMs":8}]},{"id":3,"arrivalMs":20,"priority":100,"steps":[{"pool":1,"durationMs":8}]}]},"choices":[{"pool":1,"options":[{"id":1,"capacity":1,"cost":0},{"id":2,"capacity":3,"cost":1}]}],"limits":{"budget":1,"fixedCost":0,"minCompleted":3,"maxMeanWaitMs":0,"maxGroupMeanWaitMs":0,"repeats":3,"top":5,"seed":7,"objective":"lowestCost","holdout":{"repeats":20,"arrivalJitterMs":0,"peakPermille":4000}}})");
    const auto r=ward::process_optimization::execute(req);
    CHECK(r==ward::process_optimization::execute(req) && r.getInt("holdoutCandidates")==2);
    const auto& rows=r["ranked"];
    CHECK(rows[std::size_t(0)].getInt("cost")==0 && rows[std::size_t(1)].getInt("cost")==1);
    CHECK(rows[std::size_t(0)]["holdout"]["nominal"].getInt("passed")==20);
    CHECK(rows[std::size_t(0)]["holdout"]["peak"].getInt("passed")==0);
    CHECK(rows[std::size_t(1)]["holdout"]["peak"].getInt("passed")==20);
    auto without=req; without.member("limits").erase("holdout");
    auto original=ward::process_optimization::execute(without);
    CHECK(!original.has("holdoutCandidates"));
    for(std::size_t i=0;i<rows.size();++i) {
        auto row=rows[i];row.erase("holdout");CHECK(row==original["ranked"][i]);
    }
    auto reject=[](const J& j){try{(void)ward::process_optimization::execute(j);}catch(const std::invalid_argument&){return true;}return false;};
    auto bad=req;bad.member("limits").member("holdout").set("peakPermille",J::number(std::int64_t(999)));CHECK(reject(bad));
    bad=req;bad.member("limits").member("holdout").set("repeats",J::number(std::int64_t(0)));CHECK(reject(bad));
    bad=req;bad.member("limits").member("holdout").set("unknown",J::number(std::int64_t(1)));CHECK(reject(bad));
    // Linked mode must validate the expanded path, not silently use the abstract scenario.
    auto linked=J::parse(R"({"action":"process_layout_optimize","role":"tester","publishedRevision":1,"flowRevision":0,"scenario":{"horizonMs":10000,"pools":[{"id":1,"capacity":1},{"id":2,"capacity":1}],"jobs":[{"id":1,"arrivalMs":0,"steps":[{"pool":1,"durationMs":100},{"pool":2,"durationMs":100}]}]},"choices":[{"pool":2,"options":[{"id":1,"capacity":1,"cost":0}]}],"limits":{"budget":10,"fixedCost":0,"minCompleted":1,"maxMeanWaitMs":0,"maxGroupMeanWaitMs":0,"maxMeanElapsedMs":5000,"repeats":2,"top":5,"seed":7,"objective":"lowestElapsed","holdout":{"repeats":3,"arrivalJitterMs":0,"peakPermille":2000}},"placements":[{"id":1,"cost":0,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"B"}]},{"id":2,"cost":1,"poolRooms":[{"pool":1,"roomId":"A"},{"pool":2,"roomId":"A"}]}]})");
    const auto plan=J::parse(R"({"items":[{"kind":"room","id":"A","code":"A"},{"kind":"room","id":"B","code":"B"}]})");
    auto route=[](const std::string&,const std::string&,bool){return J::parse(R"({"reachable":true,"seconds":2,"steps":[]})");};
    const auto spatial=ward::process_spatial_optimization::execute(linked,plan,1,0,route);
    CHECK(spatial.getInt("holdoutCandidates")==2);
    const auto& ranked=spatial["ranked"];
    CHECK(ranked[std::size_t(0)].getInt("placementId")==2 && ranked[std::size_t(1)].getInt("placementId")==1);
    CHECK(ranked[std::size_t(0)]["holdout"]["peak"].getInt("meanElapsedMs")==200);
    CHECK(ranked[std::size_t(1)]["holdout"]["peak"].getInt("meanElapsedMs")==2200);
    std::cout<<"Hospital holdout preserves rank and spatial route delays PASS\n";
}
