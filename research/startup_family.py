"""Private build 1.0.2.1 merged vehicle metadata. No runtime registry writes."""
import hashlib
import struct
import mmh3
from late_vehicle_package import directory, address, model, hash32, u, system, BASE_SHA

# 1.0.2.1 e59aa857.vehicleClass, enum 320e22c4. Only verified symbols.
VEHICLE_CLASSES = dict(COMPACT=0, SEDAN=1, SUV=2, COUPE=3, MUSCLE=4,
                       SPORT_CLASSIC=5, SPORT=6, SUPER=7, EMERGENCY=18)

def apply_class(stock, definition, choice):
    if choice is None:
        return
    if choice not in VEHICLE_CLASSES:
        raise ValueError(f"Unknown native vehicle class: {choice}")
    start = system(u("Q", stock, 48))
    row = next(r for r in range(start, start + 24*u("H", stock, 74), 24)
               if u("I", stock, r) == 0x320e22c4)
    code = VEHICLE_CLASSES[choice]
    item = system(u("Q", stock, row+8)) + 16*code
    if u("I", stock, item) != code or u("I", stock, item+8) != hash32("VC_"+choice):
        raise ValueError("Incompatible vehicle class schema")
    definition[568] = code

# Optional drawable references in the pinned profile's body assembly.
ATTACHMENTS = ("bonnet_mu_01b","bonnet_mu_01c","intakes_filter_01","intakes_manifold_01",
               "aerial_lr_mnt_02","aerial_lr_mnt_04","aerial_lr_mnt_05","aerial_lr_mnt_06_x2",
               "lights_roof_offr_bar_med_mnt_x1","lights_roof_offr_bar_xsml_mnt_x2")

def linked_id(stock, name, key, ids, reserved):
    """Allocate a private link, keeping existing keys whenever possible."""
    if key in ids:
        raise ValueError(f"{name}: duplicate donor record {key:08x}")
    stem = f"{name}_{key:08x}"
    for attempt in range(256):
        value = hash32(stem if not attempt else f"{stem}_{attempt}")
        if (value and value not in reserved and value not in ids.values()
                and struct.pack("<I", value) not in stock):
            ids[key] = value
            return value
    raise ValueError(f"{name}: no available link for donor record {key:08x}")


