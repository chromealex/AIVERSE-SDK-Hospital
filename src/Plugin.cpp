#include "Shift.h"
#include "Occupancy.h"
#include "Registry.h"
#include "Devices.h"
#include "Work.h"
#include "Flow.h"
#include "History.h"
#include "ProcessScenario.h"
#include "ProcessOptimization.h"
#include "ProcessLayout.h"
#include "ProcessSpatialOptimization.h"
#include "Stock.h"
#include "Schedule.h"
#include "Services.h"
#include "Family.h"
#include "Analysis.h"
#include "CommandCenter.h"
#include "ScenarioReports.h"
#include "engine/pack/Sha256.h"
#include <filesystem>
#include <fstream>
#include <memory>
#include <sqlite3.h>

namespace ward {
namespace fs = std::filesystem;
struct Db {
    sqlite3 *handle = nullptr;
    explicit Db(const fs::path &dir, bool readOnly=false) {
        check(dir.is_absolute() && fs::is_directory(dir), "Open a project");
        auto home = dir / ".hospital-demo";
        check(!fs::is_symlink(home), "Invalid store");
        if (!readOnly) fs::create_directories(home);
        auto file = home / "foundation.sqlite";
        for (auto suffix : {"", "-journal", "-wal", "-shm"})
            check(!fs::is_symlink(file.string() + suffix), "Invalid database");
        auto rc =
            sqlite3_open_v2(file.string().c_str(), &handle,
                            (readOnly ? SQLITE_OPEN_READONLY : (SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE)) | SQLITE_OPEN_FULLMUTEX, nullptr);
        if (rc != SQLITE_OK) {
            sqlite3_close(handle);
            throw std::runtime_error("Cannot open demo storage");
        }
        sqlite3_busy_timeout(handle, 5000);
    }
    ~Db() { sqlite3_close(handle); }
    S query(const char *sql, std::initializer_list<S> params = {}) {
        sqlite3_stmt *p = nullptr;
        if (sqlite3_prepare_v2(handle, sql, -1, &p, nullptr) != SQLITE_OK)
            throw std::runtime_error(sqlite3_errmsg(handle));
        std::unique_ptr<sqlite3_stmt, decltype(&sqlite3_finalize)> release(p, sqlite3_finalize);
        int i = 0;
        for (auto &s : params)
            check(sqlite3_bind_text(p, ++i, s.data(), int(s.size()), SQLITE_TRANSIENT) == SQLITE_OK,
                  "Binding failed");
        int rc = sqlite3_step(p);
        if (rc == SQLITE_DONE)
            return {};
        check(rc == SQLITE_ROW, sqlite3_errmsg(handle));
        auto text = sqlite3_column_text(p, 0);
        return text ? reinterpret_cast<const char *>(text) : "";
    }
    void open(bool reading) {
        // Readers of an initialized store need a consistent snapshot, not a
        // reserved writer lock. First use still runs the schema transaction.
        if (reading && query("PRAGMA user_version") == "1") {
            query("BEGIN");
            return;
        }
        query("BEGIN IMMEDIATE");
        query("CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,data TEXT NOT NULL)");
        query("CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY,state TEXT NOT NULL,seq INTEGER NOT "
              "NULL)");
        query("CREATE TABLE IF NOT EXISTS events(run INTEGER,seq INTEGER,source TEXT,event_id TEXT,body "
              "TEXT,received TEXT,PRIMARY KEY(run,seq),UNIQUE(run,source,event_id))");
        auto version = query("PRAGMA user_version");
        check(version == "0" || version == "1", "Unsupported database schema");
        if (version == "0")
            query("PRAGMA user_version=1");
    }
};
J canonical(const J &value) {
    auto out = value;
    if (out.isObject()) {
        std::sort(out.membersMut().begin(), out.membersMut().end(),
                  [](auto &a, auto &b) { return a.first < b.first; });
        for (auto &[k, v] : out.membersMut())
            v = canonical(v);
    } else if (out.isArray())
        for (auto &v : out.itemsMut())
            v = canonical(v);
    return out;
}
constexpr int rasterChunk = 98304, rasterChunks = 32;
inline S rasterKey(const S &id, int index) { return "underlay:" + id + ":" + std::to_string(index); }
J rasterMeta(Db &db, const S &id) {
    auto bytes = db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, -1)});
    check(!bytes.empty(), "Unknown underlay");
    return J::parse(bytes);
}
void checkUnderlays(Db &db, const J &plan) {
    if (!plan.has("underlays")) return;
    for (auto &ref : plan["underlays"].items()) {
        auto id = underlayId(ref);
        auto meta = rasterMeta(db, id);
        check(meta.getInt("pixelWidth") == ref.getInt("pixelWidth") && meta.getInt("pixelHeight") == ref.getInt("pixelHeight"),
              "Underlay dimensions changed");
        const auto count = integer(meta, "count", 1, rasterChunks);
        for (int i = 0; i < count; ++i)
            check(!db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, i)}).empty(), "Incomplete underlay");
    }
}
J rasterOperation(Db &db, const S &op, const J &args) {
    const auto id = underlayId(args);
    const auto index = integer(args, "index", 0, rasterChunks - 1);
    if (op == "underlay_get") {
        auto meta = rasterMeta(db, id);
        check(index < meta.getInt("count"), "Invalid chunk index");
        auto data = db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, index)});
        check(!data.empty(), "Incomplete underlay");
        meta.set("data", str(data));
        return meta;
    }
    auto mime = label(args, "mime");
    const auto count = integer(args, "count", 1, rasterChunks);
    const auto w = integer(args, "pixelWidth", 1, 4096), h = integer(args, "pixelHeight", 1, 4096);
    auto data = args.getStr("data");
    check(mime == "image/png" || mime == "image/jpeg", "Invalid raster MIME");
    check(index < count && !data.empty() && data.size() <= rasterChunk && data.size() % 4 == 0 &&
          (index == count - 1 || data.size() == rasterChunk), "Invalid raster chunk");
    const auto pad = data.find('=');
    check(data.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=") == S::npos &&
          (pad == S::npos || (index == count - 1 && data.size() - pad <= 2 &&
          data.find_first_not_of('=', pad) == S::npos)), "Invalid raster encoding");
    if (index == 0)
        check(data.starts_with(mime == "image/png" ? "iVBORw0KGgo" : "/9j/"), "Invalid raster signature");
    auto meta = put(J::object(), "mime", str(mime), "count", n(count), "pixelWidth", n(w), "pixelHeight", n(h));
    auto previous = db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, -1)});
    if (previous.empty()) {
        check(index == 0, "Upload first chunk");
        db.query("INSERT INTO documents VALUES(?,?)", {rasterKey(id, -1), canonical(meta).dump(-1)});
    } else
        check(previous == canonical(meta).dump(-1), "Underlay ID conflict");
    auto existing = db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, index)});
    if (existing.empty()) {
        const auto used = std::stoll(db.query("SELECT coalesce(sum(length(data)),0) FROM documents WHERE id LIKE 'underlay:%'"));
        check(used + int64_t(data.size()) <= 64 * 1024 * 1024, "Underlay storage limit");
        if (index > 0)
            check(!db.query("SELECT data FROM documents WHERE id=?", {rasterKey(id, index - 1)}).empty(), "Upload chunks in order");
        db.query("INSERT INTO documents VALUES(?,?)", {rasterKey(id, index), data});
    } else
        check(existing == data, "Underlay chunk conflict");
    return put(J::object(), "stored", flag(true));
}
J loadOccupancy(Db &db) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='occupancy'");
    return bytes.empty()?initialOccupancy():J::parse(bytes);
}
void saveOccupancy(Db &db, const Occupancy &store) {
    db.query("INSERT OR REPLACE INTO documents VALUES('occupancy',?)",{store.snapshot().dump(-1)});
}
J occupancyOperation(Db &db,const S &op,const J &args,const J &draft) {
    World world;
    Occupancy store(world,loadOccupancy(db));
    const auto &plan=draft["plan"];
    const int rev=int(draft.getInt("revision"));
    if (op=="occupancy_read") {
        if(args.has("sinceOccupancyRevision") && args.has("sinceDraftRevision") &&
           integer(args,"sinceOccupancyRevision",0,1000000000)==store.revision() &&
           integer(args,"sinceDraftRevision",0,10000000)==rev)
            return put(J::object(),"unchanged",flag(true),"revision",store.data["revision"],"draftRevision",n(rev));
        return occupancyView(plan,rev,store.snapshot());
    }
    const auto id=label(args,"id"), status=label(args,"status"), command=label(args,"commandId");
    check(bedStatus(status),"Invalid bed status");
    const auto expected=integer(args,"occupancyRevision",0,1000000000);
    const auto draftExpected=integer(args,"revision",0,10000000);
    auto body=put(J::object(),"id",str(id),"status",str(status),"revision",n(draftExpected),"occupancyRevision",n(expected));
    auto key="occupancy-event:"+command;
    const auto prior=db.query("SELECT data FROM documents WHERE id=?",{key});
    if (!prior.empty()) {
        check(prior==canonical(body).dump(-1),"Occupancy command ID conflict");
        auto result=occupancyView(plan,rev,store.snapshot());
        result.set("duplicate",flag(true));
        return result;
    }
    check(rev>0 && draftExpected==rev,"Draft changed. Reopen the saved project.");
    check(expected==store.revision(),"Occupancy changed. Refresh.");
    auto beds=bedRooms(plan);
    auto bed=beds.find(id);
    check(bed!=beds.end() && bed->second,"Bed must be inside one ward");
    // H03: a bed that holds an episode changes only through placement transfer or release.
    {
        auto regBytes=db.query("SELECT data FROM documents WHERE id='registry'");
        if(!regBytes.empty()) {
            const auto who=registry::occupant(J::parse(regBytes),id);
            check(who.empty(),"Bed holds episode "+who+". Transfer or release it.");
        }
        auto workBytes=db.query("SELECT data FROM documents WHERE id='work'");
        if(!workBytes.empty()) {
            const auto cleaning=work::cleaningOf(J::parse(workBytes),id);
            check(cleaning.empty(),"Bed is being cleaned (task "+cleaning+"). Finish or cancel the cleaning.");
        }
    }
    // Discharge explicitly to free before closing or marking unknown.
    check(store.status(id)!="occupied" || status=="occupied" || status=="free",
          "Discharge occupied bed first");
    store.set(id,status);
    store.bump();
    saveOccupancy(db,store);
    db.query("INSERT INTO documents VALUES(?,?)",{key,canonical(body).dump(-1)});
    return occupancyView(plan,rev,store.snapshot());
}
// Immutable layout snapshots use the existing transactional document store.
S layoutKey(int revision) { return "layout:revision:" + std::to_string(revision); }
int publishedRevision(Db &db) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='layout:published'");
    return bytes.empty()?0:std::stoi(bytes);
}
J layoutRecord(Db &db,int revision,const J &draft) {
    auto bytes=db.query("SELECT data FROM documents WHERE id=?",{layoutKey(revision)});
    if (!bytes.empty()) return J::parse(bytes);
    // A project saved before H02.7 has only its latest draft. Never invent older revisions.
    if (revision>0 && draft.getInt("revision")==revision)
        return put(J::object(),"revision",n(revision),"plan",draft["plan"],"reason",str("legacy"));
    throw std::invalid_argument("Unknown layout revision");
}
void archiveDraft(Db &db,const J &draft) {
    const int rev=int(draft.getInt("revision"));
    if (rev<=0) return;
    if (db.query("SELECT data FROM documents WHERE id=?",{layoutKey(rev)}).empty())
        db.query("INSERT INTO documents VALUES(?,?)",{layoutKey(rev),
            put(J::object(),"revision",n(rev),"plan",draft["plan"],"reason",str("legacy")).dump(-1)});
}
J writeDraft(Db &db,const J &old,const J &plan,const S &reason,int restoredFrom=0) {
    shape(plan);
    checkUnderlays(db,plan);
    World world;
    Occupancy occupancy(world,loadOccupancy(db));
    if (old.getInt("revision")>0 && reconcileOccupancy(old["plan"],plan,occupancy))
        saveOccupancy(db,occupancy);
    archiveDraft(db,old);
    const int revision=int(old.getInt("revision"))+1;
    check(revision<=10000000,"Layout revision limit");
    auto draft=put(J::object(),"revision",n(revision),"plan",plan);
    auto record=put(J::object(),"revision",n(revision),"plan",plan,"reason",str(reason),
                    "savedAt",str(utc(std::time(nullptr))));
    if(restoredFrom) record.set("restoredFrom",n(restoredFrom));
    db.query("INSERT INTO documents VALUES(?,?)",{layoutKey(revision),record.dump(-1)});
    db.query("INSERT OR REPLACE INTO documents VALUES('draft',?)",{draft.dump(-1)});
    return draft;
}
J layoutOperation(Db &db,const S &project,const S &op,const J &args,const J &draft) {
    const int current=int(draft.getInt("revision")), published=publishedRevision(db);
    if(op=="layout_list") {
        const int before=args.has("beforeRevision")?integer(args,"beforeRevision",1,10000001):current+1;
        auto revisions=J::array();
        // New records are contiguous from the first archived legacy draft.
        for(int rev=std::min(current,before-1);rev>0 && revisions.size()<30;--rev) {
            auto bytes=db.query("SELECT data FROM documents WHERE id=?",{layoutKey(rev)});
            if(bytes.empty() && rev!=current) break;
            auto record=bytes.empty()?layoutRecord(db,rev,draft):J::parse(bytes);
            record.erase("plan");
            revisions.push(record);
        }
        auto result=put(J::object(),"currentRevision",n(current),"publishedRevision",n(published),"revisions",revisions);
        if(revisions.size()==30) {
            int last=int(revisions[29].getInt("revision"));
            if(last>1 && !db.query("SELECT data FROM documents WHERE id=?",{layoutKey(last-1)}).empty())
                result.set("nextBeforeRevision",n(last));
        }
        return result;
    }
    if(op=="layout_get" || op=="layout_published") {
        const int target=op=="layout_published"?published:integer(args,"targetRevision",1,10000000);
        if(!target) return put(J::object(),"publishedRevision",n(0));
        return put(J::object(),"record",layoutRecord(db,target,draft),"currentRevision",n(current),
                   "publishedRevision",n(published));
    }
    check(current>0 && integer(args,"revision",0,10000000)==current,
          "Draft changed. Reopen the saved project.");
    if(op=="layout_restore") {
        const int target=integer(args,"targetRevision",1,10000000);
        check(target<current,"Choose an earlier layout revision");
        auto record=layoutRecord(db,target,draft);
        return put(J::object(),"draft",writeDraft(db,draft,record["plan"],"restore",target),
                   "publishedRevision",n(published));
    }
    check(op=="layout_publish","Unknown layout operation");
    check(integer(args,"publishedRevision",0,10000000)==published,"Published layout changed. Refresh.");
    Floor floor(draft["plan"],project);
    check(!floor.graph.issues.size(),floor.graph.issues.size()?floor.graph.issues[0].getStr("message"):"");
    checkUnderlays(db,draft["plan"]);
    archiveDraft(db,draft);
    db.query("INSERT OR REPLACE INTO documents VALUES('layout:published',?)",{std::to_string(current)});
    return put(J::object(),"publishedRevision",n(current),"currentRevision",n(current));
}
// Only inspect the fixed revision cache, never a caller-provided path.
S readSceneFile(const fs::path &path,size_t limit) {
    check(!fs::is_symlink(path)&&fs::is_regular_file(path)&&fs::file_size(path)<=limit,"Invalid scene file");
    std::ifstream in(path,std::ios::binary);
    check(bool(in),"Cannot read scene file");
    return S((std::istreambuf_iterator<char>(in)),std::istreambuf_iterator<char>());
}
fs::path sceneFile(const fs::path &dir,const S &name) {
    const fs::path relative(name);
    check(!relative.empty()&&!relative.is_absolute()&&name.find_first_of("\\:\0")==S::npos,"Invalid scene file path");
    auto path=dir;
    for(const auto &part:relative) {
        check(part!=".."&&part!="."&&!part.empty(),"Invalid scene file path");
        path/=part;
        check(!fs::is_symlink(path),"Invalid scene file path");
    }
    check(fs::is_regular_file(path),"Missing scene file");
    return path;
}
S sceneFileHash(const fs::path &file) {
    aiverse::pack::Sha256 sha;
    std::ifstream in(file,std::ios::binary);
    check(bool(in),"Cannot read scene file");
    std::array<char,65536> bytes;
    while(in) {
        in.read(bytes.data(),bytes.size());
        sha.update(bytes.data(),size_t(in.gcount()));
    }
    check(in.eof()&&!in.bad(),"Cannot read scene file");
    auto digest=sha.finish();
    return aiverse::pack::toHex(digest.data(),digest.size());
}
J sceneStatus(const S &project, const J &args, const J &draft) {
    const auto building=label(args,"building");
    const int level=integer(args,"level",0,31);
    const int revision=int(draft.getInt("revision"));
    auto result=put(J::object(),"revision",n(revision),"ready",flag(false));
    if(!revision) return result;
    bool known=building=="main";
    for(auto &b:draft["plan"]["buildings"].items()) if(b.getStr("id")==building) known=true;
    if(!known) return result;
    for(const auto& o:draft["plan"]["items"].items())
        if(buildingOf(o)==building&&Box(o).level==level&&importedConnector(o)) {
            result.set("reason",str("Imported vertical connector geometry is not yet supported"));
            return result;
        }
    S encoded="b";
    for(unsigned char c:building) {
        encoded+="0123456789abcdef"[c>>4];
        encoded+="0123456789abcdef"[c&15];
    }
    const fs::path root=fs::path(project);
    const fs::path relative=fs::path(".hospital-demo")/"scene-cache"/"v3"/("r"+std::to_string(revision))/encoded/("f"+std::to_string(level));
    auto dir=root;
    for(const auto &part:relative) {
        dir/=part;
        if(fs::is_symlink(dir)||!fs::is_directory(dir)) return result;
    }
    const auto file=dir/"ready.json", native=dir/"Foundation";
    try {
        check(!fs::is_symlink(native)&&fs::is_directory(native),"Invalid native project");
        auto marker=J::parse(readSceneFile(file,1024*1024));
        if(marker.getInt("schema")!=2||marker.getInt("exporterVersion")!=3||
           marker.getInt("revision")!=revision||marker.getStr("building")!=building||
           marker.getInt("level")!=level||marker.getInt("entities")<=0||
           marker.getStr("projectFile")!="Foundation/Foundation.aiverse") return result;
        auto source=J::parse(readSceneFile(sceneFile(dir,"Foundation/hospital-source-floor.json"),512*1024));
        auto expected=J::array();
        for(auto &o:draft["plan"]["items"].items())
            if(buildingOf(o)==building && Box(o).level==level) expected.push(o);
        check(canonical(source).dump(-1)==canonical(expected).dump(-1),"Scene source differs");
        const auto &files=marker["files"];
        check(files.isObject()&&files.size()>=6&&files.size()<=8192,"Invalid scene file list");
        for(auto name:{"Foundation/Foundation.aiverse","Foundation/hospital-source-floor.json",
                       "Foundation/hospital-scene-bindings.json","Foundation/game.json",
                       "Foundation/rules.json","Foundation/maps/floor.json"})
            check(files.has(name),"Missing scene manifest entry");
        const bool verify=args.getBool("verify");
        for(auto &[name,hash]:files.members()) {
            check(name.rfind("Foundation/",0)==0&&hash.isString()&&hash.str().size()==64,"Invalid scene manifest entry");
            auto path=sceneFile(dir,name);
            if(verify) check(sceneFileHash(path)==hash.str(),"Scene checksum mismatch");
        }
        auto bindings=J::parse(readSceneFile(sceneFile(dir,"Foundation/hospital-scene-bindings.json"),4*1024*1024));
        check(bindings.getInt("schema")==2&&int64_t(bindings["entities"].size())==marker.getInt("entities"),"Invalid scene bindings");
        const auto selected=args.getStr("id");
        auto ids=J::array();
        for(auto &row:bindings["entities"].items())
            if(!selected.empty()&&row.getStr("planId")==selected) ids.push(row["entityId"]);
        result.set("ready",flag(true));
        result.set("integrityChecked",flag(verify));
        result.set("selectedEntityIds",ids);
        result.set("entities",marker["entities"]);
        result.set("projectFile",str((relative/"Foundation/Foundation.aiverse").generic_string()));
    } catch(const std::exception &) {}
    return result;
}
// Parking counts are synthetic site state, stored apart from the layout and the shift journal.
J parkingOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='parking'");
    auto store=bytes.empty()?put(J::object(),"revision",n(0),"counts",J::object(),"commands",J::object()):J::parse(bytes);
    const J &plan=draft["plan"];
    site::Site s(plan);
    std::map<S,int> capacity;
    for(auto &p:s.summary["parking"].items()) capacity[p.getStr("id")]=int(p.getInt("capacity"));
    if(op=="parking_set") {
        const auto id=label(args,"id"), command=label(args,"commandId");
        const int parked=integer(args,"parked",0,5000);
        auto body=put(J::object(),"id",str(id),"parked",n(parked),"parkingRevision",args["parkingRevision"]);
        if(store["commands"].has(command)) {
            check(store["commands"][command]==body,"Command ID conflict");
        } else {
            check(integer(args,"parkingRevision",0,1000000000)==store.getInt("revision"),"Parking changed. Refresh.");
            check(capacity.count(id),"Unknown parking lot in the saved layout");
            check(parked<=capacity[id],"More cars than spaces");
            store.member("counts").set(id,n(parked));
            store.set("revision",n(store.getInt("revision")+1));
            auto &commands=store.member("commands");
            if(commands.size()>=1000) commands.membersMut().erase(commands.membersMut().begin());
            commands.set(command,body);
            db.query("INSERT OR REPLACE INTO documents VALUES('parking',?)",{store.dump(-1)});
        }
    }
    auto lots=J::array();
    std::map<S,std::pair<int,int>> kinds;
    for(auto &p:plan["site"]["parking"].items()) {
        const auto id=p.getStr("id");
        const int cap=capacity[id], parked=std::min(cap,int(store["counts"].getInt(id)));
        auto &k=kinds[p.getStr("kind")];
        k.first+=parked,k.second+=cap;
        lots.push(put(J::object(),"id",str(id),"code",p["code"],"kind",p["kind"],"capacity",n(cap),"parked",n(parked)));
    }
    auto totals=J::object();
    for(auto &[kind,v]:kinds) totals.set(kind,put(J::object(),"parked",n(v.first),"capacity",n(v.second)));
    return put(J::object(),"parkingRevision",store["revision"],"lots",lots,"byKind",totals,
               "draftRevision",n(draft.getInt("revision")));
}
// H03 registry, placement and role-filtered reads. Placement writes the registry and the occupancy store in one
// transaction (the caller commits).
J loadRegistry(Db &db) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='registry'");
    return bytes.empty()?registry::empty():J::parse(bytes);
}
void saveRegistry(Db &db,const J &reg) {
    db.query("INSERT OR REPLACE INTO documents VALUES('registry',?)",{reg.dump(-1)});
}
J registryOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    const J &plan=draft["plan"];
    const int rev=int(draft.getInt("revision"));
    if(op=="registry_read") {
        if(args.has("sinceRegistryRevision") &&
           integer(args,"sinceRegistryRevision",0,1000000000)==reg.getInt("revision"))
            return put(J::object(),"unchanged",flag(true),"registryRevision",reg["revision"]);
        return registry::view(reg,who);
    }
    if(op=="registry_history") {
        const int before=args.has("beforeSeq")?integer(args,"beforeSeq",1,1000000000):0;
        const int limit=args.has("limit")?integer(args,"limit",1,500):100;
        return registry::history(reg,who,before,limit);
    }
    if(op=="registry_export") {
        // The export is the same filtered view and journal; nothing else leaves the store.
        return put(J::object(),"schema",n(1),"exportedAt",str(utc(std::time(nullptr))),"role",str(who.role),
                   "registry",registry::view(reg,who),"journal",registry::history(reg,who,0,5000)["entries"]);
    }
    check(who.role!="observer","Read-only role");
    if(op=="registry_import" || op=="registry_revoke") {
        check(who.full(),"Coordinator required");
        if(op=="registry_import") {
            const bool changed=registry::importRecords(reg,args,registry::planDepartments(plan));
            if(changed) saveRegistry(db,reg);
            auto result=registry::view(reg,who);
            if(!changed) result.set("duplicate",flag(true));
            return result;
        }
        check(integer(args,"registryRevision",0,1000000000)==reg.getInt("revision"),"Registry changed. Refresh.");
        registry::revoke(reg,label(args,"targetStaffId"));
        saveRegistry(db,reg);
        return registry::view(reg,who);
    }
    check(op=="placement_set","Unknown registry operation");
    const auto command=label(args,"commandId");
    J body=args;
    for(auto k:{"role","staffId","source"}) body.erase(k);
    body=canonical(body);
    World world;
    Occupancy occupancy(world,loadOccupancy(db));
    if(reg["commands"].has(command)) {
        check(reg["commands"][command]==body,"Command ID conflict");
        auto result=occupancyView(plan,rev,occupancy.snapshot());
        registry::decorateOccupancy(result,plan,reg,who);
        result.set("duplicate",flag(true));
        return result;
    }
    check(rev>0 && integer(args,"revision",0,10000000)==rev,"Draft changed. Reopen the saved project.");
    check(integer(args,"registryRevision",0,1000000000)==reg.getInt("revision"),"Registry changed. Refresh.");
    registry::place(reg,occupancy,plan,who,args);
    auto &commands=reg.member("commands");
    if(commands.size()>=2000) commands.membersMut().erase(commands.membersMut().begin());
    commands.set(command,body);
    saveRegistry(db,reg);
    saveOccupancy(db,occupancy);
    auto result=occupancyView(plan,rev,occupancy.snapshot());
    registry::decorateOccupancy(result,plan,reg,who);
    return result;
}
// H06 history (anonymized snapshots), response metrics and forecasts. Forecasts only read.
J historyOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto hb=db.query("SELECT data FROM documents WHERE id='history'");
    auto h=hb.empty()?history::empty():J::parse(hb);
    auto wb=db.query("SELECT data FROM documents WHERE id='work'");
    const auto w=wb.empty()?work::empty():J::parse(wb);
    const auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    if(op=="history_list") {
        const int64_t from=args.getInt("fromMs",0), to=args.getInt("toMs",INT64_MAX);
        auto list=J::array();
        for(auto &s:h["snapshots"].items())
            if(s.getInt("atMs")>=from && s.getInt("atMs")<=to) list.push(put(J::object(),"atMs",s["atMs"],"reason",s["reason"]));
        return put(J::object(),"snapshots",list,"nowMs",w["nowMs"]);
    }
    if(op=="history_at") return history::at(h,args.getInt("atMs",-1));
    if(op=="metrics_read") return history::metrics(w,args.getInt("fromMs",0),args.getInt("toMs",INT64_MAX));
    if(op=="forecast_run") return history::forecast(w,args);
    check(op=="history_mark","Unknown history operation");
    check(who.full(),"Coordinator required");
    auto devBytes=db.query("SELECT data FROM documents WHERE id='devices'");
    auto snap=history::capture(w,loadOccupancy(db),draft["plan"],devBytes.empty()?devices::empty():J::parse(devBytes),
                               w.getInt("nowMs"),args.has("reason")?label(args,"reason"):S("window"));
    history::add(h,snap);
    db.query("INSERT OR REPLACE INTO documents VALUES('history',?)",{h.dump(-1)});
    return snap;
}
// D01–D09, W3, W6–W8: schedule, services, relatives, analysis and device-derived reports.
J moduleOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto load=[&](const char *id,J def){auto b=db.query("SELECT data FROM documents WHERE id=?",{id});return b.empty()?def:J::parse(b);};
    auto save=[&](const char *id,const J &doc){db.query("INSERT OR REPLACE INTO documents VALUES(?,?)",{id,doc.dump(-1)});};
    auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    const J &plan=draft["plan"];
    const auto w=load("work",work::empty());
    if(op.rfind("schedule_",0)==0 || op=="fatigue_read") {
        auto d=load("schedule",schedule::empty());
        if(op=="schedule_read") { check(who.full()||who.role=="nurse","Access denied"); return d; }
        if(op=="fatigue_read") {
            check(who.full(),"Coordinator required");
            return schedule::fatigue(w,d,load("devices",devices::empty()),args.getInt("continuousLimitMs",6*3600000),int(args.getInt("taskLimit",5)));
        }
        auto r=schedule::command(d,op,args,who,reg,w);
        save("schedule",d);
        return r;
    }
    if(op.rfind("equipment_",0)==0 || op.rfind("kitchen_",0)==0 || op.rfind("laundry_",0)==0 || op.rfind("finance_",0)==0 || op=="services_read") {
        auto d=load("services",services::empty());
        if(op=="services_read") return services::view(d,label(args,"section"),who);
        if(op=="finance_summary") {
            check(who.full()||who.role=="finance","Access denied");
            return services::financeSummary(d,w,args.getInt("fromMs",0),args.getInt("toMs",INT64_MAX));
        }
        auto r=services::command(d,op,args,who,reg,w.getInt("nowMs"));
        save("services",d);
        r.set("servicesRevision",d["revision"]);
        return r;
    }
    if(op.rfind("relative_",0)==0) {
        auto f=load("relatives",family::empty());
        if(op=="relative_view") return family::view(f,args,reg,load("devices",devices::empty()));
        if(op=="relative_notifications") return family::notifications(f,args,reg);
        if(op=="relative_diagnostics") { check(who.full(),"Coordinator required"); return family::diagnostics(f); }
        auto r=family::command(f,op,args,who,reg);
        save("relatives",f);
        return r;
    }
    if(op=="hygiene_read") return devices::hygiene(load("devices",devices::empty()),reg,plan,args.getInt("windowMs",60000));
    if(op=="climate_read") return devices::climateView(load("devices",devices::empty()),args.getInt("nowMs",w.getInt("nowMs")),args.getInt("gapMs",10*60000));
    if(op=="contacts_trace") {
        check(who.full(),"Coordinator required");
        return analysis::trace(load("devices",devices::empty()),label(args,"type"),label(args,"targetId"),args.getInt("fromMs",0),args.getInt("toMs",INT64_MAX));
    }
    auto a=load("analysis",analysis::empty());
    if(op=="compare_routes") {
        const J &variant=args.has("variantPlan")?args["variantPlan"]:a["variants"][label(args,"variant")]["plan"];
        check(variant.isObject(),"Unknown variant");
        const J &base=args.has("basePlan")?args["basePlan"]:plan;
        if(args.has("variantPlan")) shape(args["variantPlan"]);
        return analysis::compare(base,variant,args["trips"],load("flow",flow::empty()));
    }
    if(op=="training_read") return put(J::object(),"scenarios",a["scenarios"],"attempts",a["attempts"]);
    check(who.full()||(who.role=="nurse"&&op=="training_attempt"),"Coordinator required");
    J r=J::object();
    if(op=="compare_variant_save") { shape(args["plan"]); a.member("variants").set(label(args,"variant"),put(J::object(),"plan",args["plan"])); }
    else if(op=="compare_variant_close") { check(a["variants"].has(label(args,"variant")),"Unknown variant"); a.member("variants").erase(label(args,"variant")); }
    else if(op=="training_scenario_save") r=analysis::saveScenario(a,args);
    else if(op=="training_attempt") r=analysis::attempt(a,args);
    else throw std::invalid_argument("Unknown operation");
    a.set("revision",n(a.getInt("revision")+1));
    save("analysis",a);
    return r;
}
// H07 stock, queues and voice actions.
J stockOperation(Db &db,const S &op,const J &args) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='stock'");
    auto st=bytes.empty()?stock::empty():J::parse(bytes);
    const auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    if(op=="stock_read") return stock::view(st);
    if(op=="queue_board") return stock::board(st);
    check(who.role!="observer","Read-only role");
    auto result=stock::command(st,op,args,who);
    db.query("INSERT OR REPLACE INTO documents VALUES('stock',?)",{st.dump(-1)});
    result.set("stock",stock::view(st));
    return result;
}
// H05 flow: closures, flow rules, routes and reservations of movable items.
J flowOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='flow'");
    auto f=bytes.empty()?flow::empty():J::parse(bytes);
    const auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    const J &plan=args.has("plan")?args["plan"]:draft["plan"];
    if(op=="flow_read") return flow::view(f,who);
    if(op=="guest_route") {
        Floor floor(plan,{});
        auto r=flow::route(plan,floor.graph.links,f,label(args,"from"),label(args,"to"),false,"visitor",flow::guestAvoid(plan,f));
        r.set("flowRevision",f["revision"]);
        return r;
    }
    if(op=="flow_route") {
        Floor floor(plan,{});
        const auto mode=args.getStr("mode","trolley");
        check(mode=="trolley"||mode=="walk","Invalid route mode");
        auto r=flow::route(plan,floor.graph.links,f,label(args,"from"),label(args,"to"),mode=="trolley",args.getStr("flow"));
        r.set("flowRevision",f["revision"]);
        return r;
    }
    check(who.role!="observer","Read-only role");
    {   // D02: equipment overdue for inspection cannot be reserved
        auto sb=db.query("SELECT data FROM documents WHERE id='services'");
        auto wb=db.query("SELECT data FROM documents WHERE id='work'");
        const auto now=wb.empty()?int64_t(0):J::parse(wb).getInt("nowMs");
        auto list=J::array();
        if(!sb.empty()) for(auto &b:services::overdue(J::parse(sb),now)) list.push(str(b));
        f.set("_blocked",list);
    }
    auto result=flow::command(f,op,args,who,reg,draft["plan"]);
    f.erase("_blocked");
    db.query("INSERT OR REPLACE INTO documents VALUES('flow',?)",{f.dump(-1)});
    result.set("flowRevision",f["revision"]);
    return result;
}
// H04 work: tasks, shifts, handover, transfers and cleaning in one transaction with the registry and occupancy.
J workOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='work'");
    World world;
    work::State w(world, bytes.empty()?work::empty():J::parse(bytes));
    auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    const J &plan=draft["plan"];
    if(op=="work_read") {
        if(args.has("sinceWorkRevision") && integer(args,"sinceWorkRevision",0,1000000000)==w.data.getInt("revision"))
            return put(J::object(),"unchanged",flag(true),"workRevision",w.data["revision"]);
        return work::view(w,who,reg);
    }
    if(op=="work_board") {
        auto devBytes=db.query("SELECT data FROM documents WHERE id='devices'");
        return work::board(w,who,reg,devBytes.empty()?devices::empty():J::parse(devBytes));
    }
    check(who.role!="observer","Read-only role");
    Occupancy occupancy(world,loadOccupancy(db));
    const auto regBefore=reg.getInt("revision");
    const auto clockBefore=w.clock.nowMs;
    work::command(w,op,args,who,reg,occupancy,plan);
    const auto saved=w.snapshot();
    if(w.clock.nowMs!=clockBefore) {
        // H06: anonymized snapshot at every 5-minute boundary the clock crossed.
        auto hb=db.query("SELECT data FROM documents WHERE id='history'");
        auto h=hb.empty()?history::empty():J::parse(hb);
        auto devBytes=db.query("SELECT data FROM documents WHERE id='devices'");
        history::onStep(h,saved,occupancy.snapshot(),plan,devBytes.empty()?devices::empty():J::parse(devBytes),clockBefore,w.clock.nowMs);
        db.query("INSERT OR REPLACE INTO documents VALUES('history',?)",{h.dump(-1)});
    }
    db.query("INSERT OR REPLACE INTO documents VALUES('work',?)",{saved.dump(-1)});
    if(reg.getInt("revision")!=regBefore) saveRegistry(db,reg);
    saveOccupancy(db,occupancy);
    return work::view(w,who,reg);
}
// Device registry over DeviceLink. Reads are role-filtered like the registry; changes need coordinator or tester.
J deviceOperation(Db &db,const S &op,const J &args,const J &draft) {
    auto bytes=db.query("SELECT data FROM documents WHERE id='devices'");
    World world;
    devices::State doc(world, bytes.empty()?devices::empty():J::parse(bytes));
    const auto reg=loadRegistry(db);
    const auto who=registry::access(args,reg);
    const J &plan=draft["plan"];
    if(op=="device_list") {
        if(args.has("sinceDevicesRevision") && integer(args,"sinceDevicesRevision",0,1000000000)==doc.data.getInt("revision"))
            return put(J::object(),"unchanged",flag(true),"devicesRevision",doc.data["revision"]);
        return devices::view(doc,who,reg,plan);
    }
    check(who.full(),"Coordinator required");
    if(op=="device_journal") {
        auto list=J::array();
        const auto &j=doc.data["journal"].items();
        for(auto it=j.rbegin();it!=j.rend() && list.size()<200;++it) list.push(*it);
        return put(J::object(),"devicesRevision",doc.data["revision"],"entries",list);
    }
    J result;
    if(op=="device_ingest") {
        // Preserve the host reception time for legacy gateways. The model
        // itself only consumes explicit inputs, including the replay clock.
        const int64_t received = args.has("timeMs") ? args.getInt("timeMs") : int64_t(std::time(nullptr)) * 1000;
        result=devices::ingest(doc,args,received);
        // W4: every SOS or fall alert becomes an SOS task offered to the nearest free on-duty staff.
        if(result["alerts"].size()) {
            auto wb=db.query("SELECT data FROM documents WHERE id='work'");
            work::State w(world, wb.empty()?work::empty():J::parse(wb));
            auto fb=db.query("SELECT data FROM documents WHERE id='flow'");
            const auto f=fb.empty()?flow::empty():J::parse(fb);
            std::set<S> onDuty, busy;
            for(auto [sid,sh]:w.shifts.rows()) if(sh.getStr("status")!="closed") for(auto &m:sh["staff"].items()) onDuty.insert(m.str());
            for(auto [tid,t]:w.tasks.rows()) if(t.getStr("status")=="started") busy.insert(t.getStr("assignee"));
            std::map<S,S> codeOf;
            for(auto &o:plan["items"].items()) if(o.getStr("kind")=="room") codeOf[o.getStr("id")]=o.getStr("code");
            Floor floor(plan,{});
            auto sosTasks=J::array();
            for(auto &al:result["alerts"].items()) {
                if(al.getStr("kind")!="button" && al.getStr("kind")!="fall") continue;
                const auto &dev=doc.devices.at(al.getStr("deviceId"));
                S room=dev["presence"].getStr("zone");
                if(room.empty() && dev["assignedTo"].getStr("type")=="room") room=dev["assignedTo"].getStr("id");
                S dept;
                for(auto &o:plan["items"].items()) if(o.getStr("id")==room) dept=o.getStr("departmentId");
                std::vector<std::pair<int,S>> nearest;
                for(auto [did,d]:doc.devices.rows()) {
                    if(d["assignedTo"].getStr("type")!="staff" || !d.has("presence")) continue;
                    const auto staff=d["assignedTo"].getStr("id");
                    if(!onDuty.count(staff) || busy.count(staff) || room.empty()) continue;
                    const auto from=codeOf[d["presence"].getStr("zone")], to=codeOf[room];
                    if(from.empty()||to.empty()) continue;
                    auto r=flow::route(plan,floor.graph.links,f,from,to,false,"staff");
                    if(r.getBool("reachable")) nearest.push_back({int(r.getInt("seconds")),staff});
                }
                std::sort(nearest.begin(),nearest.end());
                sosTasks.push(str(work::dispatchSos(w,al.getStr("deviceId"),room,dept,nearest)));
            }
            if(sosTasks.size()) { db.query("INSERT OR REPLACE INTO documents VALUES('work',?)",{w.snapshot().dump(-1)}); result.set("sosTasks",sosTasks); }
        }
    }
    else {
        devices::manage(doc,op,args,reg,plan);
        result=devices::view(doc,who,reg,plan);
    }
    db.query("INSERT OR REPLACE INTO documents VALUES('devices',?)",{doc.snapshot().dump(-1)});
    return result;
}
J execute(const S &project, const J &args) {
    check(args.isObject() && args.dump(-1).size() < 4 * 1024 * 1024, "Invalid request");
    auto op = label(args, "action"), role = args.getStr("role", "coordinator");
    check(role == "tester" || role == "coordinator" || role == "observer" || role == "nurse" || role == "finance" || role == "relative",
          "Access denied");
    // D06: an invited relative reaches only the cabinet; D09: the finance role only rates and summaries.
    check(role != "relative" || op == "relative_view" || op == "relative_notifications", "Access denied");
    check(role != "finance" || op == "finance_rate_set" || op == "finance_summary" || op == "services_read", "Access denied");
    // site_arrival uses "source" for the arrival kind (helipad | ambulance); every other action names the data source.
    check(op == "site_arrival" || args.getStr("source", "demo") == "demo", "Only synthetic demo is enabled");
    // The scenario API consumes only synthetic numeric arguments and never opens the project database.
    if (op == "process_scenario_run" || op == "process_scenario_compare") return process_scenario::execute(args);
    if (op == "process_optimize") return process_optimization::execute(args);
    if (op.rfind("scenario_report_",0)==0) {
        scenario_reports::admission(args);
        check(fs::is_regular_file(fs::path(project)/".hospital-demo"/"foundation.sqlite"),"Save the working layout first");
        const auto id=args.getStr("reportId");
        auto load=[&](Db& db) {
            const auto bytes=db.query("SELECT data FROM documents WHERE id='scenario-reports'");
            return bytes.empty()?scenario_reports::empty():J::parse(bytes);
        };
        auto request=args["request"];
        if(op=="scenario_report_save") {
            request.set("role",str(role)); request.set("source",str("demo"));
            request=canonical(request);
        }
        // Retry by report ID returns the original record, even if the layout
        // has subsequently changed. No expensive recompute under a writer lock.
        {
            Db db(project,true);
            check(db.query("PRAGMA user_version")=="1","Save the working layout first");
            db.open(true);
            check(!db.query("SELECT data FROM documents WHERE id='draft'").empty(),"Save the working layout first");
            auto archive=load(db);
            if(op=="scenario_report_list") {auto r=scenario_reports::list(archive);db.query("COMMIT");return r;}
            if(const auto* found=scenario_reports::find(archive,id)) {
                if(op=="scenario_report_get" || op=="scenario_report_save") {
                    if(op=="scenario_report_save") check((*found)["request"]==request,"Report ID conflict");
                    auto r=*found;db.query("COMMIT");return r;
                }
            } else if(op=="scenario_report_get") check(false,"Unknown report");
            db.query("COMMIT");
        }
        J row;
        if(op=="scenario_report_save") {
            const auto result=execute(project,request); // allowlisted read-only scenario operations only
            row=scenario_reports::entry(id,request,result,utc(std::time(nullptr)));
        }
        Db db(project);
        check(db.query("PRAGMA user_version")=="1","Save the working layout first");
        db.open(false);
        check(!db.query("SELECT data FROM documents WHERE id='draft'").empty(),"Save the working layout first");
        auto archive=load(db);
        if(op=="scenario_report_delete") {
            const bool removed=scenario_reports::erase(archive,id);
            if(removed) db.query("INSERT OR REPLACE INTO documents VALUES('scenario-reports',?)",{archive.dump(-1)});
            db.query("COMMIT");
            return put(J::object(),"deleted",flag(removed));
        }
        if(const auto* found=scenario_reports::find(archive,id)) {
            check((*found)["request"]==request,"Report ID conflict");
            auto r=*found;db.query("COMMIT");return r;
        }
        scenario_reports::append(archive,row);
        db.query("INSERT OR REPLACE INTO documents VALUES('scenario-reports',?)",{archive.dump(-1)});
        db.query("COMMIT");
        return row;
    }
    if (op == "command_center_read") {
        process_scenario::keys(args,{"action","role","source","windowMinutes"});
        check(args["role"].isString() && (role=="coordinator" || role=="tester"),"Coordinator required");
        check(!args.has("source") || args["source"].isString(),"Invalid source");
        const int window=args.has("windowMinutes")?int(process_scenario::number(args,"windowMinutes",1,10080)):1440;
        check(fs::is_regular_file(fs::path(project)/".hospital-demo"/"foundation.sqlite"),"Save the working layout first");
        Db db(project,true);
        check(db.query("PRAGMA user_version")=="1","Save the working layout first");
        db.open(true);
        J sourcePresent=J::object();
        auto load=[&](const S& id,J fallback) {
            const auto bytes=db.query("SELECT data FROM documents WHERE id=?",{id});
            sourcePresent.set(id,flag(!bytes.empty()));
            return bytes.empty()?std::move(fallback):J::parse(bytes);
        };
        auto draft=load("draft",J::object());
        auto occupancy=load("occupancy",initialOccupancy());
        auto registry=load("registry",registry::empty());
        auto w=load("work",work::empty());
        auto stock=load("stock",stock::empty());
        auto flow=load("flow",flow::empty());
        auto services=load("services",services::empty());
        auto history=load("history",history::empty());
        const int published=publishedRevision(db);
        db.query("COMMIT");
        auto out=command_center::snapshot(draft,published,occupancy,registry,w,stock,flow,services,history,window);
        out.set("sourcePresent",std::move(sourcePresent));
        out.set("requestedWindowMinutes",n(window));
        return out;
    }
    // Check admission before touching project storage. The existing read transaction
    // captures both layout and flow revisions together; no model writes are allowed.
    if (op == "process_layout_context" || op == "process_layout_compare" || op == "process_layout_optimize") {
        process_layout::admission(args);
        J plan, f;
        int published = 0;
        {
            Db db(project);
            db.open(true);
            published = publishedRevision(db);
            check(published > 0, "Publish the layout before linking scenarios");
            auto bytes = db.query("SELECT data FROM documents WHERE id='draft'");
            plan = layoutRecord(db,published,bytes.empty()?J::object():J::parse(bytes))["plan"];
            bytes = db.query("SELECT data FROM documents WHERE id='flow'");
            f = bytes.empty()?flow::empty():J::parse(bytes);
            db.query("COMMIT");
        }
        const auto rev = f.getInt("revision");
        if (op == "process_layout_context") return process_layout::context(plan,published,rev);
        Floor floor(plan,{});
        if (op == "process_layout_optimize")
            return process_spatial_optimization::execute(args,plan,published,rev,[&](const S& from,const S& to,bool trolley) {
                return flow::route(plan,floor.graph.links,f,from,to,trolley,"patient");
            });
        return process_layout::compare(args,plan,published,rev,[&](const S& from,const S& to,bool trolley) {
            return flow::route(plan,floor.graph.links,f,from,to,trolley,"patient");
        });
    }
    const bool tester = role == "tester";
    const bool reading = op == "read" || op == "validate" || op == "history" || op == "replay" || op == "underlay_get" || op == "occupancy_read" ||
                         op == "layout_list" || op == "layout_get" || op == "layout_published" || op == "layout_scene_status" ||
                         op == "site_route" || op == "site_arrival" || op == "parking_read" ||
                         op == "registry_read" || op == "registry_history" || op == "registry_export" || op == "device_list" || op == "device_journal" ||
                         op == "work_read" || op == "work_board" || op == "flow_read" || op == "flow_route" ||
                         op == "history_list" || op == "history_at" || op == "metrics_read" || op == "forecast_run" ||
                         op == "stock_read" || op == "queue_board" || op == "guest_route" ||
                         op == "schedule_read" || op == "fatigue_read" || op == "services_read" || op == "finance_summary" ||
                         op == "relative_view" || op == "relative_notifications" || op == "relative_diagnostics" ||
                         op == "compare_routes" || op == "training_read" || op == "contacts_trace" || op == "hygiene_read" || op == "climate_read";
    check(reading || role != "observer", "Read-only role");
    // A nurse writes only bed placement in her own department (checked in the registry).
    static const std::set<S> nurseWrites{"placement_set","work_accept","work_start","work_done","work_transfer_request",
        "work_transfer_confirm","work_handover_accept","work_sync","work_client","flow_reserve","flow_issue","flow_return","flow_cancel",
        "stock_use","queue_join","queue_call","voice_propose","voice_confirm","voice_cancel","work_false_alarm",
        "equipment_repair","kitchen_diet_set","kitchen_reconcile","laundry_receive","laundry_send","laundry_return","laundry_issue",
        "training_attempt"};
    check(reading || role != "nurse" || nurseWrites.count(op), "Read-only role");
    if (op == "validate") {
        Floor floor(args["plan"], {});
        auto result = put(J::object(), "issues", floor.graph.issues, "links", floor.graph.links);
        const auto &campus = *floor.campus;
        if (campus.any) result.set("site", campus.summary);
        return result;
    }
    if ((op == "site_route" || op == "site_arrival") && args.has("plan")) {
        shape(args["plan"]);
    }
    Db db(project);
    db.open(reading);
    if (op == "underlay_put" || op == "underlay_get") {
        auto result = rasterOperation(db, op, args);
        db.query("COMMIT");
        return result;
    }
    if (op=="occupancy_read" || op=="occupancy_set") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto draft=bytes.empty()?J::object():J::parse(bytes);
        auto reg=loadRegistry(db);
        const auto who=registry::access(args,reg);
        auto result=occupancyOperation(db,op,args,draft);
        if(!result.getBool("unchanged")) registry::decorateOccupancy(result,draft["plan"],reg,who);
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("schedule_",0)==0 || op=="fatigue_read" || op.rfind("equipment_",0)==0 || op.rfind("kitchen_",0)==0 ||
        op.rfind("laundry_",0)==0 || op.rfind("finance_",0)==0 || op=="services_read" || op.rfind("relative_",0)==0 ||
        op=="hygiene_read" || op=="climate_read" || op=="contacts_trace" || op.rfind("compare_",0)==0 || op.rfind("training_",0)==0) {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=moduleOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",put(J::object(),"schema",n(1),"seed",n(204),"items",J::array())):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("stock_",0)==0 || op.rfind("queue_",0)==0 || op.rfind("voice_",0)==0) {
        auto result=stockOperation(db,op,args);
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("history_",0)==0 || op=="metrics_read" || op=="forecast_run") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=historyOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",J::object()):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("flow_",0)==0 || op=="guest_route") {
        if (args.has("plan")) shape(args["plan"]);
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=flowOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",put(J::object(),"schema",n(1),"seed",n(204),"items",J::array())):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("work_",0)==0) {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=workOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",J::object()):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("device_",0)==0) {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=deviceOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",J::object()):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op.rfind("registry_",0)==0 || op=="placement_set") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=registryOperation(db,op,args,bytes.empty()?put(J::object(),"revision",n(0),"plan",J::object()):J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op=="site_route" || op=="site_arrival" || op=="parking_read" || op=="parking_set") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto draft=bytes.empty()?put(J::object(),"revision",n(0),"plan",put(J::object(),"schema",n(1),"seed",n(204),"items",J::array())):J::parse(bytes);
        J result;
        if (op=="parking_read" || op=="parking_set") result=parkingOperation(db,op,args,draft);
        else {
            const J &plan=args.has("plan")?args["plan"]:draft["plan"];
            Floor floor(plan,{});
            const auto mode=args.getStr("mode","trolley");
            check(mode=="trolley" || mode=="walk","Invalid route mode");
            if (op=="site_route") {
                site::Router router(plan,*floor.campus,floor.graph.links,mode=="trolley");
                result=router.route(label(args,"from"),label(args,"to"));
                result.set("mode",str(mode));
            } else
                result=site::arrival(*floor.campus,floor.graph.links,label(args,"source"),label(args,"code"),label(args,"to"),mode=="trolley");
            result.set("draftRevision",draft["revision"]);
        }
        db.query("COMMIT");
        return result;
    }
    if (op=="layout_scene_status") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=sceneStatus(project,args,bytes.empty()?J::object():J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    if (op=="layout_list" || op=="layout_get" || op=="layout_published" ||
        op=="layout_restore" || op=="layout_publish") {
        auto bytes=db.query("SELECT data FROM documents WHERE id='draft'");
        auto result=layoutOperation(db,project,op,args,bytes.empty()?J::object():J::parse(bytes));
        db.query("COMMIT");
        return result;
    }
    auto result = J::object();
    S run = db.query("SELECT max(id) FROM runs");
    if (op == "read" && args.has("since")) {
        const int expected = integer(args, "run", 1, 10000000);
        const int since = integer(args, "since", 0, 10000000);
        if (run == std::to_string(expected) &&
            db.query("SELECT seq FROM runs WHERE id=?", {run}) == std::to_string(since)) {
            db.query("COMMIT");
            return put(J::object(), "unchanged", flag(true), "run", n(expected), "seq", n(since));
        }
    }
    auto draft = db.query("SELECT data FROM documents WHERE id='draft'");
    int revision = draft.empty() ? 0 : int(J::parse(draft).getInt("revision"));
    if (op == "save" || op == "start" || op == "template") {
        const auto &plan = args["plan"];
        shape(plan);
        checkUnderlays(db, plan);
        check(integer(args, "revision", 0, 10000000) == revision, "Draft changed. Reopen the saved project.");
        if (op == "template") {
            db.query("INSERT OR REPLACE INTO documents VALUES('template',?)", {plan.dump(-1)});
        } else {
            draft=writeDraft(db,draft.empty()?J::object():J::parse(draft),plan,op).dump(-1);
        }
        if (op == "start") {
            auto state = Shift::start(plan, project);
            db.query("INSERT INTO runs(state,seq) VALUES(?,0)", {state.dump(-1)});
            run = db.query("SELECT last_insert_rowid()");
            db.query("INSERT INTO events VALUES(?,0,'demo','@start',?,?)",
                     {run, put(J::object(), "action", str("start"), "plan", plan).dump(-1),
                      utc(std::time(nullptr))});
        }
    }
    if (!draft.empty())
        result.set("draft", J::parse(draft));
    auto saved = db.query("SELECT data FROM documents WHERE id='template'");
    if (!saved.empty())
        result.set("template", J::parse(saved));
    if (op == "history" || op == "replay") {
        check(tester, "Tester required");
        if (args.has("run"))
            run = std::to_string(integer(args, "run", 1, 10000000));
    }
    if (!run.empty()) {
        auto bytes = db.query("SELECT state FROM runs WHERE id=?", {run});
        check(!bytes.empty(), "Unknown run");
        auto seq = std::stoi(db.query("SELECT seq FROM runs WHERE id=?", {run}));
        auto data = J::parse(bytes);
        if (op == "replay" || op == "history") {
            J log = J::array(), replayed;
            for (int i = 0; i <= seq; i++) {
                auto body = J::parse(
                    db.query("SELECT body FROM events WHERE run=? AND seq=?", {run, std::to_string(i)}));
                if (!i)
                    replayed = Shift::start(body["plan"], project);
                else {
                    Shift frame(replayed);
                    frame.command(body);
                    replayed = frame.snapshot(true);
                }
                log.push(put(J::object(), "seq", n(i), "tick", replayed["tick"], "command", body,
                             "receivedAt",
                             str(db.query("SELECT received FROM events WHERE run=? AND seq=?",
                                          {run, std::to_string(i)}))));
            }
            check(canonical(replayed) == canonical(data), "Replay diverged");
            result.set("history", log);
        } else if (op != "read" && op != "save" && op != "template" && op != "start") {
            check(tester || op == "close" || op == "meeting", "Tester required");
            check(integer(args, "run", 1, 10000000) == std::stoi(run), "Stale run");
            J cmd = args;
            for (auto k : {"role", "run", "seq", "source"})
                cmd.erase(k);
            auto source = op == "event" ? "demo" : "operator";
            S key = op == "event" ? label(cmd["event"], "eventId") : label(cmd, "commandId");
            check(key.front() != '@', "Reserved event ID");
            auto request = canonical(cmd).dump(-1);
            auto prior = db.query("SELECT body FROM events WHERE run=? AND source=? AND event_id=?",
                                  {run, source, key});
            if (!prior.empty()) {
                check(prior == request, "Event ID conflict");
                result.set("duplicate", flag(true));
            } else {
                if (args.has("seq"))
                    check(integer(args, "seq", 0, 10000000) == seq, "Stale command");
                Shift world(data);
                world.command(cmd);
                data = world.snapshot(true);
                auto received = utc(std::time(nullptr));
                auto next = std::to_string(++seq);
                db.query("INSERT INTO events VALUES(?,?,?,?,?,?)",
                         {run, next, source, key, request, received});
                db.query("UPDATE runs SET state=?,seq=? WHERE id=?", {data.dump(-1), next, run});
                result.set("receivedAt", str(received));
            }
        }
        // The checkpoint and this bounded tail are read in the same transaction.
        // Only step advances the clock. Walk backwards without replaying a long shift.
        if (tester && op == "read") {
            J recent = J::array();
            auto tick = data.getInt("tick");
            for (int i = seq; i > 0 && i > seq - 10; --i) {
                auto cmd = J::parse(db.query("SELECT body FROM events WHERE run=? AND seq=?",
                                             {run, std::to_string(i)}));
                auto entry = put(J::object(), "seq", n(i), "tick", n(tick), "action", cmd["action"]);
                if (cmd.getStr("action") == "event") {
                    const auto &ev = cmd["event"];
                    put(entry, "type", ev["type"], "id", ev["id"]);
                    for (auto key : {"taskId", "online", "zone"})
                        if (ev["value"].has(key))
                            entry.set(key, ev["value"][key]);
                    if (ev.getStr("type") == "rtls.zone" && tick - eventTick(ev.getStr("occurredAt")) >= 20)
                        entry.set("late", flag(true));
                } else {
                    for (auto key : {"seconds", "id", "taskId", "zone", "enabled"})
                        if (cmd.has(key))
                            entry.set(key, cmd[key]);
                    if (cmd.getStr("action") == "step")
                        tick -= cmd.getInt("seconds");
                }
                recent.push(entry);
            }
            result.set("recent", recent);
        }
        Shift view(data);
        put(result, "state", view.snapshot(false, tester), "run", n(std::stoi(run)), "seq", n(seq));
    } else
        check(op == "read" || op == "save" || op == "template", "Start a shift first");
    db.query("COMMIT");
    return result;
}
} // namespace ward
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API __attribute__((visibility("default")))
#endif
extern "C" API void aiverseBindV1(aiverse::editor::PluginRequest dependency) { ward::medical = dependency; }
extern "C" API void aiverseStudioV1(const char *name, const char *dir, const char *text, void *context,
                                    aiverse::editor::PluginReply reply) {
    using namespace ward;
    try {
        if (!*name) {
            reply(
                context, 0,
                R"([{"name":"hospital_foundation","description":"Offline synthetic floor and shift. Read, validate, save, start, event, step, sample, move, route, bind, revoke, duty, meeting, close, history, replay, template, underlay_put, underlay_get, occupancy_read, occupancy_set, layout_list, layout_get, layout_published, layout_restore, layout_publish, layout_scene_status, site_route, site_arrival, parking_read, parking_set, registry_import, registry_read, registry_history, registry_export, registry_revoke, placement_set, device_list, device_ingest, device_add, device_update, device_assign, device_unassign, device_retire, device_profiles_set, device_config_set, device_alert_ack, device_journal, work_read, work_board, work_step, work_config_set, work_shift_open, work_shift_close, work_handover_accept, work_task_create, work_offer, work_accept, work_start, work_done, work_cancel, work_transfer_request, work_transfer_confirm, work_client, work_sync, flow_read, flow_route, flow_close, flow_open, flow_rule_set, flow_reserve, flow_issue, flow_return, flow_cancel, history_mark, history_list, history_at, metrics_read, forecast_run, process_scenario_run, process_scenario_compare, process_optimize, process_layout_context, process_layout_compare, process_layout_optimize, command_center_read, scenario_report_save, scenario_report_list, scenario_report_get, scenario_report_delete, flow_guest_restrict, guest_route, stock_read, stock_set, stock_use, stock_receive, queue_join, queue_call, queue_board, voice_propose, voice_confirm, voice_cancel, work_false_alarm, device_climate_rule, device_climate_close, schedule_read, schedule_staff_set, schedule_demand_set, schedule_generate, schedule_approve, fatigue_read, equipment_import, equipment_repair, kitchen_diet_set, kitchen_generate, kitchen_reconcile, laundry_receive, laundry_send, laundry_return, laundry_issue, finance_rate_set, finance_summary, services_read, relative_grant, relative_revoke, relative_view, relative_notifications, relative_diagnostics, hygiene_read, climate_read, contacts_trace, compare_routes, compare_variant_save, compare_variant_close, training_scenario_save, training_attempt or training_read. Devices of any vendor connect through DeviceLink JSON profiles. Roles: coordinator and tester see everything, nurse (with staffId) only her department, observer every department with masked names. Site distances, speeds and clearances are configurable synthetic project parameters, not regulations.","schema":{"type":"object","required":["action"],"properties":{"action":{"type":"string"},"role":{"type":"string","enum":["observer","coordinator","tester","nurse","finance","relative"]},"grantId":{"type":"string"},"accessCode":{"type":"string"},"sinceSeq":{"type":"integer"},"fields":{"type":"array","items":{"type":"string"}},"section":{"type":"string","enum":["equipment","kitchen","laundry","finance"]},"targetId":{"type":"string"},"variant":{"type":"string"},"variantPlan":{"type":"object"},"basePlan":{"type":"object"},"trips":{"type":"array"},"steps":{"type":"array"},"responses":{"type":"array"},"gatewayFail":{"type":"boolean"},"version":{"type":"integer"},"qualifications":{"type":"array"},"maxShifts":{"type":"integer"},"vacations":{"type":"array"},"vitalsConsent":{"type":"boolean"},"demand":{"type":"array"},"fromDay":{"type":"integer"},"days":{"type":"integer"},"draftRevision":{"type":"integer"},"items":{"type":"array"},"equipmentId":{"type":"string"},"costCents":{"type":"integer"},"nextCheckMs":{"type":"integer"},"diet":{"type":"string"},"day":{"type":"integer"},"slot":{"type":"string"},"expected":{"type":"integer"},"counted":{"type":"integer"},"batchId":{"type":"string"},"totalCents":{"type":"integer"},"tasks":{"type":"integer"},"windowMs":{"type":"integer"},"gapMs":{"type":"integer"},"nowMs":{"type":"integer"},"continuousLimitMs":{"type":"integer"},"taskLimit":{"type":"integer"},"maxTemperatureCenti":{"type":"integer"},"maxHumidityCenti":{"type":"integer"},"staffId":{"type":"string","description":"Internal staff ID of the nurse making the request"},"importId":{"type":"string"},"staff":{"type":"array"},"episodes":{"type":"array"},"registryRevision":{"type":"integer"},"sinceRegistryRevision":{"type":"integer"},"beforeSeq":{"type":"integer"},"limit":{"type":"integer"},"targetStaffId":{"type":"string"},"placement":{"type":"string","enum":["admit","transfer","release"]},"episodeId":{"type":"string"},"bed":{"type":"string"},"fromBed":{"type":"string"},"devicesRevision":{"type":"integer"},"sinceDevicesRevision":{"type":"integer"},"envelope":{"type":"string","description":"DeviceLink envelope profile ID for device_ingest"},"body":{"description":"Gateway or app upload for device_ingest"},"receiver":{"type":"string"},"timeMs":{"type":"integer"},"identity":{"type":"string"},"kind":{"type":"string","enum":["receiver","badge","band","tag","sensor","watch"]},"label":{"type":"string"},"vendor":{"type":"string"},"model":{"type":"string"},"receiverId":{"type":"string"},"room":{"type":"string"},"type":{"type":"string","enum":["staff","episode","asset","room"]},"target":{"type":"string"},"profiles":{"type":"array"},"profileMode":{"type":"string","enum":["replace","merge"]},"connector":{"type":"string"},"reason":{"type":"string"},"flows":{"type":"array","items":{"type":"string"}},"flow":{"type":"string","enum":["patient","staff","visitor","infectious","clean","dirty","supply"]},"itemId":{"type":"string"},"holderType":{"type":"string","enum":["episode","task"]},"holderId":{"type":"string"},"fromMs":{"type":"integer"},"toMs":{"type":"integer"},"acceptAlternative":{"type":"boolean"},"reservationId":{"type":"string"},"origin":{"type":"string","enum":["demo","bench"]},"rooms":{"type":"array","items":{"type":"string"}},"sku":{"type":"string"},"name":{"type":"string"},"unit":{"type":"string"},"qty":{"type":"integer"},"min":{"type":"integer"},"requestId":{"type":"string"},"point":{"type":"string"},"desk":{"type":"string"},"intent":{"type":"string","enum":["stock_use"]},"micAvailable":{"type":"boolean"},"voiceId":{"type":"string"},"atMs":{"type":"integer"},"seed":{"type":"integer"},"repeats":{"type":"integer"},"scenario":{"type":"object","description":"Synthetic process scenario: horizonMs, pools, jobs"},"baselineScenario":{"type":"object"},"variantScenario":{"type":"object"},"windowMinutes":{"type":"integer","description":"Command Center window in simulated minutes"},"reportId":{"type":"string","description":"Stable scenario report ID"},"request":{"type":"object","description":"Original synthetic comparison or optimization request"},"placements":{"type":"array","description":"Explicit published-room assignments and relocation costs"},"choices":{"type":"array","description":"Explicit resource alternatives for synthetic optimizer"},"limits":{"type":"object","description":"Optimizer objective and hard constraints"},"flowRevision":{"type":"integer"},"poolRooms":{"type":"array","description":"Pool IDs mapped to published room IDs"},"jitterMs":{"type":"integer"},"discharges":{"type":"array"},"arrivals":{"type":"array"},"acceptDemo":{"type":"boolean"},"candidates":{"type":"array","items":{"type":"string"}},"clientId":{"type":"string"},"online":{"type":"boolean"},"shiftId":{"type":"string"},"minutes":{"type":"integer"},"departmentId":{"type":"string"},"title":{"type":"string"},"sinceWorkRevision":{"type":"integer"},"escalateMs":{"type":"integer"},"handoverMs":{"type":"integer"},"cleaningMs":{"type":"integer"},"clientTimeoutMs":{"type":"integer"},"alertSeq":{"type":"integer"},"minRssi":{"type":"integer"},"hysteresisDb":{"type":"integer"},"dwellMs":{"type":"integer"},"staleMs":{"type":"integer"},"lowBatteryPercent":{"type":"integer"},"plan":{"type":"object"},"assetId":{"type":"string"},"mime":{"type":"string"},"pixelWidth":{"type":"integer"},"pixelHeight":{"type":"integer"},"count":{"type":"integer"},"index":{"type":"integer"},"data":{"type":"string"},"revision":{"type":"integer"},"targetRevision":{"type":"integer"},"building":{"type":"string"},"level":{"type":"integer"},"verify":{"type":"boolean"},"beforeRevision":{"type":"integer"},"publishedRevision":{"type":"integer"},"occupancyRevision":{"type":"integer"},"sinceOccupancyRevision":{"type":"integer"},"sinceDraftRevision":{"type":"integer"},"status":{"type":"string","enum":["unknown","free","occupied","closed"]},"run":{"type":"integer"},"seq":{"type":"integer"},"since":{"type":"integer","description":"For read with run, omit the snapshot if its sequence has not changed. Refresh unconditionally when changing roles."},"event":{"type":"object"},"commandId":{"type":"string"},"id":{"type":"string"},"zone":{"type":"string"},"door":{"type":"string","description":"Door code for a 20 second Badge round trip on the supplied path"},"path":{"type":"array","items":{"type":"string"}},"taskId":{"type":"string"},"seconds":{"type":"integer"},"ttl":{"type":"integer"},"owner":{"type":"string"},"enabled":{"type":"boolean"},"from":{"type":"string"},"to":{"type":"string"},"mode":{"type":"string","enum":["trolley","walk"]},"source":{"type":"string","enum":["helipad","ambulance"]},"code":{"type":"string"},"parked":{"type":"integer"},"parkingRevision":{"type":"integer"}}}}])");
            return;
        }
        check(S(name) == "hospital_foundation", "Unknown operation");
        auto response = execute(dir, J::parse(text)).dump(-1);
        reply(context, 0, response.c_str());
    } catch (const std::exception &error) {
        reply(context, 1, error.what());
    } catch (...) {
        reply(context, 1, "Foundation failed");
    }
}
