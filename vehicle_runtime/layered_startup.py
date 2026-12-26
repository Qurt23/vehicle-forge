"""Additive XML instructions for the official VISE VFS patch engine.

This is a build-specific contract. The game opens its own document. No
declaration is reconstructed from the game archive or distributed here.
"""
import json
from pathlib import Path

from .core import digest

COMMON_SIZE = 6642192
COMMON = "31dc6aa5394dd8cd3c83b90c9661f37325f22851cc6d5d7150e11041c7618ced"
TARGET = "common:/changesets/ccs_core_vehicle_nonrpf.meta"
PATCH = "patches/vehicle-forge/vehicles.vpatch.json"
LIST = "CDataFileMgr__ContentChangeSetDef/fileList"


def verify_source(title):
    """Pin the complete source, before allowing any build-specific edits."""
    from local_game_resources import LocalGameResources
    reader = LocalGameResources(Path(title))
    reader.verify_title()
    archive = reader.archive("common.rpf")
    if archive.stat().st_size != COMMON_SIZE or digest(archive) != COMMON:
        raise ValueError("This game version requires a matching original startup export.")


def instructions(models, handling):
    from .stock_vfs import stream_keys
    files = stream_keys(models, handling)
    edits = []
    if handling:
        # Target the handling declaration by type, independent of its position.
        edits.append(dict(op="set_text", path=LIST + "/Item[fileType=HANDLING_FILE]/filename",
                          value="common:/sdk_addons/vehiclehandling"))
    for name in files:
        if name.endswith(".zft"):
            edits.append(dict(op="append_child", path=LIST, dedupe_child="filename",
                              dedupe_value="common:/sdk_addons/" + name, xml=(
                f"<Item><filename>common:/sdk_addons/{name}</filename>"
                "<fileType>STREAMING_FILE</fileType></Item>")))
    data = json.dumps(dict(schema="vise.xml_patch.v1", mod="vehicle-forge",
                           target=TARGET, ops=edits), separators=(",", ":")).encode()
    if len(edits) > 4096 or len(data) > 1024**2:
        raise ValueError("The installed set exceeds the supported VISE patch size.")
    return data
