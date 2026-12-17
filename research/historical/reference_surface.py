"""Compile one imported surface into a compatible existing rigid geometry record."""
import struct
from glb_geometry import compile_primitive, rows
from reference_body import prepare_body
from vertex_attributes import encode_shading_streams

ROLE_SHADERS={"glass":"fa9cc069","lamp":"5a693bbe","interior":"412da645"}

def write_surface(source,config,role,reference,vertex,index,body,holder,count,bone,expected_joints):
    doc,data=prepare_body(source,reference,count,len(index),config,role)
    prim=doc["meshes"][0]["primitives"][0]
    compiled,meshlets,record=compile_primitive(doc,data,prim)
    header=struct.unpack_from("<20I",vertex)
    n=record["vertexCount"]
    def span(slot):
        start=(header[slot]>>8)*2
        end=min([len(vertex)]+[(w>>8)*2 for w in header if (w>>8)*2>start])
        if start<128:raise ValueError(f"absent surface channel {slot}")
        return start,end
    def write(slot,fmt,payload):
        start,end=span(slot)
        if header[slot]&255!=fmt or len(payload)>end-start:
            raise ValueError(f"incompatible {role} channel {slot}")
        vertex[start:start+len(payload)]=payload
    def attr(name,shape):return rows(doc,data,prim["attributes"][name],shape,(5126,))
    uv_format=header[3]&255
    shading=encode_shading_streams(attr("NORMAL","VEC3"),attr("TANGENT","VEC4"),attr("TEXCOORD_0","VEC2"),[0]*n,uv_format=uv_format)
    for slot,fmt in ((2,0x21),(3,uv_format),(11,0x27)):write(slot,fmt,shading[slot])
    offset=(struct.unpack_from("<I",compiled)[0]>>8)*2
    write(0,0x42,compiled[offset:offset+8*n])
    start,end=span(8)
    width=(end-start)//count
    if width not in (1,2):raise ValueError("unverified surface bone width")
    fmt="B" if width==1 else "H"
    raw=struct.unpack_from(f"<{count}{fmt}",vertex,start)
    if len(expected_joints)!=count or any(row!=(v,0,0,0) for row,v in zip(expected_joints,raw)):
        raise ValueError("surface binding disagrees with SixNG")
    write(8,0,struct.pack("<"+fmt,bone)*n)
    vertex[96:128]=compiled[96:128]
    index[:len(meshlets)]=meshlets
    head,faces,entries=struct.unpack_from("<III",meshlets)
    struct.pack_into("<HHI",body,holder+8,head&65535,faces,entries<<8|body[holder+12])
    return [(x,-z,y) for x,y,z in attr("POSITION","VEC3")]
