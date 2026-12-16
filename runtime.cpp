#include "vehicle_lifecycle.hpp"
#include <cstring>
#include <cstdio>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <cstdlib>

namespace registry { bool fragment_module(); bool classify(const char*); void start(); void stop(); void compare_on_tick(const vise_host_api_v1*); }
namespace {
const vise_host_api_v1* api{};
vise_handle_t tick{};
bool recorded{};
bool load_pending{};
vehicle_sdk::ModelRequest model_request;
std::chrono::steady_clock::time_point deadline{};
vise_str_view_t view(const char* s) { return {s, std::strlen(s)}; }

// Optional offline world control. Run only on a game tick, after the
// inspection runner supplies the stock hashes for this session.
static void check_world_controls(vise::game::World& world) {
    const char* path = std::getenv("VEHICLE_SDK_WORLD_CONTROL");
    static unsigned batch = 0;
    static std::ifstream input;
    static std::ofstream output;
    if (!path || batch >= 2) return;
    const auto request = std::string(path) + (batch ? ".post" : "");
    if (!input.is_open()) {
        input.open(request);
        if (!input) return;
        output.open(request + ".results");
        if (!output) { batch = 2; return; }
    }
    for (unsigned i = 0; i < 8; ++i) {
        uint64_t hash;
        if (!(input >> std::hex >> hash)) {
            output.close();
            input.close();
            ++batch;
            return;
        }
        output << std::hex << hash << " " << world.is_model_valid(hash)
               << " " << world.is_model_vehicle(hash) << "\n";
    }
    output.flush();
}

void VISE_CALL check_models(void*, double) {

    if (std::getenv("VEHICLE_SDK_MODULE_ONLY")) {
        static auto next = std::chrono::steady_clock::time_point{};
        const auto now = std::chrono::steady_clock::now();
        if (!recorded && now >= next) {
            next = now + std::chrono::seconds(1);
            recorded = registry::fragment_module();
        }
        return;
    }
    if (const char* path = std::getenv("VEHICLE_SDK_CLASSIFY_ONLY")) {
        if (!recorded) recorded = registry::classify(path);
        return;
    }
    vise::game::World world(api);
    check_world_controls(world);
    constexpr auto stock = vise::game::model_hash64("banshee");
    if (load_pending) {
        const bool loaded = world.has_model_loaded(vise::game::model_hash64("phoenix"));
        if (!loaded && std::chrono::steady_clock::now() < deadline) return;
        api->log(api->ctx, VISE_LOG_INFO, view(loaded ? "[vehicle-sdk] Phoenix HAS_MODEL_LOADED=true" : "[vehicle-sdk] Phoenix load timeout"));
        if (loaded && std::getenv("VEHICLE_SDK_INSPECTION_GATE")) {
            load_pending = false;
            api->log(api->ctx, VISE_LOG_INFO, view("[vehicle-sdk] Phoenix held for inspection"));
            return;
        }
        const bool released = model_request.release(vise::game::NativeInvoker(api));
        api->log(api->ctx, VISE_LOG_INFO, view(released ? "[vehicle-sdk] Phoenix release dispatched" : "[vehicle-sdk] Phoenix release failed"));
        load_pending = !released;
        if (!released) return;
    }
    if (recorded) {
        static unsigned checks{};
        static std::chrono::steady_clock::time_point next{};
        auto now = std::chrono::steady_clock::now();
        if (checks < 8 && now >= next) {
            registry::compare_on_tick(api);
            ++checks;
            next = now + std::chrono::seconds(checks < 3 ? 2 : 8);
        }
        return;
    }
    static_assert(stock == 0x4892BE1F9E76DE37ULL);
    if (!world.is_model_valid(stock) || !world.is_model_vehicle(stock)) return;

    constexpr auto reference = vise::game::model_hash64("phoenix");
    if (!world.is_model_valid(reference) || !world.is_model_vehicle(reference)) return;
    if (const char* marker = std::getenv("VEHICLE_SDK_LOAD_GATE")) {
        static auto next_check = std::chrono::steady_clock::time_point{};
        const auto now = std::chrono::steady_clock::now();
        if (now < next_check) return;
        next_check = now + std::chrono::milliseconds(250);
        std::error_code ec;
        if (!std::filesystem::is_regular_file(marker, ec)) return;
        api->log(api->ctx, VISE_LOG_INFO, view("[vehicle-sdk] post-binding load gate opened"));
    }
    recorded = true;
    vise::game::NativeInvoker inv(api);
    auto klass = inv.call<int32_t>(vise::natives::VEHICLE::GET_VEHICLE_CLASS_FROM_NAME, stock);
    char message[100];
    std::snprintf(message, sizeof(message), "[vehicle-sdk] Banshee native vehicle class=%d", klass);
    api->log(api->ctx, VISE_LOG_INFO, view(message));
    api->log(api->ctx, VISE_LOG_INFO, view("[vehicle-sdk] stock banshee valid and classified as vehicle"));
    const bool resident = world.has_model_loaded(reference);
    api->log(api->ctx, VISE_LOG_INFO, view(resident ? "[vehicle-sdk] Phoenix initially resident" : "[vehicle-sdk] Phoenix initially unloaded"));
    load_pending = model_request.acquire(inv, reference);
    api->log(api->ctx, VISE_LOG_INFO, view(load_pending ? "[vehicle-sdk] Phoenix request dispatched" : "[vehicle-sdk] Phoenix request failed"));
    deadline = std::chrono::steady_clock::now() + std::chrono::seconds(30);
    const auto test = vise::game::model_hash64("sdk_test_vehicle_001");
    const bool valid = world.is_model_valid(test);
    api->log(api->ctx, VISE_LOG_INFO, view(valid ? "[vehicle-sdk] test model valid" : "[vehicle-sdk] test model lookup false"));
}
}
VISE_PLUGIN_ENTRY(const vise_host_api_v1* host, vise_plugin_info_v1* info) {
    if (!vise_host_compatible(host)) return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->register_tick || !host->unregister_tick || !host->log)
        return VISE_ERR_INVALID_ARG;
    if (api) return VISE_ERR_ALREADY_REGISTERED;
    *info = {sizeof(*info), VISE_ABI_MAJOR, VISE_ABI_MINOR, view("vehicle-sdk"), view("0.1"), view("Vehicle SDK")};
    api = host;
    recorded = false;
    load_pending = false;
    auto status = host->register_tick(host->ctx, check_models, nullptr, &tick);
    if (status != VISE_OK) api = nullptr; else registry::start();
    return status;
}
VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1*) {
    registry::stop();
    if (api) api->unregister_tick(api->ctx, tick);
    api = nullptr;
}








