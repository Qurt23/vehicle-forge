// Local experimental capture of actual native skeleton joint positions.
// This observer never sets tasks, transforms, animations or IK targets.
#include <vise_game.hpp>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>

namespace {
using Clock = std::chrono::steady_clock;
using namespace vise::natives;
std::mutex callback_mutex;
const vise_host_api_v1* api{};
vise_handle_t token{};
Clock::time_point next, next_motion;
std::optional<vise::Vec3> previous;
uint64_t last_model{};
uint64_t sample{};
vise_str_view_t view(const char* x) { return {x, std::strlen(x)}; }

constexpr const char* occupant_bones[] = {
    "SKEL_ROOT", "SKEL_Pelvis", "SKEL_Spine_Root", "SKEL_Spine0", "SKEL_Spine1",
    "SKEL_Spine2", "SKEL_Spine3", "SKEL_Neck_1", "SKEL_Head",
    "SKEL_L_Clavicle", "SKEL_L_UpperArm", "SKEL_L_Forearm", "SKEL_L_Hand",
    "SKEL_R_Clavicle", "SKEL_R_UpperArm", "SKEL_R_Forearm", "SKEL_R_Hand",
    "SKEL_L_Thigh", "SKEL_L_Calf", "SKEL_L_Foot", "SKEL_L_Toe0",
    "SKEL_R_Thigh", "SKEL_R_Calf", "SKEL_R_Foot", "SKEL_R_Toe0",
    "IK_L_Hand", "IK_R_Hand", "IK_L_Foot", "IK_R_Foot",
    // Native human skeleton names, also present in the decoded animation-only rig.
    "SKEL_L_Finger00", "SKEL_L_Finger01", "SKEL_L_Finger02",
    "SKEL_L_Finger10", "SKEL_L_Finger11", "SKEL_L_Finger12", "SKEL_L_Finger13",
    "SKEL_L_Finger20", "SKEL_L_Finger21", "SKEL_L_Finger22", "SKEL_L_Finger23",
    "SKEL_L_Finger30", "SKEL_L_Finger31", "SKEL_L_Finger32", "SKEL_L_Finger33",
    "SKEL_L_Finger40", "SKEL_L_Finger41", "SKEL_L_Finger42", "SKEL_L_Finger43",
    "SKEL_R_Finger00", "SKEL_R_Finger01", "SKEL_R_Finger02",
    "SKEL_R_Finger10", "SKEL_R_Finger11", "SKEL_R_Finger12", "SKEL_R_Finger13",
    "SKEL_R_Finger20", "SKEL_R_Finger21", "SKEL_R_Finger22", "SKEL_R_Finger23",
    "SKEL_R_Finger30", "SKEL_R_Finger31", "SKEL_R_Finger32", "SKEL_R_Finger33",
    "SKEL_R_Finger40", "SKEL_R_Finger41", "SKEL_R_Finger42", "SKEL_R_Finger43"
};
constexpr const char* vehicle_bones[] = {
    "seat_dside_f", "seat_pside_f", "seat_base_lf", "seat_base_rf",
    "seat_base_lf_mover", "seat_base_rf_mover", "seat_back_lf", "seat_back_rf",
    "steer_parent", "steer_reach_mover", "steer_rake_mover", "steeringcolumn", "steeringwheel"
};

void append_point(std::string& line, const char* name, const std::optional<vise::Vec3>& position) {
    if (line.back() != '{') line += ',';
    line += '"'; line += name; line += "\":";
    if (!position || !std::isfinite(position->x) || !std::isfinite(position->y) || !std::isfinite(position->z)) {
        line += "null";
        return;
    }
    char coords[128];
    std::snprintf(coords, sizeof(coords), "[%.7g,%.7g,%.7g]", position->x, position->y, position->z);
    line += coords;
}

std::optional<vise::Vec3> local_point(const vise::game::NativeInvoker& inv,
                                      vise::NativeHandle car, vise::Vec3 world) {
    return inv.try_call<vise::Vec3>(ENTITY::GET_OFFSET_FROM_ENTITY_GIVEN_WORLD_COORDS,car,world);
}

std::optional<vise::Vec3> bone_point(const vise::game::NativeInvoker& inv,
                                     vise::NativeHandle car, vise::NativeHandle entity, const char* name) {
    const auto index = inv.try_call<int32_t>(ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME,entity,vise::game::joaat32(name));
    if (!index || *index < 0) return std::nullopt;
    const auto position = inv.try_call<vise::Vec3>(ENTITY::GET_WORLD_POSITION_OF_ENTITY_BONE,entity,*index);
    return position ? local_point(inv,car,*position) : std::nullopt;
}

// Both rotation natives take a vehicle handle, bone index, boolean and rotation order.
// Keep the raw world rotations together with chassis rotation for offline comparison.
std::optional<vise::Vec3> bone_rotation(const vise::game::NativeInvoker& inv,
                                       vise::NativeHandle entity, const char* name, bool drawn) {
    const auto index = inv.try_call<int32_t>(ENTITY::GET_ENTITY_BONE_INDEX_BY_NAME,entity,vise::game::joaat32(name));
    if (!index || *index < 0) return std::nullopt;
    return inv.try_call<vise::Vec3>(drawn ? ENTITY::_GET_LAST_DRAWN_ROTATION_OF_ENTITY_BONE :
        ENTITY::_GET_WORLD_ROTATION_OF_ENTITY_BONE,entity,*index,false,int32_t{0});
}

// Measure signed travel independently of rendered rotations. Store only
// vehicle-relative positions. Each wheel has its own non-rolling reference.
void motion(const vise::game::NativeInvoker& inv, vise::NativeHandle car,
            uint64_t model, Clock::time_point now) {
    constexpr const char* joints[] = {
        "chassis", "steeringwheel", "wheel_lf", "wheel_rf", "wheel_lr", "wheel_rr",
        "caliper_lf", "caliper_rf", "caliper_lr", "caliper_rr"
    };
    const auto position = inv.try_call<vise::Vec3>(ENTITY::GET_ENTITY_COORDS,car,true);
    const auto offset = previous && model==last_model ? local_point(inv,car,*previous) : std::nullopt;
    previous=position;
    last_model=model;
    char header[160];
    const auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count();
    std::snprintf(header,sizeof(header),"[wheel-motion] {\"ms\":%lld,\"vehicle\":\"%016llx\",",
                  static_cast<long long>(ms),static_cast<unsigned long long>(model));
    std::string line(header);
    line += "\"steer\":";
    const auto angle=inv.try_call<float>(VEHICLE::_GET_VEHICLE_STEERING_ANGLE,car);
    line += angle && std::isfinite(*angle) ? std::to_string(*angle) : "null";
    append_point(line,"previous",offset);
    line += ",\"drawn\":{";
    for (const char* joint : joints) append_point(line,joint,bone_rotation(inv,car,joint,true));
    line += "},\"centres\":{";
    for (const char* joint : joints) append_point(line,joint,bone_point(inv,car,car,joint));
    line += "}}";
    api->log(api->ctx,VISE_LOG_INFO,view(line.c_str()));
}

void VISE_CALL observe(void*,double) {
    std::lock_guard lock(callback_mutex);
    if (!api) return;
    const auto now = Clock::now();
    if (now < next_motion) return;
    if (now > next_motion + std::chrono::milliseconds(125)) previous.reset();
    next_motion = now + std::chrono::milliseconds(30);
    const vise::game::NativeInvoker inv(api);
    if (!inv.ready()) return;
    const auto player = vise::game::Player::local(api);
    const auto car = player.current_vehicle(false);
    if (!car.valid() || !car.exists()) { previous.reset(); return; }
    motion(inv,car.handle(),car.model_hash(),now);
    if (now < next) return;
    next = now + std::chrono::seconds(1);
    char header[256];
    std::snprintf(header,sizeof(header),"[occupant-pose] {\"sample\":%llu,\"vehicle\":\"%016llx\",\"speed\":%.5g,\"vehicleJoints\":{",
                  static_cast<unsigned long long>(++sample), static_cast<unsigned long long>(car.model_hash()), car.speed());
    std::string line(header);
    for (const char* name : vehicle_bones) append_point(line,name,bone_point(inv,car.handle(),car.handle(),name));
    line += "},\"steeringAngle\":";
    const auto angle = inv.try_call<float>(VEHICLE::_GET_VEHICLE_STEERING_ANGLE,car.handle());
    if (angle && std::isfinite(*angle)) {
        char value[32]; std::snprintf(value,sizeof(value),"%.7g",*angle); line += value;
    } else line += "null";
    line += ",\"vehicleRotations\":{";
    append_point(line,"steeringWorld",bone_rotation(inv,car.handle(),"steeringwheel",false));
    append_point(line,"steeringDrawn",bone_rotation(inv,car.handle(),"steeringwheel",true));
    append_point(line,"chassisWorld",bone_rotation(inv,car.handle(),"chassis",false));
    append_point(line,"chassisDrawn",bone_rotation(inv,car.handle(),"chassis",true));
    for (const char* name : {"seat_pside_f", "seat_base_rf", "seat_base_rf_mover", "seat_dside_f", "seat_base_lf", "seat_base_lf_mover"})
        append_point(line,name,bone_rotation(inv,car.handle(),name,true));
    line += "},\"occupants\":{";
    for (const int seat : {-1,0}) {
        if (seat == 0) line += ',';
        line += seat == -1 ? "\"driver\":" : "\"passenger\":";
        const auto handle = inv.try_call<vise::NativeHandle>(VEHICLE::GET_PED_IN_VEHICLE_SEAT,car.handle(),static_cast<int32_t>(seat));
        if (!handle || !handle->valid()) { line += "null"; continue; }
        const vise::game::Ped ped(inv,*handle);
        if (!ped.exists()) { line += "null"; continue; }
        char model[128];
        const float heading = std::remainder(ped.heading_rad()-car.heading_rad(), 6.28318530718f);
        std::snprintf(model,sizeof(model),"{\"model\":\"%016llx\",\"headingRad\":",static_cast<unsigned long long>(ped.model_hash()));
        line += model;
        if (std::isfinite(heading)) {
            char value[32]; std::snprintf(value,sizeof(value),"%.7g",heading); line += value;
        } else line += "null";
        line += ",\"joints\":{";
        const auto origin = inv.try_call<vise::Vec3>(ENTITY::GET_ENTITY_COORDS,*handle,true);
        append_point(line,"origin",origin ? local_point(inv,car.handle(),*origin) : std::nullopt);
        for (const char* name : occupant_bones) append_point(line,name,bone_point(inv,car.handle(),*handle,name));
        line += "}}";
    }
    line += "}}";
    api->log(api->ctx,VISE_LOG_INFO,view(line.c_str()));
}
}
VISE_PLUGIN_ENTRY(const vise_host_api_v1* host,vise_plugin_info_v1* info) {
    if (!vise_host_compatible(host)) return VISE_ERR_ABI_MISMATCH;
    if (!info || !host->register_tick || !host->unregister_tick || !host->log) return VISE_ERR_INVALID_ARG;
    {
        std::lock_guard lock(callback_mutex);
        if (api) return VISE_ERR_ALREADY_REGISTERED;
        sample=0; next={}; next_motion={}; previous.reset(); api=host;
    }
    *info={sizeof(*info),VISE_ABI_MAJOR,VISE_ABI_MINOR,view("occupant-pose-observer"),view("1"),view("Occupant pose observer")};
    const auto result=host->register_tick(host->ctx,observe,nullptr,&token);
    if (result!=VISE_OK) { std::lock_guard lock(callback_mutex); api=nullptr; }
    return result;
}
VISE_PLUGIN_SHUTDOWN(const vise_host_api_v1*) {
    const vise_host_api_v1* host;
    { std::lock_guard lock(callback_mutex); host=api; api=nullptr; }
    if (host) host->unregister_tick(host->ctx,token);
}
