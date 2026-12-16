"""Preserve original material inputs in the package for independent resource authoring."""
import base64
import hashlib
from pathlib import Path
from urllib.parse import unquote,urlsplit
from glb_geometry import safe_asset, entry, read_geometry_source


def store_materials(source, output):
    doc,data=read_geometry_source(source)
    if not doc.get("materials"):return {}
    images=[]
    for image in doc.get("images",[]):
        if "bufferView" in image:
            view=entry(doc["bufferViews"],image["bufferView"])
            start=view.get("byteOffset",0); end=start+view["byteLength"]
            if view["buffer"]!=0 or start<0 or end>len(data):raise ValueError("invalid image extent")
            payload=bytes(data[start:end])
        elif image["uri"].startswith("data:"):
            header,encoded=image["uri"].split(",",1)
            if not header.endswith(";base64"):raise ValueError("unsupported inline image")
            payload=base64.b64decode(encoded,validate=True)
        else:
            uri=urlsplit(image["uri"])
            if uri.scheme or uri.netloc or uri.query or uri.fragment:raise ValueError("expected local image")
            path=safe_asset(source.parent, unquote(uri.path))
            if not path.is_relative_to(source.parent.resolve()):raise ValueError("image outside model directory")
            payload=path.read_bytes()
        if payload.startswith(b"\x89PNG\r\n\x1a\n"):ext="png"
        elif payload.startswith(b"\xff\xd8\xff"):ext="jpg"
        elif payload.startswith(b"\xabKTX 20\xbb\r\n\x1a\n"):ext="ktx2"
        else:raise ValueError("unsupported image encoding")
        if len(payload)>128*1024**2:
            raise ValueError("Texture exceeds 128 MiB")
        if ext=="ktx2":
            import struct
            width,height=struct.unpack_from("<II",payload,20)
        else:
            from io import BytesIO
            from PIL import Image
            with Image.open(BytesIO(payload)) as surface:
                width,height=surface.size
        if not (0<width<=16384 and 0<height<=16384 and width*height<=67108864):
            raise ValueError("Texture exceeds the supported pixel budget")
        digest=hashlib.sha256(payload).hexdigest()
        dest=output/"images"/(digest+"."+ext);dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(payload)
        images.append({"path":dest.relative_to(output).as_posix(),"sha256":digest})
    return {"materials":doc["materials"],"textures":doc.get("textures",[]),
            "samplers":doc.get("samplers",[]),"images":images,
            "primitives":[{"mesh":i,"materialIndices":[p.get("material") for p in mesh["primitives"]]}
                          for i,mesh in enumerate(doc["meshes"])]}
