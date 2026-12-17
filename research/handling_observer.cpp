// Experimental read-only vehicle telemetry. Enable by building and loading this plugin locally.
#include <vise_game.hpp>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <mutex>

namespace {
std::mutex callback_mutex;
const vise_host_api_v1* api{};
bool occupied{};
vise_handle_t token{};
using Clock=std::chrono::steady_clock;
Clock::time_point next;
vise_str_view_t view(const char* x){return {x,std::strlen(x)};}

void VISE_CALL observe(void*,double) {
    std::lock_guard lock(callback_mutex);
    if (!api) return;
    auto now=Clock::now();
    if(now<next)return;
    next=now+std::chrono::milliseconds(500);
    auto player=vise::game::Player::local(api);
    auto car=player.current_vehicle(false);
    if(!car.valid() || !car.exists()){
        if(occupied)api->log(api->ctx,VISE_LOG_INFO,view("[handling] left vehicle"));
        occupied=false;
        return;
    }
    occupied=true;
    auto xyz=car.coords();
    char line[256];
    std::snprintf(line,sizeof(line),"[handling] ms=%lld model=%016llx speed=%.3f xyz=%.2f,%.2f,%.2f",
        (long long)std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count(),
        static_cast<unsigned long long>(car.model_hash()),car.speed(),xyz.x,xyz.y,xyz.z);
    api->log(api->ctx,VISE_LOG_INFO,view(line));
}
}
VISE_PLUGIN_ENTRY(const vise_host_api_v1* host,vise_plugin_info_v1* info){
    if(!vise_host_compatible(host))return VISE_ERR_ABI_MISMATCH;
    if(!info || !host->register_tick || !host->unregister_tick || !host->log)return VISE_ERR_INVALID_ARG;
    {
        std::lock_guard lock(callback_mutex);
        if(api)return VISE_ERR_ALREADY_REGISTERED;
        occupied = false;
        next = {};
        api = host;
    }
    *info={sizeof(*info),VISE_ABI_MAJOR,VISE_ABI_MINOR,view("handling-observer"),view("1"),view("Handling observer")};
    auto result=host->register_tick(host->ctx,observe,nullptr,&token);
    if(result!=VISE_OK) {
        std::lock_guard lock(callback_mutex);
        api = nullptr;
    }
    return result;
}
VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1*){
    const vise_host_api_v1* host;
    {
        std::lock_guard lock(callback_mutex);
        host = api;
        api = nullptr;
    }
    if(host)host->unregister_tick(host->ctx,token);
}
