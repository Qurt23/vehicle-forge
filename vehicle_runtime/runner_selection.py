"""Runner choices and hints. Only runners.inspect controls compatibility."""
import json
import os
from pathlib import Path

from .local_pairing import RUNNER_PROFILES


def versions():
    def order(key):
        version = RUNNER_PROFILES[key][2]
        return (key.startswith("vodka-"), tuple(map(int, version.split("."))))
    return sorted((k for k, (_, exe, _) in RUNNER_PROFILES.items() if exe == "vodka"),
                  key=order, reverse=True) + ["larp-city"]


def description(key):
    if key == "larp-city":
        return "LARP City · Experimental"
    family = "PascalVODKA" if key.startswith("pascal") else "VODKA"
    version = RUNNER_PROFILES[key][2]
    evidence = {"vodka-072": "Gameplay validated", "vodka-0.8.1": "Gameplay validated",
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
