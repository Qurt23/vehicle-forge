"""Convert a CodeWalker fragment in bind pose into an ordinary editable GLB."""
from collections import defaultdict
from pathlib import Path
import hashlib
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


def models(files, *, manual=False):
    candidates = {}
    for key, blob in sorted(files.items()):
        if key.endswith(".yft") and not (key.endswith("_hi.yft") and key[:-7]+".yft" in files):
            if len(blob)<8:
                continue
            version, = struct.unpack_from("<I", blob, 4)
            if blob[:4] != b"RSC7" or version not in (162, 171):
                continue
            edition = "Enhanced" if version == 171 else "Legacy"
            if manual:
                yield key, edition
                continue
            stem = key[:-4].removesuffix("_hi")
            high = files.get(stem+"_hi.yft")
            if high is not None and high[:8] != blob[:8]:
                high = None
            # An identical selected fragment is evidence for aliases, even with
            # different filenames. Never collapse different liveries on name alone.
            package = key.rsplit("dlc.rpf/",1)[0]+"dlc.rpf/" if "dlc.rpf/" in key else str(Path(key).parent.as_posix())+"/"
            textures = files.get(stem+".ytd")
            metadata = any(k.startswith(package) and k.endswith("/vehicles.meta") for k in files)
            rank = (bool(textures), metadata, not key.endswith("_hi.yft"), bool(high), len(high or blob))
            fingerprint = hashlib.sha256(high or blob).digest()
            signature = (fingerprint, hashlib.sha256(textures).digest() if textures else None)
            if signature not in candidates or candidates[signature][0] < rank:
                candidates[signature] = rank, key, edition
    editions = defaultdict(list)
    for (fingerprint, txd), (rank,key,edition) in candidates.items():
        if txd is None and key.endswith("_hi.yft") and any(
                other == fingerprint and texture for other,texture in candidates):
            continue
        identity = key
        if "dlc.rpf/" in key:
            prefix = key.rsplit("dlc.rpf/",1)[0]+"dlc.rpf/"
            records = tuple(sorted((Path(k).name, hashlib.sha256(data).digest())
                            for k,data in files.items() if k.startswith(prefix)
                            and Path(k).name in ("vehicles.meta","carvariations.meta","handling.meta")))
            if {"vehicles.meta","carvariations.meta"} <= {n for n,_ in records}:
                identity = (Path(key).stem, records)
        editions[identity].append((rank, key, edition))
    for variants in editions.values():
        if len(variants)==2 and len({v[2] for v in variants})==2:
            variants = [max(variants, key=lambda v:(v[0][:4], v[2]=="Enhanced"))]
        for _,key,edition in variants:
            yield key, edition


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
    high = files.get(stem+"_hi.yft", b"")
    parts = {"model.yft":high if high and (not files[key].startswith(b"RSC7") or high[:8] == files[key][:8]) else files[key]}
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
    version = 5 if parts["model.yft"][4:8]==struct.pack("<I",171) else 13
    for texture in dict.fromkeys(filter(None,dictionaries)):
        data = find(texture+".ytd")
        if data and (not data.startswith(b"RSC7") or data[4:8]==struct.pack("<I",version)):
            parts[str(len(parts))+".ytd"] = data
    # Prefer the selected DLC, then same-edition dictionaries in this package.
    # Do not silently choose between different copies of the same dictionary.
    for source in [files, *shared_files()]:
        candidates = {}
        for path, data in source.items():
            if not path.endswith(".ytd") or data[:4]!=b"RSC7" or data[4:8]!=struct.pack("<I",version):
                continue
            if source is files and "dlc.rpf/" in path and not (prefix and path.startswith(prefix)):
                # A sibling DLC's dictionary can share the filename but have
                # unrelated contents. Only consult explicit shared libraries.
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


def variations(files, key, name):
    """Keep ordered palette channels. Numeric palette IDs are not RGB values."""
    root = key.rsplit("dlc.rpf/",1)[0]+"dlc.rpf/" if "dlc.rpf/" in key else str(Path(key).parent)
    matches = []
    for path,data in files.items():
        if Path(path).name!="carvariations.meta" or (root!="." and not path.startswith(root.rstrip("/")+"/")):
            continue
        for item in xml(data).findall(".//variationData/Item"):
            if item.findtext("modelName","").strip().casefold()!=name:
                continue
            colors = []
            for entry in item.findall("colors/Item"):
                values = entry.findtext("indices","").split()
                if values and all(x.isdecimal() and int(x)<=255 for x in values):
                    colors.append(dict(indices=list(map(int,values)),
                                       liveries=[i.get("value") for i in entry.findall("liveries/Item")]))
            matches.append(colors)
    return matches[0] if len(matches)==1 else []


