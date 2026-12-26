"""Read-only prerequisite checks for the existing native build entry points."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
TARGET = "x86_64-pc-windows-msvc"


def capture(args, *, cwd=None, timeout=30):
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                            errors="replace", timeout=timeout,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise ValueError((result.stderr or result.stdout).strip()[-1000:] or
                         f"exit code {result.returncode}")
    return result.stdout.strip()


def parsed_version(text):
    match = re.search(r"\b(\d+)\.(\d+)(?:\.(\d+))?\b", text)
    if not match:
        raise ValueError("Could not determine version")
    return tuple(int(part or 0) for part in match.groups())


class Report:
    def __init__(self):
        self.rows = []

    def check(self, name, operation, recovery):
        try:
            result = operation()
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            self.rows.append((name, False, str(exc), recovery))
            return False
        self.rows.append((name, True, result or "Available", ""))
        return True

    def require(self):
        for name, ok, detail, recovery in self.rows:
            print(f"{'OK' if ok else 'BLOCKED'} | {name} | {detail}", flush=True)
            if not ok:
                print("  Next: " + recovery, flush=True)
        if any(not row[1] for row in self.rows):
            raise ValueError("Native build prerequisites are incomplete. See the recovery actions above.")


def executable(name):
    path = shutil.which(str(name))
    if not path:
        raise ValueError(f"{name} not found on PATH")
    return path


def tool_version(name, args=("--version",), *, minimum=None, cwd=None):
    text = capture([executable(name), *args], cwd=cwd)
    if minimum and parsed_version(text) < parsed_version(minimum):
        raise ValueError(f"Detected {text.splitlines()[0]}; required version {minimum} or newer")
    return text.splitlines()[0]


def rust_checks(report, source, minimum, toolchain=()):
    # Cargo builds the encoder for the host by default, including on non-x86 Linux.
    target_args = ("--target", TARGET) if os.name == "nt" else ()
    recovery = ("Install Rust through rustup and the selected Windows MSVC toolchain; "
                f"rustup target add {TARGET}. Install Visual Studio C++ Build Tools and Windows SDK."
                if os.name == "nt" else
                "Install Rust through rustup or your distribution's packages and check the system linker.")
    pinned = source / "rust-toolchain.toml"
    selected = toolchain[0][1:] if toolchain else (
        tomllib.loads(pinned.read_text())["toolchain"]["channel"] if pinned.is_file() else None)
    if selected and shutil.which("rustup"):
        def installed():
            names = capture([executable("rustup"), "toolchain", "list"], cwd=ROOT)
            if not any(line.split()[0] == selected or line.split()[0].startswith(selected + "-")
                       for line in names.splitlines() if line.strip()):
                raise ValueError(f"Selected Rust toolchain {selected} is not installed")
            return selected
        install = " ".join(("rustup", "toolchain", "install", selected, *target_args))
        if not report.check("Selected Rust toolchain", installed, f"Run {install}."):
            return
    rust_ok = report.check("Rust compiler", lambda: tool_version("rustc", (*toolchain, "--version"),
                           minimum=minimum, cwd=source), recovery)
    report.check("Cargo", lambda: tool_version("cargo", (*toolchain, "--version"),
                 cwd=source), recovery)
    if rust_ok:
        def link():
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                main = folder / "probe.rs"
                main.write_text("fn main() {}\n")
                capture([executable("rustc"), *toolchain, *target_args,
                         str(main), "-o", str(folder / ("probe.exe" if os.name == "nt" else "probe"))], cwd=source)
            return f"{TARGET if target_args else 'Host'} compile/link succeeded"
        report.check("Rust target / MSVC linker / Windows SDK" if os.name == "nt" else "Rust target / linker",
                     link, recovery)


def check_digest(path, expected):
    if not path.is_file():
        raise ValueError(f"Missing {path.name}")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Fingerprint mismatch: {path.name}")
    return "Verified"


def component_inputs(report, vise, components, inputs, profiles, expected, *, candidate=False):
    if components:
        for name, checksum in expected.items():
            def check(name=name, checksum=checksum):
                path = components / name
                if candidate and not name.startswith("profiles/"):
                    if not path.is_file():
                        raise ValueError(f"Missing {name}")
                    return "Present; candidate pairing remains subject to review"
                return check_digest(path, checksum)
            report.check(name, check, "Select the complete matching approved component set; see docs/BUILD.md.")
    elif inputs:
        for name, checksum in expected.items():
            if name.startswith("profiles/"):
                report.check(name, lambda name=name, checksum=checksum:
                             check_digest(profiles / Path(name).name, checksum),
                             "Prepare the pinned title profiles with Vise Forge tools/Prepare-Profiles.ps1.")
        def headers():
            manifest = json.loads((vise / "tools/native-headers.json").read_text())
            for name, checksum in manifest["headers"].items():
                blob = subprocess.check_output(
                    [executable("git"), "--no-replace-objects", "-C", str(inputs), "cat-file", "blob",
                     f"{manifest['revision']}:{name}"], stderr=subprocess.DEVNULL, timeout=30)
                if hashlib.sha256(blob).hexdigest() != checksum:
                    raise ValueError(f"Unverified native header: {name}")
            return f"{len(manifest['headers'])} pinned headers verified"
        report.check("External VISE headers", headers,
                     "Use the authorized VISE checkout containing the pinned revision in Vise Forge tools/native-headers.json.")


def python_version():
    if (sys.implementation.name != "cpython" or sys.version_info[:2] not in {(3, n) for n in range(12, 16)}
            or sys.version_info.releaselevel != "final" or sysconfig.get_config_var("Py_GIL_DISABLED")):
        raise ValueError(f"{sys.version.split()[0]} / {sysconfig.get_platform()}; expected CPython 3.12-3.15")
    if os.name == "nt" and sysconfig.get_platform() != "win-amd64":
        raise ValueError(f"{sys.version.split()[0]} / {sysconfig.get_platform()}; expected CPython 3.12-3.15 x64")
    return f"CPython {sys.version.split()[0]} {sysconfig.get_platform()}"


def encoder_preflight():
    report = Report()
    report.check("Python", python_version, "Use a standard CPython 3.12–3.15 virtual environment.")
    if os.name != "nt":
        report.check("Git", lambda: tool_version("git"), "Install Git and add it to PATH.")
    manifest = ROOT / "compiler/texture_dictionary/Cargo.toml"
    # The pinned OpenRage workspace declares Rust 1.95.
    minimum = tomllib.loads(manifest.read_text())["package"]["rust-version"]
    rust_checks(report, ROOT, minimum)
    report.require()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["encoder"])
    parser.parse_args()
    try:
        encoder_preflight()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
