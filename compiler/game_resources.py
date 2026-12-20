"""Local, versioned resource profiles. No executable discovery outside a selected tree."""
import workspace_paths
import hashlib
import json
import os
import tempfile
from pathlib import Path

BUILD = "1.0.2.1"
FIELDS = ("directory", "title", "catalog", "changeset", "vise")
LABELS = ("Original game files", "Title executable", "Component catalog", "Startup XML", "Vise Forge profiles")


def home():
    return Path(os.environ["LOCALAPPDATA"]) / "VehicleForge"


def read(base=None):
    path = workspace_paths.root(base or home()) / "GameData" / "profiles-v1.json"
    if not path.exists():
        return {"schema": 1, "active": "", "profiles": {}}
    try:
        if path.stat().st_size > 1024**2:
            raise ValueError()
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["schema"] != 1 or not isinstance(data["profiles"], dict):
            raise ValueError()
        for name, row in data["profiles"].items():
            if not name.strip() or row.get("build") != BUILD or any(
                not isinstance(row.get(k, ""), str) for k in FIELDS
            ):
                raise ValueError()
        if data["active"] != "" and data["active"] not in data["profiles"]:
            raise ValueError()
        return data
    except (ValueError, KeyError, AttributeError, TypeError) as exc:
        raise ValueError("Invalid resource profiles. Restore profiles-v1.json or move it aside and reopen settings.") from exc


def check_output(directory):
    for p in (directory, *directory.parents):
        if p.is_symlink() or p.is_junction() or (p/".git").exists():
            raise ValueError("Reference data must be outside Git and linked directories.")


def write_json(path, data):
    check_output(path.parent)
    payload = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).encode()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        tmp.write_bytes(payload)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save(name, fields, *, remove=False, activate=True):
    name = name.strip()
    if not name or len(name) > 80 or not name.isprintable():
        raise ValueError("Enter a profile name with 1 to 80 printable characters.")
    data = read()
    rows = data["profiles"]
    if remove:
        del rows[name]
        if data["active"] == name:
            data["active"] = ""
    else:
        row = {k: fields.get(k, "").strip() for k in FIELDS}
        for key in FIELDS:
            if row[key] and not Path(row[key]).is_absolute():
                raise ValueError("Choose an absolute path for " + key)
        if any(other.casefold() == name.casefold() and other != name for other in rows):
            raise ValueError("A profile with that name already exists.")
        rows[name] = dict(row, build=BUILD)
        if activate:
            data["active"] = name
    if len(json.dumps(data, ensure_ascii=False, indent=2).encode()) > 1024**2:
        raise ValueError("Resource profile list is full.")
    write_json(workspace_paths.root(home())/"GameData"/"profiles-v1.json", data)


def cache_path(base=None, row=None):
    base = base or home()
    data = read(base) if row is None else None
    base = workspace_paths.root(base)
    if row is None:
        if not data["active"]:
            if (base/"GameData"/"profiles-v1.json").exists():
                return base/"GameData"/"offline.json"
            return base/"reference-v1.json"
        row = data["profiles"][data["active"]]
    return base/"GameData"/cache_key(row)


