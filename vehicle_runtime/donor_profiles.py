"""Resolve verified local component catalogs once per donor for startup."""
import os
from pathlib import Path
from hashlib import sha256

from component_catalog import DONOR_DIGESTS


def compatible(row):
    donor = row.get("donor")
    component = row.get("componentCatalog")
    if not isinstance(component, dict) or component.get("binding") != "startup":
        return False
    if donor == "phoenix":
        return component.get("profile", donor) == donor
    return (isinstance(donor, str) and donor in DONOR_DIGESTS
            and component.get("profile") == donor and row.get("privateHandlingInfo") is True)


def resolve(entries, phoenix):
    families = {}
    catalogs = {}
    for row in entries:
        name = row["modelId"]
        if name in families or not compatible(row):
            raise ValueError("Duplicate model or incompatible donor profile: " + name)
        families[name] = row["donor"]
    for donor in sorted(set(families.values())):
        if donor == "phoenix":
            catalogs[donor] = Path(phoenix).read_bytes()
            continue
        variable = "VEHICLE_FORGE_" + donor.upper() + "_CATALOG"
        path = os.environ.get(variable)
        if not path or not Path(path).is_file():
            raise ValueError("Missing component catalog. Set " + variable)
        data = Path(path).read_bytes()
        if sha256(data).hexdigest() != DONOR_DIGESTS[donor]:
            raise ValueError("Unexpected component catalog for " + donor)
        catalogs[donor] = data
    return families, catalogs
