"""Convert a CodeWalker fragment in bind pose into an ordinary editable GLB."""
from collections import defaultdict
from pathlib import Path
import io
import os
import json
import re
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from gta5_archive import FLAGS, discover, LIMIT


def models(files):
    for key, blob in sorted(files.items()):
        if key.endswith(".yft") and not (key.endswith("_hi.yft") and key[:-7]+".yft" in files):
            version, = struct.unpack_from("<I", blob, 4)
            if blob[:4] != b"RSC7" or version not in (162, 171):
                continue
            yield key, ("Enhanced" if version == 171 else "Legacy")


def xml(data):
    if b"<!DOCTYPE" in data.upper():
        raise ValueError("Unexpected XML document type")
    return ET.fromstring(data.translate(None, bytes(i for i in range(32) if i not in (9,10,13))))


def shared_files():
    for value in os.getenv("VEHICLE_FORGE_GTAV_TEXTURES","").split(os.pathsep):
        if not value.strip():
            continue
        path = Path(value.strip()).expanduser()
        if not path.exists():
            raise ValueError("Check VEHICLE_FORGE_GTAV_TEXTURES. Missing path: "+str(path))
        yield discover(path)


def resources(files, key):
    stem = key[:-4].removesuffix("_hi")
    name = Path(stem).name
    if not re.fullmatch("[a-z0-9_-]+", name):
        raise ValueError("Unsupported vehicle identifier")
    prefix = key.rsplit("dlc.rpf/",1)[0]+"dlc.rpf/" if "dlc.rpf/" in key else ""
    if not prefix and "/stream/" in key:
        prefix = key.rsplit("/stream/",1)[0]+"/"
    def find(filename):
        if not filename or Path(filename).name != filename:
            raise ValueError("Invalid resource name")
        local = str(Path(key).with_name(filename).as_posix())
        if local in files:
            return files[local]
        match = [v for k,v in files.items() if k.startswith(prefix) and Path(k).name==filename]
        if len(match)>1:
            raise ValueError("Multiple candidates for "+filename+". Select a single DLC.")
        return match[0] if match else None
    meta = find("vehicles.meta")
    row = next((x for x in xml(meta).findall(".//InitDatas/Item")
                if x.findtext("modelName","").lower()==name),None) if meta else None
    txd = row.findtext("txdName",name).lower() if row is not None else name
    parts = {"model.yft":files.get(stem+"_hi.yft",files[key])}
    dictionaries = [txd,name]
    if meta:
        parents = {item.findtext("child","").lower():item.findtext("parent","").lower()
                   for item in xml(meta).findall(".//txdRelationships/Item")}
        current = txd
        while current in parents and parents[current] not in dictionaries:
            current = parents[current]
            dictionaries.append(current)
        dictionaries.append(xml(meta).findtext("residentTxd","").lower())
    dictionaries.append("vehshare")
    for texture in dict.fromkeys(filter(None,dictionaries)):
        data = find(texture+".ytd")
        if data:
            parts[str(len(parts))+".ytd"] = data
    version = 5 if parts["model.yft"][4:8]==struct.pack("<I",171) else 13
    # Prefer the selected DLC, then same-edition dictionaries in this package.
    # Do not silently choose between different copies of the same dictionary.
    for source in [files, *shared_files()]:
        candidates = {}
        for path, data in source.items():
            if not path.endswith(".ytd") or data[:4]!=b"RSC7" or data[4:8]!=struct.pack("<I",version):
                continue
            if source is files and not path.startswith(prefix) and Path(path).stem not in dictionaries:
                continue
            if any(data is other or data == other for other in parts.values()):
                continue
            candidates.setdefault(Path(path).name,[]).append(data)
        for filename, matches in sorted(candidates.items()):
            if len(matches)>1 and not all(x==matches[0] for x in matches):
                raise ValueError("Ambiguous shared dictionary "+filename+". Select a narrower resource directory.")
            if sum(map(len,parts.values()))+len(matches[0]) > 2*LIMIT:
                raise ValueError("Select a smaller GTA V texture library (1 GiB maximum).")
            parts[str(len(parts))+".ytd"]=matches[0]
    handling = find("handling.meta")
    values = {}
    if handling and row is not None:
        identifier = row.findtext("handlingId","").lower()
        for item in xml(handling).findall("./HandlingData/Item"):
            if identifier and item.findtext("handlingName","").lower()==identifier:
                for field in ("fMass","fInitialDriveForce","fBrakeForce","fSteeringLock","fSuspensionRaise"):
                    value = item.find(field)
                    if value is not None:
                        parsed = float(value.get("value"))
                        if np.isfinite(parsed):
                            values[field] = parsed
                break
    return name, parts, row, values