def cache_key(row):
    inputs = [BUILD, *(row.get(k, "") for k in ("title", "catalog", "changeset"))]
    key = hashlib.sha256(json.dumps(inputs).encode()).hexdigest()
    return "reference-"+key+".json"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def discover(directory, *, authorized_provider_port=None, authorized_protected_read=False):
    from reference_data import CATALOG_SHA, CHANGESET_NAMES, CHANGESET_CANONICAL_SHA, changeset_checksums, validated_changeset, catalog_checksums, validated_input
    from vehicle_runtime.compatibility import TITLE
    import zipfile
    import zlib
    from provider_inputs import ExposedInputs, catalog_from_levels
    exposed = ExposedInputs()
    changesets = changeset_checksums()
    root = Path(directory).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Select a local game data directory.")
    matches = {k: [] for k in FIELDS[1:]}
    warnings = []
    bundles = []
    for folder, dirs, names in root.walk(on_error=lambda e: warnings.append(str(e))):
        dirs[:] = [n for n in dirs if not (folder/n).is_symlink() and not (folder/n).is_junction()]
        for n in names:
            path = folder/n
            try:
                if path.is_symlink() or not path.is_file():
                    continue
                size = path.stat().st_size
                if size == 581576 and digest(path) == CATALOG_SHA:
                    matches["catalog"].append(path)
                elif size in changesets and digest(path) == changesets[size]:
                    matches["changeset"].append(path)
                elif n.casefold() in CHANGESET_NAMES:
                    try:
                        validated_changeset(path)
                    except (OSError,ValueError) as exc:
                        warnings.append(f"{n}: {exc}")
                    else:
                        matches["changeset"].append(path)
                elif size in (458752, 122824):
                    with path.open("rb") as stream:
                        exposed.inspect(size, stream)
                elif n.lower().endswith(".zip"):
                    bundles.append(path)
                elif n.lower().endswith(".exe") and digest(path) == TITLE:
                    matches["title"].append(path)
                elif n == BUILD+".json" and (folder/("natives."+n)).is_file():
                    matches["vise"].append(folder)
            except OSError as exc:
                warnings.append(str(exc))
    if not matches["catalog"] or not matches["changeset"]:
        for path in bundles:
            try:
                exposed.bundle(path)
            except (OSError, EOFError, ValueError, RuntimeError, zipfile.BadZipFile, zlib.error):
                warnings.append("Skipped unreadable provider ZIP: " + path.name)
        exposed.complete(matches, warnings)
    if len(matches["title"])==1:
        # A previously verified input may be available even when its resource
        # profile was reset. Verify bytes again before using it.
        cached=workspace_paths.root(home())/"GameData"/"VerifiedInputs"
        check_output(cached)
        for field,suffix,hashes,validate in (
            ("changeset",".meta",[*changesets.values(),CHANGESET_CANONICAL_SHA],validated_changeset),
            ("catalog",".psin",catalog_checksums().values(),
             lambda path:validated_input(path,catalog_checksums().values(),"component catalog")),
            ("catalog",".pso",(CATALOG_SHA,),
             lambda path:validated_input(path,catalog_checksums().values(),"component catalog")),
        ):
            if matches[field]:
                continue
            for checksum in hashes:
                path=cached/(checksum+suffix)
                if not path.is_file() or path.is_symlink() or path.is_junction():
                    continue
                try:
                    validate(path)
                except (OSError,ValueError):
                    continue
                matches[field].append(path)
                warnings.append("Reused a verified workspace "+("startup META/XML." if field=="changeset" else "component catalog."))
                break
    port = os.environ.get("VEHICLE_FORGE_STOCK_PORT")
    if port and not matches["changeset"] and len(matches["title"]) == 1:
        if authorized_provider_port != port:
            warnings.append("Local stock provider was not contacted. Confirm authorization in "
                            "Scan and prepare, or select an authorized export under Advanced.")
        else:
            from http.client import HTTPException
            from provider_inputs import fetch_stock_changeset
            try:
                matches["changeset"].append(fetch_stock_changeset(
                    port, authorized_provider_port=authorized_provider_port))
            except (HTTPException, OSError, ValueError) as exc:
                warnings.append(f"Local stock provider failed ({type(exc).__name__}). "
                                "Check VEHICLE_FORGE_STOCK_PORT and stock access or use Advanced.")
            else:
                warnings.append("Verified the original startup changeset from the local provider.")
    if not matches["changeset"] and len(matches["title"]) == 1:
        from provider_inputs import sixng_installation, sixng_stock_export
        output = os.environ.get("VEHICLE_FORGE_SIXNG_OUTPUT")
        if output:
            try:
                matches["changeset"].append(sixng_stock_export(output))
            except (OSError, ValueError, RecursionError):
                warnings.append("Check VEHICLE_FORGE_SIXNG_OUTPUT and the original common index for 1.0.2.1, or use Advanced.")
            else:
                warnings.append("Verified the original startup changeset from SixNG output.")
        elif sixng_installation():
            warnings.append("SixNG detected. Set VEHICLE_FORGE_SIXNG_OUTPUT to an authorized export folder containing toc_files.")
    if not matches["changeset"] and len(matches["title"]) == 1:
        from provider_inputs import materialize
        from sixng_clear_changeset import ProtectedArchive, stock_entry
        archive = matches["title"][0].with_name("common.rpf")
        if archive.is_file() and not archive.is_symlink():
            try:
                with archive.open("rb") as stream:
                    data = stock_entry(stream)
                matches["changeset"].append(materialize(data, hashlib.sha256(data).hexdigest(), ".meta"))
            except ProtectedArchive:
                if authorized_protected_read is not True:
                    warnings.append("Confirm authorized resource processing to read the protected stock startup XML "
                                    "or select an authorized export under Advanced.")
                else:
                    from native_changeset import prepare_protected_changeset
                    try:
                        matches["changeset"].append(prepare_protected_changeset(Path(matches["title"][0])))
                    except (OSError, ValueError) as exc:
                        warnings.append(f"Could not prepare the protected stock startup XML: {exc} "
                                        "Select an authorized export under Advanced if needed.")
                    else:
                        warnings.append("Prepared and verified the stock startup XML with the integrated SixNG reader.")
            except (OSError, ValueError, zlib.error):
                warnings.append("common.rpf did not contain a verified clear stock changeset for build 1.0.2.1. "
                                "Select an authorized export under Advanced.")
            else:
                warnings.append("Prepared the verified stock startup changeset from clear common.rpf.")
    if not matches["catalog"] and len(matches["title"]) == 1:
        levels = matches["title"][0].with_name("levels.rpf")
        if levels.is_file() and not levels.is_symlink():
            try:
                matches["catalog"].append(catalog_from_levels(levels))
            except (OSError, ValueError, zlib.error):
                warnings.append("levels.rpf does not expose the verified catalog streams for build 1.0.2.1. "
                                "Supply an authorized catalog export under Advanced.")
            else:
                warnings.append("Prepared the verified component catalog prefix from levels.rpf.")
    row = {"directory": str(root)}
    for k, paths in matches.items():
        if len(paths) == 1:
            row[k] = str(paths[0])
        elif len(paths) > 1:
            if k in ("catalog", "changeset"):
                row[k] = str(sorted(paths)[0])  # all candidates match supported fingerprints
            else:
                warnings.append(f"Multiple {k} matches. Choose one under Advanced.")
    return row, warnings


