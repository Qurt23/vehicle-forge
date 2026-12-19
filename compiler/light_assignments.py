"""Source primitive/island lighting edits. No game inputs or UI dependencies."""
import base64
import hashlib
import json
import math
from io import BytesIO

import numpy as np
from vehicle_lighting import array, islands

FUNCTIONS = dict(daytime="Daytime running", low="Headlights", high="High beam",
                 tail="Taillights", brake="Brake", front="Front indicators",
                 rear="Rear indicators", side="Side indicators", reverse="Reverse", fog="Fog")
MASKS = ("Solid", "Source emission", "Neutral highlights", "Custom PNG")


def fingerprint(doc, blob):
    h = hashlib.sha256(blob)
    h.update(json.dumps(doc, sort_keys=True, separators=(",",":")).encode())
    return h.hexdigest()


def primitives(doc, cfg):
    def visit(i):
        node=doc["nodes"][i]
        if "mesh" in node and i not in cfg.get("ground_planes",()):
            for j,prim in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
                yield (i,j),prim
        for child in node.get("children",()):
            yield from visit(child)
    for i in doc["scenes"][doc.get("scene",0)]["nodes"]:
        yield from visit(i)


def triangles(doc, blob, prim):
    if "indices" in prim:
        return array(doc,blob,prim["indices"]).reshape(-1,3)
    return np.arange(doc["accessors"][prim["attributes"]["POSITION"]]["count"]).reshape(-1,3)


def custom_image(encoded):
    from PIL import Image
    if not isinstance(encoded,str) or len(encoded)>12*1024*1024:
        raise ValueError("Use a mask under 9 MiB")
    data=base64.b64decode(encoded,validate=True)
    with Image.open(BytesIO(data),formats=["PNG"]) as im:
        if max(im.size)>4096 or im.is_animated:
            raise ValueError("Use a still PNG up to 4096 x 4096")
        im.load()
    return data


def resolve(doc,blob,cfg):
    state=cfg.get("lighting")
    if not state:
        return {}
    if state.get("version")!=1 or state.get("source")!=fingerprint(doc,blob):
        raise ValueError("Lighting source changed. Review or reset Lighting before compiling.")
    changes=state["changes"]
    found=set()
    result={}
    for pair,prim in primitives(doc,cfg):
        key="%s:%s"%pair
        edits={k:v for k,v in changes.items() if k==key or k.startswith(key+":")}
        if not edits:
            continue
        if "material" not in prim:
            raise ValueError("Lighting needs a source material on "+key)
        idx=prim["material"]
        mat=doc["materials"][idx]
        for sub,ids in islands(triangles(doc,blob,prim)).items():
            region=f"{key}:{sub}"
            name=region if region in edits else key
            if name not in edits:
                continue
            found.add(name)
            item=edits[name]
            if item.get("role")!="ignore":
                rgb=item.get("color",[])
                strength=item.get("strength")
                if (item.get("role") not in FUNCTIONS or item.get("mask") not in MASKS or
                    len(rgb)!=3 or not all(0<=c<=1 for c in rgb) or not isinstance(strength,(int,float))
                    or not math.isfinite(strength) or not 0<=strength<=100):
                    raise ValueError("Invalid lighting edit at "+name)
                if item["mask"]!="Solid" and "TEXCOORD_0" not in prim["attributes"]:
                    raise ValueError("Lighting mask needs UVs at "+name)
                if item["mask"]=="Source emission" and "emissiveTexture" not in mat:
                    raise ValueError("No source emissive map at "+name)
                if item["mask"]=="Neutral highlights" and "baseColorTexture" not in mat.get("pbrMetallicRoughness",{}):
                    raise ValueError("No base color map at "+name)
            result[region]=(pair,idx,ids,item)
        if key in edits:
            found.add(key)
    if found!=set(changes):
        raise ValueError("Missing lighting component. Reset the stale assignment.")
    return result


def apply_edits(appearance, edits, slots, white, joints):
    rows,materials=appearance["automotive"],appearance["materials"]
    variants={}
    for pair,idx,ids,item in edits.values():
        for vertex in ids:
            slots.get(pair,{}).pop(vertex,None)
            if item["role"]=="ignore":
                joints.get(pair,{}).pop(vertex,None)
        if item["role"]=="ignore":
            continue
        key=idx,json.dumps(item,sort_keys=True)
        if key not in variants:
            row=rows[idx]
            if row["role"]=="glass":
                raise ValueError("Select the emitter behind the glass, not its transparent cover")
            mat=dict(materials[idx])
            ext=dict(mat.get("extensions",{}))
            ext["KHR_materials_emissive_strength"]={"emissiveStrength":item["strength"]}
            rgb=item["color"]
            mat.update(extensions=ext,emissiveFactor=rgb)
            if item["mask"]!="Source emission":
                mat.pop("emissiveTexture",None)
            if item["mask"]=="Custom PNG":
                custom_image(item["png"])
                mat["_lightMask"]=item["png"]
            slot=variants[key]=len(rows)
            if item["role"] in ("low","high","daytime") and min(rgb)>0 and len(set(rgb))==1:
                white.add(slot)
            materials.append(mat)
            rows.append(dict(row,role="light",shader="5a693bbe",emission=rgb,
                             ledAtlas=item["mask"]=="Neutral highlights",notes=list(row["notes"])))
        slots.setdefault(pair,{}).update(dict.fromkeys(ids,variants[key]))
    return slots


