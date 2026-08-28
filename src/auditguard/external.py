"""§7 / audit-v01 T3-F005 — external inputs are pinned and checked before use.

A3, A4 and the T3-A screen read absolute `/home/wjeong/...` paths belonging to
other projects. Nothing detected those files changing, so a result could silently
stop matching the data it was derived from, and a clean clone elsewhere could not
tell whether it had the same inputs at all.

These files cannot be redistributed -- they are unpublished manuscripts owned by
other projects -- so the honest substitute for shipping them is to pin their
content hash and REFUSE TO RUN when it moves. A pin recorded in a JSON file that
nothing reads is documentation; this module is what makes it a check.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "EXTERNAL_INPUTS.json"


class ExternalInputChanged(RuntimeError):
    """Raised before generation, never after."""


def pinned_path(name: str) -> Path:
    """Resolve a registered external input, verifying its hash first.

    Fails closed on every branch: an unregistered name, a missing file, or a
    content mismatch all raise. Returning the path anyway "because it exists"
    would reproduce the defect this exists to prevent.
    """
    if not REGISTRY.exists():
        raise ExternalInputChanged(f"{REGISTRY.name} is absent; external inputs "
                                   "cannot be verified")
    reg = json.loads(REGISTRY.read_text())["inputs"]
    if name not in reg:
        raise ExternalInputChanged(
            f"external input {name!r} is not registered in {REGISTRY.name}. "
            "Register it with its hash before reading it.")
    entry = reg[name]
    p = Path(entry["path"])
    if not p.exists():
        raise ExternalInputChanged(
            f"{name}: pinned input is missing at {p}. The experiment cannot be "
            "reproduced from this machine; do not publish results derived from "
            "it without restoring or re-pinning the input.")
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    if got != entry["sha256"]:
        raise ExternalInputChanged(
            f"{name}: CONTENT CHANGED. pinned {entry['sha256'][:12]}, file is "
            f"now {got[:12]} ({p}). Every result derived from this input is "
            "stale. Re-pin deliberately and regenerate; do not silently accept.")
    return p
