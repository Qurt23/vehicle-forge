"""Reproduce the reviewed source changes in a fresh tree. No Git or shell needed."""
from hashlib import sha256
import re

from tools.runner_architecture import PATCH, OVERLAY_PATCH, adapter, verify_bridge

# Limit the build inputs. Never carry .git, target, tool overrides, or unrelated
# executables from the source provider into the private build.
INPUTS = {"apps", "crates", "third-party", "shaders", "Cargo.toml", "Cargo.lock",
          "LICENSE", ".larp-root", "locales", ".cargo"}
HEADERS = ("adapters/startup/dispatcher.hpp", "sdk/include/vise.h", "LICENSE")


def canonical(data):
    return data if b"\0" in data else data.replace(b"\r\n", b"\n")


def tree_id(root):
    checksum = sha256()
    for path in sorted(root.rglob("*"), key=lambda p: p.as_posix()):
        if path.is_file():
            checksum.update(path.relative_to(root).as_posix().encode() + b"\0")
            checksum.update(sha256(path.read_bytes()).digest())
    return checksum.hexdigest()


def _apply(root, patch, exclude=()):
    """Only our checked-in unified hunks, with an exact, unique context match."""
    created = {}
    chunks = re.split(r"^--- (?:a/.*|/dev/null)\n\+\+\+ b/(.+)\n",
                      patch.read_text(encoding="utf-8"), flags=re.M)
    if len(chunks) == 1:
        raise ValueError("Missing source adapter for " + patch.name)
    for name, body in zip(chunks[1::2], chunks[2::2]):
        if name in exclude and name != "crates/larp-hle/build.rs":
            continue
        dest = root / name
        if not dest.resolve().is_relative_to(root.resolve()):
            raise ValueError("Invalid source adapter path.")
        content = dest.read_text(encoding="utf-8") if dest.is_file() and name not in exclude else ""
        hunks = re.split(r"^@@ -(\d+),(\d+) \+\d+,(\d+) @@.*\n", body, flags=re.M)
        if len(hunks) == 1:
            raise ValueError("Invalid adapter for " + name)
        for i in range(1, len(hunks), 4):
            start, removed, added = map(int, hunks[i:i+3])
            rows = hunks[i+3].split("diff --git ", 1)[0].splitlines(keepends=True)
            old = [s[1:] for s in rows if s[0] in " -"]
            new = [s[1:] for s in rows if s[0] in " +"]
            before, after = "".join(old), "".join(new)
            if (len(old) != removed or len(new) != added or
                    (removed and content.count(before) != 1) or
                    (not removed and (start or content or (dest.exists() and name not in exclude)))):
                raise ValueError("Unexpected source context for " + name)
            content = content.replace(before, after, 1)
        if not dest.exists() or name in exclude:
            created[name] = content
        if name not in exclude:
            dest.write_text(content, encoding="utf-8", newline="\n")
    return created


def adapt(root, target):
    variant = adapter(target)
    if not variant:
        raise ValueError("No reviewed startup adapter for this revision.")
    _apply(root, PATCH.with_name(variant + ".patch"))
    main = "crates/larp-hle/build.rs"
    skip = ["apps/larp/src/run.rs"]
    if variant == "lmb":
        skip.append(main)
    created = _apply(root, PATCH, skip)
    _apply(root, OVERLAY_PATCH, ["crates/larp-hle/src/modules/files.rs"] if variant == "vodka-090" else [])
    hle = root / "crates/larp-hle"
    if variant == "lmb":
        # Reuse the common entry point without replacing LMB's upstream build script.
        with (hle / "forge_probe.rs").open("x", encoding="utf-8", newline="\n") as out:
            out.write(created[main].replace("fn main()", "fn build_forge_probe()"))
    elif variant == "vodka-090":
        mod = hle / "src/modules/mod.rs"
        text = mod.read_text(encoding="utf-8")
        mod.write_text(text.replace("placement::title_thread();", "placement::title_main_thread();"),
                       encoding="utf-8", newline="\n")
    # Log the actual resolver decision once, separately from configuration.
    # No file paths or other user data go to the session log.
    resolver = hle / "src/modules/files.rs"
    text = resolver.read_text(encoding="utf-8")
    redirect = "return Some(archive.clone());"
    if text.count(redirect) != 1:
        raise ValueError("Missing or ambiguous private archive resolution.")
    indent = text.split(redirect, 1)[0].split("\n")[-1]
    report = ('static REDIRECT: std::sync::Once = std::sync::Once::new();',
              'REDIRECT.call_once(|| eprintln!("VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 selected"));',
              redirect)
    resolver.write_text(text.replace(redirect, ("\n" + indent).join(report)), encoding="utf-8", newline="\n")
    verify_bridge(root, target)
    run = (root / "apps/larp/src/run.rs").read_text(encoding="utf-8")
    files = (hle / "src/modules/files.rs").read_text(encoding="utf-8")
    if not (run.count("modules::title_begin") == run.count("configure_startup_archive(title_dir)?") == 1
            and run.index("configure_startup_archive(title_dir)?") < run.index("modules::title_begin")
            and "VEHICLE_FORGE_STARTUP_ARCHIVE_OVERLAY_V1 active" in files):
        raise ValueError("Missing early title startup or private archive integration.")