def mapped_texture(source,doc,blob,ref):
    from material_sources import image_bytes
    image=doc["images"][doc["textures"][ref["index"]]["source"]]
    return image_bytes(source,doc,blob,image)[0]


def filter_atlas(source,doc,blob,rows,regions):
    """Measure neutral coverage on each front island in its own UV domain."""
    from complex_drawable import material_uv
    from glb_geometry import primitive_streams
    from PIL import Image
    by_material={}
    for key,(idx,side,ids) in regions.items():
        if not any(rows[idx]["emission"]):
            by_material.setdefault(idx,[]).append(key)
    for idx,keys in by_material.items():
        mat=doc["materials"][idx]
        pbr=mat.get("pbrMetallicRoughness",{})
        ref=pbr.get("baseColorTexture")
        if not ref:
            continue
        def drop():
            for k in keys:
                regions.pop(k,None)
        if (len(set(pbr.get("baseColorFactor",[1]*4)[:3]))!=1 or
                mat.get("alphaMode","OPAQUE")!="OPAQUE" or
                not {"left","right"} <= {regions[k][1] for k in keys}):
            drop()
            continue
        from native_materials import led_mask
        from complex_drawable import compatible_samplers
        material,_=compatible_samplers(mat,rows[idx])
        image=mapped_texture(source,doc,blob,ref)
        with Image.open(BytesIO(led_mask(image))) as mask:
            channel=np.asarray(mask.getchannel("R"))
            sampled={}
            for key in keys:
                i,j,_=map(int,key.split(":"))
                if (i,j) not in sampled:
                    prim=doc["meshes"][doc["nodes"][i]["mesh"]]["primitives"][j]
                    streams=primitive_streams(doc,blob,prim)[3]
                    uv=np.asarray(material_uv(material,streams)["TEXCOORD_0"])
                    xy=((uv%1)*mask.size).astype(int)
                    sampled[i,j]=channel[xy[:,1],xy[:,0]]
                values=sampled[i,j][regions[key][2]]
                if values.mean()<32 or (values>=96).mean()<.1:
                    del regions[key]


def resolve_auto(source,doc,blob,cfg,rows):
    from vehicle_lighting import detect
    from native_materials import white_led_slots
    regions, front, led = {}, {}, {}
    lamps=detect(doc,blob,cfg,regions=regions,front_emitters=front,led_regions=led)
    overrides=cfg.get("material_overrides") or {}
    white=white_led_slots(doc,rows,lamps,overrides,front)
    filter_atlas(source,doc,blob,rows,led)
    return lamps,regions,white,led

def manual_bindings(doc,blob,cfg,edits,lamps,regions):
    """Replace edited islands in automatic candidates before rigid joint resolution."""
    if not edits:
        return
    from vehicle_scene import affine,compose
    transforms={}
    def visit(i,parent):
        node=doc["nodes"][i]
        transforms[i]=compose(parent,affine(node))
        for child in node.get("children",()):
            visit(child,transforms[i])
    for i in doc["scenes"][doc.get("scene",0)]["nodes"]:
        visit(i,affine({"rotation":cfg["orientation"]}))
    points={}
    changed={}
    for pair,idx,ids,item in edits.values():
        changed.setdefault(pair,set()).update(ids)
    for pair in changed:
        i,j=pair
        prim=doc["meshes"][doc["nodes"][i]["mesh"]]["primitives"][j]
        m=np.asarray(transforms[i])
        points[pair]=array(doc,blob,prim["attributes"]["POSITION"])@m[:3,:3].T+m[:3,3]
    for key in list(lamps):
        pair=tuple(map(int,key.split(":")[:2]))
        if pair not in changed:continue
        regions[key]=[i for i in regions[key] if i not in changed[pair]]
        if not regions[key]:
            del lamps[key],regions[key]
    groups={}
    for pair,idx,ids,item in edits.values():
        role=item["role"]
        if role in ("ignore","daytime","fog","side"):continue
        pt=points[pair][ids]
        x=(pt[:,0].min()+pt[:,0].max())/2
        side="center" if pt[:,0].min()<=0<=pt[:,0].max() else "left" if x<0 else "right"
        groups.setdefault((pair,idx,role,side),[]).extend(ids)
    for (pair,idx,role,side),ids in groups.items():
        pt=points[pair][ids]
        center=(pt.min(0)+pt.max(0))/2
        key="%s:%s:%s"%(*pair,min(ids))
        if key in lamps:
            # The previous cluster retained other, unedited islands.
            rest=regions.pop(key)
            other="%s:%s:%s"%(*pair,min(rest))
            lamps[other]=lamps.pop(key)
            regions[other]=rest
        lamps[key]=dict(role="indicator" if role in ("front","rear") else role,
                        yaw=180. if role=="rear" else 0.,side=side,material=idx,label="",
                        manual=True,position=center.tolist())
        regions[key]=ids
