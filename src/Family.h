#pragma once
// D06 · invited relative's cabinet and local notifications. A relative holds a grant for one episode with explicit
// fields (status, department, bed, room); every read checks the grant and its access code, so a revoked grant or a
// lost connection hides the card on the next poll. Notifications and diagnostics carry no personal data: a kind and
// a sequence number only.
#include "Registry.h"

namespace ward::family {

inline J empty() { return put(J::object(), "schema", n(1), "revision", n(0), "next", n(1), "grants", J::object()); }
inline const std::set<S> &fields() {
    static const std::set<S> f{"status", "department", "bed", "room"};
    return f;
}
inline S code(const S &grant, int64_t salt) { // synthetic access code, not a credential for real deployments
    uint64_t h = 1469598103934665603ull ^ uint64_t(salt);
    for (char c : grant) h = (h ^ uint8_t(c)) * 1099511628211ull;
    static const char *d = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    S out;
    for (int i = 0; i < 8; ++i) { out += d[h % 32]; h /= 32; }
    return out;
}
inline const J &grantFor(const J &f, const J &args) {
    const auto id = label(args, "grantId");
    check(f["grants"].has(id), "Access denied");
    const auto &g = f["grants"][id];
    check(g.getStr("code") == args.getStr("accessCode"), "Access denied");
    check(!g.getBool("revoked"), "Access revoked");
    return g;
}
inline J command(J &f, const S &op, const J &args, const registry::Access &a, const J &reg) {
    check(a.full(), "Coordinator required");
    auto result = J::object();
    if (op == "relative_grant") {
        const auto e = label(args, "episodeId");
        check(reg["episodes"].has(e) && reg["episodes"][e].getStr("status") == "active", "Unknown or discharged episode");
        auto list = J::array();
        for (auto &x : args["fields"].items()) { check(fields().count(x.str()), "Unknown field"); list.push(x); }
        const auto id = "G" + std::to_string(f.getInt("next"));
        f.set("next", n(f.getInt("next") + 1));
        const auto c = code(id, f.getInt("revision") * 7919 + int64_t(reg["episodes"].size()));
        f.member("grants").set(id, put(J::object(), "id", str(id), "episodeId", str(e), "fields", list, "code", str(c),
                                       "revoked", flag(false), "seenSeq", n(0)));
        put(result, "grantId", str(id), "accessCode", str(c));
    } else if (op == "relative_revoke") {
        const auto id = label(args, "grantId");
        check(f["grants"].has(id), "Unknown grant");
        f.member("grants").member(id).set("revoked", flag(true));
    } else throw std::invalid_argument("Unknown relative operation");
    f.set("revision", n(f.getInt("revision") + 1));
    return result;
}
inline J view(const J &f, const J &args, const J &reg, const J &devices) {
    const auto &g = grantFor(f, args);
    const auto &e = reg["episodes"][g.getStr("episodeId")];
    auto out = put(J::object(), "grantId", g["id"]);
    for (auto &x : g["fields"].items()) {
        const auto k = x.str();
        if (k == "status") out.set("status", e["status"]);
        if (k == "department") out.set("departmentId", e["departmentId"]);
        if (k == "bed" && e.has("bed")) out.set("bed", e["bed"]);
        if (k == "room")
            for (auto &[id, d] : devices["devices"].members())
                if (d["assignedTo"].getStr("type") == "episode" && d["assignedTo"].getStr("id") == g.getStr("episodeId") && d.has("presence"))
                    out.set("room", d["presence"]["zone"]);
    }
    return out;
}
// Status changes of the episode as anonymous notices: {seq, kind}. No names, beds or departments.
inline J notifications(const J &f, const J &args, const J &reg) {
    const auto &g = grantFor(f, args);
    const auto since = args.getInt("sinceSeq", 0);
    auto list = J::array();
    for (auto &j : reg["journal"].items())
        if (j.getStr("episodeId") == g.getStr("episodeId") && j.getInt("seq") > since)
            list.push(put(J::object(), "seq", j["seq"], "kind", str(j.getStr("kind") == "release" ? "discharged" : "status-changed")));
    return put(J::object(), "notifications", list);
}
inline J diagnostics(const J &f) {
    int active = 0, revoked = 0;
    for (auto &[id, g] : f["grants"].members()) (g.getBool("revoked") ? revoked : active)++;
    return put(J::object(), "activeGrants", n(active), "revokedGrants", n(revoked));
}

} // namespace ward::family
