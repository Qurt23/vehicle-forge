"""Convert an OPEN vehicle fragment in bind pose into an ordinary editable GLB."""
from collections import defaultdict
from pathlib import Path
import hashlib
import io
import os
import json
import re
import struct
import tempfile
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from gta5_archive import discover, LIMIT


def package_scope(key):
    """Match OPEN DLC, stream/data and loose layouts without crossing into sibling packs."""
    folders = key.split("/")[:-1]
    for marker in ("dlc.rpf", "stream"):
        if marker in folders:
            stop = len(folders) - folders[::-1].index(marker)
            if marker == "stream":
                stop -= 1
            return "".join(part+"/" for part in folders[:stop]), marker
    return key[:-len(Path(key).name)], "loose"


def belongs(path, scope):
    prefix, layout = scope
    if not path.startswith(prefix):
        return False
    folders = path[len(prefix):].split("/")[:-1]
    if any(part.endswith((".zip", ".rar")) or part == "dlc.rpf" for part in folders):
        return False
    if layout == "loose":
        return not folders or folders[0] == "data"
    if layout == "stream":
        return not folders or folders[0] in ("stream", "data")
    return True


def models(files, *, manual=False):
    candidates = defaultdict(dict)
    records = {}
    metadata = {k: v for k,v in files.items() if Path(k).name in
                ("vehicles.meta", "carvariations.meta", "handling.meta")}
    for key, blob in sorted(files.items()):
        if key.endswith(".yft"):
            if key.endswith("_hi.yft") and files.get(key[:-7]+".yft",b"")[:8]==blob[:8]:
                # A companion is implicit only for the same readable edition.
                continue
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
            scope = package_scope(key)
            if scope not in records:
                records[scope] = tuple(sorted((Path(k).name, hashlib.sha256(data).digest())
                                       for k,data in metadata.items() if belongs(k, scope)))
            sidecars = records[scope]
            textures = files.get(stem+".ytd")
            rank = (bool(textures), any(n=="vehicles.meta" for n,_ in sidecars),
                    not key.endswith("_hi.yft"), bool(high), len(high or blob))
            fingerprint = hashlib.sha256(high or blob).digest()
            signature = (fingerprint, hashlib.sha256(textures).digest() if textures else None)
            # Equal geometry and base textures can still have different paint,
            # handling or dictionary bindings. Keep all distinct metadata sets.
            options = candidates[signature]
            variant = (Path(stem).name, sidecars) if sidecars else None
            if variant not in options or options[variant][0] < rank:
                options[variant] = rank, key, edition
    editions = defaultdict(list)
    textured = {fp for fp,txd in candidates if txd is not None}
    for (fingerprint, txd), options in candidates.items():
        # A plain replacement of a single fully described vehicle is an alias.
        if len(options) == 2 and None in options:
            del options[None]
        for rank, key, edition in options.values():
            if txd is None and key.endswith("_hi.yft") and fingerprint in textured:
                continue
            identity = key
            scope = package_scope(key)
            sidecars = records[scope]
            if scope[1] == "dlc.rpf" and {"vehicles.meta","carvariations.meta"} <= {n for n,_ in sidecars}:
                identity = (Path(key).stem, sidecars)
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


