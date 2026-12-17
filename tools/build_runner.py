"""Build a local ABI-1 reference host from a supported runner checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = "x86_64-pc-windows-msvc"
RUNNERS = {
    "larp-city": ("cb5d7f63daea6511946979887c7ffceb70fa6669", "larp"),
    "vodka-072": ("eeb86aeed707beb080e1be68b2aec411ac8d9cbd", "vodka"),
}
sys.path.insert(0, str(ROOT))
from vehicle_runtime.compatibility import BUILD, COMPONENTS, HOSTS, VODKA_NATIVE_HOST, VODKA_NATIVE_PAIR


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pairing(output, exe, components, runner, revision):
    host = digest(exe)
    if runner == "vodka-072":
        expected_host, expected = VODKA_NATIVE_HOST, VODKA_NATIVE_PAIR
    else:
        expected_host = next(key for key, value in HOSTS.items() if value == ("Series-X reference", 1))
        expected = COMPONENTS
    actual = {name: digest(components / name) if (components / name).is_file() else None
              for name in expected}
    mismatches = [name for name in expected if actual[name] != expected[name]]
    if host != expected_host:
        mismatches.insert(0, exe.name)
    report = {"runner": runner, "upstreamRevision": revision, "titleBuild": BUILD,
              "hostSha256": host, "componentSha256": actual, "mismatches": mismatches}
    (output / "pairing-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if mismatches:
        raise ValueError(f"Unreviewed pairing: {', '.join(mismatches)}. See pairing-report.json.")
    with tempfile.TemporaryDirectory(dir=output) as temporary:
        folder = Path(temporary) / "pair"
        folder.mkdir()
        sources = {exe.name: exe, **{name: components / name for name in expected}}
        for name, source in sources.items():
            target = folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            if digest(target) != (expected_host if name == exe.name else expected[name]):
                raise ValueError(f"File changed during staging: {name}")
        folder.rename(output / "verified-pair")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", choices=RUNNERS)
    parser.add_argument("--upstream", required=True, type=Path, help="Local runner Git checkout")
    parser.add_argument("--vise", required=True, type=Path, help="Local Vise Forge source checkout")
    parser.add_argument("--components", required=True, type=Path, help="Locally built component set")
    parser.add_argument("--output", required=True, type=Path, help="A new local build directory")
    args = parser.parse_args()
    upstream = args.upstream.resolve(strict=True)
    vise = args.vise.resolve(strict=True)
    components = args.components.resolve(strict=True)
    output = args.output.resolve()
    if any(output.is_relative_to(path) for path in (upstream, vise, components, ROOT)):
        raise ValueError("Choose an output directory outside the source and component trees")
    revision, binary = RUNNERS[args.runner]
    head = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if head != revision:
        raise ValueError(f"Unsupported runner revision {head}; expected {revision}")
    if not (vise / "adapters/startup/dispatcher.hpp").is_file() or not (vise / "sdk/include/vise.h").is_file():
        raise ValueError("Missing Vise Forge startup dispatcher or SDK header")

    output.mkdir()
    source = output / "source"
    subprocess.run(["git", "clone", "--no-local", "--no-checkout", "--", str(upstream), str(source)],
                   check=True)
    subprocess.run(["git", "checkout", "--detach", revision], cwd=source, check=True)
    patch = ROOT / "tools/runner-patches" / f"{args.runner}.patch"
    subprocess.run(["git", "apply", "--check", str(patch)], cwd=source, check=True)
    subprocess.run(["git", "apply", str(patch)], cwd=source, check=True)
    target = output / "target"
    env = dict(os.environ, VISE_STARTUP_SOURCE=str(vise), CARGO_TARGET_DIR=str(target))
    subprocess.run(["cargo", "build", "--release", "--locked", "--target", TARGET, "-p", "larp",
                    "--bin", binary], cwd=source, env=env, check=True)
    pairing(output, target / TARGET / "release" / f"{binary}.exe", components, args.runner, revision)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
