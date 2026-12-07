#pragma once
#include "ProcessScenario.h"

namespace ward::scenario_reports {
using process_scenario::J;
using process_scenario::n;
using process_scenario::keys;
using process_scenario::require;
using S=std::string;
#ifndef AIVERSE_HOSPITAL_MODEL_FINGERPRINT
#define AIVERSE_HOSPITAL_MODEL_FINGERPRINT "unversioned"
#endif
inline constexpr std::size_t maxReports=32, maxEntryBytes=1024*1024, maxArchiveBytes=8*1024*1024;
inline bool actionAllowed(const S& op) {
    return op=="process_scenario_compare" || op=="process_layout_compare" ||
           op=="process_optimize" || op=="process_layout_optimize";
}
inline bool validId(const S& id) {
    if(id.empty()||id.size()>64) return false;
    for(char c:id)
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='-'||c=='_')) return false;
    return true;
}
inline J empty() {
    auto out=J::object(); out.set("schema",n(1)); out.set("reports",J::array()); return out;
}
inline void admission(const J& args) {
    const auto op=args.getStr("action");
    if(op=="scenario_report_save") keys(args,{"action","role","source","reportId","request"});
    else if(op=="scenario_report_list") keys(args,{"action","role","source"});
    else if(op=="scenario_report_get"||op=="scenario_report_delete") keys(args,{"action","role","source","reportId"});
    else require(false,"Unknown report operation");
    require(args["role"].isString()&&(args.getStr("role")=="coordinator"||args.getStr("role")=="tester"),"Coordinator required");
    require(!args.has("source")||(args["source"].isString()&&args.getStr("source")=="demo"),"Only synthetic demo is enabled");
    if(op!="scenario_report_list") require(args["reportId"].isString()&&validId(args.getStr("reportId")),"Invalid report ID");
    if(op=="scenario_report_save") {
        require(args["request"].isObject()&&actionAllowed(args["request"].getStr("action")),"Unsupported report scenario");
        require(!args["request"].has("source")||(args["request"]["source"].isString()&&args["request"].getStr("source")=="demo"),"Only synthetic demo is enabled");
        require(args["request"].dump(-1).size()<=maxEntryBytes,"Report request too large");
    }
}
inline void validateArchive(const J& archive) {
    require(archive.getInt("schema")==1&&archive["reports"].isArray()&&archive["reports"].size()<=maxReports,"Invalid report archive");
}
inline const J* find(const J& archive,const S& id) {
    validateArchive(archive);
    for(const auto& row:archive["reports"].items()) if(row.getStr("id")==id) return &row;
    return nullptr;
}
inline J entry(const S& id,const J& request,const J& result,const S& savedAt) {
    require(validId(id)&&actionAllowed(request.getStr("action")),"Invalid report");
    require(result.getBool("synthetic")&&result.getInt("schema")==1&&result.getInt("writesToWorkingJournal",-1)==0,"Invalid scenario result");
    auto row=J::object(); row.set("id",J::string(id)); row.set("savedAt",J::string(savedAt));
    row.set("action",request["action"]); row.set("request",request); row.set("result",result);
    row.set("reportSchema",n(1)); row.set("synthetic",J::fromBool(true));
    row.set("modelFingerprint",J::string(AIVERSE_HOSPITAL_MODEL_FINGERPRINT));
    require(row.dump(-1).size()<=maxEntryBytes,"Report too large");
    return row;
}
inline void append(J& archive,J row) {
    validateArchive(archive);
    require(!find(archive,row.getStr("id")),"Report ID already exists");
    require(archive["reports"].size()<maxReports,"Report archive full; delete a report first");
    archive.member("reports").push(std::move(row));
    require(archive.dump(-1).size()<=maxArchiveBytes,"Report archive byte limit");
}
inline J list(const J& archive) {
    validateArchive(archive); auto rows=J::array();
    const auto& reports=archive["reports"].items();
    for(auto it=reports.rbegin();it!=reports.rend();++it) {
        auto row=J::object();
        for(auto key:{"id","savedAt","action","reportSchema","synthetic","modelFingerprint"}) row.set(key,(*it)[key]);
        const auto& result=(*it)["result"];
        for(auto key:{"publishedRevision","flowRevision","horizonMs","repeats","objective","feasible","combinations"})
            if(result.has(key)) row.set(key,result[key]);
        rows.push(std::move(row));
    }
    auto out=J::object();out.set("reports",std::move(rows));out.set("maxReports",n(maxReports));return out;
}
inline bool erase(J& archive,const S& id) {
    validateArchive(archive);
    auto& rows=archive.member("reports").itemsMut();
    const auto it=std::find_if(rows.begin(),rows.end(),[&](const auto& r){return r.getStr("id")==id;});
    if(it==rows.end()) return false;
    rows.erase(it); return true;
}
} // namespace ward::scenario_reports
