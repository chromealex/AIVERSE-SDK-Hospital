#include "Shift.h"
#include <filesystem>
#include <memory>
#include <sqlite3.h>

namespace ward {
namespace fs = std::filesystem;
struct Db {
    sqlite3 *handle = nullptr;
    explicit Db(const fs::path &dir) {
        check(dir.is_absolute() && fs::is_directory(dir), "Open a project");
        auto home = dir / ".hospital-demo";
        check(!fs::is_symlink(home), "Invalid store");
        fs::create_directories(home);
        auto file = home / "foundation.sqlite";
        for (auto suffix : {"", "-journal", "-wal", "-shm"})
            check(!fs::is_symlink(file.string() + suffix), "Invalid database");
        auto rc =
            sqlite3_open_v2(file.string().c_str(), &handle,
                            SQLITE_OPEN_READWRITE | SQLITE_OPEN_CREATE | SQLITE_OPEN_FULLMUTEX, nullptr);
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
J execute(const S &project, const J &args) {
    check(args.isObject() && args.dump(-1).size() < 512 * 1024, "Invalid request");
    auto op = label(args, "action"), role = args.getStr("role", "coordinator");
    check(role == "tester" || role == "coordinator" || role == "observer", "Access denied");
    check(args.getStr("source", "demo") == "demo", "Only synthetic demo is enabled");
    const bool tester = role == "tester";
    const bool reading = op == "read" || op == "validate" || op == "history" || op == "replay" || op == "underlay_get";
    check(reading || role != "observer", "Read-only role");
    if (op == "validate") {
        Floor floor(args["plan"], {});
        return put(J::object(), "issues", floor.issues, "links", floor.links);
    }
    Db db(project);
    db.open(reading);
    if (op == "underlay_put" || op == "underlay_get") {
        auto result = rasterOperation(db, op, args);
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
            draft = put(J::object(), "revision", n(++revision), "plan", plan).dump(-1);
            db.query("INSERT OR REPLACE INTO documents VALUES('draft',?)", {draft});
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
                R"([{"name":"hospital_foundation","description":"Offline synthetic floor and shift. Read, validate, save, start, event, step, sample, move, route, bind, revoke, duty, meeting, close, history, replay, template, underlay_put or underlay_get.","schema":{"type":"object","required":["action"],"properties":{"action":{"type":"string"},"role":{"type":"string","enum":["observer","coordinator","tester"]},"plan":{"type":"object"},"assetId":{"type":"string"},"mime":{"type":"string"},"pixelWidth":{"type":"integer"},"pixelHeight":{"type":"integer"},"count":{"type":"integer"},"index":{"type":"integer"},"data":{"type":"string"},"revision":{"type":"integer"},"run":{"type":"integer"},"seq":{"type":"integer"},"since":{"type":"integer","description":"For read with run, omit the snapshot if its sequence has not changed. Refresh unconditionally when changing roles."},"event":{"type":"object"},"commandId":{"type":"string"},"id":{"type":"string"},"zone":{"type":"string"},"door":{"type":"string","description":"Door code for a 20 second Badge round trip on the supplied path"},"path":{"type":"array","items":{"type":"string"}},"taskId":{"type":"string"},"seconds":{"type":"integer"},"ttl":{"type":"integer"},"owner":{"type":"string"},"enabled":{"type":"boolean"}}}}])");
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