def resources(files, key, *, dependencies=None):
    stem = key[:-4].removesuffix("_hi")
    name = Path(stem).name
    if not re.fullmatch("[a-z0-9_-]+", name):
        raise ValueError("Unsupported vehicle identifier")
    scope = package_scope(key)
    def find(filename, edition=None):
        if not filename or Path(filename).name != filename:
            raise ValueError("Invalid resource name")
        local = str(Path(key).with_name(filename).as_posix())
        def eligible(data):
            return edition is None or not data.startswith(b"RSC7") or data[4:8]==edition
        if local in files and eligible(files[local]):
            return files[local]
        match = [v for k,v in files.items() if Path(k).name==filename
                 and belongs(k, scope) and eligible(v)]
        if len(match)>1 and not all(v==match[0] for v in match):
            raise ValueError("Multiple candidates for "+filename+". Select a single DLC.")
        return match[0] if match else None
    meta = find("vehicles.meta")
    document = xml(meta) if meta else None
    row = next((x for x in document.findall(".//InitDatas/Item")
                if x.findtext("modelName","").strip().lower()==name),None) if document is not None else None
    txd = row.findtext("txdName",name).strip().lower() if row is not None else name
    high = files.get(stem+"_hi.yft", b"")
    parts = {"model.yft":high if high and (not files[key].startswith(b"RSC7") or high[:8] == files[key][:8]) else files[key]}
    dictionaries = [txd,name]
    declared = [txd] if row is not None and row.findtext("txdName","").strip() else []
    available = set()
    if document is not None:
        parents = {item.findtext("child","").strip().lower():item.findtext("parent","").strip().lower()
                   for item in document.findall(".//txdRelationships/Item")}
        current, visited = txd, set()
        while current and current in parents and current not in visited:
            visited.add(current)
            current = parents[current]
            dictionaries.append(current)
            declared.append(current)
        resident = document.findtext("residentTxd","").strip().lower()
        dictionaries.append(resident)
        declared.append(resident)
    dictionaries.append("vehshare")
    priority = {texture+".ytd":i for i,texture in enumerate(dict.fromkeys(filter(None,dictionaries)))}
    version = struct.pack("<I",5 if parts["model.yft"][4:8]==struct.pack("<I",171) else 13)
    for filename in priority:
        data = find(filename,version)
        if data:
            available.add(filename)
            if sum(map(len,parts.values()))+len(data) > 2*LIMIT:
                raise ValueError("Select a smaller GTA V texture library (1 GiB maximum).")
            parts[str(len(parts))+".ytd"] = data
    # Prefer the selected DLC, then same-edition dictionaries in this package.
    # Do not silently choose between different copies of the same dictionary.
    from itertools import chain
    for source in chain((files,), shared_files()):
        candidates = {}
        for path, data in source.items():
            if not path.endswith(".ytd") or data[:4]!=b"RSC7" or data[4:8]!=version:
                continue
            if source is files and not belongs(path, scope):
                continue
            available.add(Path(path).name)
            if any(data is other or data == other for other in parts.values()):
                continue
            candidates.setdefault(Path(path).name,[]).append(data)
        # A declared parent must win over an unrelated alphabetically earlier YTD.
        for filename in sorted(candidates, key=lambda n:(priority.get(n,len(priority)),n)):
            matches = candidates[filename]
            if len(matches)>1 and not all(x==matches[0] for x in matches):
                raise ValueError("Ambiguous shared dictionary "+filename+". Select a narrower resource directory.")
            if sum(map(len,parts.values()))+len(matches[0]) > 2*LIMIT:
                raise ValueError("Select a smaller GTA V texture library (1 GiB maximum).")
            parts[str(len(parts))+".ytd"]=matches[0]
    handling = find("handling.meta")
    values = {}
    identifier = row.findtext("handlingId","").strip().lower() if row is not None else ""
    matched = False
    if handling and identifier:
        for item in xml(handling).findall("./HandlingData/Item"):
            if item.findtext("handlingName","").strip().lower()==identifier:
                matched = True
                for field in ("fMass","fInitialDriveForce","fBrakeForce","fSteeringLock","fSuspensionRaise"):
                    value = item.find(field)
                    if value is not None:
                        parsed = float(value.get("value"))
                        if np.isfinite(parsed):
                            values[field] = parsed
                break
    if dependencies is not None:
        dependencies.update(metadata="matched" if row is not None else "replacement-or-incomplete",
                            missingDictionaries=sorted({n+".ytd" for n in declared if n} - available),
                            missingHandling=identifier if identifier and not matched else None)
    return name, parts, row, values


def variations(files, key, name, *, dependencies=None):
    """Keep ordered palette channels. Numeric palette IDs are not RGB values."""
    scope = package_scope(key)
    matches = []
    for path,data in files.items():
        if Path(path).name!="carvariations.meta" or not belongs(path, scope):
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
    conflict = any(colors != matches[0] for colors in matches[1:])
    if dependencies is not None:
        dependencies["conflictingVariations"] = conflict
    return matches[0] if matches and not conflict else []


def convert(files, key, destination):
    dependencies = {}
    name, parts, row, handling = resources(files,key,dependencies=dependencies)
    from gta5_reader import read_vehicle
    with tempfile.TemporaryDirectory(dir=Path(destination).parent) as tmp:
        folder = Path(tmp)
        root = read_vehicle(parts,folder)
        colors = variations(files, key, name, dependencies=dependencies)
        info = write_glb(root,folder,destination,name,row,colors)
        info["sourceDependencies"] = dependencies
        info["sourceHandling"] = handling
        info["resources"] = {n:hashlib.sha256(data).hexdigest() for n,data in parts.items()}
        info["resources"]["base.yft"] = hashlib.sha256(files[key]).hexdigest()
        return info


def number(item, tag):
    return int(item.find(tag).get("value"))


def xyz(item):
    return np.array([float(item.get(k)) for k in "xyz"])


