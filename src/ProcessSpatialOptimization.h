#pragma once
#include "ProcessLayout.h"
#include "ProcessOptimization.h"

namespace ward::process_spatial_optimization {
using process_scenario::J;
using process_scenario::n;
using process_scenario::keys;
using process_scenario::require;
using process_scenario::number;
using process_scenario::parse;
namespace P = process_scenario::P;
using S=std::string;
// A placement changes only the mapping of primary service pools to rooms.
// Route delays are derived by the existing layout adapter; no second router.
template<class Route>
inline J execute(const J& args,const J& plan,std::int64_t published,std::int64_t flowRevision,Route&& route) {
    process_layout::admission(args);
    require(args.getStr("action")=="process_layout_optimize","Unknown spatial optimizer operation");
    require(number(args,"publishedRevision",1,10000000)==published,"Published layout changed. Refresh.");
    require(number(args,"flowRevision",0,2147483647)==flowRevision,"Flow rules changed. Refresh.");
    const auto mode=args.getStr("mode","walk");
    require(!args.has("mode") || args["mode"].isString(),"Invalid mode");
    require(mode=="walk" || mode=="trolley","Invalid mode");
    J plain=J::object(); plain.set("action",J::string("process_optimize"));
    for (auto key:{"role","source","scenario","choices","limits"}) if (args.has(key)) plain.set(key,args[key]);
    const auto req=process_optimization::parseRequest(plain);
    require(args["placements"].isArray() && args["placements"].size()>0 && args["placements"].size()<=8,"Expected 1..8 placements");
    std::map<P::Id,const J*> placements;
    for (const auto& placement:args["placements"].items()) {
        keys(placement,{"id","poolRooms","cost"});
        const auto id=P::Id(number(placement,"id",1,2147483647));
        require(placements.emplace(id,&placement).second,"Duplicate placement ID");
        require(number(placement,"cost",0,1000000000000LL)<=1000000000000LL-req.limits.fixedCost,"Placement cost exceeds limit");
    }
    std::size_t combinations=1, optionWork=0;
    for (const auto& d:req.choices) {
        combinations*=d.options.size();
        std::size_t maxCalendar=0;
        for (const auto& o:d.options) maxCalendar=std::max(maxCalendar,o.pool.calendar.size());
        optionWork+=maxCalendar;
    }
    require(combinations<=512/placements.size(),"Spatial optimizer combination budget");
    std::map<std::pair<S,S>,J> routeCache;
    auto cached=[&](const S& from,const S& to,bool trolley) -> J {
        auto key=std::make_pair(from,to);
        if (const auto i=routeCache.find(key);i!=routeCache.end()) return i->second;
        require(routeCache.size()<64,"Too many spatial route legs");
        auto result=route(from,to,trolley);
        routeCache.emplace(key,result); return result;
    };
    struct Prepared { P::Id id; P::Scenario scenario; P::OptimizeLimits limits; };
    std::vector<Prepared> ready;
    J placementRows=J::array();
    std::size_t routeRejected=0,work=0;
    // Resolve every explicit placement before running simulations. A closed
    // route rejects that placement only; invalid inputs still fail the request.
    for (const auto& [id,placement]:placements) {
        const auto cost=number(*placement,"cost",0,1000000000000LL);
        J row=J::object(); row.set("id",n(id)); row.set("cost",n(cost)); row.set("poolRooms",(*placement)["poolRooms"]);
        J pair=J::object(); pair.set("action",J::string("process_layout_compare"));
        pair.set("role",J::string(args.getStr("role","coordinator")));
        pair.set("publishedRevision",n(published)); pair.set("flowRevision",n(flowRevision));
        pair.set("mode",J::string(mode)); pair.set("repeats",n(1)); pair.set("poolRooms",(*placement)["poolRooms"]);
        pair.set("baselineScenario",args["scenario"]); pair.set("variantScenario",args["scenario"]);
        try {
            auto prepared=process_layout::prepareComparison(pair,plan,published,flowRevision,cached);
            auto scenario=parse(prepared.request["baselineScenario"]);
            const auto units=P::validate(scenario)+scenario.jobs.size()+scenario.pools.size()+optionWork;
            work+=units;
            require(work<=2000000/combinations/req.limits.repeats,"Spatial optimizer simulation budget");
            P::Time planned=0;
            for (const auto& job:scenario.jobs) for (const auto& step:job.steps)
                if (step.pool==process_layout::travelPool) planned+=step.duration;
            row.set("reachable",J::fromBool(true)); row.set("travelLegs",prepared.metadata["travelLegs"]);
            row.set("meanPlannedTravelMs",n((planned+P::Time(scenario.jobs.size())-1)/P::Time(scenario.jobs.size())));
            auto limits=req.limits; limits.fixedCost+=cost;
            ready.push_back({id,std::move(scenario),limits});
        } catch (const process_layout::RouteUnavailable& e) {
            row.set("reachable",J::fromBool(false)); row.set("reason",J::string(e.what()));
            routeRejected+=combinations;
        }
        placementRows.push(std::move(row));
    }
    P::Optimization total; total.combinations=combinations*placements.size();
    struct Ranked { P::Id placement; P::RankedOption option; };
    std::vector<Ranked> ranked;
    for (const auto& p:ready) {
        auto result=P::optimize(p.scenario,req.choices,p.limits);
        total.evaluated+=result.evaluated; total.overBudget+=result.overBudget;
        total.infeasible+=result.infeasible; total.feasible+=result.feasible;
        for (auto& option:result.ranked) ranked.push_back({p.id,std::move(option)});
    }
    std::sort(ranked.begin(),ranked.end(),[&](const auto& a,const auto& b){
        if (P::rankLess(a.option,b.option,req.limits.objective)) return true;
        if (P::rankLess(b.option,a.option,req.limits.objective)) return false;
        return a.placement<b.placement;
    });
    if (ranked.size()>req.limits.top) ranked.resize(req.limits.top);
    for (const auto& r:ranked) total.ranked.push_back(r.option);
    auto out=process_optimization::response(req,total);
    auto& rows=out.member("ranked").itemsMut();
    for (std::size_t i=0;i<rows.size();++i) rows[i].set("placementId",n(ranked[i].placement));
    process_optimization::attachHoldout(req,total,out,[&](std::size_t i)->const P::Scenario& {
        return std::find_if(ready.begin(),ready.end(),[&](const auto& p){return p.id==ranked[i].placement;})->scenario;
    });
    out.set("routeRejected",n(routeRejected)); out.set("placements",std::move(placementRows));
    out.set("publishedRevision",n(published)); out.set("flowRevision",n(flowRevision)); out.set("mode",J::string(mode));
    return out;
}
} // namespace ward::process_spatial_optimization
