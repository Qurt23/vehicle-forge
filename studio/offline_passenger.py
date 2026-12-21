"""Offline front occupant reference poses sampled from locally decoded native clips."""
from functools import lru_cache
import hashlib
from pathlib import Path
import struct
import zlib

import numpy as np

from metadata_control import ENTRY, STORED, PLAIN, hash32
from late_vehicle_package import BASE_SHA, directory, model
from occupant_pose import CHAINS, placement

# Names resolved against the stock vehicle layout field and the available
# front-right native animation dictionaries. No vehicle identity is involved.
LAYOUTS = {hash32("layout_car_"+name): style for name,style in (
    ("classic", "classic"), ("classic_two_seater", "classic"),
    ("standard", "standard"), ("sports", "sports"))}


def clip_name(style, role="passenger"):
    suffix={"passenger":"front_right@normal@base", "driver":"front_left@normal@steer@two_hand"}[role]
    return f"gameplay@vehicles@car@in_seat@{style}@default@{suffix}/reference"


@lru_cache(maxsize=8)
def stock_layout(path, size, mtime, donor):
    with Path(path).open("rb") as stream:
        stream.seek(ENTRY)
        body=zlib.decompressobj().decompress(stream.read(STORED), PLAIN+1)
    if len(body)!=PLAIN or hashlib.sha256(body).hexdigest()!=BASE_SHA:
        raise ValueError("Unsupported stock vehicle layout metadata")
    at,_=model(body,directory(body),donor)
    return struct.unpack_from("<I",body,at+256)[0]


def layout_for(p):
    import project
    from reference_data import settings
    index=project.load(settings())
    if index.get("build")!="1.0.2.1":raise ValueError("Unsupported title build")
    archive=Path(index["title"]).with_name("packs.rpf")
    stamp=archive.stat()
    # The current compiler's super_low option inherits the Tempesta layout.
    donor="tempesta" if p["fit"].get("occupant_layout")=="super_low" else p["template"]
    return stock_layout(str(archive),stamp.st_size,stamp.st_mtime_ns,donor)


def cache_path(style, role="passenger"):
    import project,workspace_paths
    if style not in LAYOUTS.values():raise ValueError("Unknown animation layout style")
    return workspace_paths.root(project.HOME)/"GameData"/"OccupantPoses"/(style+{"passenger":"-front-right.json", "driver":"-front-left.json"}[role])


def model_body_scale(index, character):
    """Read the selected reference character's default outfit scale from SixNG metadata."""
    import json
    data=json.loads(Path(index).read_text(encoding="utf-8"))
    if data.get("version")!=5:
        raise ValueError("Unsupported SixNG ped model index version")
    row=data["by_model"][str(hash32(character.lower()))]
    variation,_,scale=row["outfits"][0]
    if not np.isfinite(scale) or scale<=0:
        raise ValueError("Invalid native outfit body scale")
    return variation,float(scale)


def scaled_joints(joints, scale):
    """Apply body proportions about the clip root, preserving root motion."""
    if not np.isfinite(scale) or scale<=0:
        raise ValueError("Invalid native outfit body scale")
    points={name:np.asarray(point,dtype=float) for name,point in joints.items()}
    if scale==1:return points
    root=points["SKEL_ROOT"]
    return {name:root+(point-root)*scale if name.startswith("SKEL_") else point
            for name,point in points.items()}


def sample_channel(times, values, time, interpolation, *, rotation=False):
    """Evaluate one native-exported glTF channel at a valid clip time."""
    times=np.asarray(times,dtype=float).reshape(-1)
    values=np.asarray(values,dtype=float)
    if not len(times) or len(values)!=len(times) or not np.isfinite(times).all() or not np.isfinite(values).all():
        raise ValueError("Invalid animation channel")
    if np.any(np.diff(times)<=0) or interpolation not in ("LINEAR","STEP") or not np.isfinite(time):
        raise ValueError("Unsupported animation channel")
    if time<times[0]-1e-5 or time>times[-1]+1e-5:
        raise ValueError("Animation time outside channel")
    right=int(np.searchsorted(times,time,side="right"))
    if right==0:return values[0]
    if right==len(times) or interpolation=="STEP":return values[right-1]
    left=right-1
    weight=(time-times[left])/(times[right]-times[left])
    a,b=values[left],values[right]
    if not rotation:return (1-weight)*a+weight*b
    # glTF rotation tracks interpolate with shortest-path unit quaternions.
    na,nb=np.linalg.norm(a),np.linalg.norm(b)
    if min(na,nb)<1e-8:raise ValueError("Invalid animation quaternion")
    a=a/na;b=b/nb
    dot=float(a@b)
    if dot<0:b=-b;dot=-dot
    if dot>0.9995:
        value=(1-weight)*a+weight*b
        return value/np.linalg.norm(value)
    angle=np.arccos(np.clip(dot,-1,1))
    return (np.sin((1-weight)*angle)*a+np.sin(weight*angle)*b)/np.sin(angle)


