#pragma once
// Experimental SDK adapter for an existing authoritative AIVERSE host.
// Not a Studio C ABI entry point; no second Simulation or physics owner.
#include "engine/buildings/BuildingWorldRuntime.h"
#include "engine/pack/Sha256.h"
#include <optional>
#include <set>
#include <string>
#include <string_view>

namespace hospital::native_bim {
using namespace aiverse;
using namespace aiverse::building;

class LiftAssets {
public:
    // The host supplies exact bytes from its verified asset intake.
    // Recheck identity, content hashes and engine model compatibility here;
    // a manifest digest is not a publisher signature.
    static std::optional<LiftAssets> read(const std::string& manifestBytes,
        const std::string& collisionBytes,const std::string& glb,uint32_t feature,
        std::string* error=nullptr){
        auto fail=[&](const std::string& why)->std::optional<LiftAssets>{
            if(error)*error=why;return {};
        };
        if(manifestBytes.empty()||manifestBytes.size()>256u*1024u||
           collisionBytes.empty()||collisionBytes.size()>16u*1024u*1024u||
           glb.empty()||glb.size()>32u*1024u*1024u)
            return fail("Hospital lift asset size budget exceeded");
        try{
            const auto m=Json::parse(manifestBytes);
            if(m["format"].str()!="aiverse-hospital-authored-lift-bundle"||
               m["schema"].numberLiteral()!="1"||!m["synthetic"].boolean()||
               !m["experimental"].boolean()||
               m["coordinateFrame"].str()!="reference-anchor-relative-Y-up"||
               m["modelPolicy"].str()!=
                   "node-local-mesh-only; replace reference translation with committed runtime pose"||
               !m["files"].isObject()||m["files"].size()!=2)
                return fail("Unsupported Hospital lift asset manifest");
            const auto verify=[&](const char* name,const std::string& bytes){
                const auto& entry=m["files"][name];
                const auto digest=pack::sha256(bytes.data(),bytes.size());
                return entry.isObject()&&entry.size()==2&&
                    entry["bytes"].numberLiteral()==std::to_string(bytes.size())&&
                    entry["sha256"].str()==pack::toHex(digest.data(),digest.size());
            };
            if(!verify("lift-collision-layout.json",collisionBytes)||
               !verify("lift-reference.glb",glb))return fail("Hospital lift asset checksum mismatch");
            auto collision=Json::parse(collisionBytes);
            const auto& ids=m["nodeIds"];
            const auto& nodes=collision["motion"]["nodes"];
            if(!ids.isArray()||!nodes.isArray()||ids.size()!=nodes.size()||ids.size()>82)
                return fail("Hospital lift node inventory mismatch");
            std::set<std::string> seen;
            for(size_t i=0;i<ids.size();++i){
                auto id=ids[i].str();
                if(id.empty()||id.size()>96||id!=nodes[i]["id"].str()||!seen.insert(id).second)
                    return fail("Invalid Hospital lift node binding");
            }
            BuildingLiftRenderState::AuthoredModels models;
            if(!loadAuthoredLiftModels(glb,collision,feature,models,error))return {};
            // Compute a conservative world-space envelope from the SAME
            // validated resource, including all door and cabin travel.
            const auto& motion=collision["motion"];
            const auto& floors=motion["floors"];
            const auto rise=Fixed::fromRatio(
                floors[floors.size()-1]["platformYmm"].integer()-
                    motion["referencePlatformYmm"].integer(),1000);
            const auto mm=[](int64_t n){return Fixed::fromRatio(n,1000);};
            std::optional<world::Bounds> envelope;
            for(const auto& row:collision["boxes"].items()){
                const auto id=row["id"].str();
                const auto n=std::find_if(nodes.items().begin(),nodes.items().end(),
                    [&](const Json& node){return node["id"].str()==id;});
                if(n==nodes.items().end())return fail("Missing motion node");
                const auto& t=(*n)["closedMm"];
                const auto& slide=(*n)["slideMm"];
                const auto group=(*n)["group"].str();
                const Vec3 origin{mm(t[0].integer()),mm(t[1].integer()),mm(t[2].integer())};
                const Vec3 delta{mm(slide[0].integer()),mm(slide[1].integer()),mm(slide[2].integer())};
                for(const auto& box:row["boundsMm"].items()){
                    world::Bounds b{origin+Vec3{mm(box[0].integer()),mm(box[1].integer()),mm(box[2].integer())},
                        origin+Vec3{mm(box[3].integer()),mm(box[4].integer()),mm(box[5].integer())}};
                    b.min.x+=fxMin(Fixed{},delta.x);b.max.x+=fxMax(Fixed{},delta.x);
                    b.min.z+=fxMin(Fixed{},delta.z);b.max.z+=fxMax(Fixed{},delta.z);
                    if(group=="cabin"||group=="cabin-door")b.max.y+=rise;
                    if(!envelope)envelope=b;
                    else{
                        envelope->min={fxMin(envelope->min.x,b.min.x),fxMin(envelope->min.y,b.min.y),fxMin(envelope->min.z,b.min.z)};
                        envelope->max={fxMax(envelope->max.x,b.max.x),fxMax(envelope->max.y,b.max.y),fxMax(envelope->max.z,b.max.z)};
                    }
                }
            }
            if(!envelope)return fail("Missing Hospital lift collision envelope");
            if(error)error->clear();
            return LiftAssets(std::move(collision),glb,feature,*envelope);
        }catch(const std::exception& e){return fail(e.what());}
    }
    const Json& collision()const noexcept{return collision_;}
    const world::Bounds& envelope()const noexcept{return envelope_;}
    uint32_t feature()const noexcept{return feature_;}
    // Register before the host completes Simulation setup. Shell shapes
    // are explicit and must exclude lift-owned geometry. The host retains
    // its graph, obstruction and lifecycle policies.
    bool defineScene(BuildingWorldRuntime& runtime,BuildingWorldRuntime::Definition definition,
                     std::vector<world::Bounds> shell,
                     BuildingCirculationScene::ObstructionProbe obstruction,
                     std::string* error=nullptr)const{
        return runtime.defineAuthored(std::move(definition),std::move(shell),collision_,feature_,
                                      envelope_,std::move(obstruction),error);
    }
    // Existing render owner and GPU lease; only call at its normal device
    // barrier. The caller must retire graphics through runtime as usual.
    template<class SceneView>
    bool prepareGraphics(BuildingWorldRuntime& runtime,uint64_t sceneId,gfx::Device& device,
        render::Renderer3D& renderer,render::RenderDeviceLifetime::Lease lease,SceneView& view,
        std::unique_ptr<render::Model> shell={},std::string* error=nullptr)const{
        return runtime.prepareAuthoredGraphicsFromGlb(sceneId,device,renderer,std::move(lease),
                  view,glb_,std::move(shell),error);
    }
private:
    LiftAssets(Json collision,std::string glb,uint32_t feature,world::Bounds envelope)
        :collision_(std::move(collision)),glb_(std::move(glb)),feature_(feature),envelope_(envelope){}
    Json collision_;
    std::string glb_;
    uint32_t feature_;
    world::Bounds envelope_;
};
} // namespace hospital::native_bim