def streams(geom):
    if hasattr(geom,"arrays"):
        return geom.arrays()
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
    if falloff is not None and "emissive" not in shader.findtext("Name","").lower():
        power = float(falloff)
        if np.isfinite(power) and power>0:
            # Approximate Blinn exponent -> microfacet alpha -> glTF roughness.
            pbr["roughnessFactor"] = (2/(power+2))**.25


class TextureLookup:
    """Resolve texture names without making a hash collision a texture assignment."""
    def __init__(self, folder):
        from native_materials import parameter_hash
        self.files = defaultdict(set)
        self.aliases = defaultdict(set)
        manifest = json.loads((folder/"textures.json").read_text(encoding="utf-8"))
        for raw, path in manifest.items():
            name = raw.strip().lower()
            if not name:
                continue
            self.files[name].add(path)
            stem = name.removesuffix(".dds")
            self.aliases[stem].add(name)
            if name.isascii():
                self.aliases[f"hash_{parameter_hash(name):08x}"].add(name)
        # New readers record selected and shadowed dictionaries. Older readers
        # only expose the winning name, so leave ownership unknown for them.
        sources = folder/"textureSources.json"
        self.sources = ({k.strip().lower():v for k,v in json.loads(sources.read_text(encoding="utf-8")).items()}
                        if sources.is_file() else {})

    def lookup(self, key):
        if not key:
            return {"status":"unassigned"}
        candidates = {key} if key in self.files else self.aliases.get(key.removesuffix(".dds"),set())
        if not candidates:
            return {"status":"missing"}
        if len(candidates)!=1:
            return {"status":"ambiguous","candidates":sorted(candidates)}
        name, = candidates
        sources = self.sources.get(name,[])
        result = {"status":"unused","texture":name}
        if sources:
            result["dictionary"] = sources[0]
            if len(sources)>1:
                result["shadowed"] = sources[1:]
        if len(self.files[name])!=1 or (sources and sources.count(sources[0])>1):
            result["status"] = "ambiguous"
        return result


def source_samplers(shader):
    # Keep sampler semantics consistent between PC editions.
    aliases = {"diffusetex":"diffusesampler","bumptex":"bumpsampler",
               "speculartex":"specsampler","detailtex":"detailsampler"}
    samplers = {}
    for item in shader.findall("Parameters/Item"):
        if item.get("type")!="Texture":
            continue
        key = item.get("name","").strip().lower()
        key = aliases.get(key,key)
        value = item.findtext("Name","").strip().lower()
        if value and samplers.get(key) and value!=samplers[key]:
            raise ValueError("Conflicting GTA V texture references for "+key)
        samplers[key] = value or samplers.get(key,"")
    return samplers


def detail_normal_limit(extra, image_path, has_frame):
    """Only the primary, unmasked UV0 detail sample fits the shared normal slot."""
    from PIL import ImageStat
    if any(extra["samplers"].get(k) for k in ("bumpsampler","bumpsampler2","bumptex2")):
        return "Preserving the separate bump sampler"
    if not has_frame:
        return "Missing normal or UV0 on a primitive"
    # A detail map uses UV0 * detailSettings.zw and specular alpha.
    # A single glTF normalTexture cannot express independent tiling or layering.
    settings = extra["vectors"].get("detailSettings",{})
    try:
        strength,u,v = (float(settings[key]) for key in "yzw")
    except (KeyError,ValueError):
        return "No verified detail settings"
    if not np.isfinite(strength) or strength<=0 or (u,v)!=(1.,1.):
        return "Disabled detail or independent texture scale"
    if "specularTexture" not in extra:
        return "Missing specular alpha mask"
    bindings = extra["samplerBindings"]
    with Image.open(image_path(bindings["specsampler"])) as image:
        if image.convert("RGBA").getextrema()[3]!=(255,255):
            return "Detail uses a specular alpha mask"
    with Image.open(image_path(bindings["detailsampler"])) as image:
        rgba = image.convert("RGBA")
        r,g,_,alpha = rgba.getextrema()
        if r[0]==r[1] and g[0]==g[1]:
            return "Constant detail normal"
        if alpha!=(255,255) or ImageStat.Stat(rgba.getchannel("B")).mean[0]<128:
            return "Unverified RGB detail normal encoding"
    return None


