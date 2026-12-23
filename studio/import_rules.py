import reference_data
"""Import checks. Rules receive an analysis, never mutate an asset or the donor."""
from collections import Counter
import re
import numpy as np
from project import NATIVE_BRAKE_SCALE, effective_fit, LOCAL, load, plan, preflight
from fit_scene import inspect_scene
from viewport import array

RULES = {}
CHECKS = []


def rule(key, category, condition, strategy, dependencies, structures, procedure):
    def register(check):
        RULES[key] = dict(category=category, detection=condition, correction=strategy,
                          dependencies=dependencies, structures=structures, validation=procedure,
                          confidence="High for measured facts, medium for geometric estimates, low for name hints",
                          native="Unverified on this source", regression="test_import_rules.ImportRules.test_"+check.__name__)
        CHECKS.append((key,check))
        return check
    return register


def apply_verified(p, doc, blob):
    """Fill unset template settings on a fresh import only. Never commit guessed seats."""
    cfg, fit = p["config"], p["fit"]
    if p["template"] != "phoenix" or cfg.get("wheel_source") != "native":
        return []
    from startup_family import ATTACHMENTS
    changes = []
    for key,value in (("brake_scale",NATIVE_BRAKE_SCALE),("orient_right_wheels",True),("omit_visuals",list(ATTACHMENTS))):
        if key not in fit:
            fit[key]=value
            changes.append(key)
    if "seat_preview" not in cfg and not cfg.get("apply_seat_anchors"):
        seats=inspect_scene(doc,blob,cfg)["seats"]
        if seats:
            cfg["seat_preview"]=seats
            changes.append("Seat guides only")
    return changes


def dimensions(scene, mounts=None):
    wheels=scene["wheels"]
    out={"source_extent":(np.array(scene["bounds"][1])-scene["bounds"][0]).tolist()}
    if set(wheels) != {"lf","rf","lr","rr"}:return out
    def spans(points):
        return [sum(points[k][2] for k in ("lr","rr"))/2-sum(points[k][2] for k in ("lf","rf"))/2,
                points["rf"][0]-points["lf"][0],points["rr"][0]-points["lr"][0]]
    raw=spans({k:w["center"] for k,w in wheels.items()})
    out["axles"]=raw
    if mounts is None:return out
    target=spans(mounts)
    if not np.isfinite(raw+target).all() or min(raw)<=0 or min(target)<=0:return out
    scales=np.array(target)/raw
    if not np.isfinite(scales).all():return out
    factor=float(np.median(scales))
    out.update(axles=raw, target=target, estimated_scale=factor,
               score=round(100*min(scales)/max(scales)),scale_spread=float(max(scales)/min(scales)),
               estimated_dimensions=(factor*np.array(out["source_extent"])).tolist())
    return out


def hub_positions(ref):
    mounts = ref["wheel_mounts"]
    if len(mounts) != 4 or {m["bone"] for m in mounts} != {"wheel_lf","wheel_rf","wheel_lr","wheel_rr"}:
        raise ValueError("Four distinct native wheel mounts required.")
    return {m["bone"][6:]:(x,z,-y) for m in mounts for x,y,z in [m["centre"]]}


class Analysis:
    def __init__(self,p,doc,blob):
        self.p,self.doc,self.blob=p,doc,blob
        self.rows=[]
        self.data={}
        self.scene=inspect_scene(doc,blob,p["config"])

    def issue(self,level,component,cause,action,confidence="High",target=None,page=1):
        self.rows.append(dict(rule=self.key,severity=level,component=component,cause=cause,
                              action=action,confidence=confidence,target=target,page=page,
                              native=RULES[self.key]["native"]))


@rule("fit.axes","Fit","Measure wheelbase and tracks against mount pivots","Review fit before changing anchors",
      "Native wheel mounts","Individual or merged tires","Inspect wheels under steering and suspension travel")
