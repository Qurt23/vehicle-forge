"""Runtime file requirements from the supported runner source revisions.

The inventory for Vodka 0.7.2 comes from shaders/replace, apps/larp/build.rs,
apps/larp/src/agility.rs and scripts/get-runtimes.ps1 at the pinned revision.
It is independent of the host/component ABI approval.
"""
import hashlib
import json
from pathlib import Path
import stat

from .local_pairing import RUNNER_PROFILES, REVISIONS

INVENTORY = Path(__file__).with_name("runner-dependencies.json")
MANIFEST = "runner-runtime.json"


def requirements(runner, revision):
    profiles = json.loads(INVENTORY.read_text(encoding="utf-8"))["profiles"]
    if runner in REVISIONS["profiles"]:
        if revision != RUNNER_PROFILES[runner][0]:
            raise ValueError("Runner runtime profile revision mismatch")
        base = profiles[RUNNER_PROFILES["vodka-072"][0]]
        if REVISIONS["profiles"][runner]["shaders"] is None:
            return dict(base, runner=runner, shaderFiles=[])
        delta = REVISIONS["sets"][REVISIONS["profiles"][runner]["shaders"]]
        files = (set(base["shaderFiles"]) - set(delta["remove"])) | set(delta["add"])
        return dict(base, runner=runner, shaderFiles=sorted(files))
    spec = profiles.get(revision)
    if spec and spec["runner"] != runner:
        raise ValueError("Runner runtime profile does not match the selected revision")
    if runner == "vodka-072" and revision == RUNNER_PROFILES[runner][0] and not spec:
        raise ValueError("Missing runtime profile for supported Vodka revision")
    return spec


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def ordinary_file(path):
    try:
        for part in (path, *path.parents):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return False
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def shader_valid(path):
    if not ordinary_file(path):
        return False
    try:
        if path.suffix == ".dxil":
            with path.open("rb") as stream:
                return stream.read(4) == b"DXBC"
        return True
    except OSError:
        return False


def runtime_errors(folder, spec, revision):
    """Report required files, even for legacy pairs without a build manifest."""
    if spec is None:
        return []
    errors = []
    for name in spec["shaderFiles"]:
        path = folder / "shader-replace" / name
        if not shader_valid(path):
            errors.append(f"shader-replace/{name}")
    for name, checksum in spec["agilityFiles"].items():
        path = folder / "D3D12" / name
        try:
            if ordinary_file(path) and digest(path) == checksum:
                continue
        except OSError:
            pass
        errors.append(f"D3D12/{name}")
    manifest = folder / MANIFEST
    if revision in {item["revision"] for item in REVISIONS["profiles"].values()} and not manifest.is_file():
        errors.append(MANIFEST)
    elif manifest.exists() or manifest.is_symlink():
        try:
            if not ordinary_file(manifest) or manifest.stat().st_size > 256 * 1024:
                raise ValueError("invalid runtime manifest")
            data = json.loads(manifest.read_text(encoding="utf-8"))
            files = data["shaderSha256"]
            if (data["schema"] != 1 or data["revision"] != revision or
                    data["agilityPackage"] != spec["agilityPackage"] or
                    not isinstance(files, dict) or set(files) != set(spec["shaderFiles"])):
                raise ValueError("runtime manifest revision or inventory mismatch")
            for name, checksum in files.items():
                path = folder / "shader-replace" / name
                if shader_valid(path) and digest(path) != checksum:
                    errors.append(f"shader-replace/{name} (hash mismatch)")
        except (OSError, ValueError, KeyError, TypeError):
            errors.append(MANIFEST)
    return errors


def recovery_message(errors, spec):
    sample = ", ".join(errors[:4])
    if len(errors) > 4:
        sample += f" (+{len(errors)-4} more)"
    return (f"Missing or incompatible runner runtime dependencies: {sample}. "
            f"Restore the matching compiled shader-replace folder and Agility SDK "
            f"{spec['agilityPackage']} using build_runner.py --repair-runtime "
            "with the original build directory, or rebuild the pair in a new output directory. "
            "See docs/BUILD.md.")