def convert(files, key, destination):
    name, parts, row, handling = resources(files,key)
    from vehicle_runtime.portable import PORTABLE
    if PORTABLE:
        from portable_reader import command
        reader_args = command()
    else:
        reader = Path(__file__).resolve().parents[1]/"tools/gta5/bin/Release/net8.0/Read.dll"
        if not reader.is_file():
            raise ValueError("Build the optional GTA V reader first. See docs/GTA-V.md.")
        reader_args = ["dotnet", str(reader)]
    with tempfile.TemporaryDirectory(dir=Path(destination).parent) as tmp:
        folder = Path(tmp)
        for filename, data in parts.items():
            (folder/filename).write_bytes(data)
        proc = subprocess.run([*reader_args,*parts],cwd=tmp,capture_output=True,
                              timeout=240,creationflags=FLAGS)
        if proc.returncode:
            raise ValueError("GTA V reader failed: "+proc.stderr.decode(errors="replace")[:600])
        root = xml((folder/"model.yft.xml").read_bytes())
        info = write_glb(root,folder,destination,name,row,variations(files,key,name))
        info["sourceHandling"] = handling
        info["resources"] = {n:hashlib.sha256(data).hexdigest() for n,data in parts.items()}
        info["resources"]["base.yft"] = hashlib.sha256(files[key]).hexdigest()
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
    from vehicle_lighting import gta5_lamp_role
    role = gta5_lamp_role(channel,front)
    return {"low":"headlight","tail":"taillight","brake":"brakelight"}.get(role,role)


def wheel_instances(names, groups, discs, row):
    """Resolve empty fragment children without replacing authored axle designs."""
    corners = {n[-2:]:i for i,n in enumerate(names) if re.fullmatch("wheel_[lr][fr]",n)}
    authored = {c:i for c,i in corners.items() if groups.get(i)}
    result = {}
    for corner,target in corners.items():
        if corner in authored:
            continue
        opposite = ("l" if corner[0]=="r" else "r")+corner[1]
        if opposite in authored:
            result[target] = authored[opposite]
        elif len(authored)==1 and len(corners)==4 and row is not None:
            source = next(iter(authored.values()))
            scales = [row.find(k) for k in ("wheelScale","wheelScaleRear")]
            if any(v is None or not v.get("value") for v in scales):
                continue
            front,rear = (float(v.get("value")) for v in scales)
            if (front == rear and 0 < front < np.inf and source in discs and target in discs
                    and np.all(discs[source]>0)
                    # Disc widths are serialized at different decimal precision.
                    and np.max(np.round(np.abs(discs[source]-discs[target]), 8)) <= .001):
                result[target] = source
    return result


def source_surface(shader, material, paint, glass):
    params = {i.get("name"):dict(i.attrib) for i in shader.findall("Parameters/Item")
              if i.get("type")=="Vector" and i.get("name")}
    pbr = material["pbrMetallicRoughness"]
    factor = shader.find("Parameters/Item[@name='matDiffuseColor']")
    if factor is not None and "lightsemissive" not in shader.findtext("Name","").lower():
        tint = xyz(factor)
        if np.all((0<=tint)&(tint<=1)):
            pbr["baseColorFactor"] = [*tint.tolist(),pbr.get("baseColorFactor",[1]*4)[3]]
        elif paint:
            # Encoded channel selectors must never be treated as HDR RGB.
            material["extras"]["paintSelector"] = dict(factor.attrib)
    material["extras"]["vectors"] = params
    falloff = params.get("specularFalloffMult",{}).get("x")
    if falloff is not None and (paint or glass):
        power = float(falloff)
        if np.isfinite(power) and power>0:
            # Approximate Blinn exponent -> microfacet alpha -> glTF roughness.
            pbr["roughnessFactor"] = (2/(power+2))**.25


