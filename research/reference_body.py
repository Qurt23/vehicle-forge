"""Prepare a static GLB body for the rigid reference draw, using four named wheel centres."""

import math
import struct
from glb_geometry import read_geometry_source
from meshlet_buffer import encode_meshlets


def prepare_body(source, reference, vertex_limit, index_byte_limit, config=None, role="body"):
    doc, data = read_geometry_source(source)
    from vehicle_scene import collect
    config = config or {}
    wheels,bodies = collect(doc,data,config)
    mounts = {m["bone"][6:]:m["centre"] for m in reference["wheel_mounts"]}
    # Convert the reference mounts back into glTF axes; compile_primitive applies
    # the usual Y-up to Z-up rotation when writing the native resource.
    dst = {k:(x,z,-y) for k,(x,y,z) in mounts.items() if k in wheels}
    def delta(mapping, axis, left, right):
        return sum(mapping[k][axis] for k in left)/2-sum(mapping[k][axis] for k in right)/2
    if set(dst)!=set(wheels):
        raise ValueError("the reference is missing a matching wheel mount")
    track = delta(wheels,0,("lf","lr"),("rf","rr"))
    wheelbase = delta(wheels,2,("lf","rf"),("lr","rr"))
    if abs(track)<1e-6 or abs(wheelbase)<1e-6:
        raise ValueError("wheel centres do not define a track and wheelbase in glTF X/Z")
    sx = delta(dst,0,("lf","lr"),("rf","rr"))/track
    sz = delta(dst,2,("lf","rf"),("lr","rr"))/wheelbase
    if sx*sz<=0:
        raise ValueError("wheel labels imply a reflected or unsupported vehicle basis")
    scale = (sx,abs(sx),sz)
    translation = tuple(sum(dst[k][i]-wheels[k][i]*scale[i] for k in wheels)/4 for i in range(3))
    body_scale=float(config.get("body_scale",1))
    if not math.isfinite(body_scale) or body_scale<=0:raise ValueError("invalid body scale")
    pos,normals,uv,indices=[],[],[],[]
    def unit(v):
        length=math.hypot(*v)
        if length<1e-10: raise ValueError("zero direction")
        return tuple(x/length for x in v)
    for coords,dirs,tex,faces,material,surface in bodies:
        if surface!=role:continue
        base=len(pos)
        pos.extend(tuple(a*s*body_scale+t for a,s,t in zip(p,scale,translation)) for p in coords)
        normals.extend(unit(tuple(x/s for x,s in zip(n,scale))) for n in dirs)
        uv.extend(tex)
        indices.extend(base+i for i in faces)
    if not indices or len(indices)%3 or any(i>=len(pos) for i in indices): raise ValueError("invalid body indices")
    low=tuple(map(min,zip(*pos))); extent=max(max(a)-min(a) for a in zip(*pos))
    if not math.isfinite(extent) or extent<=0:
        raise ValueError("body has no finite spatial extent")
    # Keep one representative per cell with its original normal and UV. Discard
    # collapsed faces; use the finest tested grid fitting both native buffers.
    # Constant-UV faces address individual palette colors. Merging their seam
    # vertices by position interpolates between unrelated palette entries.
    palette_faces = all(uv[a] == uv[b] == uv[c] for a, b, c in zip(indices[::3], indices[1::3], indices[2::3]))
    for grid in (None,64,48,32,24,16,12,10,8,6,4):
        cells,selected,remap={},[],[]
        for i,p in enumerate(pos):
            key = i if grid is None else tuple(math.floor((x-y)*grid/extent) for x,y in zip(p,low))
            if palette_faces and grid is not None:
                key = (key, tuple(uv[i]))
            if key not in cells:
                cells[key]=len(selected)
                selected.append(i)
            remap.append(cells[key])
        if len(selected)>vertex_limit: continue
        tri=[]
        for at in range(0,len(indices),3):
            face=[remap[i] for i in indices[at:at+3]]
            if len(set(face))==3: tri.extend(face)
        pts=[pos[i] for i in selected]
        if tri and len(encode_meshlets(pts,tri))<=index_byte_limit: break
    else: raise ValueError("body exceeds native reference capacity")
    ns=[normals[i] for i in selected]; tex=[uv[i] for i in selected]
    # Generate tangents from texture derivatives, with a perpendicular fallback
    # for the constant palette coordinates commonly used on flat-shaded cars.
    tangent=[[0.,0.,0.] for _ in pts]; bitangent=[[0.,0.,0.] for _ in pts]
    for a,b,c in zip(tri[::3],tri[1::3],tri[2::3]):
        du,dv=(tex[b][j]-tex[a][j] for j in range(2))
        eu,ev=(tex[c][j]-tex[a][j] for j in range(2))
        determinant=du*ev-eu*dv
        if abs(determinant)<1e-10: continue
        for j in range(3):
            dp,dq=pts[b][j]-pts[a][j],pts[c][j]-pts[a][j]
            for k in (a,b,c):
                tangent[k][j]+=(dp*ev-dq*dv)/determinant
                bitangent[k][j]+=(dq*du-dp*eu)/determinant
    ts=[]
    for n,t,b in zip(ns,tangent,bitangent):
        dot=sum(x*y for x,y in zip(n,t))
        v=[x-dot*y for x,y in zip(t,n)]
        if math.hypot(*v)<1e-8:
            axis=min(range(3),key=lambda j:abs(n[j]))
            v=[(j==axis)-n[axis]*n[j] for j in range(3)]
        v=unit(v)
        cross=[n[(j+1)%3]*v[(j+2)%3]-n[(j+2)%3]*v[(j+1)%3] for j in range(3)]
        ts.append((*v,-1 if sum(x*y for x,y in zip(cross,b))<0 else 1))
    blob=bytearray(); views=[]; accessors=[]
    def accessor(values,fmt,shape,typ):
        offset=len(blob)
        for v in values: blob.extend(struct.pack("<"+fmt,*v))
        views.append(dict(buffer=0,byteOffset=offset,byteLength=len(blob)-offset))
        accessors.append(dict(bufferView=len(views)-1,count=len(values),type=shape,componentType=typ))
        return len(accessors)-1
    attrs={k:accessor(v,fmt,shape,5126) for k,v,fmt,shape in (
        ("POSITION",pts,"3f","VEC3"),("NORMAL",ns,"3f","VEC3"),("TANGENT",ts,"4f","VEC4"),("TEXCOORD_0",tex,"2f","VEC2"))}
    primitive=dict(attributes=attrs)
    primitive["indices"]=accessor([(i,) for i in tri],"I","SCALAR",5125)
    return dict(accessors=accessors,bufferViews=views,meshes=[dict(primitives=[primitive])]),blob
