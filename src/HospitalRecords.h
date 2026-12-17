#pragma once
#include "engine/core/ECS.h"
#include "engine/data/Json.h"
#include <algorithm>
#include <map>
#include <ranges>
#include <string>
#include <utility>
#include <vector>

namespace ward::records {
// Payloads retain schema-1 extension fields. Only entity handles live in the
// indices. Object insertion order is observable in dispatch, views and replay.
template<class Tag> struct Row {
    aiverse::Entity owner;
    std::string id;
    aiverse::Json fields;
};

template<class Tag> class Table {
    using Entity = aiverse::Entity;
    using Json = aiverse::Json;
    using Component = Row<Tag>;
    aiverse::World &world;
    Entity owner;
    std::map<std::string, Entity> byId;
    std::vector<Entity> order;
public:
    Table(aiverse::World &world, Entity owner, Json &input) : world(world), owner(owner) {
        if (!input.isObject()) throw std::invalid_argument("Invalid Hospital record collection");
        order.reserve(input.size());
        for (auto &[id, fields] : input.membersMut()) {
            if (has(id)) throw std::invalid_argument("Duplicate Hospital record ID");
            set(id, std::move(fields));
        }
        input = Json::object();
    }
    Table(const Table &) = delete;
    size_t size() const { return order.size(); }
    bool has(const std::string &id) const { return byId.contains(id); }
    Entity entity(const std::string &id) const { return byId.at(id); }
    const Json &at(const std::string &id) const {
        return world.tryGetConst<Component>(entity(id))->fields;
    }
    Json &edit(const std::string &id) { return world.get<Component>(entity(id)).fields; }
    Json &ensure(const std::string &id) {
        if (!has(id)) set(id, Json::object());
        return edit(id);
    }
    void set(const std::string &id, Json fields) {
        if (has(id)) { edit(id) = std::move(fields); return; }
        auto e = world.create();
        world.add<Component>(e, Component{owner, id, std::move(fields)});
        byId.emplace(id, e);
        order.push_back(e);
    }
    void erase(const std::string &id) {
        auto it = byId.find(id);
        if (it == byId.end()) return;
        auto e = it->second;
        byId.erase(it);
        std::erase(order, e);
        world.destroy(e);
    }
    void eraseFirst() { erase(world.tryGetConst<Component>(order.front())->id); }
    auto rows() const {
        return order | std::views::transform([this](Entity e) {
            const auto &r = *world.tryGetConst<Component>(e);
            return std::pair<const std::string &, const Json &>{r.id, r.fields};
        });
    }
    auto writable() {
        return order | std::views::transform([this](Entity e) {
            auto &r = world.get<Component>(e);
            return std::pair<const std::string &, Json &>{r.id, r.fields};
        });
    }
    Json save() const {
        Json out = Json::object();
        auto &entries = out.membersMut();
        entries.reserve(size());
        for (auto [id, fields] : rows()) entries.emplace_back(id, fields);
        return out;
    }
};
} // namespace ward::records