def convert(files, key, destination):
    name, parts, row, handling = resources(files,key)
    reader = Path(__file__).resolve().parents[1]/"tools/gta5/bin/Release/net8.0/Read.dll"
    if not reader.is_file():
        raise ValueError("Build the optional GTA V reader first. See docs/GTA-V.md.")
    with tempfile.TemporaryDirectory(dir=Path(destination).parent) as tmp:
        folder = Path(tmp)
        for filename, data in parts.items():
            (folder/filename).write_bytes(data)
        proc = subprocess.run(["dotnet",str(reader),*parts],cwd=tmp,capture_output=True,
                              timeout=240,creationflags=FLAGS)
        if proc.returncode:
            raise ValueError("GTA V reader failed: "+proc.stderr.decode(errors="replace")[:600])
        root = xml((folder/"model.yft.xml").read_bytes())
        info = write_glb(root,folder,destination,name,row)
        info["sourceHandling"] = handling
        return info


def number(item, tag):
    return int(item.find(tag).get("value"))


def xyz(item):
    return np.array([float(item.get(k)) for k in "xyz"])


def streams(geom):
    vb = geom.find("VertexBuffer")
    layout = {}
    width = 0
    for field in vb.find("Layout"):
        size = 2 if field.tag.startswith("TexCoord") else 3 if field.tag in ("Position","Normal") else 4
        layout[field.tag] = slice(width,width+size)
        width += size
    values = np.fromstring(vb.findtext("Data"),sep=" ",dtype="<f4").reshape(-1,width)
    faces = np.fromstring(geom.findtext("IndexBuffer/Data"),sep=" ",dtype="<i4").reshape(-1,3)
    if not np.isfinite(values).all() or faces.min()<0 or faces.max()>=len(values):
        raise ValueError("Invalid vertex or index data")
    return {k:values[:,v] for k,v in layout.items()},faces


def repair_normals(pos, indices, normals):
    """Repair only zero-length source normals using area-weighted incident faces."""
    result = normals.copy()
    missing = np.linalg.norm(result,axis=1)<1e-8
    if missing.any():
        faces = indices.reshape(-1,3)
        a,b,c = pos[faces].transpose(1,0,2)
        cross = np.cross(b-a,c-a)
        sums = np.zeros_like(result)
        for column in faces.T:
            np.add.at(sums,column,cross)
        result[missing] = sums[missing]
        # Coincident vertices or opposite faces can cancel out.
        for i in np.flatnonzero(np.linalg.norm(result,axis=1)<1e-8):
            local = cross[(faces==i).any(axis=1)]
            result[i] = local[np.argmax(np.linalg.norm(local,axis=1))]
    lengths = np.linalg.norm(result,axis=1,keepdims=True)
    if np.any(lengths<1e-12):
        raise ValueError("Cannot infer normals from degenerate triangles")
    return result/lengths


# GTA V vehicle_lightsemissive stores the light function in Colour0 alpha.
# Do not interpret that byte as opacity, a material index or a GTA VI joint.
def lamp_channels(attrs, faces):
    if "Colour0" not in attrs:
        return np.zeros(len(faces), dtype=int)
    ids = attrs["Colour0"][faces,3]
    return np.where((ids==ids[:,:1]).all(1),ids[:,0],0).astype(int)


def lamp_role(channel, front):
    if channel in (1,2): return "headlight"
    if channel in (3,4): return "taillight"
    if 5<=channel<=8: return "indicator"
    if 9<=channel<=11: return "brakelight"
    if channel in (12,13): return "reverse"
    if channel in (14,15) and front: return "daytime"
    return ""


def neutral_emission(image, uv=None, indices=None):
    # Near-grayscale block compression can leave sparse chroma in a mask.
    rgb = np.asarray(image.convert("RGB"))
    spread = np.ptp(rgb,axis=2)
    if spread.max()>36 or np.count_nonzero(spread>2)>.01*spread.size:
        # A mixed atlas can include colored indicators elsewhere. Check every
        # triangle in this primitive, not just its vertices or the whole atlas.
        if uv is None or indices is None:
            return None
        from PIL import ImageDraw
        points = np.asarray(uv,dtype=float)
        cover = Image.new("1",image.size)
        draw = ImageDraw.Draw(cover)
        triangles = points[indices.reshape(-1,3)]
        triangles -= np.floor(triangles.min(axis=1,keepdims=True))
        if triangles.max()>2:
            return None
        for tri in triangles:
            for x in range(1+int(tri[:,0].max())):
                for y in range(1+int(tri[:,1].max())):
                    pixels = np.floor((tri-[x,y])*image.size).astype(int)
                    draw.polygon(pixels.ravel().tolist(),fill=1)
        active = spread[np.asarray(cover)]
        if not active.size or active.max()>20 or np.median(active)>8:
            return None
    gray = image.convert("L")
    return Image.merge("RGBA",(gray,gray,gray,image.convert("RGBA").getchannel("A")))