def fit(a):
    # Report measured source hubs even when local donor resources are unavailable.
    a.data["fit"]=dimensions(a.scene)
    method=a.scene.get("method")
    if a.scene.get("ground_planes"):
        a.issue("Info","Ground plane","Transparent ground quad excluded from vehicle dimensions","Check fitted preview against original.")
    if method:
        estimated=any(w.get("anchor_only") for w in a.scene["wheels"].values())
        a.issue("Warning" if estimated else "Info","Compatibility fallback applied" if estimated else "Automatically configured",
                "Hub detection: "+method,"Check clearance and overlapping wheels in fitted preview." if estimated else "Verify wheel centers.","Low" if estimated else "High",page=5)
    if a.scene["seats"] and any("Estimated" in s.get("confidence","") for s in a.scene["seats"].values()):
        a.issue("Warning","Manual refinement recommended","Seat guides estimated from cabin bounds. Native seating retained.","Review occupant height before enabling offsets.","Low",page=4)
    a.data["wheels"]=a.scene["wheels"]
    a.data["orientation"]=a.p["config"]["orientation"]
    a.data["separate_wheel_roots"]=len({v["node"] for v in a.scene["wheels"].values()})
    if a.data["separate_wheel_roots"]==1 and len(a.scene["wheels"])==4:
        a.issue("Info","Shared tire mesh","Four local anchors on one mesh","Native wheels required. Inspect fitted positions.","Medium",page=5)
    if a.p["config"].get("wheel_meshes"):
        a.issue("Info","Native wheels",f"{len(a.p['config']['wheel_meshes'])} additional wheel-only mesh candidates","Check fitted preview against source.","Medium",page=5)
    a.data["profile"]=dict(template=a.p["template"],stock_physics=True,alternatives=[],
                           omitted=a.p["fit"].get("omit_visuals",[]),brakes=effective_fit(a.p).get("brake_scale"))
    for k,w in a.scene["wheels"].items():
        gap=(w["center"][1]-w["radius"]-a.scene["bounds"][0][1])/w["radius"]
        if abs(gap)>.15:
            a.issue("Warning",k,"Tire bottom differs from source floor by over 15% of radius","Check ground contact and suspension travel.","Medium",("anchor",k),5)
    from donor_profiles import require
    a.selected_path, ref=reference_data.reference(require(a.p["template"])+".zft")
    a.selected_reference = ref
    mounts=hub_positions(ref)
    d=dimensions(a.scene,mounts)
    a.data["fit"]=d
    if "score" not in d:
        a.issue("Warning","Wheel geometry","Four measurable hubs unavailable","Review manual anchors and orientation","Medium",page=5)
        return
    a.issue("Info",a.p["template"].title()+" · donor profile",
            f"Axle proportion fit {d['score']}/100 · wheelbase and tracks "+", ".join(f"{n:.4g}" for n in d["axles"]),
            f"Estimated scale ×{d['estimated_scale']:.4g}. Check clearance. Collision and suspension inherited.","Medium",page=5)
    if d["scale_spread"]>1.12:
        a.issue("Warning","Proportions","Wheelbase and track scales differ by over 12%","Check body stretching in fitted preview","Medium",page=5)
    if a.scene["backwards"]:
        a.issue("Warning","Direction","Component cues suggest reversed travel","Review forward axis before fitting","Low",page=5)
    for k,w in a.scene["wheels"].items():
        if "anchor" in w and np.linalg.norm(np.array(w["anchor"])-w["center"])>.15*w["radius"]:
            a.issue("Warning",k,"Anchor offset exceeds 15% of tire radius","Inspect wheel pivot","Medium",("anchor",k),5)


@rule("fit.clearance","Fit","Compare fitted geometry with the inherited collision envelope",
      "Report gaps without changing the donor","Prepared intact composite","Four assigned anchors",
      "Check obstacles, ground, curbs and entry in game")
