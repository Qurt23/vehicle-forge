"""Bake glTF factors once before native compression. Pillow is needed only for images."""
from io import BytesIO


def bake(data, factors, *, linear_rg=False):
    from PIL import Image
    from native_materials import srgb
    with Image.open(BytesIO(data)) as source:
        r,g,b,a = source.convert("RGBA").split()
    if linear_rg:
        # glTF metallic=B, roughness=G. The reference encoder accepts RG.
        channels = (b.point(lambda x: round(x*factors[0])),
                    g.point(lambda x: round(x*factors[1])),
                    Image.new("L",r.size,0), Image.new("L",r.size,255))
    else:
        def linear(x):
            return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
        channels = [ch.point([srgb(linear(v/255)*f) for v in range(256)])
                    for ch,f in zip((r,g,b),factors)]
        channels.append(a.point(lambda x: round(x*factors[3])))
    output=BytesIO()
    Image.merge("RGBA",channels).save(output,format="PNG")
    return output.getvalue()


def grayscale_emission(image):
    from PIL import Image
    gray = image.convert("L")
    return Image.merge("RGBA",(gray,gray,gray,image.convert("RGBA").getchannel("A")))


def neutral_emission(image, uv=None, indices=None):
    """Verify neutral emission globally or in the selected triangle UV domain."""
    import numpy as np
    from PIL import Image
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
    return grayscale_emission(image)
