"""Runner choices and hints. Only runners.inspect controls compatibility."""
import json
import os
from pathlib import Path

from .local_pairing import RUNNER_PROFILES


def versions():
    def order(key):
        version = RUNNER_PROFILES[key][2]
        return (key.startswith("vodka-"), tuple(map(int, version.split("."))))
    return sorted((k for k, (_, exe, _) in RUNNER_PROFILES.items() if k != "larp-city"),
                  key=order, reverse=True) + ["larp-city"]


def description(key):
    if key == "larp-city":
        return "LARP City · Experimental"
    family = "LARP More Better" if key.startswith("lmb-") else "PascalVODKA" if key.startswith("pascal") else "VODKA"
    version = RUNNER_PROFILES[key][2]
    evidence = {"lmb-0.8.1": "Gameplay validated (prepared host, controller)",
                "vodka-0.9.0": "Gameplay validated",
                "vodka-072": "Gameplay validated", "vodka-0.8.1": "Gameplay validated",
                "vodka-0.7.7": "Registration validated", "vodka-0.8.0": "Registration validated"}
    return f"{family} {version} · {evidence.get(key, 'Experimental')}"


def preferred(rows):
    # A configured game is more useful than an unbound but complete pair.
    ranks = {k: i for i, k in enumerate(versions()) if k.startswith("vodka-")}
    candidates = [(bool(s["error"]), ranks[s["profile_id"]], key)
                  for key, s in rows.items() if s.get("profile_id") in ranks
                  and s["abi"] == 1 and s["pairing_status"] == "verified"
                  and s["dependency_status"] == "available"
                  and (not s["error"] or s["game"] == "unconfigured")]
    return min(candidates)[2] if candidates else None


def executable_architecture(path):
    """Read the PE machine ID without loading the executable."""
    try:
        import struct
        with Path(path).open("rb") as stream:
            header=stream.read(64)
            if len(header)!=64 or header[:2]!=b"MZ":
                return None
            stream.seek(struct.unpack_from("<I",header,60)[0])
            pe=stream.read(6)
            if len(pe)!=6 or pe[:4]!=b"PE\0\0":
                return None
            return {0x8664:"x64",0x14c:"x86",0xaa64:"ARM64"}.get(struct.unpack_from("<H",pe,4)[0])
    except (OSError,ValueError):
        return None


def folder_candidates(folder):
    """Find reviewed host fingerprints and path-bound approvals in local folders."""
    from . import runners, library
    folder=Path(folder).resolve(strict=True)
    library.ordinary_path(folder)
    found=[]
    hints=[]
    for base,dirs,files in os.walk(folder,followlinks=False):
        root=Path(base)
        # Exclude repository internals, generated dependency objects, and runtime cache trees.
        dirs[:]=[d for d in dirs if d.casefold() not in (".git","deps","incremental","cache","node_modules",".venv")
                 and not (root/d).is_symlink() and not (root/d).is_junction()]
        for name in files:
            path=root/name
            if path.suffix.casefold()!=".exe" or path.is_symlink() or executable_architecture(path)!="x64":
                continue
            try:
                library.ordinary_path(path)
                fingerprint=runners.digest(path)
                if fingerprint in runners.HOSTS or runners.approval(path,fingerprint):
                    found.append(path)
                else:
                    staged=runners.staged_match(path,fingerprint,None)
                    if staged and staged.is_relative_to(folder):
                        found.append(staged)
                    elif (name.casefold() in ("vodka.exe","larp.exe","larp-znver5.exe","pascalvodka.exe")
                          or version_hint(path,fingerprint).startswith("Unverified build report")):
                        hints.append(path)
            except (OSError,ValueError,KeyError):
                continue
    return list(dict.fromkeys(found)),list(dict.fromkeys(hints))


def preferred_in_folder(rows, manual=None):
    """Prefer a verified family/version, preserving explicit target intent."""
    order={key:i for i,key in enumerate(versions())}
    def rank(item):
        key,row=item
        profile=row.get("profile_id")
        return (bool(manual and profile!=manual),
                not (row.get("abi")==1 and row.get("pairing_status")=="verified"
                     and row.get("dependency_status") in ("available","no-profile")),
                order.get(profile,len(order)),bool(row.get("error")),key)
    return min(rows.items(),key=rank)[0] if rows else None


def version_hint(path, fingerprint):
    """Read only, never execute a binary to discover its version."""
    path = Path(path)
    try:
        report = path.parent.parent / "pairing-report.json"
        if report.is_file() and report.stat().st_size <= 65536:
            data = json.loads(report.read_text(encoding="utf-8"))
            key = data["runner"]
            if (data["hostSha256"] == fingerprint and key in RUNNER_PROFILES and
                    data["upstreamRevision"] == RUNNER_PROFILES[key][0]):
                return f"Unverified build report · {key}"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if os.name == "nt":
        import ctypes as c
        api = c.WinDLL("version.dll")
        size = api.GetFileVersionInfoSizeW(str(path), None)
        if 0 < size <= 1048576:
            buf, ptr, length = c.create_string_buffer(size), c.c_void_p(), c.c_uint()
            if (api.GetFileVersionInfoW(str(path), 0, size, buf)
                    and api.VerQueryValueW(buf, "\\", c.byref(ptr), c.byref(length))
                    and length.value >= 16):
                words = c.cast(ptr, c.POINTER(c.c_uint32))
                if words[0] == 0xFEEF04BD:
                    return f"Unverified file version · {words[2] >> 16}.{words[2] & 65535}.{words[3] >> 16}"
    return "Executable version unverified · choose a build target above"