def extend(stock, name, donor="phoenix", *, vehicle_info=None, own_body=False, early_info=None, paint_rgb=None, _packages=None, classes=None, filters=None, layouts=None, handling=None, years=None, localized=None, _legacy_handling=False):
    if hashlib.sha256(stock).hexdigest()!=BASE_SHA or not name.isidentifier() or not name.isascii() or name.lower()!=name:
        raise ValueError("unexpected control or model identifier")
    if own_body != (early_info is not None):
        raise ValueError("independent body requires a startup LOD catalog")
    t=directory(stock)
    # Each tuple identifies a pool in the hash-pinned merged resource.
    for index, expected in ((41,0x51019114),(56,0xfc1c7000),(57,0xfc1c7000),
                            (75,0x78814510),(121,0xe59aa857),(6,7),(10,16)):
        if t[index-1][0]!=expected:
            raise ValueError("unexpected startup schema")
    def data(i):
        _,size,p=t[i-1]
        return stock[system(p):system(p)+size]
    def h64(s):
        return mmh3.hash64(s.encode(),signed=False)[0]
    def rows(i,stride):
        block=data(i)
        if len(block)%stride: raise ValueError("invalid row size")
        return [bytearray(block[j:j+stride]) for j in range(0,len(block),stride)]
    additions={}
    refs=[]
    linked_keys=set()
    extra=[]
    packages=_packages or [(name,vehicle_info,early_info,paint_rgb)]
    if handling:
        ids32=[hash32(item[0]) for item in packages]
        dependencies=[hash32(item[0]+suffix) for item in packages for suffix in
                      ("_vehicleinfostr","_handlinginfo") if suffix=="_vehicleinfostr" or item[0] in handling]
        if (len(set(ids32))!=len(ids32) or len(set(dependencies))!=len(dependencies)
                or not set(handling).issubset({item[0] for item in packages})
                or any(not key for key in ids32+dependencies)):
            raise ValueError("Invalid or colliding vehicle metadata identities")
    families=donor if isinstance(donor,dict) else {item[0]:donor for item in packages}
    if set(families)!={item[0] for item in packages}:raise ValueError('Incomplete donor mapping')
    for name,vehicle_info,early_info,paint_rgb in packages:
        donor=families[name]
        if not name.isascii() or not name.isidentifier() or name.lower()!=name:
            raise ValueError("invalid package identity")
        if struct.pack("<Q",h64(name)) in stock or struct.pack("<I",hash32(name)) in stock:
            raise ValueError("model identity collision")
        group,=[r for r in rows(75,208) if u("Q",r,24)==h64(donor)]
        parent=u("I",group,8)
        children=[r for i in (56,57) for r in rows(i,240) if u("I",r,12)==parent]
        linked=[r for r in rows(41,144) if u("I",r,16)==parent]
        if not children or not linked or not all(u("Q",r,24)==h64(donor) for r in children):
            raise ValueError("inconsistent donor family")
        ids={}
        for r in [group]+linked+children:
            key=u('I',r,8)
            linked_id(stock, name, key, ids, linked_keys)
        def add(i,row):
            extra=additions.setdefault(i,bytearray())
            off=t[i-1][1]+len(extra)
            if off+len(row)>1<<20: raise ValueError("pool overflow")
            extra.extend(row)
            return (off<<20)|i
        def addrow(i,row):
            refs.append(add(i,row))
        if own_body:
            def unique(key):
                return linked_id(stock, name, key, ids, linked_keys)
            def copy_array(row,field,old,new,remove=None):
                cap,count,ptr=struct.unpack_from("<IIQ",row,field-8)
                kind,start=address(ptr,t,4*cap)
                if kind!=0x4a or count>cap:raise ValueError("bad component list")
                buf=bytearray(stock[start:start+cap*4])
                offsets=[i for i in range(0,count*4,4) if u("I",buf,i)==old]
                if len(offsets)!=1:raise ValueError("ambiguous component list")
                struct.pack_into("<I",buf,offsets[0],new)
                if remove:
                    keys=struct.unpack_from(f"<{count}I",buf)
                    retained=[k for k in keys if k not in remove]
                    if len(keys)-len(retained)!=len(remove) or new not in retained:
                        raise ValueError("Unexpected donor attachments")
                    buf=struct.pack(f"<{len(retained)}I",*retained)
                    struct.pack_into("<II",row,field-8,len(retained),len(retained))
                struct.pack_into("<Q",row,field,add(54,buf))
            if [t[i-1][0] for i in (44,119,54)]!=[0x77f2b89e,0xcaef606,0x4a]:
                raise ValueError("bad component schema")
            body,=[r for r in rows(44,48) if u("Q",r,32)==h64(donor)]
            key=u("I",body,8)
            struct.pack_into("<I",body,8,unique(key))
            struct.pack_into("<Q",body,32,h64(name))
            addrow(44,body)
            def contains(row):
                n,ptr=struct.unpack_from("<IQ",row,36)
                if not n:return False
                kind,off=address(ptr,t,4*n)
                return kind==0x4a and key in struct.unpack_from(f"<{n}I",stock,off)
            part,=[r for r in rows(118 if donor=="italirsx" else 119,72) if contains(r)]
            parent_part=u("I",part,8)
            struct.pack_into("<I",part,8,unique(parent_part))
            exclude=(filters or {}).get(name,[])
            if not isinstance(exclude,list) or set(exclude)-set(ATTACHMENTS):
                raise ValueError("Unsupported donor attachment filter")
            omitted_hashes={h64(donor+"_"+s) for s in exclude}
            remove={u("I",r,8) for r in rows(44,48) if u("Q",r,32) in omitted_hashes}
            if len(remove)!=len(exclude):raise ValueError("Missing or repeated attachment")
            copy_array(part,40,key,ids[key],remove)
            addrow(119,part)
            copy_array(group,48,parent_part,ids[parent_part])
            if (t[78][0],t[103][0])!=(0x6442e507,0x3aace08d):
                raise ValueError("unexpected weighted component schema")
            # Select the donor's explicit null choice only for optional groups
            # whose entire visual set belongs to the excluded attachment family.
            null=hash32("null")
            omit={h64(f"{donor}_dmg_mod_{part}_{i:03d}")
                  for part in ("bumper_f","bumper_r","bonnet","boot","wing_lf","wing_rf")
                  for i in range(1,4)}
            omitted={u("I",r,8) for r in rows(44,48) if u("Q",r,32) in omit}
            roof_ids={u("I",r,8) for r in rows(44,48) if u("Q",r,32)==h64(f"{donor}_roof")}
            roofs=set()
            options=set()
            for row in rows(119,72):
                if u("I",row,36)==1:
                    kind,at=address(u("Q",row,40),t,4)
                    if kind==0x4a and u("I",stock,at) in omitted:options.add(u("I",row,8))
                    if kind==0x4a and u("I",stock,at) in roof_ids:roofs.add(u("I",row,8))
            # Select a body-compatible appearance with minimal donor drawables.
            # The catalog is shared, but installed choices belong to this copy.
            counts={u("I",r,8):u("I",r,36) for r in rows(119,72)}
            def installed(row):
                cap,n,p=struct.unpack_from("<IIQ",row,32)
                kind,start=address(p,t,cap*4)
                if kind!=0x4a or n>cap:raise ValueError("invalid appearance array")
                return struct.unpack_from(f"<{n}I",stock,start)
            candidates=[r for r in linked if installed(r).count(parent_part)==1]
            def score(row):
                keys=installed(row)
                return sum(counts.get(k,0) for k in keys if k!=parent_part),len(keys)
            if not candidates:raise ValueError("no compatible appearance profile")
            profile=min(candidates,key=score)
            keys=[ids[parent_part] if k==parent_part else k for k in installed(profile)
                  if k not in roofs and k not in options]
            packed=struct.pack(f"<{len(keys)}I",*keys)
            struct.pack_into("<IIQ",profile,32,len(keys),len(keys),add(54,packed))
            if paint_rgb is not None:
                # 1.0.2.1 appearance 0x51019114 field 0x5bdc13e3, RGB8 and alpha.
                if len(paint_rgb)!=3 or profile[107]!=255:raise ValueError("unexpected primary colour")
                profile[104:107]=bytes(paint_rgb)
            linked=[profile]
            null_offset=data(79).find(struct.pack("<If",null,100.0))
            if null_offset<0 or null_offset%8:raise ValueError("missing null weight")
            weights_pool=bytearray()
            excluded=set()
            body_profiles=set()
            for child in children:
                cap,count,ptr=struct.unpack_from("<IIQ",child,48)
                if not count:continue
                kind,off=address(ptr,t,64*cap)
                if kind!=0x3aace08d or count>cap:raise ValueError("bad component group")
                groups=bytearray(stock[off:off+64*cap])
                changed=False
                binds_body=False
                for j in range(0,count*64,64):
                    size,num,ref=struct.unpack_from("<IIQ",groups,j+8)
                    if not num:continue
                    kind,start=address(ref,t,8*size)
                    if kind!=0x6442e507 or num>size:raise ValueError("bad component weights")
                    weights=bytearray(stock[start:start+size*8])
                    choices={u("I",weights,k) for k in range(0,num*8,8)}
                    # Some profiles also pin the same optional roof at 100%.
                    visuals=choices-{null}
                    binds_body |= parent_part in choices
                    if visuals and (visuals<=roofs or (null in choices and visuals<=options)):
                        struct.pack_into("<IIQ",groups,j+8,1,1,(null_offset<<20)|79)
                        changed=True
                        continue
                    for k in range(0,num*8,8):
                        if u("I",weights,k)==parent_part:
                            struct.pack_into("<I",weights,k,ids[parent_part])
                    if weights!=stock[start:start+size*8]:
                        changed=True
                        struct.pack_into("<Q",groups,j+16,add(79,weights))
                # Keep referenced presets and one independent body preset per parent.
                parent_id=u("I",child,124)
                if stock.count(child[8:12])==1 and (not binds_body or parent_id in body_profiles):
                    excluded.add(u("I",child,8))
                    continue
                if binds_body:
                    body_profiles.add(parent_id)
                if changed:
                    if early_info and (weights_pool or count==10):
                        struct.pack_into("<Q",child,56,len(weights_pool)<<20|len(t)+len(extra)+1)
                        weights_pool.extend(groups)
                    else:struct.pack_into("<Q",child,56,add(104,groups))
            children=[r for r in children if u("I",r,8) not in excluded]
            if not body_profiles or any(u("I",r,124) in excluded for r in children):
                raise ValueError("missing body or parent preset")
        if early_info:
            from startup_component import prepare,finish
            body_ref,more=prepare(early_info,t+[None]*len(extra),name,add,weights_pool)
            extra.extend(more)
            refs.insert(0,body_ref)
        # The live tuning owner selects its base through the appearance and
        # component presets separately from the model's primary handling ID.
        if name in (handling or ()) and not _legacy_handling:
            for records,field in ((linked,20),(children,16)):
                for record in records:
                    if u("I",record,field)!=hash32(donor):
                        raise ValueError("Unexpected preset handling binding")
                    struct.pack_into("<I",record,field,hash32(name))
        for r in linked:
            struct.pack_into("<I",r,8,ids[u("I",r,8)])
            struct.pack_into("<I",r,16,ids[parent])
            addrow(41,r)
        for r in children:
            struct.pack_into("<II",r,8,ids[u("I",r,8)],ids[parent])
            struct.pack_into("<Q",r,24,h64(name))
            if u("I",r,124) in ids:struct.pack_into("<I",r,124,ids[u("I",r,124)])
            addrow(57,r)
        struct.pack_into("<I",group,8,ids[parent])
        struct.pack_into("<Q",group,24,h64(name))
        addrow(75,group)
        at,_=model(stock,t,donor)
        definition=bytearray(stock[at:at+1152])
        year=(years or {}).get(name)
        if year is not None:
            if type(year)!=int or not (year==-1 or 1000<=year<=9999):
                raise ValueError("Invalid vehicle year")
            if u("I",definition,20)!=(2020 if donor=="italirsx" else 2008 if donor=="schafter3" else 1977):raise ValueError("Unexpected template year")
            struct.pack_into("<i",definition,20,year)
        if name in (localized or {}):
            if (u("I",definition,176),u("I",definition,180))!=(hash32(donor),0x3d60c83d if donor=="italirsx" else 0xcfbb35aa if donor=="schafter3" else hash32("imponte")):
                raise ValueError("Unexpected donor display fields")
            struct.pack_into("<II",definition,176,hash32("vsdk_name_"+name),
                             hash32("vsdk_make_"+name) if localized[name] else 0)
        apply_class(stock, definition, (classes or {}).get(name))
        layout=(layouts or {}).get(name)
        if layout:
            profiles={"super_low":("tempesta",7,0x8b20ea40),"schafter3":("schafter3",6,0x5633cf1b)}
            if layout not in profiles:raise ValueError("Unsupported occupant layout")
            source,category,expected_layout=profiles[layout]
            # e59aa857.layout (hash 2f19c989, type 74), from the stock directory only.
            src,_=model(stock,t,source)
            if stock[src+568]!=category or u("I",stock,src+256)!=expected_layout:
                raise ValueError("Incompatible occupant layout profile")
            definition[256:260]=stock[src+256:src+260]
        struct.pack_into("<Q",definition,8,add(10,name.encode()+b"\0"))
        # Keep both dependency lookup keys for the existing donor metadata.
        if vehicle_info:
            slices=[]
            for field in (72,88,104,136):
                cap,count,ref=struct.unpack_from("<IIQ",definition,field-8)
                if not (cap or count or ref):continue
                kind,loc=address(ref,t,cap*4)
                if kind!=0x4a or count>cap:raise ValueError("unexpected dependencies")
                slices.append((field,loc,loc+cap*4))
            start=min(lo for _,lo,_ in slices)
            end=max(hi for _,_,hi in slices)
            if end-start!=(40 if donor=="italirsx" else 28) or t[53][0]!=0x4a:raise ValueError("unexpected donor allocation")
            payload=bytearray(stock[start:end])
            if u("I",payload,0)!=hash32(donor+"/vehicleinfostr"):raise ValueError("wrong dependency")
            struct.pack_into("<I",payload,0,hash32(vehicle_info))
            if name in (handling or ()):
                if u("I",definition,172)!=hash32(donor) or u("I",payload,8)!=hash32(donor+"/handlinginfo"):
                    raise ValueError("Incompatible handling dependency")
                struct.pack_into("<I",definition,172,hash32(name))
                struct.pack_into("<I",payload,8,hash32(name+"_handlinginfo"))
            ref=add(54,payload)
            for field,lo,_ in slices:
                struct.pack_into("<Q",definition,field,ref+((lo-start)<<20))
        addrow(121,definition)
        if linked_keys.intersection(ids.values()):raise ValueError("linked record collision")
        linked_keys.update(ids.values())
    add(6,struct.pack("<"+"Q"*len(refs),*refs))
    changes={}
    if len(packages)>1 or "italirsx" in families.values():
        from startup_weights import compact
        changes=compact(t,data,additions,extra)
    out=bytearray(stock)
    for i,buf in changes.items():
        if i==103:
            start=system(t[i-1][2])
            out[start:start+len(buf)]=buf
    # Repack the contiguous pools ahead of the directory. All offsets in
    # serialized references remain relative to their original pool.
    pos=system(t[118 if own_body else 5][2])
    end=system(u("Q",stock,56))
    cursor=pos
    if changes:out[pos:end]=bytes(end-pos)
    tail=len(stock)-(10752 if own_body else 8192)
    if any(stock[tail:]): raise ValueError("scratch in use")
    for start,i,n in sorted((system(p),i,n) for i,(_,n,p) in enumerate(t,1) if pos<=system(p)<end):
        if not 0<=start-cursor<16 or any(stock[cursor:start]):raise ValueError("unexpected gap")
        cursor=start+n
        blob=changes.get(i,data(i))+additions.pop(i,b"")
        if early_info and i==85:continue
        if i in (95,85) or (own_body and i==94):
            target=tail
            tail+=len(blob)
        else:
            target=pos
            pos=(pos+len(blob)+15)&~15
        if pos>end or tail>len(stock):raise ValueError("resource allocation exhausted")
        out[target:target+len(blob)]=blob
        struct.pack_into("<IIQ",out,end+16*(i-1),t[i-1][0],len(blob),0x50000000+target)
    if additions:raise ValueError("unplaced pool")
    if early_info:finish(out,stock,early_info,extra,pos,tail,end)
    td=directory(out)
    _,root=address(u("I",out,32),td,56)
    count,cap,vec=struct.unpack_from("<IIQ",out,root+40)
    if count!=cap or vec!=6:raise ValueError("unexpected root")
    struct.pack_into("<II",out,root+40,count+len(refs),cap+len(refs))
    for i,(_,n,p) in enumerate(td[:len(t)],1):
        orig=changes.get(i,data(i))
        if i!=u("I",out,32) and out[system(p):system(p)+len(orig)]!=orig:
            raise ValueError(f"changed pool {i}")
    _,at=address(vec,td,(count+len(refs))*8)
    if list(struct.unpack_from("<"+"Q"*len(refs),out,at+count*8))!=refs:
        raise ValueError("startup reference readback failed")
    for ref in refs:
        address(ref,td,1)
    for name,*_ in packages:
        donor=families[name]
        resolved,_=model(out,td,name)
        if name in (years or {}) and u("i",out,resolved+20)!=years[name]:
            raise ValueError("Vehicle year readback failed")
        if name in (handling or ()):
            _,pos=address(u("Q",out,resolved+72),td,12)
            if (u("I",out,resolved+172)!=hash32(name) or
                u("I",out,pos+8)!=hash32(name+"_handlinginfo") or
                u("I",out,pos+4)!=hash32(donor+"/hullinfo")):
                raise ValueError("Private handling linkage failed: "+name)
    return bytes(out)