def sample_reference(path, style, role="passenger", *, animation=None, time=0.):
    """Evaluate a SixNG animation-only GLB in glTF Y-up metres."""
    from glb_geometry import read_glb, rows, entry
    from vehicle_scene import affine
    doc,blob=read_glb(path)
    nodes=doc["nodes"]
    anim,=[a for a in doc["animations"] if a.get("name")==(animation or clip_name(style,role))]
    animated=set()
    for channel in anim["channels"]:
        target=channel["target"]
        prop=target["path"]
        if prop not in ("translation","rotation","scale"):continue
        sampler=entry(anim["samplers"],channel["sampler"])
        times=rows(doc,blob,sampler["input"],"SCALAR",{5126})
        values=rows(doc,blob,sampler["output"],"VEC4" if prop=="rotation" else "VEC3",{5126})
        node=entry(nodes,target["node"])
        node[prop]=sample_channel(times,values,time,sampler.get("interpolation","LINEAR"),rotation=prop=="rotation")
        if prop=="rotation":animated.add(node.get("name",""))
    points={}; visited=set()
    names={name.casefold():name for chain in CHAINS for name in chain}
    names["skel_root"]="SKEL_ROOT"
    for name in ("IK_L_Hand","IK_R_Hand","IK_L_Foot","IK_R_Foot"):
        names[name.casefold()]=name
    def visit(i,parent):
        if i in visited:raise ValueError("Ambiguous skeleton hierarchy")
        visited.add(i)
        node=entry(nodes,i)
        world=parent@np.asarray(affine(node),dtype=float)
        name=names.get(node.get("name","").casefold())
        if name:
            if name in points:raise ValueError("Duplicate occupant joint")
            points[name]=world[:3,3].tolist()
        for child in node.get("children",[]):visit(child,world)
    scene=entry(doc["scenes"],doc.get("scene",0))
    for i in scene["nodes"]:visit(i,np.eye(4))
    required={"SKEL_ROOT","SKEL_Head","SKEL_Pelvis","SKEL_L_Hand","SKEL_R_Hand","SKEL_L_Foot","SKEL_R_Foot"}
    if required-points.keys() or len(animated)<10 or not np.isfinite(list(points.values())).all():
        raise ValueError("Reference clip lacks a complete animated occupant skeleton")
    return points


def load(p,doc,role="passenger"):
    import project
    style=LAYOUTS.get(layout_for(p))
    if style is None:return None
    record=project.load(cache_path(style,role))
    if record.get("build")!="1.0.2.1" or record.get("clip")!=clip_name(style,role):return None
    joints=scaled_joints(record["joints"],record.get("bodyScale",1.0))
    fit=placement(p,doc)
    # SixNG exports RAGE native metres as X right, Y up, Z rear, exactly
    # the coordinate basis of the compiler placement. Transform vectors only:
    # the clip's entity origin is placed at the editable seat marker.
    inverse=np.linalg.inv(fit[:3,:3])
    points={name:inverse@np.asarray(point,dtype=float) for name,point in joints.items()}
    if any(v.shape!=(3,) or not np.isfinite(v).all() for v in points.values()):return None
    return style, points


def load_driver(p,doc):
    return load(p,doc,"driver")


def lines(reference,seat,mid,basis):
    from viewport import OCCUPANT_COLOR
    _,points=reference
    # Native heading is not yet controlled by seat yaw. Keep the authentic
    # animation orientation in this reference rather than rotating it artificially.
    base=np.asarray(seat["position"],dtype=float)
    result=[]
    for chain in CHAINS:
        joints=[(base+points[name]-mid)@basis for name in chain if name in points]
        result.extend((OCCUPANT_COLOR,a,b) for a,b in zip(joints,joints[1:]))
    return result
