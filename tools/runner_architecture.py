"""Source inspection only. Never infer executable trust from tags or source layout."""
import re
import shutil
import subprocess
from pathlib import Path

from vehicle_runtime.local_pairing import RUNNER_PROFILES

PATCH = Path(__file__).parent / "runner-patches/vodka-072.patch"
OVERLAY_PATCH = PATCH.with_name("startup-archive-overlay.patch")


def git(root, *args):
    from tools.setup_sources import build_environment
    from tools.managed_git import managed_environment, explain_git_error
    env=managed_environment((root,),build_environment())
    git_path=shutil.which("git",path=env["PATH"]) or "git"
    try:
        return subprocess.check_output([git_path, "-C", str(root), *args], text=True,
                                       encoding="utf-8", stderr=subprocess.PIPE,env=env).strip()
    except subprocess.CalledProcessError as exc:
        raise ValueError(explain_git_error(exc.stderr or "")+"\n"+(exc.stderr or "")) from exc


def adapter(key):
    return {"vodka-0.9.0": "vodka-090", "lmb-0.8.1": "lmb"}.get(key)


def check_adapter(root, key):
    """Read-only maintenance check. Never apply or acquire a runner patch."""
    variant = adapter(key)
    if not variant:
        raise ValueError("No matching bridge reference")
    git(root, "apply", "--check", str(PATCH.with_name(variant + ".patch")))


def inspect_source(root):
    revision = git(root, "rev-parse", "HEAD")
    key = next((name for name, info in RUNNER_PROFILES.items() if info[0] == revision), None)
    if key == "larp-city":
        raise ValueError("Use the existing larp-city profile")
    loader = git(root, "show", "HEAD:crates/larp-loader/src/windows.rs")
    run = git(root, "show", "HEAD:apps/larp/src/run.rs")
    if loader.count("pub unsafe fn spawn_main(") != 1:
        raise ValueError("Unknown title loader. Review the owner thread before adapting ABI 1.")
    block = loader.split("pub unsafe fn spawn_main(", 1)[1].split("\n    }", 1)[0]
    if not re.search(r'\.name\("title-main".*?\.spawn\(move \|\| \{\s*on_start\(\);.*?dll.attach\(\).*?self.run_tls_callbacks.*?entry\(', block, re.S):
        raise ValueError("Title owner callback order changed. Review before enabling startup.")
    if adapter(key):
        if key == "lmb-0.8.1":
            expected = "image.clone().spawn_main(dlls, start)"
            if "let start = if trace_jobs" not in run or "larp_hle::modules::placement::title_thread" not in run:
                raise ValueError("Unexpected LARP More Better startup dispatch")
        else:
            expected = "spawn_main(dlls, larp_hle::modules::placement::title_main_thread)"
        if run.count("spawn_main(") != 1 or expected not in run:
            raise ValueError("Unsupported runner startup sequence")
        check_adapter(root, key)
        return key, revision, False
    original = "spawn_main(dlls, larp_hle::modules::placement::title_thread)"
    patched = "spawn_main(dlls, larp_hle::modules::title_begin)"
    if run.count("spawn_main(") != 1 or original not in run and patched not in run:
        raise ValueError("Unrecognized title launch path. Review the startup adapter.")
    installed = patched in run
    try:
        git(root, "apply", "--check", *(["--reverse"] if installed else []), str(PATCH))
    except subprocess.CalledProcessError as exc:
        raise ValueError("ABI-1 patch context changed or partially installed. Use a clean checkout and review the diff. " + exc.stderr) from exc
    try:
        git(root,"apply","--check",str(OVERLAY_PATCH))
    except ValueError:
        git(root,"apply","--reverse","--check",str(OVERLAY_PATCH))
    return key, revision, installed


def verify_bridge(source, key=None):
    placement = "title_main_thread" if adapter(key) == "vodka-090" else "title_thread"
    modules = (source / "crates/larp-hle/src/modules/mod.rs").read_text(encoding="utf-8")
    probe = (source / "crates/larp-hle/src/startup_probe.cpp").read_text(encoding="utf-8")
    if (modules.count("address: vise_clock as") != 1 or
            not re.search(rf"title_begin\(\).*?placement::{placement}\(\).*?vise_title_begin\(base\)", modules, re.S)
            or not re.search(r"thread_local.*?state\[0\]!=2.*?state\[1\]!=2.*?state\[2\]!=-1.*?image=0;.*?owner->before_changeset_jobs", probe, re.S)):
        raise ValueError("Missing or ambiguous ABI-1 owner, state or one-shot guard")