def reuse_selected_originals(row, previous):
    """Reuse a saved Advanced selection only for the same discovered title."""
    from reference_data import catalog_checksums, validated_changeset, validated_input
    notes = []
    if not row.get("title") or not previous.get("title"):
        return notes
    try:
        same_title = Path(row["title"]).resolve() == Path(previous["title"]).resolve()
    except OSError:
        return notes
    if not same_title:
        return notes
    for field, validate, label in (
        ("catalog", lambda path: validated_input(path,catalog_checksums().values(),"component catalog PSO"),
         "component catalog PSO"),
        ("changeset", validated_changeset, "ccs_core_vehicle_nonrpf.meta"),
    ):
        path = previous.get(field)
        if row.get(field) or not path or not Path(path).is_absolute():
            continue
        try:
            validate(path)
        except (OSError, ValueError):
            notes.append(f"Saved {label} is unavailable or has changed. Check the original under Advanced.")
        else:
            row[field] = path
            notes.append(f"Verified the saved {label} for this title.")
    return notes


def diagnostics(row):
    from vehicle_runtime.compatibility import TITLE, COMPONENTS
    from reference_data import catalog_checksums, validated_changeset
    messages = []
    def check(path, expected, label):
        try:
            if not path.is_file():
                messages.append("Missing " + label)
            elif expected and digest(path) not in expected:
                messages.append("Incompatible " + label)
            else:
                return True
        except OSError as exc:
            messages.append(f"{label}: {exc}")
        return False
    title = Path(row.get("title",""))
    if check(title, (TITLE,), "title executable"):
        messages.append("Detected build " + BUILD)
        for name in ("levels.rpf", "packs.rpf", "data.rpf"):
            check(title.parent/name, None, name + (" (independent handling)" if name=="data.rpf" else ""))
    catalog_ready = check(Path(row.get("catalog","")), catalog_checksums().values(), "original component catalog")
    changeset_path=Path(row.get("changeset",""))
    changeset_ready=False
    if changeset_path.is_file():
        try:
            validated_changeset(changeset_path)
        except (OSError,ValueError) as exc:
            messages.append(f"Startup XML: {exc}")
        else:
            changeset_ready=True
    else:
        messages.append("Missing original startup XML")
    if catalog_ready:
        messages.append("Verified the component catalog input.")
    else:
        messages.append("For native compilation, supply the authorized 458,752-byte catalog prefix from levels.rpf "
                        "or the complete 581,576-byte baseline PSO as a readable file or in an unencrypted provider ZIP.")
    if changeset_ready:
        messages.append("Verified the original ccs_core_vehicle_nonrpf.meta.")
    else:
        messages.append("For installation and native startup, supply the authorized 1,590-byte export of "
                        "common:/changesets/ccs_core_vehicle_nonrpf.meta from common.rpf as a readable file or in a provider ZIP. "
                        "The verified 1,594-byte form and formatting-only exports of the same stock document are also accepted.")
    if row.get("vise"):
        for name, expected in COMPONENTS.items():
            if name.startswith("profiles/"):
                check(Path(row["vise"])/Path(name).name, (expected,), name)
    else:
        messages.append("Vise Forge profiles optional for offline editing.")
    if not catalog_ready or not changeset_ready:
        messages.append("Ask your authorized resource provider for the missing originals and rescan the original game files. "
                        "Advanced can select original files outside the scanned folder.")
    return messages


def has_index(base):
    try:
        return cache_path(base).is_file()
    except (OSError, ValueError):
        return False
