"""Build the SDK's original rigid-skinned test vehicle. glTF axes, metres."""
import json
import math
import struct
from pathlib import Path

OUT = Path(__file__).with_name("procedural.glb")


def box(x, y, z):
    points = [(a*x, b*y, c*z) for c in (-1, 1) for b in (-1, 1) for a in (-1, 1)]
    quads = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 4, 6, 2),
             (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3)]
    return points, [tri for a,b,c,d in quads for tri in ((a,b,c),(a,c,d))]


def wheel(count=16):
    points = [(x, .32*math.cos(i*math.tau/count), .32*math.sin(i*math.tau/count))
              for x in (-.11, .11) for i in range(count)]
    faces = []
    for i in range(count):
        j = (i+1) % count
        faces.extend([(i,j,count+j), (i,count+j,count+i)])
    for i in range(1, count-1):
        faces.extend([(0,i+1,i), (count,count+i,count+i+1)])
    return points, faces


def build():
    data = bytearray()
    views, accessors, primitives = [], [], []
    def accessor(rows, fmt, component, shape, bounds=False):
        data.extend(bytes(-len(data) % 4))
        offset = len(data)
        for row in rows:
            data.extend(struct.pack("<"+fmt, *row))
        views.append(dict(buffer=0, byteOffset=offset, byteLength=len(data)-offset))
        if shape != "MAT4":
            views[-1]["target"] = 34962
        item = dict(bufferView=len(views)-1, componentType=component, count=len(rows), type=shape)
        if bounds:
            item.update(min=list(map(min, zip(*rows))), max=list(map(max, zip(*rows))))
        accessors.append(item)
        return len(accessors)-1

    parts = [("chassis", (0,.67,0), box(.76,.24,1.63))]
    for label,x,z in [("lf",-.78,1.08),("rf",.78,1.08),("lr",-.78,-1.08),("rr",.78,-1.08)]:
        parts.append(("wheel_"+label, (x,.33,z), wheel()))
    nodes = [dict(name="sdk_test_vehicle_001", children=[1]),
             dict(name="chassis", translation=list(parts[0][1]), children=[2,3,4,5])]
    matrices = []
    for joint,(name, pos, geometry) in enumerate(parts):
        if joint:
            local = [v-p for v,p in zip(pos,parts[0][1])]
            nodes.append(dict(name=name, translation=local))
        x,y,z = pos
        matrices.append((1,0,0,0, 0,1,0,0, 0,0,1,0, -x,-y,-z,1))
        points, faces = geometry
        vertices, normals, tangents, texcoords = [], [], [], []
        for face in faces:
            a,b,c = [points[index] for index in face]
            u = [i-j for i,j in zip(b,a)]
            v = [i-j for i,j in zip(c,a)]
            cross = [u[1]*v[2]-u[2]*v[1], u[2]*v[0]-u[0]*v[2], u[0]*v[1]-u[1]*v[0]]
            normal = tuple(i/math.hypot(*cross) for i in cross)
            tangent = tuple(i / math.hypot(*u) for i in u)
            bitangent = (normal[1]*tangent[2] - normal[2]*tangent[1],
                         normal[2]*tangent[0] - normal[0]*tangent[2],
                         normal[0]*tangent[1] - normal[1]*tangent[0])
            for point in (a,b,c):
                delta = tuple(i-j for i,j in zip(point,a))
                texcoords.append(tuple(sum(i*j for i,j in zip(delta,axis))
                                       for axis in (tangent,bitangent)))
                tangents.append((*tangent,1.0))
                vertices.append(tuple(p+t for p,t in zip(point,pos)))
                normals.append(normal)
        attrs = dict(POSITION=accessor(vertices,"3f",5126,"VEC3",True),
                     NORMAL=accessor(normals,"3f",5126,"VEC3"),
                     TANGENT=accessor(tangents,"4f",5126,"VEC4"),
                     TEXCOORD_0=accessor(texcoords,"2f",5126,"VEC2"),
                     JOINTS_0=accessor([(joint,0,0,0)]*len(vertices),"4B",5121,"VEC4"),
                     WEIGHTS_0=accessor([(1,0,0,0)]*len(vertices),"4f",5126,"VEC4"))
        primitives.append(dict(attributes=attrs, material=int(joint != 0)))
    nodes.append(dict(mesh=0,skin=0,name="body_and_wheels"))
    # Authoring collision primitives in joint-local coordinates.
    nodes[1]["extras"] = dict(collision=dict(shape="box", halfExtents=[.76,.24,1.63]))
    for node in nodes[2:6]:
        node["extras"] = dict(collision=dict(shape="cylinder",axis="X",radius=.32,halfLength=.11))
    inverse = accessor(matrices,"16f",5126,"MAT4")
    doc = dict(asset=dict(version="2.0", generator="Vehicle Add-on SDK"), scene=0,
               scenes=[dict(nodes=[0,6])], nodes=nodes, skins=[dict(skeleton=1,joints=[1,2,3,4,5],
               inverseBindMatrices=inverse)], meshes=[dict(primitives=primitives)],
               materials=[dict(name=n,pbrMetallicRoughness=dict(baseColorFactor=color,metallicFactor=m,roughnessFactor=.8))
                          for n,color,m in [("paint",[.1,.4,.7,1],.3),("rubber",[.03,.03,.03,1],0)]],
               buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=accessors)
    meta = json.dumps(doc,separators=(",",":")).encode()
    meta += b" " * (-len(meta)%4)
    data.extend(bytes(-len(data)%4))
    return (struct.pack("<4sII",b"glTF",2,28+len(meta)+len(data)) +
            struct.pack("<I4s",len(meta),b"JSON")+meta+
            struct.pack("<I4s",len(data),b"BIN\0")+data)


if __name__ == "__main__":
    OUT.write_bytes(build())