def clearance(a):
    from collision_fit import describe, offsets, read_envelope
    from complex_drawable import scene_instances
    from donor_profiles import pinned_reference
    from reference_fragment import ReferenceFragment
    from vehicle_scene import point
    if not getattr(a, "selected_path", None):
        return
    pinned_reference(a.p["template"], "", a.selected_reference)
    count, collision, original = read_envelope(ReferenceFragment(a.selected_path))
    row = a.data["clearance"] = dict(children=count, inherited=collision.tolist(),
                                     stockOffsets=offsets(collision, original))
    cfg = a.p["config"]
    if set(cfg.get("wheels",{})) != {"lf","rf","lr","rr"}:
        return
    matrix = scene_instances(a.doc, cfg, a.selected_reference, placement_only=True)
    corners = np.array([(x,-z,y) for x,y,z in (point(matrix, p) for p in a.scene["bounds"])])
    # The placement returned above is a positive, axis-aligned scale and translation.
    fitted = np.array([corners.min(axis=0), corners.max(axis=0)])
    if not np.isfinite(fitted).all():
        raise ValueError("Check fitted body bounds and wheel anchors.")
    delta = row["estimatedOffsets"] = offsets(collision, fitted)
    excess = [face for face in delta if abs(delta[face]) > abs(row["stockOffsets"][face])+1e-5]
    a.issue("Info","Inherited collision · estimated",describe(delta) +
            (" Larger gaps than the stock vehicle at " + ", ".join(excess) + "." if excess else ""),
            "Check curb, obstacle and entry clearance in game. Source bounds include wheel geometry. "
            "These boxes do not predict exact contact.","Medium",page=5)


def profile_geometry(a, donor):
    """Compare prepared references only. The normal donor gate still owns eligibility."""
    from donor_profiles import TIERS, pinned_reference
    from occupant_fit import PAIRS
    from panels import JOINTS
    hierarchy = mounts = None
    for tier in TIERS:
        selected = not tier and donor == a.p["template"]
        ref = getattr(a, "selected_reference", None) if selected else None
        if ref is None:
            _, ref = reference_data.reference(donor+tier+".zft")
        pinned_reference(donor, tier, ref)
        joints = [(b["name"],b["parent"]) for b in ref["drawable"]["skeleton"]]
        hubs = hub_positions(ref)
        if hierarchy is not None and (joints != hierarchy or hubs != mounts):
            raise ValueError("Joint hierarchy or wheel mounts differ between detail levels.")
        hierarchy, mounts = joints, hubs
    bones = {name for name, _ in hierarchy}
    if len(bones) != len(hierarchy):
        raise ValueError("Ambiguous joint names in the prepared profile.")
    cfg = a.p["config"]
    required = {"chassis", *("wheel_"+key for key in mounts)}
    required.update(JOINTS[role] for role in cfg.get("panels",{}))
    if cfg.get("apply_seat_anchors",True):
        for side in cfg.get("seat_preview",{}):
            required.update(PAIRS[side])
    if "steering_target" in cfg:
        required.add("steeringwheel")
    if required - bones:
        raise ValueError("Missing selected joints: "+", ".join(sorted(required-bones)))
    d = dimensions(a.scene, mounts)
    if "score" not in d:
        raise ValueError("Check front/rear and left/right wheel anchors.")
    return dict(axles=d["target"], score=d["score"], scaleSpread=d["scale_spread"],
                jointCount=len(bones), steering="steeringwheel" in bones,
                frontSeats=sorted(side for side,names in PAIRS.items() if set(names) <= bones),
                panels=sorted(role for role,joint in JOINTS.items() if joint in bones))


@rule("fit.profiles","Fit","Compare prepared, pinned tiers and selected joints","Retain the selected donor",
      "Prepared donor references","Four measured wheel centres","Verify each candidate independently in game")
