// Compile with the pinned engine include path and engine Json/Fixed sources.
#include "src/ProcessScenario.h"
// Reproduce the enclosing namespace helper from Plan.h, which previously
// made unqualified imports of process_scenario::n ambiguous.
namespace ward { inline aiverse::Json n(std::int64_t i) {return aiverse::Json::number(i);} }
#include "src/ProcessSpatialOptimization.h"
#include "src/ScenarioReports.h"
#include <iostream>
using J=aiverse::Json;
namespace R=ward::scenario_reports;
#define CHECK(x) do {if(!(x)){std::cerr<<"check failed at "<<__LINE__<<'\n';return 1;}}while(false)
int main(){
    const auto request=J::parse(R"({"action":"process_scenario_compare"})");
    const auto result=J::parse(R"({"schema":1,"synthetic":true,"writesToWorkingJournal":0,"horizonMs":20})");
    auto archive=R::empty();
    auto row=R::entry("a",request,result,"2026-01-01T00:00:00Z");
    R::append(archive,row);
    CHECK(*R::find(archive,"a")==row && !R::find(archive,"b"));
    CHECK(R::list(archive)["reports"][std::size_t(0)].getStr("id")=="a");
    CHECK(!R::list(archive)["reports"][std::size_t(0)].has("request"));
    auto rejected=[](auto f){try{f();}catch(const std::invalid_argument&){return true;}return false;};
    CHECK(rejected([&]{R::append(archive,row);}));
    CHECK(rejected([&]{R::admission(J::parse(R"({"action":"scenario_report_save","role":"tester","reportId":"x","request":{"action":"save"}})"));}));
    CHECK(rejected([&]{R::admission(J::parse(R"({"action":"scenario_report_list","role":"observer"})"));}));
    CHECK(rejected([&]{(void)R::entry("../x",request,result,"x");}));
    for(int i=1;i<32;++i)R::append(archive,R::entry("r-"+std::to_string(i),request,result,"x"));
    CHECK(rejected([&]{R::append(archive,R::entry("overflow",request,result,"x"));}));
    CHECK(R::erase(archive,"a")&&!R::erase(archive,"a"));
    CHECK(archive["reports"].size()==31);
    std::cout<<"H14b archive helpers and explicit namespace imports PASS\n";
}
