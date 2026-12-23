"""Translate opaque GTA V shader inputs while keeping the glTF PBR path separate."""
import math


def scalar(vectors, name):
    item = vectors.get(name, {})
    if not isinstance(item, dict) or "x" not in item:
        return None
    value = float(item["x"])
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid source {name}")
    return value


def resolve_surfaces(doc):
    meta = doc.get("extras")
    if (not isinstance(meta, dict) or not meta.get("sourceModel")
            or doc.get("asset", {}).get("generator") != "Vehicle Forge"):
        return
    # Older conversions recorded the specular sampler name but only embedded
    # diffuse and bump inputs. Recover a map only from this same dictionary.
    embedded = {}
    materials = doc.get("materials", [])
    for material in materials:
        extra = material.get("extras")
        if not isinstance(extra,dict):
            continue
        samplers = extra.get("samplers", {})
        pbr = material.get("pbrMetallicRoughness", {})
        for key, ref in (("diffusesampler",pbr.get("baseColorTexture")),
                         ("specsampler",extra.get("specularTexture"))):
            name = samplers.get(key)
            if name and ref:
                embedded.setdefault(name,set()).add(ref["index"])
    for material in materials:
        extra = material.get("extras")
        if not isinstance(extra, dict):
            continue
        kind = extra.get("sourceShader","")
        if (not kind.startswith("vehicle_") or any(k in kind for k in ("paint","glass","emissive"))
                or "emissiveFactor" in material or material.get("alphaMode")=="BLEND"):
            continue
        vectors = extra.get("vectors",{})
        samplers = extra.get("samplers",{})
        spec = samplers.get("specsampler")
        ref = extra.get("specularTexture")
        if not ref and spec and len(embedded.get(spec,())) == 1:
            ref = {"index":next(iter(embedded[spec]))}
        if ref and (type(ref["index"]) is not int or not 0 <= ref["index"] < len(doc.get("textures",()))):
            raise ValueError("Invalid source specular texture index")
        intensity = scalar(vectors,"specularIntensityMult")
        reflection = scalar(vectors,"reflectivePower")
        fresnel = scalar(vectors,"specularFresnel")
        power = scalar(vectors,"specularFalloffMult")
        pbr = material.setdefault("pbrMetallicRoughness",{})
        if power and pbr.get("roughnessFactor")==.65:
            pbr["roughnessFactor"] = (2/(power+2))**.25
        surface = {}
        if ref:
            surface["map"] = ref
        elif spec:
            surface["missingSpecular"] = spec
        if intensity is not None:
            surface["intensity"] = intensity
        if reflection is not None:
            surface["reflection"] = reflection
        if fresnel is not None:
            surface["fresnel"] = fresnel
        mask = vectors.get("specMapIntMask")
        if isinstance(mask,dict) and all(k in mask for k in "xyz"):
            weights = [float(mask[k]) for k in "xyz"]
            if not all(math.isfinite(x) for x in weights):
                raise ValueError("Invalid source specular mask")
            surface["mask"] = weights
        if material.get("normalTexture"):
            bump = scalar(vectors,"bumpiness")
            if bump is not None:
                surface["bumpiness"] = bump
        if surface or material.get("normalTexture"):
            material["_gtaSurface"] = surface


def native_surface(surface, roughness):
    """Return reflected constants and optional linear data for a missing map."""
    params = {}
    # reflectivePower is the strength of the source environment term.
    # It cannot also be used as the native Fresnel parameter.
    fresnel = surface.get("fresnel")
    if fresnel is not None:
        params["fresnel"] = (fresnel,)
    if "bumpiness" in surface:
        params["bumpiness"] = (surface["bumpiness"],)
    if "map" in surface:
        # Keep all texels, even when the diffuse map is entirely black.
        # Apply the scalar only once in the native dot product.
        mask = surface.get("mask",(1,0,0))
        params["specMapIntMask"] = tuple(x*surface.get("intensity",1) for x in mask)
        return params, None
    # A missing specular map must not turn a dielectric into a metal or
    # suppress an authored highlight. Use the available source scalars.
    value = surface.get("intensity",surface.get("reflection",surface.get("fresnel")))
    if value is None:
        return params, None
    return params, (min(value,1),roughness)


def normal_xy(data):
    """Pack conventional RGB normals or alpha/green normals as linear BC5 input."""
    from io import BytesIO
    from PIL import Image, ImageStat
    with Image.open(BytesIO(data)) as image:
        r,g,b,a = image.convert("RGBA").split()
    if r.getextrema() in ((255,255),(0,0)) and a.getextrema()[0] != a.getextrema()[1]:
        r = a
    else:
        # Transparent atlas padding is frequently black. Only covered pixels
        # describe normals. BC5 has no alpha, so encode zero XY in empty texels.
        covered = a.point(lambda value: 255 if value else 0)
        if not covered.getbbox() or ImageStat.Stat(b,covered).mean[0] < 128:
            return None
        if a.getextrema()[0] == 0:
            flat = Image.new("L",r.size,128)
            r,g = (Image.composite(channel,flat,covered) for channel in (r,g))
    output = BytesIO()
    Image.merge("RGBA",(r,g,Image.new("L",r.size,0),Image.new("L",r.size,255))).save(output,"PNG",compress_level=1)
    return output.getvalue()