def donor_comparison(a):
    from donor_profiles import PINS
    profile = a.data.get("profile")
    if profile is None or "axles" not in a.data.get("fit",{}):
        return
    matches, skipped = [], []
    for name in sorted(PINS):
        try:
            matches.append(dict(donor=name, **profile_geometry(a,name)))
        except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
            skipped.append(dict(donor=name, reason=str(exc) or "Incomplete local reference."))
    matches.sort(key=lambda row:(row["scaleSpread"],row["donor"]))
    profile.update(geometryComparison=matches, unavailable=skipped)
    profile["alternatives"] = [r["donor"] for r in matches if r["donor"] != a.p["template"]]
    if len(matches) > 1:
        scores = ", ".join(f"{r['donor']} {r['score']}/100" for r in matches)
        tied = matches[0]["score"] == matches[1]["score"]
        a.issue("Info","Axle proportions",scores,
                ("No clear geometric preference. " if tied else "") +
                "Only axle spacing and selected joint availability were compared. "
                "Check panel fit and handling before changing the donor. Current selection retained.",
                "Medium",page=5)
    for row in skipped:
        if row["donor"] != a.p["template"] or "score" in a.data["fit"]:
            a.issue("Info",row["donor"]+" · comparison unavailable",row["reason"],
                    "Prepare the profile to compare its geometry. The selected donor is unchanged.",page=5)


@rule("scene.parts","Components","Token and transformed geometry search","Preview seats, preserve manual placements",
      "Scene hierarchy","Static scene","Inspect occupant, entry, roof, camera and donor clearance")
def parts(a):
    labels={}
    nodes=a.doc["nodes"]
    for i,n in enumerate(nodes):
        text=n.get("name","").lower()
        for token in ("seat","steering","pedal","door","hood","bonnet","trunk","interior","wheel","rim",
                      "tire","glass","headlight","taillight","collision","brake","mirror","bumper"):
            if token in text:labels.setdefault(token,[]).append(i)
    a.data.update(components=labels,nodes=len(nodes),skins=len(a.doc.get("skins",[])),
                  transformed=sum(any(k in n for k in ("matrix","rotation","scale","translation")) for n in nodes),
                  seat_candidates=a.scene["seats"], identity=a.p.get("identityOrigins",{}))
    a.issue("Info","Components",", ".join(f"{k} {len(v)}" for k,v in labels.items()) or "No named groups",
            "Name hints only. Check resource hierarchy.","Low",page=3)
    a.issue("Warning","Occupants",f"{len(a.scene['seats'])} estimated seats. Camera and exit paths unverified.",
            "Review guides in Seats before enabling offsets.","Low",page=4)
    if a.p["config"].get("seat_preview"):
        factor=a.data.get("fit",{}).get("estimated_scale")
        for side,seat in a.p["config"]["seat_preview"].items():
            if factor and (a.scene["bounds"][1][1]-seat["position"][1])*factor<.82:
                a.issue("Warning",side,"Low estimated clearance above seat","Check headroom against the roof in the occupant editor.","Low",("anchor",side),4)
    if a.p["template"]=="phoenix" and not a.p["fit"].get("omit_visuals"):
        a.issue("Warning","Donor","Optional donor parts retained","Review optional parts or use Auto Configure.",page=3)
    if any("skin" in n for n in nodes):
        a.issue("Error","Skin","Source skin deformation is not transferred","Review rest pose and skeleton.",page=6)


@rule("mesh.integrity","Geometry","Inspect indices, area, transforms, UVs and vertex frames",
      "Skip non-surfaces, preserve source, rebuild supported frames","glTF buffers","Triangle lists",
      "Compare silhouette, seams and fitted LODs")