def write_glb(root, folder, destination, name, row=None, colors=None):
    from scene_output import SceneOutput
    output = SceneOutput()
    doc, view, accessor = output.doc, output.view, output.accessor

    textures = TextureLookup(folder)
    cache = {}

    def image_path(binding):
        path, = textures.files[binding["texture"]]
        return folder/path

    def texture(binding):
        if not binding or binding["status"]!="unused":
            return None
        key = binding["texture"]
        binding["status"] = "bound"
        if key not in cache:
            with Image.open(image_path(binding)) as image:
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
    shaders = d.find("ShaderGroup/Shaders")
    for slot,shader in enumerate(shaders):
        kind = shader.findtext("Name","").strip().lower()
        samplers = source_samplers(shader)
        bindings = {key:textures.lookup(value) for key,value in samplers.items()}
        diffuse = samplers.get("diffusesampler","")
        paint = "paint" in kind
        glass = "vehglass" in kind
        pbr = dict(metallicFactor=.55 if paint else 0.,roughnessFactor=.2 if paint or glass else .65)
        material = dict(name=kind+" "+diffuse,pbrMetallicRoughness=pbr,
                        extras=dict(sourceShader=kind,sourceShaderIndex=slot,samplers=samplers,
                                    samplerBindings=bindings))
        diffuse_binding = bindings.get("diffusesampler")
        mask_only = paint and (diffuse==samplers.get("specsampler") or "specmap" in diffuse)
        tex = None if mask_only else texture(diffuse_binding)
        if tex:
            pbr["baseColorTexture"] = tex
        if glass:
            material["alphaMode"]="BLEND"
            # Neutral fallback opacity for an opaque lens texture. Preserve
            # authored transparency when the source carries an alpha channel.
            opacity = .32
            if tex:
                with Image.open(image_path(diffuse_binding)) as image:
                    if image.convert("RGBA").getextrema()[3][0] < 255:
                        opacity = 1.
            pbr["baseColorFactor"]=[1.,1.,1.,opacity]
        source_surface(shader,material,paint,glass)
        if not (paint or glass or "emissive" in kind):
            specular = texture(bindings.get("specsampler"))
            if specular:
                # The RGB specular map is linear. It is not a glTF metallic map.
                material["extras"]["specularTexture"] = specular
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
        bump = texture(bindings.get("bumpsampler"))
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
                            if ids.min() < 0 or ids.max() >= len(palette):
                                raise ValueError("Invalid local vehicle joint index.")
                            ids = palette[ids]
                        tri = ids[faces]
                        owners = np.where(tri[:,1]==tri[:,2],tri[:,1],tri[:,0])
                    else:
                        owners = np.full(len(faces),joint if joint is not None else number(model,"BoneIndex"))
                    if owners.min() < 0 or owners.max() >= len(bones):
                        raise ValueError("Invalid vehicle joint reference.")
                    shader_index = number(geom,"ShaderIndex")
                    if not 0<=shader_index<len(shaders):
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
    no_frame = {p["material"] for mesh in doc["meshes"] for p in mesh["primitives"]
                if not {"NORMAL","TEXCOORD_0"} <= p["attributes"].keys()}
    for slot,material in enumerate(doc["materials"]):
        extra = material["extras"]
        if extra["sourceShader"] not in ("vehicle_detail","vehicle_detail2"):
            continue
        detail = extra["samplerBindings"].get("detailsampler")
        ref = texture(detail)
        if ref is None:
            continue
        detail["textureIndex"] = ref["index"]
        reason = detail_normal_limit(extra,image_path,slot not in no_frame)
        if reason:
            # Keep the source image for editing even when it cannot be layered.
            detail.update(status="retained",reason=reason)
        else:
            material["normalTexture"] = ref
            detail.update(target="normalTexture",
                          approximation="Primary UV0 normal only. Secondary frequency and detail blending are not reproduced.")
    for field in ("textures","images"):
        if not doc[field]:
            del doc[field]
    if any("KHR_materials_emissive_strength" in m.get("extensions",{}) for m in doc["materials"]):
        doc["extensionsUsed"] = ["KHR_materials_emissive_strength"]
    # Report active materials only, after geometry filtering and lamp splitting.
    issues = defaultdict(set)
    for material in doc["materials"]:
        extra = material["extras"]
        for key,binding in extra["samplerBindings"].items():
            if key in ("diffusesampler","specsampler","bumpsampler","detailsampler"):
                issues[binding["status"]].add(extra["samplers"][key])
    doc["extras"] = dict(sourceModel=name,sourceLightingVersion=1,
                         missingTextures=sorted(issues["missing"]),ambiguousTextures=sorted(issues["ambiguous"]))
    doc["extras"]["colorVariations"] = colors or []
    from gta5_paint import resolve_paint
    resolve_paint(doc)
    doc["extras"]["resolvedPaint"] = [m["extras"]["resolvedPaint"] for m in doc["materials"]
                                       if "resolvedPaint" in m["extras"]]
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
    output.write(destination)
    return doc["extras"]


def make_project(glb, info):
    import project
    from fit_scene import auto_fit
    from import_rules import apply_verified
    doc, data = project.read_geometry_source(glb)
    p = project.new(glb,document=doc)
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
