"""GTA V stock paint indices for converted fragments. No game files needed at run time."""

# Numeric sRGB lookup by Index, low 24 bits of PrimarySecondaryColors.ColorHex.
# https://github.com/DurtyFree/gta-v-data-dumps/blob/903e799d411904c0149af5d4d31ab07b5996a0a9/vehicleColors.json
PALETTE = (
    "080808 0F0F0F 1C1E21 292C2E 5A5E66 777C87 515459 323B47 333333 1F2226 "
    "23292E 121110 050505 121212 2F3233 080808 121212 202224 575961 23292E "
    "323B47 0F1012 212121 5B5D5E 888A99 697187 3B4654 690000 8A0B00 6B0000 "
    "611009 4A0A0A 470E0E 380C00 26030B 630012 802800 6E4F2D BD4800 780000 "
    "360000 AB3F00 DE7E00 520000 8C0404 4A1000 592525 754231 210804 001207 "
    "001A0B 00211E 1F261E 003805 0B4145 418503 0F1F15 023613 162419 2A3625 "
    "455C56 000D14 001029 1C2F4F 001B57 3B4E78 272D3B 95B2DB 3E627A 1C3140 "
    "0055C4 1A182E 161629 0E316D 395A83 09142E 0F1021 152A52 324654 152563 "
    "223BA1 1F1FA1 030E2E 0F1E73 001C32 2A3754 303C5E 3B6796 F5890F D9A600 "
    "4A341B A2A827 568F00 57514B 291B06 262117 120D07 332111 3D3023 5E5343 "
    "37382B 221918 575036 241309 3B1700 6E6246 998D73 CFC0A5 1F1709 3D311D "
    "665847 F0F0F0 B3B9C9 615F55 241E1A 171413 3B372F 3B4045 1A1E21 5E646B "
    "000000 B0B0B0 999999 B56519 C45C33 47783C BA8425 2A77A1 243022 6B5F54 "
    "C96E34 D9D9D9 F0F0F0 3F4228 FFFFFF B01259 F69799 8F2F55 C26610 69BD45 "
    "00AEEF 000108 050008 080000 565751 320642 00080F 080808 320642 050008 "
    "6B0B00 121710 323325 3B352D 706656 2B302B 414347 6690B5 47391B 47391B "
    "FFD859 "
).split()
# matDiffuseColor = (2, layer, layer, ...). 5 is unpainted.
CHANNELS = {1: 0, 2: 1, 3: 2, 4: 3, 6: 4, 7: 5}


def linear(value):
    x = value / 255
    return x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4


def resolve_paint(doc):
    """Resolve the first authored variation once, including older Forge GLBs."""
    meta = doc.get("extras")
    if (not isinstance(meta, dict) or not meta.get("sourceModel")
            or doc.get("asset", {}).get("generator") != "Vehicle Forge"):
        return
    variations = meta.get("colorVariations")
    if not isinstance(variations, list) or not variations or not isinstance(variations[0], dict):
        return
    indices = variations[0].get("indices")
    if not isinstance(indices, list):
        return
    for material in doc.get("materials", []):
        extras = material.get("extras")
        if not isinstance(extras, dict) or not str(extras.get("sourceShader", "")).startswith("vehicle_"):
            continue
        vectors = extras.get("vectors")
        selector = extras.get("paintSelector") or (vectors.get("matDiffuseColor") if isinstance(vectors, dict) else None)
        if not isinstance(selector, dict):
            continue
        try:
            x, y, z = (float(selector[k]) for k in "xyz")
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if x != 2 or y != z or y not in CHANNELS or "emissiveFactor" in material:
            continue
        channel = CHANNELS[y]
        if channel >= len(indices):
            continue
        index = indices[channel]
        # Chrome is a shader effect. Its zero swatch would incorrectly paint it black.
        if type(index) is not int or not 0 <= index < len(PALETTE) or index == 120:
            continue
        pbr = material.setdefault("pbrMetallicRoughness", {})
        if "baseColorFactor" in pbr:
            continue
        rgb = PALETTE[index]
        pbr["baseColorFactor"] = [*(linear(c) for c in bytes.fromhex(rgb)), 1.]
        extras["resolvedPaint"] = dict(variation=0, channel=channel, index=index, srgb=rgb)
