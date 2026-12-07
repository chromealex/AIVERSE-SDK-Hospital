// Native host smoke, separate from the installed Studio plugin ABI.
// Uses the engine's one authoritative world/physics/graph owner.
#include "BimLiftAssets.h"
#include <fstream>
#include <iostream>
#include <stdexcept>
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
class Host final:public GameModule{
public:
    explicit Host(LiftAssets input):assets(std::move(input)){}
    std::string name()const override{return "hospital-synthetic-lift-native";}
    void setup(Simulation& sim,const Json&,const Json&)override{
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
        // Isolated fixture shell marker, no real patient or facility data.
        std::string issue;
        if(!assets.defineScene(*runtime,std::move(definition),
            {{{30_fx,0_fx,30_fx},{34_fx,1_fx,34_fx}}},
            [](uint32_t,uint32_t){return false;},&issue))
            throw std::runtime_error(issue);
    }
    void applyCommand(Simulation&,const Command&)override{}
    void hashState(Simulation&,Hasher&)override{}
    int result(Simulation&)override{return 0;}
    bool serializeState(Simulation&,Archive& ar)override{return ar.ok();}
    world::SpatialWorld spatial;
    scene::SceneCollisionNamespaces namespaces;
    std::shared_ptr<BuildingWorldRuntime> runtime;
    LiftAssets assets;
    std::map<uint32_t,world::Bounds> published;
};
int main(int argc,char** argv){
    try{
        CHECK(argc==4);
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
        CHECK(rt.unload(1)&&game->published.empty()&&game->spatial.colliders().empty());
        CHECK(rt.shutdown());
        std::cout<<"Hospital SDK native host smoke: PASS\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
