#pragma once

#include <vise_game.hpp>
#include <optional>

namespace vehicle_sdk {

// Call on the VISE script tick. Keep the model request until release succeeds.
class ModelRequest {
public:
    bool acquire(const vise::game::NativeInvoker& inv, uint64_t model) {
        if (held_) return held_ == model;
        vise::game::World world(inv.host());
        if (!model || !world.is_model_valid(model) || !world.is_model_vehicle(model) ||
            !world.request_model(model)) return false;
        held_ = model;
        return true;
    }

    bool release(const vise::game::NativeInvoker& inv) {
        if (!held_) return true;
        if (!vise::game::World(inv.host()).release_model(held_)) return false;
        held_ = 0;
        return true;
    }

    ModelRequest() = default;
    ModelRequest(const ModelRequest&) = delete;
    ModelRequest& operator=(const ModelRequest&) = delete;
private:
    uint64_t held_{};
};

enum class EntityState { unknown, absent, present, different_model };

class SpawnedVehicle {
public:
    // The creation backend must return this exact handle, or the caller must
    // have separately established ownership. A nearby model match alone is
    // insufficient grounds to delete an entity.
    bool track_result(const vise::game::NativeInvoker& inv, vise::NativeHandle entity, uint64_t model) {
        if (entity_.valid() || !model || inspect(inv, entity, model) != EntityState::present) return false;
        entity_ = entity;
        model_ = model;
        return true;
    }

    static EntityState inspect(const vise::game::NativeInvoker& inv, vise::NativeHandle entity, uint64_t model) {
        if (!entity.valid()) return EntityState::absent;
        auto exists = inv.try_call<bool>(vise::natives::ENTITY::DOES_ENTITY_EXIST, entity);
        if (!exists) return EntityState::unknown;
        if (!*exists) return EntityState::absent;
        auto hash = inv.try_call<uint64_t>(vise::natives::ENTITY::GET_ENTITY_MODEL, entity);
        if (!hash) return EntityState::unknown;
        return *hash == model ? EntityState::present : EntityState::different_model;
    }

    static std::optional<vise::NativeHandle> nearby(const vise::game::NativeInvoker& inv,
                                                    vise::Vec3 position, uint64_t model) {
        return inv.try_call<vise::NativeHandle>(vise::natives::VEHICLE::GET_CLOSEST_VEHICLE,
                                                position, 30.f, model, 70);
    }

    std::optional<bool> entered(const vise::game::NativeInvoker& inv, vise::NativeHandle ped) const {
        if (!ped.valid() || !entity_.valid()) return std::nullopt;
        if (inspect(inv, entity_, model_) != EntityState::present) return std::nullopt;
        auto current = inv.try_call<vise::NativeHandle>(vise::natives::PED::GET_VEHICLE_PED_IS_USING, ped, false);
        if (!current) return std::nullopt;
        return current->lo == entity_.lo && current->hi == entity_.hi;
    }

    // Poll on successive ticks. Retain the original GUID while deletion is
    // pending: DELETE_ENTITY may clear its in/out handle before removal.
    EntityState erase(const vise::game::NativeInvoker& inv) {
        auto state = inspect(inv, entity_, model_);
        if (state == EntityState::absent || state == EntityState::different_model) {
            entity_ = {};
            deleting_ = false;
        } else if (state == EntityState::present && !deleting_) {
            auto argument = entity_;
            if (!vise::game::Entity::delete_entity_safe(inv, argument)) return EntityState::unknown;
            deleting_ = true;
        }
        return state;
    }

    SpawnedVehicle() = default;
    SpawnedVehicle(const SpawnedVehicle&) = delete;
    SpawnedVehicle& operator=(const SpawnedVehicle&) = delete;
private:
    vise::NativeHandle entity_{};
    uint64_t model_{};
    bool deleting_{};
};

// Read-only correlation for backends that return a request ID instead of an
// entity handle. Sample immediately before submit, then poll on the script
// tick after acceptance. A match is observational and carries no ownership.
class SpawnObservation {
public:
    bool begin(const vise::game::NativeInvoker& inv, vise::Vec3 position, uint64_t model) {
        model_ = 0;
        if (!model) return false;
        auto prior = SpawnedVehicle::nearby(inv, position, model);
        if (!prior || prior->valid()) return false;
        position_ = position;
        model_ = model;
        return true;
    }

    std::optional<vise::NativeHandle> poll(const vise::game::NativeInvoker& inv) const {
        if (!model_) return std::nullopt;
        auto handle = SpawnedVehicle::nearby(inv, position_, model_);
        if (!handle || !handle->valid() ||
            SpawnedVehicle::inspect(inv, *handle, model_) != EntityState::present)
            return std::nullopt;
        return handle;
    }

private:
    uint64_t model_{};
    vise::Vec3 position_{};
};

} // namespace vehicle_sdk
