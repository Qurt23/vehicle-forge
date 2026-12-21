"""Build separate native shader records and owned textures for glTF materials."""
import hashlib
import struct
import zlib
from reference_fragment import append, VIRTUAL, PHYSICAL


def solid_png(rgba):
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    scan = (b"\0"+bytes(rgba)*4)*4
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",4,4,8,6,0,0,0))
            +chunk(b"IDAT",zlib.compress(scan))+chunk(b"IEND",b""))


def srgb(value):
    return round(255*(12.92*value if value<=.0031308 else 1.055*value**(1/2.4)-.055))


def parameter_hash(name):
    value=0
    for byte in name.lower().encode("ascii"):
        value=((value+byte)*1025)&0xffffffff
        value^=value>>6
    value=(value*9)&0xffffffff
    return ((value^(value>>11))*32769)&0xffffffff


def choose_shader(material):
    from automotive import classify
    return classify(material)["shader"]


def white_led_slots(doc, rows, lamps, overrides, front_emitters=None):
    """Only retune neutral emitters exclusively used by front lighting."""
    import re
    from vehicle_lighting import EXCLUDE, HINTS
    if front_emitters is not None:
        return {i for i, front in front_emitters.items() if front and rows[i]["role"] == "light"
                and rows[i]["name"] not in overrides and min(rows[i]["emission"]) > 0
                and len(set(rows[i]["emission"])) == 1}
    accepted, other = set(), set()
    for lamp in lamps.values():
        idx = lamp["material"]
        label = re.sub("[^a-z0-9]+", " ", lamp["label"].lower())
        front = re.search(r"head ?(?:light|lamp)|\bdrls?\b|day ?(?:time|light|running)|(?:low|high) ?beam", label)
        conflict = EXCLUDE.search(label) or re.search(
            r"\b(red|amber|orange|blue|purple|violet|pink|green|rgb|yellow|rear|tail)\b", label) or any(
            re.search(pattern, label) for role, pattern in HINTS
            if role not in ("low", "high", "daytime"))
        (accepted if front and not conflict else other).add(idx)
    # A shared material may also be used by a primitive excluded by detection.
    seen = {tuple(map(int, key.split(":")[:2])) for key in lamps}
    for i, node in enumerate(doc["nodes"]):
        if "mesh" in node:
            for j, prim in enumerate(doc["meshes"][node["mesh"]]["primitives"]):
                if (i,j) not in seen:
                    other.add(prim.get("material"))
    return {i for i in accepted - other if i >= 0 and rows[i]["role"] == "light"
            and rows[i]["name"] not in overrides and min(rows[i]["emission"]) > 0
            and len(set(rows[i]["emission"])) == 1}


def neutral_map(data):
    from PIL import Image, ImageChops
    from io import BytesIO
    with Image.open(BytesIO(data)) as image:
        r,g,b = image.convert("RGB").split()
        return all(ImageChops.difference(ch,g).getextrema()[1] <= 2 for ch in (r,b))


def led_mask(data):
    """Use bright neutral texels as coverage, never a solid emissive housing."""
    from io import BytesIO
    from PIL import Image, ImageChops
    with Image.open(BytesIO(data)) as im:
        r,g,b,a = im.convert("RGBA").split()
    lo = ImageChops.darker(ImageChops.darker(r,g),b)
    hi = ImageChops.lighter(ImageChops.lighter(r,g),b)
    neutral = ImageChops.subtract(hi,lo).point(lambda x: max(0,255-12*x))
    coverage = lo.point(lambda x: min(255,max(0,(x-135)*4)))
    mask = ImageChops.multiply(ImageChops.multiply(coverage,neutral),a)
    output=BytesIO()
    Image.merge("RGB",(mask,mask,mask)).save(output,"PNG")
    return output.getvalue()


