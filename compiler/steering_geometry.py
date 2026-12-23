"""Identify the rigid cabin wheel and fit its grip plane in oriented source space."""
import re

import numpy as np


# GTA V skeleton tag of the steeringwheel joint. The importer carries the
# original tag even if a model editor renamed the bone.
STEERING_TAG = 20285
_WHEEL = re.compile(r"steer(?:ing)?[ _.-]*wheel|hand[ _.-]*wheel",re.I)
_FIXED = re.compile(r"dashboard|dash[ _.-]*board|column|steer(?:ing)?[ _.-]*(?:rack|shaft)|stalk|shroud",re.I)


def _identity(item):
    extra=item.get("extras")
    if not isinstance(extra,dict):extra={}
    names=" ".join(str(x) for x in (item.get("name",""),extra.get("component",""),
                                      extra.get("boneName",""),extra.get("sourceJoint","")))
    if _FIXED.search(names):return False
    if extra.get("sourceJoint")==STEERING_TAG or _WHEEL.search(names):return True
    if "sourceJoint" in extra:return False
    return None


def candidates(doc,cfg):
    """Group referenced primitives by their nearest steering assembly.

    A steering root can own multiple meshes. Exclude road wheels, separately
    tagged joints, columns and dashboard siblings. Explicit primitive tags
    can isolate a wheel within a mesh shared with the dashboard.
    """
    from complex_drawable import scene_nodes
    instances,_=scene_nodes(doc,cfg)
    nodes=doc["nodes"]
    roots={}
    for i,n in enumerate(nodes):
        for child in n.get("children",()):
            roots[child]=i
    def owner(i):
        result=None
        seen_ancestors=set()
        while i is not None:
            if i in seen_ancestors:raise ValueError("Cyclic steering hierarchy")
            seen_ancestors.add(i)
            marker=_identity(nodes[i])
            if marker is False:break
            if marker:result=i
            i=roots.get(i)
        return result
    groups={}
    seen=set()
    for i,m,corner in instances:
        if corner:continue
        mesh=doc["meshes"][nodes[i]["mesh"]]
        root=owner(i)
        tag=_identity(mesh)
        if tag is False:root=None
        if tag and root is None and _identity(nodes[i]) is not False:root=i
        prims=mesh["primitives"]
        indices=mesh.get("_source_primitives",range(len(prims)))
        for j,prim in zip(indices,prims,strict=True):
            marker=_identity(prim)
            if marker is False or (root is None and not marker):continue
            if (i,j) in seen:return {}
            seen.add((i,j))
            groups.setdefault(root if root is not None else i,{})[i,j]=(m,prim)
    return groups


def positions(doc,data,selection):
    from glb_geometry import rows
    parts=[]
    for matrix,prim in selection.values():
        pts=np.asarray(rows(doc,data,prim["attributes"]["POSITION"],"VEC3",(5126,)))
        if "indices" in prim:
            indices=rows(doc,data,prim["indices"],"SCALAR",(5121,5123,5125))
            idx=np.unique(indices)
            if idx[-1]>=len(pts):raise ValueError("Invalid steering mesh indices")
            pts=pts[idx]
        transform=np.asarray(matrix)
        parts.append(pts@transform[:3,:3].T+transform[:3,3])
    return np.vstack(parts) if parts else None


def fit_ring(points):
    """Fit the rim, not the dashboard-facing hub or the high-density controls."""
    points=np.unique(points,axis=0)
    if len(points)<8 or not np.isfinite(points).all():return None
    centre=(points.min(0)+points.max(0))/2
    basis=points-points.mean(0)
    _,scales,axes=np.linalg.svd(basis,full_matrices=False)
    if scales[0]<=0 or scales[1]<.35*scales[0] or scales[2]>.7*scales[1]:return None
    for _ in range(2):
        plane=(points-centre)@axes[:2].T
        length=np.linalg.norm(plane,axis=1)
        # One outer sample per angular sector makes the fit independent of tessellation.
        # A low-poly grip may have far fewer radial segments than its hub.
        # Count only outer directions. Coarsen the bins if a finer partition
        # would substitute spoke or button vertices for missing rim samples.
        sectors=min(32,len(points))
        angle=np.arctan2(plane[:,1],plane[:,0])
        while True:
            labels=np.floor((angle/2/np.pi+.5)*sectors+.5).astype(int)%sectors
            idx=[group[length[group].argmax()] for k in range(sectors)
                 if len(group:=np.flatnonzero(labels==k))]
            outer=length[idx]>=.75*length.max()
            if np.count_nonzero(outer)>=.70*sectors:break
            if sectors<=8:return None
            sectors=max(8,sectors//2)
        angles=np.sort(angle[idx][outer])
        if np.max(np.diff(np.r_[angles,angles[0]+2*np.pi]))>np.pi/2+1e-6:return None
        rim=points[idx]
        origin=rim.mean(0)
        _,scales,axes=np.linalg.svd(rim-origin,full_matrices=False)
        if scales[1]<.65*scales[0] or scales[2]>.35*scales[1]:return None
        xy=(rim-origin)@axes[:2].T
        a=np.c_[2*xy,np.ones(len(rim))]
        uv=np.linalg.lstsq(a,np.sum(xy*xy,axis=1),rcond=None)[0][:2]
        centre=origin+uv@axes[:2]
    radii=np.linalg.norm(xy-uv,axis=1)
    radius=np.median(radii)
    if np.std(radii)>.15*radius:return None
    return centre, axes[-1],radius


def selection(doc,data,cfg):
    if not doc.get("nodes"):return {},None
    groups=candidates(doc,cfg)
    if len(groups)!=1:return {},None
    root,group=next(iter(groups.items()))
    if data is None or len(data)==0:return group,None
    points=positions(doc,data,group)
    ring=fit_ring(points)
    if ring is None:return {},None
    centre,axis,radius=ring
    # A distant dashboard or a long steering column sharing the same mesh
    # makes the rigid assignment unsafe. Keep that ambiguous assembly static.
    if np.max(np.abs((points-centre)@axis))>radius:return {},None
    extra=doc["nodes"][root].get("extras")
    if (isinstance(extra,dict) and extra.get("sourceJoint")==STEERING_TAG
            and "pivot" in extra and "mesh" in doc["nodes"][root]):
        # GTA V node positions are already in source model space. Check that
        # the source pivot is near the fitted axis, not necessarily on the
        # rim plane. A pivot behind the spokes is normal.
        from vehicle_scene import point
        pivot=np.asarray(extra["pivot"],dtype=float)
        if pivot.shape!=(3,) or not np.isfinite(pivot).all():return {},None
        matrix=next((m for (i,_),(m,_) in group.items() if i==root),None)
        if matrix is not None:
            delta=np.asarray(point(matrix,pivot))-centre
            if np.linalg.norm(np.cross(delta,axis))>radius*.25:return {},None
    return group,points
