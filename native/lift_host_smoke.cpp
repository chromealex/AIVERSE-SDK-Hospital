// Native host smoke, separate from the installed Studio plugin ABI.
// Uses the engine's one authoritative world/physics/graph owner.
#include "BimLiftAssets.h"
#include "engine/buildings/BuildingAgentNavigation.h"
#include "engine/core/FixedMath.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <type_traits>
using namespace hospital::native_bim;
#define CHECK(x) do{if(!(x))throw std::runtime_error(std::string("Native Hospital lift check failed: ")+#x);}while(false)

static std::string readBounded(const char* path,size_t limit){
    std::ifstream in(path,std::ios::binary);
    if(!in)throw std::runtime_error("Missing native fixture resource");
    std::string result;
    char buffer[65536];
    while(in.read(buffer,sizeof buffer)||in.gcount()){
        if(size_t(in.gcount())>limit-result.size())throw std::runtime_error("Fixture size budget");
        result.append(buffer,size_t(in.gcount()));
    }
    if(!in.eof()||in.bad())throw std::runtime_error("Fixture read failed");
    return result;
}
// The pinned engine requires a virtual GameModule. Typed registrations
// own the concrete host directly, so they need no module base.
struct StandaloneLiftHost {};
using LiftHostBase = std::conditional_t<std::is_abstract_v<GameModule>, GameModule, StandaloneLiftHost>;
class Host final : public LiftHostBase {
public:
    explicit Host(LiftAssets input):assets(std::move(input)){}
    std::string name()const {return "hospital-synthetic-lift-native";}
    // Synthetic equipment marker, not a medical clearance model.
    static world::Bounds bodyBounds(const Transform& t){
        const auto radius=Fixed::fromRatio(1,10),skin=Fixed::fromRatio(5,1000);
        return {{t.pos.x-radius,t.pos.y+skin,t.pos.z-radius},
                {t.pos.x+radius,t.pos.y+skin+Fixed::fromRatio(3,10),t.pos.z+radius}};
    }
    static Vec3 start(){return {Fixed::fromRatio(5,4),1_fx,Fixed::fromRatio(7,4)};}
    static Vec3 entry(){return {Fixed::fromRatio(5,4),1_fx,Fixed::fromRatio(3,4)};}
    static Vec3 exit(){return {Fixed::fromRatio(5,4),4_fx,Fixed::fromRatio(3,4)};}
    static Vec3 goal(){return {Fixed::fromRatio(5,4),4_fx,Fixed::fromRatio(7,4)};}
    Vec3 cabin()const{
        const auto& xz=assets.collision()["motion"]["platformXZMm"];
        return {start().x,start().y,Fixed::fromRatio(xz[1].integer()+xz[3].integer(),2000)};
    }
    void setup(Simulation& sim,const Json&,const Json&) {
        CHECK(namespaces.define("instances/buildings/hospital-synthetic",1)&&namespaces.seal());
        runtime=BuildingWorldRuntime::install(sim,spatial,namespaces,0x6b4d,
            BuildingWorldRuntime::commonOwnerPolicy());
        CHECK(runtime);
        BuildingWorldRuntime::Definition definition;
        definition.sceneId=1;definition.instanceKey="instances/buildings/hospital-synthetic";
        definition.authorize=[](Entity,const std::string&,bool){return false;};
        definition.reachable=[](Entity,const world::Bounds&){return false;};
        definition.canUnload=[](){return true;};
        definition.physicalPublication=[this](const std::map<uint32_t,world::Bounds>& shapes,
                      const std::set<uint32_t>&,std::string*){
            for(const auto& [id,box]:shapes){
                const auto it=spatial.colliders().find(id);
                if(it==spatial.colliders().end()||
                   it->second.bounds.min.x!=box.min.x||it->second.bounds.max.x!=box.max.x||
                   it->second.bounds.min.y!=box.min.y||it->second.bounds.max.y!=box.max.y||
                   it->second.bounds.min.z!=box.min.z||it->second.bounds.max.z!=box.max.z)return false;
            }
            published=shapes;return true;
        };
        // Actual walkable landing slabs beside the reviewed synthetic shaft.
        const world::Bounds lower{{Fixed::fromRatio(1,2),Fixed::fromRatio(4,5),0_fx},{2_fx,1_fx,2_fx}};
        const world::Bounds upper{{Fixed::fromRatio(1,2),Fixed::fromRatio(19,5),0_fx},{2_fx,4_fx,2_fx}};
        shell={lower,upper};
        std::string issue;
        if(!assets.defineScene(*runtime,std::move(definition),shell,
            [](uint32_t,uint32_t){return false;},&issue))
            throw std::runtime_error(issue);
        nav::Config cfg;cfg.width=12;cfg.depth=16;cfg.originX=-2_fx;cfg.originZ=-4_fx;
        cfg.cell=Fixed::fromRatio(1,2);cfg.tile=4;cfg.maxSpans=128;
        CHECK(runtime->configureAuthoredNavigation(1,navigation,cfg,shell));
        actor=sim.world().create();
        sim.world().add<Transform>(actor,Transform{start(),start(),{}});
        sim.world().add<Owner>(actor,Owner{1});
        CHECK(spatial.add({actorCollider,bodyBounds(sim.world().get<Transform>(actor))}));
        actorGeneration=spatial.colliderGeneration(actorCollider);
        auto admit=[this](Entity e,const Transform&,uint32_t feature,uint32_t){
            return e==actor&&feature==assets.feature();
        };
        auto stage=[this](const world::SpatialWorld& w,const std::map<uint64_t,uint32_t>& riders,
                          int64_t delta,std::vector<world::BoxUpdate>& updates){
            if(riders.empty())return true;
            if(riders.size()!=1||!riders.contains(actor.packed())||
               w.colliderGeneration(actorCollider)!=actorGeneration)return false;
            auto b=w.colliders().at(actorCollider).bounds;
            const auto dy=Fixed::fromRatio(delta,1000);b.min.y+=dy;b.max.y+=dy;
            updates.push_back({actorCollider,actorGeneration,b,authoredPassengerRigidGroup(actor)});
            return true;
        };
        auto committed=[this](const world::SpatialWorld& w,const std::vector<world::BoxUpdate>&){
            actorGeneration=w.colliderGeneration(actorCollider);
        };
        CHECK(runtime->configureAuthoredPassengers(1,
            [](Entity,const Transform& t)->std::optional<world::Bounds>{return bodyBounds(t);},
            admit,admit,stage,committed));
        BuildingAgentMotor motor;
        motor.stop=[](Simulation&,Entity){};
        motor.move=[this](Simulation& current,Entity e,Vec3 target,BuildingAgentMoveKind){
            if(e!=actor)return BuildingAgentMoveResult::Blocked;
            auto& t=current.world().get<Transform>(e);
            const auto delta=target-t.pos;
            const auto limit=Fixed::fromRatio(1,10);
            const bool reached=delta.length()<=limit;
            const auto next=reached?target:t.pos+fxNormalize(delta)*limit;
            Transform proposed=t;proposed.pos=next;
            const auto before=bodyBounds(t),after=bodyBounds(proposed);
            const world::Bounds swept{
                {fxMin(before.min.x,after.min.x),fxMin(before.min.y,after.min.y),fxMin(before.min.z,after.min.z)},
                {fxMax(before.max.x,after.max.x),fxMax(before.max.y,after.max.y),fxMax(before.max.z,after.max.z)}};
            for(auto id:spatial.query(swept)){
                if(id==actorCollider)continue;
                const auto& b=spatial.colliders().at(id).bounds;
                if(swept.min.x<b.max.x&&swept.max.x>b.min.x&&swept.min.y<b.max.y&&
                   swept.max.y>b.min.y&&swept.min.z<b.max.z&&swept.max.z>b.min.z)
                    return BuildingAgentMoveResult::Blocked;
            }
            if(!spatial.applyBoxBatch({{actorCollider,actorGeneration,after}}))
                return BuildingAgentMoveResult::Blocked;
            actorGeneration=spatial.colliderGeneration(actorCollider);
            t.prevPos=t.pos;t.pos=next;
            return reached?BuildingAgentMoveResult::Reached:BuildingAgentMoveResult::Moving;
        };
        BuildingAuthoredExitLease lease=[this](Simulation&,Entity e)
                ->std::optional<std::pair<uint32_t,uint64_t>>{
            if(e!=actor)return {};
            return std::pair{actorCollider,actorGeneration};
        };
        CHECK(installAuthoredBuildingAgentNavigation(sim,runtime,std::move(motor),std::move(lease)));
    }
    void applyCommand(Simulation&,const Command&) {}
    void hashState(Simulation& sim,Hasher& h) {
        if(sim.world().alive(actor))h.v3(sim.world().get<Transform>(actor).pos);
    }
    int result(Simulation&) {return 0;}
    bool serializeState(Simulation& sim,Archive& ar) {
        if(!sim.world().alive(actor))return false;
        auto& t=sim.world().get<Transform>(actor);ar(t.pos,t.prevPos,t.yaw);return ar.ok();
    }
    static Json point(Vec3 p){
        auto a=Json::array();a.push(Json::number(p.x));a.push(Json::number(p.y));a.push(Json::number(p.z));return a;
    }
    Json sample(const Simulation& sim)const{
        const auto frame=runtime->authoredLiftFrame(1);CHECK(frame);
        Json out=Json::object(),nodes=Json::array();
        out.set("tick",Json::number(int64_t(sim.tick())));
        const auto* body=sim.world().tryGetConst<Transform>(actor);
        const auto* intent=sim.world().tryGetConst<BuildingAuthoredAgentRoute>(actor);
        CHECK(body&&intent);
        out.set("actorM",point(body->pos));
        const auto& route=*intent;
        out.set("agentPhase",Json::number(int64_t(route.phase)));
        out.set("riding",Json::fromBool(runtime->authoredActorRiding(1,actor)));
        out.set("queuedTrips",Json::number(int64_t(runtime->authoredTripCount(1))));
        for(const auto& n:frame->nodes){
            Json row=Json::object();row.set("id",Json::string(n.id));
            row.set("translationM",point(n.translationFixed));nodes.push(std::move(row));
        }
        out.set("nodes",std::move(nodes));return out;
    }
    world::SpatialWorld spatial;
    scene::SceneCollisionNamespaces namespaces;
    std::shared_ptr<BuildingWorldRuntime> runtime;
    LiftAssets assets;
    nav::Mesh navigation;
    std::vector<world::Bounds> shell;
    Entity actor{};
    uint32_t actorCollider=41;
    uint64_t actorGeneration=0;
    std::map<uint32_t,world::Bounds> published;
};
int main(int argc,char** argv){
    try{
        CHECK(argc==4||(argc==5&&std::string_view(argv[4])=="--trace"));
        const bool trace=argc==5;
        const auto manifest=readBounded(argv[1],256u*1024u);
        const auto collision=readBounded(argv[2],16u*1024u*1024u);
        const auto glb=readBounded(argv[3],32u*1024u*1024u);
        std::string issue;
        CHECK(!LiftAssets::read(manifest,collision,glb+"X",17,&issue));
        auto assets=LiftAssets::read(manifest,collision,glb,17,&issue);
        if(!assets)throw std::runtime_error(issue);
        auto module=std::make_unique<Host>(std::move(*assets));
        auto* game=module.get();
        SimConfig cfg;cfg.tickRate=20;cfg.inputDelayTicks=1;
        Simulation sim(cfg,std::move(module));
        sim.setup(Json::object(),Json::parse(R"({"players":[{"name":"Operator"}]})"));
        auto& rt=*game->runtime;
        CHECK(rt.ready()&&!game->published.empty());
        const auto lower=rt.authoredLiftFrame(1);
        CHECK(lower);
        const auto findFloor=[](const BuildingLiftAuthoredFrame& f){
            const auto it=std::find_if(f.nodes.begin(),f.nodes.end(),[](const auto& n){return n.id=="c-floor";});
            if(it==f.nodes.end())throw std::runtime_error("Missing synthetic cabin floor");
            return it->translationFixed.y;
        };
        CHECK(rt.callAuthoredLift(1,1));
        for(int i=0;i<100;++i){
            const auto tick=sim.tick();sim.step();
            CHECK(sim.tick()==tick+1&&rt.ready());
        }
        const auto upper=rt.authoredLiftFrame(1);
        CHECK(upper&&findFloor(*upper)-findFloor(*lower)==3_fx);
        // The cabin starts upstairs; the ECS agent must call it down,
        // board physically, ride back upstairs, exit and walk to its goal.
        CHECK(assignAuthoredBuildingAgentGoal(sim.world(),rt,game->actor,1,0,1,
            Host::entry(),game->cabin(),Host::exit(),Host::goal()));
        Json samples=Json::array();bool rode=false,finished=false;
        for(int i=0;i<500;++i){
            const auto& route=sim.world().get<BuildingAuthoredAgentRoute>(game->actor);
            CHECK(route.phase!=BuildingAuthoredAgentPhase::Blocked);
            if(trace)samples.push(game->sample(sim));
            rode|=rt.authoredActorRiding(1,game->actor);
            if(route.phase==BuildingAuthoredAgentPhase::Arrived){finished=true;break;}
            const auto tick=sim.tick();sim.step();CHECK(sim.tick()==tick+1&&rt.ready());
        }
        CHECK(rode&&finished&&!rt.authoredActorRiding(1,game->actor)&&rt.authoredTripCount(1)==0);
        CHECK(buildingAgentAt(sim.world(),game->actor,Host::goal()));
        CHECK(clearAuthoredBuildingAgentGoal(sim.world(),rt,game->actor));
        CHECK(rt.retireActor(game->actor));
        CHECK(game->spatial.removeIfGeneration(game->actorCollider,game->actorGeneration));
        sim.world().destroy(game->actor);
        CHECK(rt.unload(1)&&game->published.empty()&&game->spatial.colliders().empty());
        CHECK(rt.shutdown());
        if(trace){
            Json report=Json::object(),floors=Json::array();
            report.set("format",Json::string("hospital-native-lift-trace"));
            report.set("schema",Json::number(int64_t(1)));report.set("synthetic",Json::fromBool(true));
            report.set("tickRate",Json::number(int64_t(20)));
            for(const auto& b:game->shell){
                Json row=Json::object();row.set("minM",Host::point(b.min));row.set("maxM",Host::point(b.max));floors.push(std::move(row));
            }
            report.set("shell",std::move(floors));report.set("frames",std::move(samples));
            std::cout<<"HOSPITAL_NATIVE_TRACE "<<report.dump(-1)<<"\n";
        }else std::cout<<"Hospital SDK native host smoke and scheduled NPC trip: PASS\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