def front_variants(appearance, regions, overrides, white_leds):
    """Local material slots for front islands sharing rear or housing materials."""
    rows, materials = appearance["automotive"], appearance["materials"]
    selected, slots = {}, {}
    has_emitters = bool(white_leds) or any(
        rows[i]["role"] == "light" and min(rows[i]["emission"]) > 0
        and len(set(rows[i]["emission"])) == 1
        for i,_,_,*flags in regions.values() if len(flags)<2 or flags[1]!="reverse")
    sides = {}
    for i,side,*_ in regions.values():
        sides.setdefault(i,set()).add(side)
    for key,(idx,side,vertices,*flags) in regions.items():
        normalize = bool(flags and flags[0])
        role = flags[1] if len(flags)>1 else ""
        row, mat = rows[idx], materials[idx]
        if (idx in white_leds and role != "daytime") or row["name"] in overrides:
            continue
        rgb = row["emission"]
        atlas = (not has_emitters and row["role"] in ("chrome","metal","gloss","matte") and not any(rgb)
                 and "emissiveTexture" not in mat and "baseColorTexture" in mat.get("pbrMetallicRoughness",{})
                 and sides[idx] >= {"left","right"})
        if not atlas and not (row["role"]=="light" and min(rgb)>0 and len(set(rgb))==1):
            continue
        variant = (idx, normalize, role)
        if variant not in slots:
            slot = slots[variant] = len(rows)
            white_leds.add(slot)
            if atlas:
                # The UV mask selected the islands already. Sampling it a second
                # time as emission darkens the subpixel strips at native mips.
                # Preserve the diffuse atlas, emit only on the selected faces.
                ext=dict(mat.get("extensions",{}))
                ext["KHR_materials_emissive_strength"]={"emissiveStrength":10.}
                materials.append(dict(mat,emissiveFactor=[1.,1.,1.],extensions=ext))
            elif role == "daytime":
                # Reuse the existing automatic LED emission level for dedicated
                # neutral DRLs; explicit surface edits can still replace it.
                ext=dict(mat.get("extensions",{}))
                strength=ext.get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1.)
                ext["KHR_materials_emissive_strength"]={"emissiveStrength":max(strength,10.)}
                materials.append(dict(mat,extensions=ext))
            else:
                materials.append(mat)
            rows.append(dict(row,role="light",shader="5a693bbe",ledIslands=atlas,neutralEmission=normalize,neutralRole=role,notes=list(row["notes"])))
        node,prim,_=map(int,key.split(":"))
        selected.setdefault((node,prim),{}).update(dict.fromkeys(vertices,slots[variant]))
    return selected


