#include "vehicle_lifecycle.hpp"
#include <cstdio>

namespace {
using namespace vise::natives;
constexpr uint64_t model = 0x7d409a35dad5745bULL;
constexpr vise::NativeHandle entity{123, 456};
struct Context {
    uint64_t model_hash = model;
    bool exists = true;
    bool available = true;
    bool release_available = false;
    vise::NativeHandle seated{};
    int acquires{}, releases{}, deletes{};
};

vise_status_t VISE_CALL capability(void*, vise_str_view_t, int32_t* yes) {
    *yes = 1;
    return VISE_OK;
}

vise_status_t VISE_CALL invoke(void* opaque, uint64_t native, vise_native_ctx_v1* call) {
    auto& c = *static_cast<Context*>(opaque);
    if (!c.available) return VISE_ERR_NOT_SUPPORTED;
    call->return_count = 1;
    if (native == STREAMING::IS_MODEL_VALID || native == STREAMING::IS_MODEL_A_VEHICLE)
        call->returns[0] = call->args[0] == model;
    else if (native == STREAMING::REQUEST_MODEL) ++c.acquires;
    else if (native == STREAMING::SET_MODEL_AS_NO_LONGER_NEEDED) {
        if (!c.release_available) return VISE_ERR_NOT_SUPPORTED;
        ++c.releases;
    } else if (native == ENTITY::DOES_ENTITY_EXIST) call->returns[0] = c.exists;
    else if (native == ENTITY::GET_ENTITY_MODEL) call->returns[0] = c.model_hash;
    else if (native == PED::GET_VEHICLE_PED_IS_USING) {
        call->return_count = 2;
        call->returns[0] = c.seated.lo;
        call->returns[1] = c.seated.hi;
    } else if (native == ENTITY::DELETE_ENTITY) {
        if (call->arg_count != 1) return VISE_ERR_INVALID_ARG;
        auto& handle = *reinterpret_cast<vise::NativeHandle*>(call->args[0]);
        if (handle.lo != entity.lo || handle.hi != entity.hi) return VISE_ERR_INVALID_ARG;
        handle = {};
        ++c.deletes;
    } else return VISE_ERR_NOT_SUPPORTED;
    return VISE_OK;
}
}

#define CHECK(x) do { if (!(x)) { std::fprintf(stderr,"failed at line %d\n",__LINE__); return 1; } } while (false)
int main() {
    Context c;
    vise_host_api_v1 host{};
    host.size = sizeof(host);
    host.ctx = &c;
    host.query_capability = capability;
    host.invoke_native = invoke;
    vise::game::NativeInvoker inv(&host);
    vehicle_sdk::ModelRequest request;
    CHECK(!request.acquire(inv, 99));
    CHECK(request.acquire(inv, model) && request.acquire(inv, model) && c.acquires == 1);
    CHECK(!request.release(inv));
    c.release_available = true;
    CHECK(request.release(inv) && request.release(inv) && c.releases == 1);
    vehicle_sdk::SpawnedVehicle spawned;
    using State = vehicle_sdk::EntityState;
    CHECK(!spawned.track_result(inv, entity, 99));
    CHECK(spawned.track_result(inv, entity, model));
    c.seated = {entity.lo, entity.hi + 1};
    CHECK(spawned.entered(inv, {1,2}) == false);
    c.seated = entity;
    CHECK(spawned.entered(inv, {1,2}) == true);
    c.available = false;
    CHECK(spawned.erase(inv) == State::unknown && c.deletes == 0);
    c.available = true;
    CHECK(spawned.erase(inv) == State::present);
    CHECK(spawned.erase(inv) == State::present && c.deletes == 1);
    c.exists = false;
    CHECK(spawned.erase(inv) == State::absent);
    c.exists = true;
    CHECK(spawned.track_result(inv, entity, model));
    c.model_hash = 99;
    CHECK(spawned.erase(inv) == State::different_model && c.deletes == 1);
}