def write_glb(root, folder, destination, name, row=None):
    doc = dict(asset={"version":"2.0","generator":"Vehicle Forge"},scene=0,
               scenes=[{"nodes":[]}],nodes=[],meshes=[],accessors=[],bufferViews=[],
               materials=[],images=[],textures=[])
    blob = bytearray()

    def view(data):
        blob.extend(bytes(-len(blob)%4))
        doc["bufferViews"].append(dict(buffer=0,byteOffset=len(blob),byteLength=len(data)))
        blob.extend(data)
        return len(doc["bufferViews"])-1

    def accessor(data, kind, indices=False):
        data = np.asarray(data,dtype="<u4" if indices else "<f4")
        entry = dict(bufferView=view(data.tobytes()),type=kind,count=data.size if indices else len(data),
                     componentType=5125 if indices else 5126)
        if kind=="VEC3":
            entry.update(min=data.min(0).tolist(),max=data.max(0).tolist())
        doc["accessors"].append(entry)
        return len(doc["accessors"])-1

    textures = {k.lower():v for k,v in json.loads((folder/"textures.json").read_text()).items()}
    cache = {}
    missing = set()

    def texture(key):
        if key not in textures:
            if key:
                missing.add(key)
            return None
        if key not in cache:
            with Image.open(folder/textures[key]) as image:
                buf = io.BytesIO()
                image.convert("RGBA").save(buf,"PNG",compress_level=1)
            cache[key] = len(doc["images"])
            doc["images"].append(dict(bufferView=view(buf.getvalue()),mimeType="image/png"))
            doc["textures"].append(dict(source=cache[key]))
        return dict(index=cache[key])

    variants = {}
    masks = {}
    def variant(index,role,uv,indices):
        if not role:
            return index
        mat = dict(doc["materials"][index])
        mat["name"] += f" {role} {index}"
        mask = mat.get("emissiveTexture")
        if role in ("headlight","daytime") and mask and len(set(mat["emissiveFactor"]))==1:
            original = mask["index"]
            buf = doc["bufferViews"][doc["images"][original]["bufferView"]]
            start = buf["byteOffset"]
            with Image.open(io.BytesIO(blob[start:start+buf["byteLength"]])) as image:
                mono = neutral_emission(image,uv,indices)
            if mono is not None and original not in masks:
                png = io.BytesIO()
                mono.save(png,"PNG",compress_level=1)
                masks[original] = dict(index=len(doc["textures"]))
                doc["textures"].append(dict(source=len(doc["images"])))
                doc["images"].append(dict(bufferView=view(png.getvalue()),mimeType="image/png"))
            mat["emissiveTexture"] = masks[original] if mono is not None else mask
        key = index,role,mat.get("emissiveTexture",{}).get("index")
        if key in variants:
            return variants[key]
        variants[key] = len(doc["materials"])
        doc["materials"].append(mat)
        return variants[key]

    d = root.find("Drawable")
    for shader in d.find("ShaderGroup/Shaders"):
        kind = shader.findtext("Name","").lower()
        samplers = {p.get("name","").lower():p.findtext("Name","").lower()
                    for p in shader.findall("Parameters/Item") if p.get("type")=="Texture"}
        diffuse = samplers.get("diffusesampler","")
        paint = "paint" in kind
        glass = "vehglass" in kind
        pbr = dict(metallicFactor=.55 if paint else 0.,roughnessFactor=.2 if paint or glass else .65)
        material = dict(name=kind+" "+diffuse,pbrMetallicRoughness=pbr)
        tex = texture(diffuse)
        if tex and not (paint and "specmap" in diffuse):
            pbr["baseColorTexture"] = tex
        if glass:
            material["alphaMode"]="BLEND"
            pbr["baseColorFactor"]=[.65,.72,.8,.32]
        if "lightsemissive" in kind:
            factor = shader.find("Parameters/Item[@name='matDiffuseColor']")
            tint = xyz(factor) if factor is not None else np.ones(3)
            # HDR control values are not normalized diffuse colour factors.
            material["emissiveFactor"] = (tint if np.all((0<=tint)&(tint<=1)) and tint.any()
                                           else np.ones(3)).tolist()
            if tex:
                material["emissiveTexture"]=tex
        bump = texture(samplers.get("bumpsampler",""))
        if bump:
            material["normalTexture"]=bump
        doc["materials"].append(material)

    bones = list(d.find("Skeleton/Bones"))
    tags = {number(b,"Tag"):i for i,b in enumerate(bones)}
    names = [b.findtext("Name","") for b in bones]
    from vehicle_scene import affine
    matrices = []
    for i,b in enumerate(bones):
        q = [float(b.find("Rotation").get(k)) for k in "xyzw"]
        matrix = np.eye(4)
        matrix[:3,:4] = np.asarray(affine(dict(rotation=q,translation=xyz(b.find("Translation")).tolist(),
                                                scale=xyz(b.find("Scale")).tolist())))[:3,:4]
        parent = number(b,"ParentIndex")
        matrices.append(matrices[parent]@matrix if parent>=0 else matrix)
    groups = defaultdict(list)
    for child in root.findall("Physics/LOD1/Children/Item"):
        drawer = child.find("Drawable")
        if drawer is not None and drawer.find("DrawableModelsHigh/Item") is not None:
            groups[tags[number(child,"BoneTag")]].append(drawer)
    for i,label in enumerate(names):
        if i not in groups and re.fullmatch("wheel_[lr][fr]",label):
            other = label[:-2]+("l" if label[-2]=="r" else "r")+label[-1]
            if other in names and names.index(other) in groups:
                groups[i] = groups[names.index(other)]
    parts = defaultdict(list)
    axis = np.array([[1,0,0],[0,0,1],[0,-1,0]])
    for joint,drawers in [(None,[d]),*groups.items()]:
        for drawer in drawers:
            tier = next((x for x in ("High","Medium","Low","VeryLow")
                         if drawer.find("DrawableModels"+x+"/Item") is not None),None)
            if tier is None:
                continue
            for model in drawer.find("DrawableModels"+tier):
                for geom in model.find("Geometries"):
                    attrs,faces = streams(geom)
                    if joint is None and "BlendWeights" in attrs:
                        palette = np.fromstring(geom.findtext("BoneIDs",""),sep=",",dtype=int)
                        weights = attrs["BlendWeights"]
                        ids = attrs["BlendIndices"][np.arange(len(weights)),weights.argmax(1)].astype(int)
                        if len(palette):
                            ids = palette[ids]
                        tri = ids[faces]
                        owners = np.where(tri[:,1]==tri[:,2],tri[:,1],tri[:,0])
                    else:
                        owners = np.full(len(faces),joint if joint is not None else number(model,"BoneIndex"))
                    shader_index = number(geom,"ShaderIndex")
                    if shader_index>=len(d.find("ShaderGroup/Shaders")):
                        raise ValueError("Invalid YFT shader reference")
                    mat = doc["materials"][shader_index]
                    channels = lamp_channels(attrs,faces) if "emissiveFactor" in mat else np.zeros(len(faces),int)
                    pairs = owners.astype(np.int64)*256 + channels
                    for pair in np.unique(pairs):
                        owner, channel = divmod(int(pair),256)
                        used,idx = np.unique(faces[pairs==pair].ravel(),return_inverse=True)
                        transform = matrices[owner] if joint is not None or not number(model,"HasSkin") else np.eye(4)
                        linear = axis@transform[:3,:3]
                        pos = attrs["Position"][used]@linear.T+axis@transform[:3,3]
                        if np.linalg.det(linear)<0:
                            idx = idx.reshape(-1,3)[:,::-1].ravel()
                        triangles = idx.reshape(-1,3)
                        a,b,c = pos[triangles].transpose(1,0,2)
                        valid = np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-12
                        if not valid.any():
                            continue
                        if not valid.all():
                            keep,idx = np.unique(triangles[valid].ravel(),return_inverse=True)
                            used,pos = used[keep],pos[keep]
                        out = {"POSITION":accessor(pos,"VEC3")}
                        if "Normal" in attrs:
                            normals = attrs["Normal"][used]@np.linalg.inv(linear)
                            normals = repair_normals(pos,idx,normals)
                            out["NORMAL"]=accessor(normals,"VEC3")
                        for n in range(2):
                            if "TexCoord"+str(n) in attrs:
                                out[f"TEXCOORD_{n}"]=accessor(attrs["TexCoord"+str(n)][used],"VEC2")
                        parts[int(owner)].append(dict(attributes=out,indices=accessor(idx,"SCALAR",True),
                                                      extras={"gta5LightChannel":channel} if channel else {},
                                                      material=variant(shader_index,lamp_role(channel,pos[:,2].mean()<0),
                                                                       attrs["TexCoord0"][used] if "TexCoord0" in attrs else None,idx)))
    for i,b in enumerate(bones):
        node = dict(name=names[i],extras=dict(sourceJoint=number(b,"Tag"),pivot=(axis@matrices[i][:3,3]).tolist()))
        if parts[i]:
            node["mesh"]=len(doc["meshes"])
            doc["meshes"].append(dict(name=names[i],primitives=parts[i]))
        doc["nodes"].append(node)
        parent = number(b,"ParentIndex")
        if parent<0:
            doc["scenes"][0]["nodes"].append(i)
        else:
            doc["nodes"][parent].setdefault("children",[]).append(i)
    used_slots = sorted({p["material"] for mesh in doc["meshes"] for p in mesh["primitives"]})
    remap = {slot:i for i,slot in enumerate(used_slots)}
    doc["materials"] = [doc["materials"][slot] for slot in used_slots]
    for mesh in doc["meshes"]:
        for primitive in mesh["primitives"]:
            primitive["material"] = remap[primitive["material"]]
    for field in ("textures","images"):
        if not doc[field]:
            del doc[field]
    doc["extras"] = dict(sourceModel=name,missingTextures=sorted(missing))
    if row is not None:
        doc["extras"]["vehicle"]={x.tag:x.text for x in row if x.tag in
                                  ("vehicleMakeName","gameName","handlingId","vehicleClass")}
    blob.extend(bytes(-len(blob)%4))
    doc["buffers"]=[dict(byteLength=len(blob))]
    header=json.dumps(doc,separators=(",",":"),allow_nan=False).encode()
    header+=b" "*(-len(header)%4)
    with destination.open("xb") as stream:
        stream.write(struct.pack("<4sIII4s",b"glTF",2,28+len(header)+len(blob),len(header),b"JSON"))
        stream.write(header)
        stream.write(struct.pack("<I4s",len(blob),b"BIN\0"))
        stream.write(blob)
    return doc["extras"]


