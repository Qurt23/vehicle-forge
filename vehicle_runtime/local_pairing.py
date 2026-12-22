"""User-scoped approval of one exact source-built pair for native evaluation."""
import hashlib
import json
import os
from pathlib import Path
import re
from .platform_support import local_app_data

from .compatibility import BUILD, COMPONENTS

RUNNER_PROFILES = {
    "larp-city": ("cb5d7f63daea6511946979887c7ffceb70fa6669", "larp", "1.2.5 reference"),
    "vodka-072": ("eeb86aeed707beb080e1be68b2aec411ac8d9cbd", "vodka", "0.7.2"),
}


REVISIONS = json.loads(Path(__file__).with_name("runner-revisions.json").read_text(encoding="utf-8"))
RUNNER_PROFILES.update({
    key: (entry["revision"], "vodka", entry["version"])
    for key, entry in REVISIONS["profiles"].items()
})


def approval_path(executable):
    key = hashlib.sha256(str(executable.resolve()).casefold().encode("utf-8")).hexdigest()
    return local_app_data() / "VehicleForge" / "LocalRunnerApprovals" / f"{key}.json"


def approval(executable, fingerprint):
    """Resolve local policy by path and host hash, never by runner-supplied metadata."""
    try:
        path = approval_path(executable)
        if path.resolve() != path or path.stat().st_size > 32_768:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        revision, binary, _ = RUNNER_PROFILES[data["runner"]]
        if (data["schema"], data["titleBuild"], data["startupAbi"], data["upstreamRevision"],
            data["hostSha256"], executable.name.casefold(), data["scope"]) != (
            1, BUILD, 1, revision, fingerprint, binary + ".exe", "local-native-evaluation"
        ):
            return None
        pair = data["componentSha256"]
        if set(pair) != set(COMPONENTS) or not all(re.fullmatch("[a-f0-9]{64}", s) for s in pair.values()):
            return None
        if any(pair[k] != COMPONENTS[k] for k in pair if k.startswith("profiles/")):
            return None
        return data
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return None