def geometry(a):
    doc,blob=a.doc,a.blob
    stats=Counter(meshes=len(doc["meshes"]), skipped=doc.get("_skipped_guides",0))
    stats["mirrored"]=sum(bool(np.linalg.det(m[:3,:3])<0) for m in a.scene["matrices"].values())
    if stats["skipped"]:
        a.issue("Info","Non-surfaces",f"Skipped {stats['skipped']} line/point primitives","Source preserved.")
    seen=set()
    for i,m in enumerate(doc["meshes"]):
        for p in m["primitives"]:
            attrs=p["attributes"]
            v=array(doc,blob,attrs["POSITION"])
            ix=array(doc,blob,p["indices"]).reshape(-1) if "indices" in p else np.arange(len(v))
            target=("mesh",i)
            name=m.get("name") or f"Mesh {i}"
            if p.get("mode",4)!=4 or len(ix)%3 or np.any(ix>=len(v)) or not np.isfinite(v).all():
                a.issue("Blocking",name,"Invalid triangle stream","Re-export indexed triangles.",target=target)
                continue
            signature=(attrs["POSITION"],p.get("indices"),p.get("material"),i)
            if signature in seen:
                a.issue("Warning",name,"Repeated surface and material references","Check for intentional layering or depth flicker.","Medium",target)
            seen.add(signature)
            faces=ix.reshape(-1,3)
            x,y,z=v[faces].transpose(1,0,2).astype(float)
            cross=np.cross(y-x,z-x)
            bad=int(np.count_nonzero(~cross.any(axis=1)))
            stats.update(triangles=len(faces),vertices=len(v),degenerate=bad,primitives=1,
                         missing_normals=int("NORMAL" not in attrs),missing_tangents=int("TANGENT" not in attrs),
                         partitioned=int(len(ix)>65535))
            for uv in (k for k in attrs if k.startswith("TEXCOORD_")):stats[uv]+=1
            if bad:
                a.issue("Warning",name,f"{bad} zero-area triangles","Review mesh cleanup in source.",target=target)
            if "NORMAL" in attrs:
                n=array(doc,blob,attrs["NORMAL"])
                if not np.isfinite(n).all() or np.any(np.linalg.norm(n,axis=1)<1e-8):
                    a.issue("Error",name,"Invalid surface normals","Recalculate source normals.",target=target)
                elif len(faces) and np.mean(np.sum(cross*n[faces[:,0]],axis=1)<0)>.8:
                    a.issue("Warning",name,"Most normals oppose winding","Inspect sidedness before flipping.","Medium",target)
            if "material" not in p or p["material"]>=len(doc.get("materials",[])):
                a.issue("Blocking",name,"Missing material binding","Assign a glTF material.",target=target)
            else:
                mat=doc["materials"][p["material"]]
                for group in (mat,mat.get("pbrMetallicRoughness",{})):
                    for key,r in group.items():
                        if key.endswith("Texture") and isinstance(r,dict):
                            uv=r.get("extensions",{}).get("KHR_texture_transform",{}).get("texCoord",r.get("texCoord",0))
                            if f"TEXCOORD_{uv}" not in attrs:
                                a.issue("Error",name,f"{key} references missing UV{uv}","Repair texture coordinates.",target=target)
    if stats["missing_tangents"] or stats["missing_normals"]:
        a.issue("Info","Surface frames",f"{stats['missing_normals']} primitives without normals and {stats['missing_tangents']} without tangents",
                "Compiler builds missing frames. Inspect normal maps under moving light.")
    if stats["mirrored"]:
        a.issue("Info","Mirrored nodes","Negative transform determinant","Compiler reverses winding on mirrored instances.")
    a.data["geometry"]=dict(stats)
    a.issue("Info","Geometry",f"{stats['triangles']:,} source triangles · {stats['mirrored']} mirrored transforms",
            f"{stats['partitioned']} large primitives. Inspect high, medium and base previews.",page=8)


@rule("material.pbr","Materials","Inspect source PBR and compiler classifications","Keep source factors and overrides",
      "Material plan","glTF PBR","Compare in daylight, shadow and motion")