class MaterialCompiler:
    def __init__(self,fragment,drawable,work,tool):
        self.f,self.shaders,self.work,self.tool=fragment,drawable["shaders"],work,tool
        self.textures={}
        self.work.mkdir(exist_ok=True,parents=True)

    def texture(self, data, linear, two_channels=False):
        # data is an encoded source image or a constant fallback.
        import mmh3
        name="gltf_"+hashlib.sha256(bytes([linear,two_channels])+data).hexdigest()[:20]
        if name in self.textures:
            return self.textures[name][1]
        directory=self.work/name
        if not directory.exists():
            image=self.work/(name+".image")
            # The native encoder selects the decoder by file extension.
            image=image.with_suffix(".png" if data.startswith(b"\x89PNG") else ".jpg")
            image.write_bytes(data)
            import build_events
            if build_events.on_stage: print("Texture conversion  /  "+str(name),flush=True)
            build_events.run_tool([self.tool,image,name,directory]+(["--linear-rg"] if two_channels else ["--linear"] if linear else []),check=True)
        v=(directory/"virtual.bin").read_bytes()
        p=(directory/"physical.bin").read_bytes()
        def ptr(at):return struct.unpack_from("<Q",v,at)[0]-VIRTUAL
        source=ptr(ptr(48))
        hash32=struct.unpack_from("<I",v,ptr(32))[0]
        if struct.unpack_from("<HH",v,56)!=(1,1) or ptr(source+40)!=source+80:
            raise ValueError("unrecognized texture object")
        f=self.f
        obj=append(f.v,v[source:source+112])
        pixel=append(f.p,p,65536)
        struct.pack_into("<Q",f.v,obj+24,PHYSICAL+pixel)
        f.link(obj+40,obj+80)
        record=append(f.v,struct.pack("<QQQQ",6,hash32,0,mmh3.hash64(name.encode(),signed=False)[0]))
        f.link(record+16,record+5)
        f.link(obj+48,record+16)
        self.textures[name]=(hash32,obj)
        return obj

    def compile(self,appearance,root,white_leds=()):
        f=self.f; old_table=f.ptr(f.group+16)
        count=struct.unpack_from("<H",f.v,f.group+24)[0]
        table=bytearray(f.v[old_table:old_table+8*count])
        from automotive import plan
        rows=appearance.get("automotive") or plan(appearance)
        for index,(material,row) in enumerate(zip(appearance["materials"],rows,strict=True)):
            family=row["shader"]
            by_family = {s["name_hash"]:s for s in reversed(self.shaders)}
            donor=by_family.get(family) or by_family["476ac73a"]
            family=donor["name_hash"]
            if family!=row["shader"]:
                warning="LOD template substitutes "+family+" for "+row["shader"]
                if warning not in row["notes"]:
                    row["notes"].append(warning)
            shader=f.clone(donor["record_off"],64)
            # Slots include unreflected/null entries. Preserve the native descriptor span.
            info=f.ptr(shader+32)
            slot_count=f.v[info+1]
            # The native block owns the constant-buffer table, constant bytes and
            # texture slots contiguously (OpenRage material::lay). Keep relative
            # placement as well as the shader's measured serialized-length field.
            old_block=f.ptr(shader+8)
            old_slots=f.ptr(shader+16)
            if old_slots < old_block:
                raise ValueError("unexpected shader block ordering")
            block=f.clone(old_block,old_slots-old_block+8*slot_count)
            f.link(shader+8,block)
            slots=block+old_slots-old_block
            f.link(shader+16,slots)
            buffers=f.v[info]
            for i in range(buffers):
                orig=f.ptr(old_block+8*i)
                if not old_block <= orig < old_slots:
                    raise ValueError("constant buffer outside material block")
                f.link(block+8*i,block+orig-old_block)
            f.link(shader+32,f.clone(info,8+8*f.v[info+4]))
            strength=material.get("extensions",{}).get("KHR_materials_emissive_strength",{}).get("emissiveStrength",1)
            if family=="5a693bbe":
                reflected=donor["constants"]
                buffer_ids=sorted({c["buffer"] for c in reflected})
                for c in reflected:
                    if int(c["hash"],16)==parameter_hash("emissivemultiplier") and c["count"]==1:
                        dst=f.ptr(block+8*buffer_ids.index(c["buffer"]))+c["offset"]
                        struct.pack_into("<f",f.v,dst,strength)
            pbr=material.get("pbrMetallicRoughness",{})
            rgba=pbr.get("baseColorFactor",[1,1,1,1])
            def image(ref,factors,linear_rg=False):
                if set(ref.get("extensions", {})) - {"KHR_texture_transform"}:
                    raise ValueError("Unsupported texture coordinate extension")
                tex=appearance["textures"][ref["index"]]
                data=(root/appearance["images"][tex["source"]]["path"]).read_bytes()
                if not linear_rg and all(x==1 for x in factors):
                    return data
                from material_pixels import bake
                return bake(data,factors,linear_rg=linear_rg)

            def colour(ref,factors):
                return image(ref,factors) if ref else solid_png(
                    [*(srgb(x) for x in factors[:3]),round(255*factors[3])])

            diffuse=colour(pbr.get("baseColorTexture"),rgba)
            if family=="476ac73a" and index in white_leds and not row.get("ledIslands"):
                # The distant template only samples diffuse. Keep the lamp's
                # luminance detail and alpha, without a second shader correction.
                mask=material.get("emissiveTexture")
                if not mask or neutral_map(image(mask,[1]*4)) or (row.get("neutralEmission") and mask==pbr.get("baseColorTexture")):
                    from PIL import Image
                    from io import BytesIO
                    with Image.open(BytesIO(diffuse)) as source:
                        gray=source.convert("L")
                        output=BytesIO()
                        Image.merge("RGBA",(gray,gray,gray,source.convert("RGBA").getchannel("A"))).save(output,"PNG")
                        diffuse=output.getvalue()
            bindings={"c8e8c282":self.texture(diffuse,False)}
            if family!="476ac73a":
                mr=[row["metallic"],row["roughness"]]
                ref=pbr.get("metallicRoughnessTexture")
                data=image(ref,mr,True) if ref else solid_png([*(round(255*x) for x in mr),0,255])
                bindings["c6f46e79"]=self.texture(data,True,two_channels=True)
            if family=="5a693bbe":
                if row.get("ledAtlas") or "_lightMask" in material:
                    from light_assignments import custom_image
                    from material_pixels import bake
                    mask=custom_image(material["_lightMask"]) if "_lightMask" in material else led_mask(diffuse)
                    data=bake(mask,[*material["emissiveFactor"],1])
                else:
                    data=colour(material.get("emissiveTexture"),[*material["emissiveFactor"],1])
                if row.get("neutralEmission"):
                    from material_pixels import grayscale_emission
                    from PIL import Image
                    from io import BytesIO
                    output = BytesIO()
                    with Image.open(BytesIO(data)) as source:
                        grayscale_emission(source).save(output,"PNG")
                    data = output.getvalue()
                if index in white_leds and ("emissiveTexture" not in material or neutral_map(data)):
                    # Median linear G/R and G/B of unsaturated white LED pixels
                    # in the 1.0.2.1 night capture. Apply once, after sRGB decode.
                    for c in reflected:
                        if int(c["hash"],16)==parameter_hash("emissivecolormultiplier") and c["count"]==3:
                            dst=f.ptr(block+8*buffer_ids.index(c["buffer"]))+c["offset"]
                            if struct.unpack_from("<3f",f.v,dst)==(1.,1.,1.):
                                struct.pack_into("<3f",f.v,dst,.537,1.,.492)
                bindings["8e0d63ee"]=self.texture(data,False)
            if family=="476ac73a":
                bindings={t["param_hash"]:bindings["c8e8c282"] for t in donor["textures"]
                          if t["param_hash"] in ("c8e8c282","346394ea","7d4f12e2")}
            for key,texture in bindings.items():
                slot,=[t["param"] for t in donor["textures"] if t["param_hash"]==key]
                if not 0<=slot<slot_count:raise ValueError("texture binding outside reflected table")
                f.link(slots+8*slot,texture)
            table.extend(struct.pack("<Q",VIRTUAL+shader))
        f.link(f.group+16,append(f.v,table))
        struct.pack_into("<HH",f.v,f.group+24,len(table)//8,len(table)//8)
        dictionary=f.ptr(f.group+8) if struct.unpack_from("<Q",f.v,f.group+8)[0] else append(f.v,bytes(64))
        if struct.unpack_from("<H",f.v,dictionary+56)[0]:raise ValueError("reference already owns textures")
        ordered=sorted(self.textures.values())
        if len(set(h for h,_ in ordered))!=len(ordered):raise ValueError("texture dictionary hash collision")
        struct.pack_into("<I",f.v,dictionary+24,1)
        for off,fmt,values in ((32,"I",[h for h,_ in ordered]),(48,"Q",[VIRTUAL+x for _,x in ordered])):
            f.link(dictionary+off,append(f.v,struct.pack("<"+fmt*len(values),*values)))
            struct.pack_into("<HH",f.v,dictionary+off+8,len(values),len(values))
        f.link(f.group+8,dictionary)
        return count
