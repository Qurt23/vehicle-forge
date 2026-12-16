#include <windows.h>
#include <vise_game.hpp>
#include <array>
#include <charconv>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <thread>
#include <vector>

namespace registry {
namespace fs = std::filesystem;
using namespace std::chrono_literals;
static std::jthread worker;

static bool read_bytes(uintptr_t address, void* dest, size_t count) {
    SIZE_T got{};
    return ReadProcessMemory(GetCurrentProcess(), reinterpret_cast<void*>(address),
                             dest, count, &got) && got == count;
}
template<class T> bool read(uintptr_t address, T& dest) {
    return read_bytes(address, &dest, sizeof(dest));
}

// Use the host's target match. Recheck the mapped PE identity for this session.
static uintptr_t resolve(const fs::path& dir) {
    std::ifstream log(dir / "vise.log");
    std::string line;
    uintptr_t base{};
    while (std::getline(log,line)) {
        if (line.find("matched target image: build='1.0.2.1' executable='game_scarlett_master.exe'") == line.npos) continue;
        auto at = line.find("base=0x");
        if (at != line.npos) std::from_chars(line.data()+at+7,line.data()+line.size(),base,16);
    }
    IMAGE_DOS_HEADER dos{};
    IMAGE_NT_HEADERS64 nt{};
    if (!base || !read(base,dos) || dos.e_magic != IMAGE_DOS_SIGNATURE ||
        dos.e_lfanew < 0 || dos.e_lfanew > 65536 || !read(base+dos.e_lfanew,nt) ||
        nt.Signature != IMAGE_NT_SIGNATURE || nt.FileHeader.TimeDateStamp != 0x6AF783D4 ||
        nt.OptionalHeader.SizeOfImage != 0x0B06D000) return 0;
    return base;
}

static void sample(const fs::path& dir, unsigned seq) {
    auto base=resolve(dir);
    uintptr_t slots{}, bits{};
    uint32_t cap{}, stride{}, occupied{}, failures{};
    bool layout = base && read(base+0x076D5C98,slots) && read(base+0x076D5CA0,stride) &&
        read(base+0x076D5CA8,cap) && read(base+0x076D5CC0,bits) &&
        slots && bits && cap && cap <= 0x3fffff && stride >= sizeof(uintptr_t) && stride <= 4096;
    std::ostringstream vehicles;
    bool first=true, stock=false;
    std::vector<unsigned char> bitmap;
    if (layout) {
        bitmap.resize((cap+7)/8);
        layout=read_bytes(bits,bitmap.data(),bitmap.size());
    }
    if (layout) {
        for (uint32_t slot=0;slot<cap;++slot) {
            if (!(bitmap[slot/8] & (1u<<(slot%8)))) continue;
            ++occupied;
            uintptr_t model{};
            uint8_t type{};
            uint64_t hash{};
            if (!read(slots+uintptr_t(slot)*stride,model) || !model || !read(model+0x99,type)) { ++failures; continue; }
            if ((type&7)!=5) continue;
            if (!read(model+0x60,hash) || !hash) { ++failures; continue; }
            if (!first) vehicles << ',';
            first=false;
            stock |= hash==0x4892BE1F9E76DE37ULL;
            vehicles << "{\"slot\":" << slot << ",\"type\":5,\"hash\":\"" << std::hex << hash << std::dec << "\"}";
        }
    }
    std::ofstream out(dir / ("vehicle-registry-"+std::to_string(GetCurrentProcessId())+"-"+std::to_string(seq)+".json"));
    out << "{\"utcMs\":" << std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::system_clock::now().time_since_epoch()).count() << ",\"sample\":" << seq << ",\"profileMatched\":" << (base?"true":"false")
        << ",\"layoutReadable\":" << (layout?"true":"false") << ",\"capacity\":" << cap
        << ",\"occupied\":" << occupied << ",\"readFailures\":" << failures
        << ",\"bansheePresent\":" << (stock?"true":"false") << ",\"vehicles\":[" << vehicles.str() << "]}";
}
bool fragment_module() {
    HMODULE own{};
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            reinterpret_cast<LPCWSTR>(&fragment_module), &own)) return false;
    wchar_t path[32768]{};
    if (!GetModuleFileNameW(own,path,32768)) return false;
    const auto dir = fs::path(path).parent_path().parent_path();
    const auto base = resolve(dir);
    if (!base) return false;
    using GetModule = void* (*)(uint32_t);
    const bool packages = GetEnvironmentVariableW(L"VEHICLE_SDK_PACKAGE_INFO", nullptr, 0) != 0;
    const uint32_t type_id = packages ? 11u : 3u;
    auto mod = reinterpret_cast<GetModule>(base+0x055aec90)(type_id);
    if (!mod) return false;
    const auto addr = reinterpret_cast<uintptr_t>(mod);
    uintptr_t table{}, uses64{}, find{};
    uint32_t first{}, version{};
    if (!read(addr,table) || !read(addr+8,first) || !read(addr+0x2c,version) ||
        !read(table+0xc8,uses64) || !read(table+0x10,find)) return false;
    if (uses64<base || find<base || uses64-base>=0x0b06d000 || find-base>=0x0b06d000) return false;
    struct Key { uint32_t kind, pad; uint64_t hash; };
    const bool wide = reinterpret_cast<uint8_t (*)(void*)>(uses64)(mod) != 0;
    std::ostringstream result;
    result << "{\"typeId\":" << type_id << ",\"baseIndex\":" << first << ",\"expectedVersion\":" << version
           << ",\"usesHash64\":" << (wide?"true":"false") << ",\"entries\":[";
    bool comma=false;
    const std::array<const char*,3> names = packages ?
        std::array{"phoenix/vehicleinfostr","phoenix/hullinfo","phoenix/handlinginfo"} :
        std::array{"phoenix","phoenix_hi","phoenix_mid"};
    for (const char* name : names) {
        uint32_t joaat=0;
        for (const char* c=name;*c;++c) {joaat+=static_cast<unsigned char>(*c);joaat+=joaat<<10;joaat^=joaat>>6;}
        joaat+=joaat<<3;joaat^=joaat>>11;joaat+=joaat<<15;
        Key key{wide?4u:3u,0,wide?vise::game::model_hash64(name):joaat};
        uint32_t local=0x3fffff, index=0xffffffff;
        reinterpret_cast<void (*)(void*,uint32_t*,const Key*)>(find)(mod,&local,&key);
        if (local==0x3fffff) return false;
        reinterpret_cast<uint32_t* (*)(uint32_t,uint32_t*,uint32_t)>(base+0x04d9edb0)(first,&index,local);
        if(comma) result << ',';
        comma=true;
        std::ofstream observation(dir/("handle-check-"+std::to_string(GetCurrentProcessId())+"-"+fs::path(name).filename().string()+".txt"));
        observation << "streamIndex=" << index << "\n";
        const auto slot = index & 0x0fffffffu;
        uintptr_t handleTable{}, collectionRegistry{};
        uint32_t handle{};
        if (slot==0x0fffffffu || !read(base+0x0abcc598,handleTable) || !handleTable ||
            !read(handleTable+sizeof(uint32_t)*uintptr_t(slot),handle) || !(handle>>16) ||
            !read(base+0x098d4b30,collectionRegistry) || !collectionRegistry) return false;
        observation << "handle=" << std::hex << handle << "\n";
        using Collection = void* (*)(void*,uint32_t);
        auto col = reinterpret_cast<Collection>(base+0x04efc9f0)(reinterpret_cast<void*>(collectionRegistry),handle);
        uintptr_t vt{};
        if(!col || !read(reinterpret_cast<uintptr_t>(col),vt)) return false;
        std::array<uintptr_t,6> funcs{};
        constexpr std::array<unsigned,6> offsets{0x2b0,0x2b8,0x2c0,0x2e8,0x308,0x318};
        for(size_t n=0;n<funcs.size();++n)
            if(!read(vt+offsets[n],funcs[n]) || funcs[n]<base || funcs[n]-base>=0x0b06d000) return false;
        using U32=uint32_t (*)(void*,uint32_t);
        using U64=uint64_t (*)(void*,uint32_t);
        const auto hash32=reinterpret_cast<U32>(funcs[0])(col,handle);
        const auto hash64=reinterpret_cast<U64>(funcs[1])(col,handle);
        const auto type=reinterpret_cast<U32>(funcs[2])(col,handle);
        observation << "hash32=" << hash32 << " expected32=" << joaat << " hash64=" << hash64 << " type=" << type << "\n";
        if((wide ? hash64!=key.hash : hash32!=joaat) || type!=type_id) return false;
        const auto size=reinterpret_cast<U64>(funcs[3])(col,handle);
        const auto resource=reinterpret_cast<uint8_t (*)(void*,uint32_t)>(funcs[4])(col,handle);
        if(!resource && !packages) return false;
        uint32_t info[2]{}, repeated{};
        if(resource) reinterpret_cast<void (*)(void*,uint32_t*,uint32_t)>(funcs[5])(col,info,handle);
        if(!read(handleTable+sizeof(uint32_t)*uintptr_t(slot),repeated) || repeated!=handle) return false;
        result << "{\"name\":\"" << name << "\",\"local\":" << local << ",\"streamingIndex\":" << index
               << ",\"collectionHandle\":" << handle << ",\"collectionId\":" << (handle>>16)
               << ",\"entry\":" << (handle&65535) << ",\"hash32\":" << hash32 << ",\"hash64\":\"" << std::hex
               << hash64 << std::dec << "\",\"type\":" << type << ",\"entrySize\":" << size
               << ",\"isResource\":" << (resource ? "true" : "false") << ",\"virtualDescriptor\":" << info[0] << ",\"physicalDescriptor\":" << info[1] << "}";
    }
    std::ofstream out(dir/(std::string(packages ? "package-module-" : "fragment-module-")+std::to_string(GetCurrentProcessId())+".json"));
    out << result.str() << "]}";
    return bool(out);
}
bool classify(const char* candidate) {
    HMODULE module{};
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                            reinterpret_cast<LPCWSTR>(&classify), &module)) return false;
    wchar_t path[32768]{};
    if (!GetModuleFileNameW(module,path,32768)) return false;
    const auto dir = fs::path(path).parent_path().parent_path();
    const auto base = resolve(dir);
    uintptr_t raw{}, table{};
    if (!base || !read(base+0x07bc7fc0,raw) || !raw || !read(raw,table)) return false;
    std::ofstream out(dir / ("vehicle-classification-"+std::to_string(GetCurrentProcessId())+".json"));
    std::array<uintptr_t,4> methods{};
    constexpr std::array<unsigned,4> slots{0x2a8,0x2c0,0x308,0x318};
    constexpr std::array<unsigned,4> expected{0x013def20,0x02a89930,0x000f63b0,0x02a89a40};
    bool matched = table == base+0x0631cdd0;
    out << "{\"vtableMatched\":" << (matched?"true":"false") << ",\"observedRvas\":[";
    for (size_t i=0;i<methods.size();++i) {
        const bool ok=read(table+slots[i],methods[i]) && methods[i]>=base;
        if(i) out<<',';
        out << (ok?methods[i]-base:0);
        matched &= ok && methods[i]==base+expected[i];
    }
    out << "],\"methodsMatched\":" << (matched?"true":"false");
    if (matched) {
        auto self=reinterpret_cast<void*>(raw);
        using Entry=uint16_t (*)(void*,const char*);
        using Type=uint32_t (*)(void*,uint32_t);
        using Resource=uint8_t (*)(void*,uint32_t);
        using Info=void (*)(void*,uint32_t*,uint32_t);
        auto index=reinterpret_cast<Entry>(methods[0])(self,candidate);
        out << ",\"rawIndex\":" << index;
        if(index!=0xffff) {
            auto type=reinterpret_cast<Type>(methods[1])(self,index);
            auto classified=reinterpret_cast<Resource>(methods[2])(self,index);
            out << ",\"typeId\":" << type << ",\"isResource\":" << unsigned(classified);
            if(classified) {
                uint32_t info[2]{};
                reinterpret_cast<Info>(methods[3])(self,info,index);
                out << ",\"virtualDescriptor\":" << info[0] << ",\"physicalDescriptor\":" << info[1];
            } else out << ",\"virtualDescriptor\":null,\"physicalDescriptor\":null";
        }
    }
    out << "}";
    return true;
}
void compare_on_tick(const vise_host_api_v1* api) {
    // Capture on the script thread and require two identical vehicle sets.
    // Other engine threads may still run between the two observations.
    HMODULE module{};
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
        GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
        reinterpret_cast<LPCWSTR>(&compare_on_tick), &module)) return;
    wchar_t path[32768]{};
    if (!GetModuleFileNameW(module,path,32768)) return;
    const auto dir = fs::path(path).parent_path().parent_path();
    const auto base = resolve(dir);
    if (!base) return;
    vise::game::World world(api);
    constexpr std::array names{"phoenix","banshee","infernus","sultan","sdk_test_vehicle_001"};
    static unsigned batch{};
    auto prefix = "vehicle-registry-" + std::to_string(GetCurrentProcessId()) + "-";
    const auto first = 1000 + batch++ * 2;
    sample(dir, first);
    std::ofstream out(dir / (prefix + "paired-" + std::to_string(first) + ".json"));
    out << "{\"before\":" << first << ",\"after\":" << first+1 << ",\"native\":[";
    bool comma = false;
    for (auto name : names) {
        const auto hash = vise::game::model_hash64(name);
        if (comma) out << ',';
        comma = true;
        out << "{\"name\":\"" << name << "\",\"hash\":\"" << std::hex << hash << std::dec
            << "\",\"valid\":" << (world.is_model_valid(hash) ? "true":"false")
            << ",\"vehicle\":" << (world.is_model_vehicle(hash) ? "true":"false") << "}";
    }
    out << "]}";
    sample(dir, first+1);
}
void start() {
    HMODULE module{};
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
          reinterpret_cast<LPCWSTR>(&start), &module)) return;
    wchar_t path[32768]{};
    if (!GetModuleFileNameW(module,path,32768)) return;
    auto dir=fs::path(path).parent_path().parent_path();
    worker=std::jthread([dir](std::stop_token stop){
        try {
            for (unsigned i=0;i<36 && !stop.stop_requested();++i) {
                sample(dir,i);
                for (int n=0;n<50 && !stop.stop_requested();++n) std::this_thread::sleep_for(100ms);
            }
        } catch (const std::exception&) { OutputDebugStringA("vehicle-sdk: snapshot failed"); }
    });
}
void stop() { if (worker.joinable()) { worker.request_stop(); worker.join(); } }
}






