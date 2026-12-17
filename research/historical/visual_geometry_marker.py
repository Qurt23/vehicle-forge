"""Private visual control. Compile the fixture box as an asymmetric roof marker."""

from local_paths import PRIVATE, PROCEDURAL
import json
from pathlib import Path
import math
import struct
from glb_geometry import read_geometry_source, compile_primitive, rows



def marker(name, *, chassis_source=None, chassis_only=False, retire_shaders=(), config=None):
    source = (PRIVATE/"stored-reference"/name).read_bytes()
    out = bytearray(source)
    size = struct.unpack_from("<I", source, 8)[0] & ~15
    body = memoryview(out)[16:16+size]
    def ptr(at, section=5):
        val, = struct.unpack_from("<Q", body, at)
        if val >> 28 != section:
            raise ValueError("unexpected section")
        return val & 0xfffffff
    doc, binary = read_geometry_source(chassis_source or PROCEDURAL)
    external = chassis_source is not None and not doc.get("skins")
    if external:
        from reference_body import prepare_body
        export, = (p for p in (PRIVATE/"models").rglob("model.json")
                   if p.parent.name.rsplit("_",1)[0] == Path(name).stem)
        reference = json.loads(export.read_bytes())
        chassis_bone, = (b["index"] for b in reference["drawable"]["skeleton"] if b["name"]=="chassis")
        vertex_limits, index_limits = [], []
        for i in range(4):
            field = ptr(24)+80+8*i
            if not struct.unpack_from("<Q",body,field)[0]: continue
            geom = ptr(ptr(ptr(ptr(ptr(field)))+8))
            vb,ib = ptr(geom+8),ptr(ptr(geom+64))
            vertex_limits.append(struct.unpack_from("<Q",body,ptr(vb+64)+312)[0]>>10)
            index_limits.append(struct.unpack_from("<I",body,ib+8)[0]*4)
        doc,binary = prepare_body(chassis_source,reference,min(vertex_limits),min(index_limits),config)
    binary = bytearray(binary)
    prim = doc["meshes"][0]["primitives"][0]
    idx = prim["attributes"]["POSITION"]
    acc = doc["accessors"][idx]
    view = doc["bufferViews"][acc["bufferView"]]
    points = rows(doc,binary,idx,"VEC3",(5126,))
    low, high = min(y for x,y,z in points), max(y for x,y,z in points)
    target = []
    for i,(x,y,z) in enumerate(points):
        t = 0 if chassis_source else (y-low)/(high-low)
        point = (x,y,z) if chassis_source else (0.65*x+0.9*t,0.5+3.8*t,z*0.22)
        target.append((point[0],-point[2],point[1]))
        struct.pack_into("<3f",binary,view.get("byteOffset",0)+acc.get("byteOffset",0)+i*view.get("byteStride",12),*point)
    vertex,indices,record = compile_primitive(doc,binary,prim)
    draw = ptr(24)
    def extend(at, other, replace=False):
        for delta,fn in ((0,min),(16,max)):
            old = struct.unpack_from("<3f",body,at+delta)
            values = tuple(fn(axis) for axis in zip(*other))
            struct.pack_into("<3f",body,at+delta,*(values if replace else map(fn,old,values)))
    levels = []
    for level in range(4):
        field = draw+80+level*8
        if not struct.unpack_from("<Q",body,field)[0]:continue
        model = ptr(ptr(ptr(field)))
        geom = ptr(ptr(model+8))
        vb,holder = ptr(geom+8),ptr(geom+64)
        ib = ptr(holder)
        def graphics(desc):
            start = 16+size+ptr(desc+24,6)
            length = struct.unpack_from("<I",body,desc+8)[0]*4
            if start+length>len(out):raise ValueError("graphics extent")
            return memoryview(out)[start:start+length]
        dest = graphics(vb)
        dest[96:128] = vertex[96:128]
        if chassis_source:
            from vertex_attributes import encode_shading_streams
            attrs = prim["attributes"]
            uv_format = struct.unpack_from("<I",dest,12)[0] & 255
            shading = encode_shading_streams(
                rows(doc,binary,attrs["NORMAL"],"VEC3",(5126,)),
                rows(doc,binary,attrs["TANGENT"],"VEC4",(5126,)),
                rows(doc,binary,attrs["TEXCOORD_0"],"VEC2",(5126,)),
                [0]*len(points),uv_format=uv_format)
            for slot, payload in shading.items():
                word = struct.unpack_from("<I",dest,4*slot)[0]
                start = (word>>8)*2
                offsets = [(v>>8)*2 for v in struct.unpack_from("<20I",dest)]
                end = min([len(dest)]+[v for v in offsets if v>start])
                expected = {2:0x21,3:uv_format,11:0x27}[slot]
                if not start or word&255 != expected or len(payload)>end-start:
                    raise ValueError(f"incompatible reference shading channel {slot}")
                dest[start:start+len(payload)] = payload
        for slot,width in ((0,8),(2,4)):
            a, = struct.unpack_from("<I",vertex,4*slot)
            b, = struct.unpack_from("<I",dest,4*slot)
            if a&255 != b&255:raise ValueError("format")
            n = record["vertexCount"]*width
            start = (b>>8)*2
            end = min([len(dest)] + [(v>>8)*2 for v in struct.unpack_from("<20I",dest) if (v>>8)*2>start])
            if not start or n > end-start:
                raise ValueError(f"reference vertex capacity exceeded in channel {slot}")
            dest[(b>>8)*2:(b>>8)*2+n] = vertex[(a>>8)*2:(a>>8)*2+n]
        if external:
            words = struct.unpack_from("<20I",dest)
            count = struct.unpack_from("<Q",body,ptr(vb+64)+312)[0]>>10
            start = (words[8]>>8)*2
            end = min([len(dest)]+[(w>>8)*2 for w in words if (w>>8)*2>start])
            width=(end-start)//count
            if not start or words[8]&255 or width not in (1,2) or len(points)>count:
                raise ValueError("unverified rigid chassis binding")
            decoded, payload = read_geometry_source(export.parent/("model.glb" if level==0 else f"model_lod{level}.glb"))
            joint_attr=decoded["meshes"][0]["primitives"][0]["attributes"]["JOINTS_0"]
            expected=rows(decoded,payload,joint_attr,"VEC4",(5121,5123))
            fmt="B" if width==1 else "H"
            raw=struct.unpack_from(f"<{count}{fmt}",dest,start)
            if len(expected)!=count or any(row!=(value,0,0,0) for row,value in zip(expected,raw)):
                raise ValueError("reference export disagrees with rigid bone indices")
            dest[start:start+width*len(points)] = struct.pack("<"+fmt,chassis_bone)*len(points)
        if len(indices)>len(graphics(ib)): raise ValueError("reference index capacity exceeded")
        graphics(ib)[:len(indices)] = indices
        head,faces,entries = struct.unpack_from("<III",indices)
        struct.pack_into("<HHI",body,holder+8,head&65535,faces,entries<<8|body[holder+12])
        bounds = ptr(model+24)
        extend(bounds,target)
        extend(bounds+32,target,True)
        if chassis_only:
            # Both arrays retain their backing allocation and capacity.
            # Only the first model and its first geometry contain the imported chassis.
            struct.pack_into("<H",body,model+16,1)
            struct.pack_into("<H",body,ptr(field)+8,1)
        levels.append(level)
    if retire_shaders:
        from position_buffer import encode_positions
        from meshlet_buffer import encode_meshlets
        meta_path, = (p for p in (PRIVATE/"models").rglob("model.json") if p.parent.name.rsplit("_",1)[0] == Path(name).stem)
        drawable = json.loads(meta_path.read_bytes())["drawable"]
        # Keep a nonempty GLB triangle inside the imported body. This leaves the
        # material binding, bone channels, descriptors and fragment graph in place.
        center = tuple((min(axis)+max(axis))/2 for axis in zip(*target))
        corners = (rows(doc,binary,prim["indices"],"SCALAR",(5121,5123,5125))[:3]
                   if "indices" in prim else ((0,),(1,),(2,)))
        triangle = [tuple(c+(v-c)*0.01 for c,v in zip(center,target[i])) for i, in corners]
        quant, packed = encode_positions(triangle)
        meshlets = encode_meshlets(triangle, (0,1,2))
        uses = []
        from reference_surface import ROLE_SHADERS, write_surface
        requested_roles = set((config or {}).get("materials",{}).values()) | set((config or {}).get("nodes",{}).values())
        if external:
            from vehicle_scene import collect
            source_doc,source_data=read_geometry_source(chassis_source)
            _,surfaces=collect(source_doc,source_data,config or {})
            requested_roles={surface[-1] for surface in surfaces}
        requested_roles.discard("body")
        assigned=set()
        lod_primitive={}
        for m in drawable["models"]:
            for slot,(gi,si) in enumerate(zip(m["geometries"],m["shader_indices"],strict=True)):
                geom = ptr(ptr(m["struct_off"])+8*slot)
                if geom+8 != drawable["geometries"][gi]["record_off"]:
                    raise ValueError("geometry disagrees with independent export")
                vb, holder = ptr(geom+8), ptr(geom+64)
                flag = drawable["shaders"][si]["name_hash"] in retire_shaders
                first_model = ptr(ptr(ptr(draw+80+m["lod"]*8)))
                control = geom == ptr(ptr(first_model+8))
                lod=m["lod"]
                ordinal=lod_primitive.get(lod,0)
                lod_primitive[lod]=ordinal+1
                for role in requested_roles:
                    if (lod,role) in assigned or drawable["shaders"][si]["name_hash"]!=ROLE_SHADERS[role]: continue
                    if control or not external:raise ValueError("material slot conflicts with the body")
                    decoded,payload=read_geometry_source(export.parent/("model.glb" if lod==0 else f"model_lod{lod}.glb"))
                    prims=[p for mesh in decoded["meshes"] for p in mesh["primitives"]]
                    attr=prims[ordinal]["attributes"]["JOINTS_0"]
                    joints=rows(decoded,payload,attr,"VEC4",(5121,5123))
                    count=struct.unpack_from("<Q",body,ptr(vb+64)+312)[0]>>10
                    coords=write_surface(chassis_source,config,role,reference,graphics(vb),graphics(ptr(holder)),
                                         body,holder,count,chassis_bone,joints)
                    bounds=ptr(m["struct_off"]+16)
                    extend(bounds,coords)
                    extend(bounds+32*(slot+1),coords,True)
                    extend(draw+48,coords)
                    assigned.add((lod,role))
                    flag=False
                uses.append((vb,holder,flag and not control))
        if any((level,role) not in assigned for level in levels for role in requested_roles):
            raise ValueError("requested material slot unavailable in one or more LODs")
        protected = {ptr(v+24,6) for v,h,active in uses if not active}
        protected.update(ptr(ptr(h)+24,6) for v,h,active in uses if not active)
        for vb,holder,active in uses:
            if not active:
                continue
            ib = ptr(holder)
            if {ptr(vb+24,6),ptr(ib+24,6)} & protected:
                raise ValueError("selected geometry shares a preserved buffer")
            dest = graphics(vb)
            word, = struct.unpack_from("<I",dest)
            start = (word>>8)*2
            next_start = min([len(dest)]+[(w>>8)*2 for w in struct.unpack_from("<20I",dest) if (w>>8)*2>start])
            index = graphics(ib)
            if word&255 != 0x42 or start<128 or len(packed)>next_start-start or len(meshlets)>len(index):
                raise ValueError("incompatible geometry buffers")
            dest[96:128] = quant
            dest[start:start+len(packed)] = packed
            index[:len(meshlets)] = meshlets
            head,faces,entries = struct.unpack_from("<III",meshlets)
            struct.pack_into("<HHI",body,holder+8,head&65535,faces,entries<<8|body[holder+12])
    extend(draw+48,target)
    lo = struct.unpack_from("<3f",body,draw+48)
    hi = struct.unpack_from("<3f",body,draw+64)
    center = tuple((a+b)/2 for a,b in zip(lo,hi))
    struct.pack_into("<4f",body,draw+32,*center,math.dist(center,hi))
    return bytes(out),levels
