"""Private Windows distribution. Never obtain a trust policy from a runner directory."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from .local_pairing import approval, approval_path, reviewed_profiles, RUNNER_PROFILES
from .compatibility import BUILD, COMPONENTS, HOSTS
from .runner_dependencies import MANIFEST, digest, ordinary_file, requirements, runtime_errors

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "portable.json"
PORTABLE = INDEX.is_file() or Path(sys.executable).parent == ROOT.parent / "runtime"


def catalog():
    if not PORTABLE:
        return {}
    if not ordinary_file(INDEX):
        raise ValueError("Extract a complete Vehicle Forge ZIP into a new folder.")
    data = json.loads(INDEX.read_text(encoding="utf-8"))
    if data["schema"] != 1:
        raise ValueError("Unsupported Vehicle Forge runtime catalog.")
    return data


def inventory(folder, names):
    files = {}
    for name in sorted(names):
        path = folder / name
        if not ordinary_file(path):
            raise ValueError(f"Missing or linked runtime file: {name}")
        files[name] = digest(path)
    return files


def copy_checked(source, stage, files):
    """Call only with an inventory derived from the app's build-time allowlist."""
    for name, expected in files.items():
        path = source / name
        target = stage / name
        if not target.resolve().is_relative_to(stage.resolve()) or not ordinary_file(path):
            raise ValueError(f"Invalid runtime input: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        with path.open("rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        if digest(target) != expected:
            raise ValueError(f"Unexpected or changed runtime file: {name}")


def runner_files(key):
    revision, binary, _ = RUNNER_PROFILES[key]
    spec = requirements(key, revision)
    names = {binary + ".exe", *COMPONENTS}
    if spec:
        names.update("D3D12/" + n for n in spec["agilityFiles"])
        names.update("shader-replace/" + n for n in spec["shaderFiles"])
        names.add(MANIFEST)
    return names


def check_pack(key, pack, require_overlay=False):
    revision, binary, _ = RUNNER_PROFILES[key]
    if (pack["revision"] != revision or set(pack["files"]) != runner_files(key)
            or not reviewed_profiles({n: pack["files"][n] for n in COMPONENTS})
            or pack["files"][binary + ".exe"] in HOSTS
            or (require_overlay and not pack["overlay"])):
        raise ValueError("The runtime pack does not match the selected runner, profiles or storage layout.")
    return pack["files"][binary + ".exe"]


def pack_id(pack):
    return hashlib.sha256(json.dumps(pack, sort_keys=True).encode()).hexdigest()[:24]


def install_pack(key, pack, source, root, confirmed, require_overlay=False):
    """Stage a separate evaluation copy. Require the exact locally confirmed selection."""
    host = check_pack(key, pack, require_overlay)
    if confirmed != pack_id(pack):
        raise ValueError("Review this exact host and component set before installation.")
    revision, binary, _ = RUNNER_PROFILES[key]
    name = binary + ".exe"
    expected = pack["files"]
    components = {n: expected[n] for n in COMPONENTS}
    destination = root / confirmed / "evaluation-pair"
    exe = destination / name
    decision = approval_path(exe)
    for path in (destination, decision):
        if path.resolve() != path or any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
            raise ValueError("Choose ordinary local folders for the runtime and approval.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    decision.parent.mkdir(parents=True, exist_ok=True)
    if os.path.lexists(destination):
        if (approval(exe, host) or {}).get("componentSha256") != components or inventory(destination, expected) != expected:
            raise ValueError("An existing runtime changed or its approval was removed. Select another verified installation.")
        return exe
    if os.path.lexists(decision):
        raise ValueError("Approval already exists for a missing installation. Select a different verified runner.")
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / "runtime"
        stage.mkdir()
        copy_checked(source, stage, expected)
        if runtime_errors(stage, requirements(key, revision), revision):
            raise ValueError("The runtime dependencies do not match this revision.")
        if pack["overlay"] and b"VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 active" not in (stage / name).read_bytes():
            raise ValueError("Missing startup overlay support.")
        report = dict(schema=1, titleBuild=BUILD, runner=key, upstreamRevision=revision,
                      startupAbi=1, hostSha256=host, componentSha256=components,
                      startupArchiveOverlay=int(pack["overlay"]), scope="local-native-evaluation")
        # Never copy a producer's decision or grant permission to a mutable source folder.
        stage.rename(destination)
        try:
            with decision.open("x", encoding="utf-8") as file:
                json.dump(report, file, indent=2)
        except BaseException:
            destination.rename(stage)
            raise
    return exe