def make_project(glb, info):
    import project
    from fit_scene import auto_fit
    from import_rules import apply_verified
    p = project.new(glb)
    model = info["sourceModel"]
    meta = info.get("vehicle", {})
    p.update(model=model, name=meta.get("gameName") or model,
             manufacturer=meta.get("vehicleMakeName") or "", gta5=info)
    if p["manufacturer"].casefold()==model.casefold():
        p["manufacturer"]=""
    p["modelName"]=p["name"]
    from startup_family import VEHICLE_CLASSES
    category = meta.get("vehicleClass","").removeprefix("VC_")
    category = {"SPORTS":"SPORT","SPORTS_CLASSIC":"SPORT_CLASSIC"}.get(category,category)
    if category in VEHICLE_CLASSES:
        p["fit"]["vehicle_class"]=category
        p["category"]=category.title()
    doc, data = project.read_geometry_source(glb)
    cfg = p["config"]
    cfg.update(auto_fit(doc,data,cfg) or {})
    apply_verified(p,doc,data)
    pivots = {n["name"][-2:]:dict(node=n["name"],point=n["extras"]["pivot"])
              for n in doc["nodes"] if "mesh" in n and re.fullmatch("wheel_[lr][fr]",n["name"])}
    if len(pivots)==4:
        cfg.update(wheels=pivots,wheel_source="imported",anchor_only=[],wheel_meshes=[])
    for n in doc["nodes"]:
        if n["name"] in ("seat_dside_f","seat_pside_f"):
            pivot = n["extras"]["pivot"]
            side = "left" if pivot[0]<0 else "right"
            cfg.setdefault("seat_preview",{})[side] = dict(position=pivot,yaw=0,confidence="Source seat joint")
    p["fit"]["private_handling_info"]=True
    from handling_catalog import FIELDS
    mass = info.get("sourceHandling",{}).get("fMass")
    low, high = FIELDS["fMass"][-2:]
    if mass is not None and low <= mass <= high:
        p["fit"]["handling_overrides"] = {"fMass":mass}
    return p