def materials(a):
    rows=plan(a.doc,a.p["config"]["material_overrides"])
    from vehicle_lighting import legacy_gta5_lighting
    if legacy_gta5_lighting(a.doc):
        a.issue("Warning","Lighting", "GTA V source light IDs are missing", "Reimport the original mod to recover source colors and lamp functions.",page=2)
    if any(row["role"]=="light" or "baseColorTexture" in row["textures"] for row in rows):
        from light_assignments import resolve_auto
        from native_materials import front_variants
        from pathlib import Path
        cfg=a.p["config"]
        lamps,_,white,regions=resolve_auto(Path(a.p["source"]),a.doc,a.blob,cfg,rows)
        preview=dict(automotive=list(rows), materials=list(a.doc["materials"]))
        variants=front_variants(preview,regions,cfg["material_overrides"],white.copy())
        for node,prim in variants:
            mesh=a.doc["nodes"][node]["mesh"]
            i=a.doc["meshes"][mesh]["primitives"][prim]["material"]
            note="Separate front LED material; neutral highlights only"
            if note not in rows[i]["notes"]:
                rows[i]["notes"].append(note)
        for i in white:
            rows[i]["notes"].append("Front LED candidate; only neutral emission maps receive color correction")
    images=a.doc.get("images",[])
    a.data["source_pbr"]=[{k:m[k] for k in ("name","pbrMetallicRoughness","doubleSided","alphaMode","alphaCutoff","emissiveFactor","extensions","normalTexture","emissiveTexture","occlusionTexture") if k in m} for m in a.doc["materials"]]
    a.data.update(images=len(images),external_images=sum("uri" in i and not i["uri"].startswith("data:") for i in images),
                  materials=rows)
    a.issue("Info","Materials",f"{len(rows)} materials · {len(images)} images","Inspect shader assignments.",page=2)
    for i,t in enumerate(a.doc.get("textures",[])):
        if not 0<=t.get("source",-1)<len(images):
            a.issue("Blocking",f"Texture {i}","Missing standard image source","Export a PNG or JPEG fallback.",page=2)
    for i,(r,m) in enumerate(zip(rows,a.doc["materials"])):
        from complex_drawable import compatible_samplers
        _,fallback=compatible_samplers(m,r)
        notes=list(r["notes"])+fallback
        pbr=m.get("pbrMetallicRoughness",{})
        for group in (m,pbr):
            for key,ref in group.items():
                if key.endswith("Texture") and isinstance(ref,dict) and not 0<=ref.get("index",-1)<len(a.doc.get("textures",[])):
                    a.issue("Blocking",r["name"],"Invalid "+key+" index","Reconnect source image.",target=("material",i),page=2)
        if max(pbr.get("baseColorFactor",[1]*4)[:3])<.003:notes.append("near-black base factor")
        if m.get("alphaMode","OPAQUE") not in ("OPAQUE","BLEND","MASK"):notes.append("unknown alpha mode")
        if pbr.get("metallicFactor",1)>.9 and pbr.get("roughnessFactor",1)<.05:notes.append("mirror-like finish")
        if notes:a.issue("Warning",r["name"]," · ".join(notes),"Review material and reflections.","Medium",("material",i),2)


def analyze(p,doc,blob):
    a=Analysis(p,doc,blob)
    for a.key,check in CHECKS:
        try:check(a)
        except (ValueError,TypeError,KeyError,IndexError,StopIteration,OSError) as exc:
            a.issue("Blocking",a.key,str(exc) or type(exc).__name__,"Review source and local profile dependencies.")
    try:
        _,_,messages=preflight(p,source_only=True)
        if messages:a.issue("Info","Automatic recovery"," · ".join(messages),"Apply Auto Repair All to update the project.",page=5)
    except (ValueError,OSError) as exc:
        a.issue("Blocking","Project",str(exc),"Resolve before compilation.",page=9)
    native=dict.fromkeys("registration spawn entry exit driving steering wheel_rotation suspension reflections lods donor_clearance display_name".split(),"untested")
    return dict(schema=1,model=p["model"],measurements=a.data,issues=a.rows,native=native)
