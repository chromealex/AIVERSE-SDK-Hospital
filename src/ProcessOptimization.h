#pragma once
#include "ProcessScenario.h"
#include <aiverselib/process/ProcessValidation.h>
#include <optional>

namespace ward::process_optimization {
using process_scenario::J;
using process_scenario::n;
using process_scenario::keys;
using process_scenario::require;
using process_scenario::number;
using process_scenario::parse;
namespace P = process_scenario::P;
struct Request { P::Scenario base; std::vector<P::PoolChoices> choices; P::OptimizeLimits limits; J rawLimits; std::optional<P::HoldoutLimits> holdout; };
inline Request parseRequest(const J& args) {
    keys(args,{"action","role","source","scenario","choices","limits"});
    require(args.getStr("action")=="process_optimize", "Unknown optimizer operation");
    require(!args.has("role") || args["role"].isString(),"Invalid role");
    require(!args.has("source") || args["source"].isString(),"Invalid source");
    const auto role=args.getStr("role","coordinator");
    require(role=="coordinator" || role=="tester","Coordinator required");
    require(args.getStr("source","demo")=="demo","Only synthetic demo is enabled");
    auto base=parse(args["scenario"]);
    require(!base.jobs.empty(),"Optimizer requires jobs");
    const auto& l=args["limits"];
    keys(l,{"budget","fixedCost","minCompleted","maxMeanWaitMs","maxGroupMeanWaitMs","maxMeanElapsedMs","repeats","top","seed","objective","holdout"});
    P::OptimizeLimits limits;
    constexpr std::int64_t maxCost=1000000000000LL;
    limits.budget=number(l,"budget",0,maxCost);
    limits.fixedCost=number(l,"fixedCost",0,maxCost);
    limits.minCompleted=std::uint32_t(number(l,"minCompleted",0,base.jobs.size()));
    limits.maxMeanWait=number(l,"maxMeanWaitMs",0,P::maxTime);
    limits.maxGroupMeanWait=number(l,"maxGroupMeanWaitMs",0,P::maxTime);
    if (l.has("maxMeanElapsedMs")) limits.maxMeanElapsed=number(l,"maxMeanElapsedMs",0,P::maxTime);
    limits.repeats=std::uint32_t(number(l,"repeats",1,100));
    limits.top=std::uint32_t(number(l,"top",1,20));
    limits.seed=std::uint64_t(number(l,"seed",0,2147483647));
    const auto objective=l.getStr("objective");
    require(objective=="lowestCost" || objective=="lowestWait" || objective=="lowestElapsed","Invalid objective");
    limits.objective=objective=="lowestCost"?P::Objective::lowestCost:objective=="lowestWait"?P::Objective::lowestWait:P::Objective::lowestElapsed;
    std::vector<P::PoolChoices> choices;
    require(args["choices"].isArray() && args["choices"].size()<=8,"Expected up to eight choice pools");
    require(args["choices"].size()>0,"Expected choice pools");
    std::set<P::Id> known,seen;
    for (const auto& p:base.pools) known.insert(p.id);
    std::size_t combinations=1;
    for (const auto& dimension:args["choices"].items()) {
        keys(dimension,{"pool","options"});
        P::PoolChoices d{P::Id(number(dimension,"pool",1,2147483647)),{}};
        require(dimension["options"].isArray() && dimension["options"].size()<=32,"Expected up to 32 options");
        require(known.contains(d.pool) && seen.insert(d.pool).second && dimension["options"].size()>0,"Invalid optimizer dimension");
        require(combinations<=512/dimension["options"].size(),"Optimizer combination budget");
        combinations*=dimension["options"].size();
        std::set<P::Id> optionIds;
        for (const auto& option:dimension["options"].items()) {
            keys(option,{"id","capacity","calendar","cost"});
            // Reuse the scenario parser for replacement pools and calendars.
            J pool=J::object(); pool.set("id",n(d.pool)); pool.set("capacity",option["capacity"]);
            if (option.has("calendar")) pool.set("calendar",option["calendar"]);
            J pools=J::array(); pools.push(std::move(pool));
            J doc=J::object(); doc.set("horizonMs",n(base.horizon)); doc.set("pools",std::move(pools)); doc.set("jobs",J::array());
            auto parsed=parse(doc);
            const auto id=P::Id(number(option,"id",1,2147483647));
            require(optionIds.insert(id).second,"Duplicate optimizer option");
            d.options.push_back({id,std::move(parsed.pools.front()),number(option,"cost",0,maxCost)});
        }
        choices.push_back(std::move(d));
    }
    std::optional<P::HoldoutLimits> holdout;
    if (l.has("holdout")) {
        const auto& config=l["holdout"];
        keys(config,{"repeats","arrivalJitterMs","peakPermille"});
        holdout=P::HoldoutLimits{std::uint32_t(number(config,"repeats",1,100)),
                                 number(config,"arrivalJitterMs",0,P::maxTime),
                                 std::uint32_t(number(config,"peakPermille",1000,4000))};
        P::validateHoldout(base,limits,*holdout);
    }
    return {std::move(base),std::move(choices),limits,l,holdout};
}
inline J response(const Request& req,const P::Optimization& result) {
    const auto& base=req.base; const auto& choices=req.choices; const auto& l=req.rawLimits;
    const auto objective=l.getStr("objective");
    J out=J::object();
    out.set("schema",n(1)); out.set("synthetic",J::fromBool(true)); out.set("writesToWorkingJournal",n(0));
    out.set("objective",J::string(objective)); out.set("limits",l);
    out.set("population",n(base.jobs.size())); out.set("horizonMs",n(base.horizon));
    out.set("combinations",n(result.combinations)); out.set("evaluated",n(result.evaluated));
    out.set("overBudget",n(result.overBudget)); out.set("infeasible",n(result.infeasible)); out.set("feasible",n(result.feasible));
    J ranked=J::array();
    for (const auto& candidate:result.ranked) {
        J row=J::object();
        row.set("cost",n(candidate.cost)); row.set("completedAcrossRuns",n(candidate.completedAcrossRuns));
        row.set("worstCompleted",n(candidate.worstCompleted)); row.set("meanWaitMs",n(candidate.meanWait));
        row.set("worstMeanWaitMs",n(candidate.worstMeanWait)); row.set("worstGroupMeanWaitMs",n(candidate.worstGroupMeanWait));
        row.set("meanElapsedMs",n(candidate.meanElapsed)); row.set("worstMeanElapsedMs",n(candidate.worstMeanElapsed));
        J selection=J::array();
        for (const auto& [pool,id]:candidate.selection) {
            const auto& d=*std::find_if(choices.begin(),choices.end(),[&](const auto& x){return x.pool==pool;});
            const auto& option=*std::find_if(d.options.begin(),d.options.end(),[&](const auto& x){return x.id==id;});
            J selected=J::object(); selected.set("pool",n(pool)); selected.set("optionId",n(id));
            selected.set("capacity",n(option.pool.capacity)); selected.set("cost",n(option.cost));
            J calendar=J::array();
            for (const auto& change:option.pool.calendar) {
                J item=J::object(); item.set("atMs",n(change.at)); item.set("capacity",n(change.capacity)); calendar.push(std::move(item));
            }
            selected.set("calendar",std::move(calendar)); selection.push(std::move(selected));
        }
        row.set("selection",std::move(selection)); ranked.push(std::move(row));
    }
    out.set("ranked",std::move(ranked));
    return out;
}
inline J holdoutStats(const P::HoldoutStats& s) {
    J row=J::object();
    row.set("repeats",n(s.repeats)); row.set("passed",n(s.passed));
    row.set("completionFailures",n(s.completionFailures)); row.set("waitFailures",n(s.waitFailures));
    row.set("groupFailures",n(s.groupFailures)); row.set("elapsedFailures",n(s.elapsedFailures));
    row.set("worstCompleted",n(s.worstCompleted)); row.set("completedAcrossRuns",n(s.completedAcrossRuns));
    row.set("meanWaitMs",n(s.meanWait)); row.set("p95MeanWaitMs",n(s.p95MeanWait));
    row.set("meanElapsedMs",n(s.meanElapsed)); row.set("worstGroupMeanWaitMs",n(s.worstGroupMeanWait));
    return row;
}
template<class BaseForRank>
inline void attachHoldout(const Request& req,const P::Optimization& result,J& out,BaseForRank&& baseForRank) {
    if (!req.holdout) return;
    const auto& h=*req.holdout;
    std::vector<P::Scenario> candidates;
    std::size_t work=0;
    for (std::size_t i=0;i<result.ranked.size();++i) {
        auto selected=P::selectedScenario(baseForRank(i),req.choices,result.ranked[i]);
        P::validateHoldout(selected,req.limits,h);
        work+=P::validate(selected)+selected.jobs.size()+selected.pools.size();
        require(work<=1000000/h.repeats,"Aggregate holdout simulation budget");
        candidates.push_back(std::move(selected));
    }
    auto& rows=out.member("ranked").itemsMut();
    for (std::size_t i=0;i<candidates.size();++i) {
        const auto checked=P::validateCandidate(candidates[i],req.limits,h);
        J report=J::object(); report.set("nominal",holdoutStats(checked.nominal)); report.set("peak",holdoutStats(checked.peak));
        rows[i].set("holdout",std::move(report));
    }
    out.set("holdoutCandidates",n(candidates.size()));
}
inline J execute(const J& args) {
    const auto req=parseRequest(args);
    const auto result=P::optimize(req.base,req.choices,req.limits);
    auto out=response(req,result);
    attachHoldout(req,result,out,[&](std::size_t)->const P::Scenario& {return req.base;});
    return out;
}
} // namespace ward::process_optimization
