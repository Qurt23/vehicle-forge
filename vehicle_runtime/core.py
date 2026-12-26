# SPDX-License-Identifier: GPL-3.0-only
"""Primitives shared by Studio and vehicle_runtime. Import no editor, importer or GUI module here."""
import hashlib
import json
from pathlib import Path
import tempfile

import mmh3

from .platform_support import local_app_data

ROOT = Path(__file__).resolve().parents[1]
HOME = local_app_data()/"VehicleForge"
HOME.mkdir(parents=True, exist_ok=True)


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def save(p, obj):
    # Use a unique sibling so concurrent writers never share a temporary
    # file. The final replace remains atomic on the workspace volume.
    payload = json.dumps(obj, indent=2)
    handle = tempfile.NamedTemporaryFile(dir=p.parent, prefix=".save-", delete=False,
                                         mode="w", encoding="utf8")
    tmp = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
        tmp.replace(p)
    finally:
        tmp.unlink(missing_ok=True)


def digest(p):
    """Stream even large resources, including full startup archives."""
    with p.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


fingerprint = digest


def model_hash(name):
    return "%016x" % mmh3.hash64(name.encode(), signed=False)[0]


def display_name(identity):
    make = " ".join(identity["manufacturer"].split())
    name = " ".join(identity["name"].split())
    if not make or (name+" ").casefold().startswith((make+" ").casefold()):
        return name
    return make+" "+name
