"""Map editable seat anchors to verified native sibling joints."""
import numpy as np

def anchor_offsets(doc,cfg,reference):
    from complex_drawable import scene_instances
    placement=np.array(scene_instances(doc,cfg,reference,placement_only=True))
    bones=reference["drawable"]["skeleton"]
    # The editor expresses neutral seat positions relative to template
    # seating markers, in oriented glTF coordinates (X, Y up, Z rear).
    out={}
    for side,seat in cfg.get("seat_preview",{}).items():
        name={"left":"seat_dside_f","right":"seat_pside_f"}[side]
        bone,=(b for b in bones if b["name"]==name)
        x,y,z,_=placement@np.r_[seat["position"],1.]
        out[side]=(np.array([x,-z,y])-bone["pivot"]).tolist()
    if not out:raise ValueError("Set a seat anchor before enabling native seat translation")
    return out



def steering_instance(doc,cfg):
    """Resolve one separately modeled steering wheel, excluding road wheels."""
    from complex_drawable import scene_nodes
    import re
    instances,_=scene_nodes(doc,cfg)
    selected=[]
    for i,m,corner in instances:
        if corner:continue
        node=doc["nodes"][i]
        mesh=doc["meshes"][node["mesh"]]
        if re.search(r"steer(?:ing)?[ _-]*wheel",node.get("name","")+" "+mesh.get("name",""),re.I):
            selected.append((i,m))
    return selected[0] if len(selected)==1 else None


def steering_component(doc,data,cfg):
    """Return the unique separately modeled steering surface in oriented source space."""
    from glb_geometry import primitive_streams
    from vehicle_scene import point
    selected=steering_instance(doc,cfg)
    if selected is None:return None
    i,m=selected
    mesh=doc["meshes"][doc["nodes"][i]["mesh"]]
    points=[point(m,(x,z,-y)) for prim in mesh["primitives"] for x,y,z in primitive_streams(doc,data,prim)[0]]
    if points:
        pts=np.asarray(points)
        if np.isfinite(pts).all() and (np.ptp(pts,axis=0)>0).sum()>=2:return pts
    return None


def steering_target(doc, data, cfg):
    """Resolve an explicit source target or a unique separate steering component."""
    if "steering_target" in cfg:
        value=np.asarray(cfg["steering_target"],dtype=float)
        if value.shape!=(3,) or not np.isfinite(value).all():
            raise ValueError("Invalid steering target coordinates")
        return value.tolist()
    pts=steering_component(doc,data,cfg)
    return ((pts.min(0)+pts.max(0))/2).tolist() if pts is not None else None


def steering_position(doc,data,cfg,reference):
    from complex_drawable import scene_instances
    target=steering_target(doc,data,cfg)
    if target is None:return None
    placement=np.asarray(scene_instances(doc,cfg,reference,placement_only=True))
    x,y,z,_=placement@np.r_[target,1.]
    return [float(x),float(-z),float(y)]


def steering_orientation(doc,data,cfg,reference):
    """Fit the wheel plane; leave donor orientation if no unique planar surface is found."""
    from complex_drawable import scene_instances
    matrix=np.asarray(scene_instances(doc,cfg,reference,placement_only=True))
    if "steering_normal" in cfg:
        source=np.asarray(cfg["steering_normal"],dtype=float)
        if source.shape!=(3,) or not np.isfinite(source).all() or np.linalg.norm(source)<1e-8:
            raise ValueError("Invalid steering plane normal")
        fitted=np.linalg.solve(matrix[:3,:3].T,source)
        normal=fitted[[0,2,1]]*[1,-1,1]
        normal/=np.linalg.norm(normal)
    else:
        pts=steering_component(doc,data,cfg)
        if pts is None:return None
        fitted=(np.c_[pts,np.ones(len(pts))]@matrix.T)[:,:3]
        native=fitted[:,[0,2,1]]*[1,-1,1]
        _,scales,axes=np.linalg.svd(native-native.mean(0),full_matrices=False)
        if len(scales)!=3 or scales[1]<=0 or scales[2]>.5*scales[1]:return None
        normal=axes[-1]
    wheel=[b for b in reference["drawable"]["skeleton"] if b["name"]=="steeringwheel"]
    if len(wheel)!=1:return None
    donor=np.asarray(wheel[0]["bind_matrix"]).reshape(4,4)[:3,:3]
    if normal@donor[1]<0:normal=-normal
    # The donor wheel rotates about its local Y axis. Preserve lateral roll.
    x=donor[0]-normal*(donor[0]@normal)
    if np.linalg.norm(x)<1e-6:return None
    x/=np.linalg.norm(x)
    return np.array([x,normal,np.cross(x,normal)]).tolist()


def yaw_matrix(degrees):
    if not np.isfinite(degrees) or abs(degrees)>30:
        raise ValueError("Seat yaw is outside the experimental +/-30 degree range")
    t=np.deg2rad(degrees);c,s=np.cos(t),np.sin(t)
    return np.array([[c,s,0],[-s,c,0],[0,0,1.]])


def translate(section, bones, offsets, base, steering=None, steering_rotation=None, seat_yaws=None):
    from reference_fragment import FragmentView
    from joint_pose import translate as translate_joints
    names={"left":("seat_dside_f","seat_base_lf"),
           "right":("seat_pside_f","seat_base_rf")}
    positions={}
    rotations={}
    for side,xyz in offsets.items():
        delta=np.asarray(xyz,dtype=float)
        if delta.shape!=(3,) or not np.isfinite(delta).all() or np.linalg.norm(delta)>.35:
            raise ValueError("Seat offset outside test envelope")
        group=[]
        for name in names[side]:
            matches=[b for b in bones if b["name"]==name]
            if len(matches)!=1:raise ValueError(f"Missing or ambiguous seat joint {name}")
            group.append(matches[0])
        if group[0]["parent"]!=group[1]["parent"]:
            raise ValueError("Seat marker and seat base do not share the verified mover")
        yaw=(seat_yaws or {}).get(side,0)
        turn=yaw_matrix(yaw)
        pivot=np.asarray(group[0]["pivot"])
        for b in group:
            positions[b["name"]]=pivot+delta+(np.asarray(b["pivot"])-pivot)@turn
            if yaw:rotations[b["name"]]=np.asarray(b["bind_matrix"]).reshape(4,4)[:3,:3]@turn
    if steering is not None:
        matches=[b for b in bones if b["name"]=="steeringwheel"]
        target=np.asarray(steering,dtype=float)
        if len(matches)!=1 or target.shape!=(3,) or not np.isfinite(target).all():
            raise ValueError("Missing or invalid steering target")
        if np.linalg.norm(target-np.asarray(matches[0]["pivot"]))>.35:
            raise ValueError("Steering target outside test envelope")
        positions["steeringwheel"]=target
    fragment=FragmentView(bytearray(section),b"")
    translate_joints(fragment,bones,positions)
    from joint_pose import rotate_leaf
    for name,rotation in rotations.items():rotate_leaf(fragment,bones,name,rotation)
    if steering_rotation is not None:
        rotate_leaf(fragment,bones,"steeringwheel",steering_rotation)
    return bytes(fragment.v)
