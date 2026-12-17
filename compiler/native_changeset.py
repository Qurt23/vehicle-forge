# SPDX-License-Identifier: GPL-3.0-only
"""Use the locally built Vehicle Forge helper for the protected stock changeset."""
import hashlib
from pathlib import Path
import subprocess
import sys

from build_events import run_tool
from provider_inputs import materialize
from reference_data import changeset_from_bytes


def prepare_protected_changeset(title):
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    helper = root / "tools" / "vehicle-texture-dictionary.exe"
    if not helper.is_file():
        raise ValueError("Build the Vehicle Forge native helper with Start-Studio.ps1 -BuildEncoder.")
    try:
        result = run_tool(
            [str(helper), "--read-stock-changeset", str(title)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, timeout=30, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("The integrated reader timed out.") from exc
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()[:300]
        raise ValueError(detail or f"The local reader exited with status {result.returncode}.")
    data = changeset_from_bytes(result.stdout)
    return materialize(data, hashlib.sha256(data).hexdigest(), ".meta")