def write_glb(root, folder, destination, name, row=None, colors=None):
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
    def variant(index,role):
        if not role:
            return index
        mat = dict(doc["materials"][index])
        mat["name"] += f" {role} {index}"
        key = index,role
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
        material = dict(name=kind+" "+diffuse,pbrMetallicRoughness=pbr,
                        extras=dict(sourceShader=kind,samplers=samplers))
        tex = texture(diffuse)
        if tex and not (paint and (diffuse==samplers.get("specsampler") or "specmap" in diffuse)):
            pbr["baseColorTexture"] = tex
        if glass:
            material["alphaMode"]="BLEND"
            # Neutral fallback opacity for an opaque lens texture. Preserve
            # authored transparency when the source carries an alpha channel.
            opacity = .32
            if tex:
                with Image.open(folder/textures[diffuse]) as image:
                    if image.convert("RGBA").getextrema()[3][0] < 255:
                        opacity = 1.
            pbr["baseColorFactor"]=[1.,1.,1.,opacity]
        source_surface(shader,material,paint,glass)
        if "lightsemissive" in kind:
            factor = shader.find("Parameters/Item[@name='matDiffuseColor']")
            tint = xyz(factor) if factor is not None else np.ones(3)
            # HDR control values are not normalized diffuse colour factors.
            material["emissiveFactor"] = (tint if np.all((0<=tint)&(tint<=1)) and tint.any()
                                           else np.ones(3)).tolist()
            # The source diffuse color participates in both reflected and emitted light.
            # Keep its normalized factor and the source emission multiplier separately.
            pbr["baseColorFactor"] = [*material["emissiveFactor"],1.]
            multiplier = shader.find("Parameters/Item[@name='emissiveMultiplier']")
            if multiplier is not None:
                strength = float(multiplier.get("x", "1"))
                if np.isfinite(strength) and 0 <= strength <= 100:
                    material["extensions"] = {"KHR_materials_emissive_strength":{"emissiveStrength":strength}}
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
    children = root.findall("Physics/LOD1/Children/Item")
    bounds = root.findall("Physics/LOD1/Archetype/Bounds/Children/Item")
    discs = {}
    for ci,child in enumerate(children):
        joint = tags.get(number(child,"BoneTag"))
        if joint is None:
            continue
        drawer = child.find("Drawable")
        if drawer is not None and any(drawer.find("DrawableModels"+level+"/Item") is not None
                                      for level in ("High","Medium","Low","VeryLow")):
            groups[joint].append(drawer)
        if len(bounds)==len(children) and bounds[ci].get("type")=="Disc":
            lo,hi = bounds[ci].find("BoxMin"),bounds[ci].find("BoxMax")
            if lo is not None and hi is not None:
                discs[joint] = xyz(hi)-xyz(lo)
    instances = wheel_instances(names,groups,discs,row)
    for target,source in instances.items():
        groups[target] = groups[source]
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
                        if joint in instances:
                            source = instances[joint]
                            # Mirror across the vehicle centre plane around the target
                            # pivot. Do not reflect twice for already mirrored bones.
                            if names[source][-2]!=names[joint][-2] and np.dot(
                                    matrices[source][:3,0], transform[:3,0])>0:
                                linear = linear.copy()
                                linear[:,0] *= -1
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
                        # GTA colours carry masks and light IDs, not glTF diffuse multipliers.
                        for semantic in ("Colour0","Colour1"):
                            if semantic in attrs:
                                out["_GTA5_"+semantic.upper()]=accessor(attrs[semantic][used],"VEC4")
                        parts[int(owner)].append(dict(attributes=out,indices=accessor(idx,"SCALAR",True),
                                                      extras={"gta5LightChannel":channel} if channel else {},
                                                      material=variant(shader_index,lamp_role(channel,pos[:,2].mean()<0))))
    for i,b in enumerate(bones):
        node = dict(name=names[i],extras=dict(sourceJoint=number(b,"Tag"),pivot=(axis@matrices[i][:3,3]).tolist()))
        node["extras"]["bindMatrix"] = matrices[i][:3].tolist()
        if i in instances:
            node["extras"]["wheelInstanceOf"] = names[instances[i]]
        if i in discs:
            node["extras"]["discDimensions"] = discs[i].tolist()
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
    if any("KHR_materials_emissive_strength" in m.get("extensions",{}) for m in doc["materials"]):
        doc["extensionsUsed"] = ["KHR_materials_emissive_strength"]
    doc["extras"] = dict(sourceModel=name,sourceLightingVersion=1,missingTextures=sorted(missing))
    doc["extras"]["colorVariations"] = colors or []
    doc["extras"]["sourceLights"] = [{field.tag:dict(field.attrib) for field in light}
                                      for light in root.findall("Lights/Item")]
    doc["extras"]["sourceLODs"] = {level:len(root.findall(".//DrawableModels"+level+"/Item"))
                                    for level in ("High","Medium","Low","VeryLow")}
    doc["extras"]["collisionBounds"] = [dict(type=item.get("type"),boneTag=number(child,"BoneTag"),
        minimum=xyz(item.find("BoxMin")).tolist(),maximum=xyz(item.find("BoxMax")).tolist())
        for child,item in zip(children,bounds) if len(children)==len(bounds)
        and item.find("BoxMin") is not None and item.find("BoxMax") is not None]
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
