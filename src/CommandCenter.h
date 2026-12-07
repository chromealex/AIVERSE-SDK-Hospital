#pragma once
#include "Occupancy.h"
#include "History.h"
#include "Stock.h"
#include "Services.h"

namespace ward::command_center {
// Operational projection only: no identities, individual devices, commands or
// raw documents leave this function. All source documents share one DB snapshot.
struct Beds {
    int64_t total=0, free=0, occupied=0, closed=0, unknown=0;
    void add(const S& status) {
        ++total;
        if(status=="free") ++free;
        else if(status=="occupied") ++occupied;
        else if(status=="closed") ++closed;
        else ++unknown;
    }
    J view() const {
        auto row=put(J::object(),"total",n(total),"free",n(free),"occupied",n(occupied),
                     "closed",n(closed),"unknown",n(unknown),"capacity",n(total-closed));
        if(!unknown && total>closed) row.set("percentTenths",n((1000*occupied+(total-closed)/2)/(total-closed)));
        return row;
    }
};
struct Department {
    S name;
    Beds beds;
    int64_t staff=0,onDuty=0,episodes=0,openTasks=0,escalated=0;
    std::map<S,int64_t> openByKind;
    std::vector<int64_t> waits;
    int64_t unanswered=0;
};
inline J snapshot(const J& draft,int published,const J& occupancy,const J& reg,const J& workDoc,
                  const J& stockDoc,const J& flowDoc,const J& servicesDoc,const J& historyDoc,int windowMinutes) {
    const auto revision=draft.getInt("revision");
    check(revision>0,"Save the working layout first");
    check(windowMinutes>=1 && windowMinutes<=10080,"Invalid overview window");
    const auto now=workDoc.getInt("nowMs");
    check(now>=0 && now<INT64_MAX,"Invalid work clock");
    const auto from=std::max<int64_t>(0,now-int64_t(windowMinutes)*60000),to=now+1;
    const auto& plan=draft["plan"];
    std::map<S,Department> departments;
    for(const auto& d:plan["departments"].items()) {
        const auto id=d.getStr("id");
        if(!id.empty()) departments[id].name=d.getStr("name",id);
    }
    // Empty key is the explicit unassigned bucket, including references to
    // departments no longer present in the saved working plan.
    departments[""].name="Unassigned";
    auto department=[&](const S& id)->Department& {
        const auto it=departments.find(id);
        return it==departments.end()?departments.at(""):it->second;
    };
    const auto view=occupancyView(plan,int(revision),occupancy);
    std::map<S,S> roomDepartment;
    for(const auto& item:plan["items"].items())
        if(item.getStr("kind")=="room") roomDepartment[item.getStr("id")]=item.getStr("departmentId");
    for(const auto& [id,bed]:view["beds"].members()) {
        const auto r=roomDepartment.find(bed.getStr("roomId"));
        department(r==roomDepartment.end()?S{}:r->second).beds.add(bed.getStr("status","unknown"));
    }
    std::set<S> onDuty;
    for(const auto& [id,shift]:workDoc["shifts"].members())
        if(shift.getStr("status")!="closed")
            for(const auto& staff:shift["staff"].items()) onDuty.insert(staff.str());
    int64_t staff=0,duty=0,episodes=0,open=0,escalated=0;
    for(const auto& [id,person]:reg["staff"].members()) {
        if(person.getBool("revoked")) continue;
        auto& d=department(person.getStr("departmentId"));
        ++staff;++d.staff;
        if(onDuty.contains(id)) {++duty;++d.onDuty;}
    }
    for(const auto& [id,episode]:reg["episodes"].members())
        if(episode.getStr("status")=="active") {++episodes;++department(episode.getStr("departmentId")).episodes;}
    for(const auto& [id,task]:workDoc["tasks"].members()) {
        auto& d=department(task.getStr("departmentId"));
        if(task.has("offeredMs")&&task.getInt("offeredMs")>=from&&task.getInt("offeredMs")<to) {
            if(task.has("acceptedMs")) d.waits.push_back(task.getInt("acceptedMs")-task.getInt("offeredMs"));
            else ++d.unanswered;
        }
        if(!work::openStatus(task.getStr("status"))) continue;
        ++d.openByKind[task.getStr("kind")];
        ++open;++d.openTasks;
        if(task.has("escalatedMs")) {++escalated;++d.escalated;}
    }
    auto rows=J::array();
    for(auto& [id,d]:departments) {
        if(id.empty() && !d.beds.total && !d.staff && !d.episodes && !d.openTasks && d.waits.empty() && !d.unanswered) continue;
        auto byKind=J::object();for(const auto& [kind,count]:d.openByKind) byKind.set(kind,n(count));
        std::sort(d.waits.begin(),d.waits.end());
        auto response=put(J::object(),"offers",n(int64_t(d.waits.size())+d.unanswered),"answered",n(int64_t(d.waits.size())),"unanswered",n(d.unanswered));
        if(!d.waits.empty()) {const auto k=d.waits.size()/2;response.set("medianMs",n(d.waits.size()%2?d.waits[k]:(d.waits[k-1]+d.waits[k])/2));}
        rows.push(put(J::object(),"id",str(id),"name",str(d.name),"beds",d.beds.view(),
                      "staff",n(d.staff),"onDuty",n(d.onDuty),"activeEpisodes",n(d.episodes),
                      "openTasks",n(d.openTasks),"escalatedOpenTasks",n(d.escalated),"openTasksByKind",byKind,"response",response));
    }
    int64_t waiting=0,low=0,requests=0,reserved=0,issued=0;
    auto queues=J::array();
    const auto board=stock::board(stockDoc);
    for(const auto& point:board["points"].items()) {
        const auto count=point.getInt("waiting");
        waiting+=count;
        queues.push(put(J::object(),"point",point["point"],"waiting",n(count)));
    }
    for(const auto& [id,item]:stockDoc["items"].members())
        if(item.getInt("qty")<item.getInt("min")) ++low;
    for(const auto& [id,request]:stockDoc["requests"].members())
        if(request.getStr("status")=="open") ++requests;
    for(const auto& [id,r]:flowDoc["reservations"].members()) {
        if(r.getStr("status")=="reserved") ++reserved;
        if(r.getStr("status")=="issued") ++issued;
    }
    const auto costs=services::financeSummary(servicesDoc,workDoc,from,to);
    int64_t unrated=0;
    for(const auto& [kind,count]:costs["tasksWithoutRate"].members()) unrated+=count.integer();
    // H06 snapshots do not carry layout revision; show aggregate recorded counts
    // only, never attach them to current departments or infer intermediate values.
    std::map<int64_t,const J*> points;
    for(const auto& point:historyDoc["snapshots"].items()) {
        const auto at=point.getInt("atMs",-1);
        if(at>=from && at<=now) points[at]=&point;
    }
    while(points.size()>48) points.erase(points.begin());
    auto trend=J::array();
    for(const auto& [at,point]:points) {
        Beds b;
        for(const auto& [id,value]:(*point)["beds"].members()) b.add(value.str());
        trend.push(put(J::object(),"atMs",n(at),"beds",b.view()));
    }
    auto revisions=put(J::object(),"draft",n(revision),"published",n(published),
                       "occupancy",n(occupancy.getInt("revision")),"registry",n(reg.getInt("revision")),
                       "work",n(workDoc.getInt("revision")),"stock",n(stockDoc.getInt("revision")),
                       "flow",n(flowDoc.getInt("revision")),"services",n(servicesDoc.getInt("revision")));
    return put(J::object(),"schema",n(1),"synthetic",flag(true),"nowMs",n(now),"fromMs",n(from),"toMsExclusive",n(to),
               "revisions",revisions,"beds",view["summary"],"departments",rows,
               "staff",n(staff),"onDuty",n(duty),"activeEpisodes",n(episodes),"openTasks",n(open),
               "escalatedOpenTasks",n(escalated),"waiting",n(waiting),"queues",queues,
               "lowStockItems",n(low),"openStockRequests",n(requests),
               "closedConnectors",n(int64_t(flowDoc["closures"].size())),"reservedItems",n(reserved),"issuedItems",n(issued),
               "overdueEquipment",n(int64_t(services::overdue(servicesDoc,now).size())),
               "response",history::metrics(workDoc,from,to),
               "finance",put(J::object(),"knownCents",costs["knownCents"],"tasksCents",costs["tasksCents"],
                             "repairsCents",costs["repairsCents"],"tasksWithoutRate",n(unrated)),
               "trend",trend);
}
} // namespace ward::command_center
