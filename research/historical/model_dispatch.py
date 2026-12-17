"""Read the dispatch-table RVAs of occupied vehicle slots in a matching Series X runner."""
import argparse
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import struct

def capture(pid, base, snapshot, wrapper_probe=False, fragment_hashes=()):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.ReadProcessMemory.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                         ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel.OpenProcess(0x10, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    def read(address, fmt):
        buf = ctypes.create_string_buffer(struct.calcsize(fmt))
        count = ctypes.c_size_t()
        if not kernel.ReadProcessMemory(handle,address,buf,len(buf),ctypes.byref(count)) or count.value != len(buf):
            raise OSError("incomplete model read")
        return struct.unpack(fmt,buf)[0]
    try:
        pe = base + read(base+0x3c,"<I")
        if read(pe,"<I") != 0x4550 or read(pe+8,"<I") != 0x6af783d4 or read(pe+0x50,"<I") != 0xb06d000:
            raise ValueError("unexpected game profile")
        if wrapper_probe:
            manager = read(base + 0xa922f30, "<Q")
            if not manager or read(manager+8,"<I") != 0x79a22883:
                raise ValueError("unexpected wrapper manager identity")
            count = read(manager+0x14,"<I")
            capacity = read(manager+0x10,"<I")
            if not 0 < count <= capacity <= 100000: raise ValueError("unexpected wrapper count")
            arena = read(base+0xab83ec0,"<Q")
            entries = read(manager+0x18,"<Q")
            hashes = []
            input_types = {}
            package_keys = {}
            observed_inputs = {}
            for i in range(count):
                offset = read(entries+4*i,"<I")
                if not offset: raise ValueError("empty wrapper")
                wrapper = arena + offset
                if read(wrapper,"<Q") != base+0x63df690: raise ValueError("wrapper type mismatch")
                decoded = read(wrapper+0x10,"<Q")
                vtable = hex(read(decoded,"<Q")-base)
                input_types[vtable] = input_types.get(vtable,0)+1
                h = f"{read(wrapper+0x20,'<Q'):016x}"
                hashes.append(h)
                n = read(decoded+0x44,"<I")
                capacity = read(decoded+0x40,"<I")
                if not n <= capacity <= 10000: raise ValueError("unexpected dependency count")
                vector = read(decoded+0x48,"<Q")
                if h in ("7d409a35dad5745b","4892be1f9e76de37","6804b36d700c6f88"):
                    observed_inputs[h]=dict(wrapper=hex(wrapper),definition=hex(decoded),
                                            dependencyVector=hex(vector),count=n,capacity=capacity)
                package_keys[h] = [f"{read(vector+4*j,'<I'):08x}" for j in range(n)]
            if count != read(manager+0x14,"<I") or entries != read(manager+0x18,"<Q"):
                raise ValueError("wrapper list changed")
            # This 32-bit module map is used by the package-load dispatcher.
            heads = read(base+0x32cd5d3+0x78fef75,"<Q")
            modulus = read(base+0x32cd5e1+0x78fef6f,"<I")
            rows = read(base+0x32cd5f5+0x78fef43,"<Q")
            module_start = read(base+0xe493fa+0x9d830c6,"<I")
            handles = read(base+0xabcc598,"<Q")
            package_streams = {}
            for key in sorted({k for h in ('7d409a35dad5745b','4892be1f9e76de37') for k in package_keys.get(h,[])}):
                try:
                    h = int(key,16)
                    if not 0 < modulus < 10000000: raise ValueError("invalid package modulus")
                    index = read(heads+4*(h%modulus),"<I")
                    seen = set()
                    while index != 0xffffffff:
                        if index in seen or len(seen)>256: raise ValueError("invalid package chain")
                        seen.add(index)
                        at = rows+12*index
                        if read(at,"<I")==h:
                            local = read(at+4,"<I") & 0x3fffff
                            if local!=0x3fffff:
                                global_index = module_start+local
                                collection_handle = read(handles+4*global_index,"<I")
                                # IsLoaded (1.0.2.1) partitions the indices into 503 columns.
                                row, column = divmod(global_index, 503)
                                state_manager = read(base+0x4d9eda7+0x28ac499,"<Q")
                                words = read(state_manager+160*column+0x68,"<Q")
                                word = words+4*(row//32)
                                package_streams[key] = dict(loaded=bool(read(word,"<I") & (1<<(row%32))),
                                    loadedWord=word, loadedMask=1<<(row%32),local=local,stream=global_index,
                                    collection=collection_handle>>16,entry=collection_handle&65535)
                                if key in ("d68c48a3","a2e4750e"):
                                    bank=read(state_manager+0x14,"<I")
                                    if bank not in (0,1): raise ValueError("unexpected record bank")
                                    banks=[]
                                    for side in range(2):
                                        header=state_manager+160*column+16*side+0x24
                                        length=read(header,"<I")
                                        array=read(header+4,"<Q")
                                        if length>100000: raise ValueError("unexpected record count")
                                        matches=[i for i in range(length) if read(array+28*i,"<I") & 0xfffffff == global_index]
                                        banks.append(dict(countAddress=header,count=length,matches=matches))
                                    package_streams[key].update(activeBank=bank,banks=banks)
                            break
                        index = read(at+8,"<I")
                except OSError:
                    package_streams[key] = dict(readable=False)
            return dict(pid=pid,count=count,inputTypes=input_types,hashes=hashes,packageKeys=package_keys,packageStreams=package_streams,observedInputs=observed_inputs)
        slots,stride,capacity,bits = [read(base+r,fmt) for r,fmt in
            [(0x76d5c98,"<Q"),(0x76d5ca0,"<I"),(0x76d5ca8,"<I"),(0x76d5cc0,"<Q")]]
        tables = {}
        associations = {}
        name_rules = read(base+0x99fed30,"<Q")
        hash_functions = {str(n):hex(read(name_rules + n*0x58+0x28,"<Q")-base) for n in (5,7)}
        table = read(base+0x1cc8078+0x8c668a8,"<Q")
        buckets = read(base+0x1cc8059+0x8c668d7,"<Q")
        bucket_count = read(base+0x1cc8052+0x8c668e6,"<I")
        def lookup(h):
            if not 0 < bucket_count < 10000000: raise ValueError("invalid bucket count")
            index = read(buckets+4*(h%bucket_count),"<I")
            seen = set()
            while index != 0xffffffff:
                if index in seen or len(seen)>256: raise ValueError("invalid chain")
                seen.add(index)
                entry = table + 16*index
                if read(entry,"<Q")==h: return read(entry+8,"<I")
                index = read(entry+12,"<I")
            return None
        for row in snapshot["vehicles"]:
            i = row["slot"]
            if not 0 <= i < capacity or not read(bits+i//8,"<B") & (1<<(i%8)):
                raise ValueError("slot no longer occupied")
            obj = read(slots+i*stride,"<Q")
            if read(obj+0x60,"<Q") != int(row["hash"],16) or read(obj+0x99,"<B") & 7 != 5:
                raise ValueError("model changed")
            rva = read(obj,"<Q")-base
            if not 0 < rva < 0xb06d000: raise ValueError("dispatch table outside image")
            h = int(row["hash"],16)
            associations[row["hash"]] = dict(inputHashTableValue=lookup(h),
                model58=read(obj+0x58,"<I"),model5c=read(obj+0x5c,"<I"),slot=i)
            tables.setdefault(hex(rva),[]).append(row["hash"])
        return dict(pid=pid,build="1.0.2.1",tables=tables,hashFunctions=hash_functions,associations=associations,
                    additionalTableValue=lookup(0x6804b36d700c6f88),
                    fragmentLookups={f"{h:016x}":lookup(h) for h in fragment_hashes})
    finally:
        kernel.CloseHandle(handle)

if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pid",type=int)
    p.add_argument("base",type=lambda s:int(s,0))
    p.add_argument("snapshot",type=Path)
    p.add_argument("--wrappers",action="store_true")
    a=p.parse_args()
    print(json.dumps(capture(a.pid,a.base,json.loads(a.snapshot.read_bytes()),a.wrappers),indent=2))
