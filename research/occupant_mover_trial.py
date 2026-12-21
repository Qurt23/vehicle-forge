"""Experimental native seat-mover orientation trial, outside supported compilation.

Use the selected donor hierarchy and rotate the complete seat subtree about its
edited occupant marker. Retain every descendant local transform. This tests
whether native task heading follows the mover instead of an individual leaf.
"""
import struct
import numpy as np

from joint_pose import rotation_quaternion
from reference_fragment import FragmentView
from seat_group import translate as translate_leaves, yaw_matrix
from native_preflight import verify_pose
from vehicle_scene import affine


def rotate_subtree(fragment,bones,root,marker,rotation):
    v,ptr=fragment.v,fragment.ptr
    sk=ptr(fragment.draw+24)
    descriptors,inverse,local=(ptr(sk+field) for field in (40,48,56))
    count=struct.unpack_from("<H",v,sk+108)[0]
    if len(bones)!=count or root<1 or marker<1:raise ValueError("Invalid seat subtree")
    parents=[65535 if b["parent"] is None else b["parent"] for b in bones]
    locals_=np.frombuffer(v,"<f4",count*16,local).reshape(count,4,4)[:,:,:3].copy()
    inverses=np.frombuffer(v,"<f4",count*16,inverse).reshape(count,4,4)[:,:,:3].copy()
    world=verify_pose(parents,locals_,inverses)
    members={root}
    for i,parent in enumerate(parents):
        if parent in members:members.add(i)
    if marker not in members or parents[marker]!=root:raise ValueError("Marker does not belong to selected seat mover")
    # Row-vector rigid transform about the current, already translated marker.
    pivot=world[marker,3,:3].copy();transform=np.eye(4)
    transform[:3,:3]=rotation;transform[3,:3]=pivot-pivot@rotation
    rotation_quaternion(rotation)
    moved={i:world[i]@transform for i in members}
    root_local=moved[root]@np.linalg.inv(world[parents[root]])
    q=struct.unpack_from("<4f",v,descriptors+80*root)
    if not np.allclose(np.asarray(affine({"rotation":q}))[:3,:3].T,locals_[root,:3,:3],atol=3e-5):
        raise ValueError("Inconsistent mover quaternion")
    if not np.allclose(struct.unpack_from("<3f",v,descriptors+80*root+16),locals_[root,3],atol=3e-5):
        raise ValueError("Inconsistent mover translation")
    world_table=ptr(ptr(160)+32) if struct.unpack_from("<Q",v,160)[0] else None
    if world_table is not None:
        for i in members:
            q=struct.unpack_from("<4f",v,world_table+48*i+32)
            if not np.allclose(np.asarray(affine({"rotation":q}))[:3,:3].T,world[i,:3,:3],atol=3e-5):
                raise ValueError("Inconsistent subtree world rotation")
            if not np.allclose(struct.unpack_from("<3f",v,world_table+48*i+16),world[i,3,:3],atol=3e-5):
                raise ValueError("Inconsistent subtree world translation")
    struct.pack_into("<4f",v,descriptors+80*root,*rotation_quaternion(root_local[:3,:3]))
    struct.pack_into("<3f",v,descriptors+80*root+16,*root_local[3,:3])
    for j in range(4):struct.pack_into("<3f",v,local+64*root+16*j,*root_local[j,:3])
    for i,new in moved.items():
        inv=np.linalg.inv(new)
        for j in range(4):struct.pack_into("<3f",v,inverse+64*i+16*j,*inv[j,:3])
        if world_table is not None:
            struct.pack_into("<3f",v,world_table+48*i+16,*new[3,:3])
            struct.pack_into("<4f",v,world_table+48*i+32,*rotation_quaternion(new[:3,:3]))
    verify_pose(parents,*[np.frombuffer(v,"<f4",count*16,at).reshape(count,4,4)[:,:,:3] for at in (local,inverse)])


def translate(section,bones,offsets,base,steering=None,steering_rotation=None,seat_yaws=None):
    output=translate_leaves(section,bones,offsets,base,steering=steering,steering_rotation=steering_rotation)
    fragment=FragmentView(bytearray(output),b"")
    pairs={"left":("seat_dside_f","seat_base_lf"),"right":("seat_pside_f","seat_base_rf")}
    for side,yaw in (seat_yaws or {}).items():
        if not yaw:continue
        marker,base_bone=(next(b for b in bones if b["name"]==name) for name in pairs[side])
        if marker["parent"]!=base_bone["parent"]:raise ValueError("Seat siblings do not share a mover")
        rotate_subtree(fragment,bones,marker["parent"],marker["index"],yaw_matrix(yaw))
    return bytes(fragment.v)
