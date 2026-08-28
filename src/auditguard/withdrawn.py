"""Precondition 4: withdrawn artifacts are rejected AUTOMATICALLY.

WHY A REGISTRY AND NOT A README
-------------------------------
A5's numbers were withdrawn in prose, then kept being published: the script
printed a warning and wrote the CSV anyway; a second experiment re-read that CSV
and marked the row `trusted: 1`; the manifest indexed both. Moving the files to
`results/withdrawn/` with a README was still a CONVENTION -- anything that did
not read the README kept consuming the data.

A withdrawal is only real when a consumer cannot silently succeed. So:

    load_result(path)   raises WithdrawnArtifact if the path is registered
    assert_not_withdrawn(path)  the same check for callers that read directly

The registry is data, not prose, and lives beside the artifacts it governs.
"""

from __future__ import annotations

import json
from pathlib import Path

__all__ = ["WithdrawnArtifact", "registry_path", "load_registry",
           "is_withdrawn", "assert_not_withdrawn", "load_result"]

# KNOWN LIMIT, stated rather than papered over: this gate binds callers that use
# load_result()/assert_not_withdrawn(). A direct open() still bypasses it. Full
# closure needs the manifest to stop indexing withdrawn paths as live artifacts
# and the regeneration graph to stop advertising their commands -- both done
# below in build_manifest, not here.

ROOT = Path(__file__).resolve().parents[2]


class WithdrawnArtifact(RuntimeError):
    """Raised when a consumer tries to read a retracted result."""


def registry_path() -> Path:
    return ROOT / "results" / "WITHDRAWN.json"


def load_registry() -> dict[str, str]:
    """FAIL CLOSED. A missing registry is an unknown state, not an empty one.

    Returning {} meant "nothing is withdrawn", so deleting the registry silently
    re-activated every retracted artifact.
    """
    p = registry_path()
    if not p.exists():
        raise WithdrawnArtifact(
            f"withdrawal registry missing at {p}. Refusing to treat an absent "
            "registry as 'nothing is withdrawn' -- that would silently "
            "re-activate every retracted artifact. Restore it or write {}.")
    return json.loads(p.read_text())


def _key(path: Path | str) -> str:
    p = Path(path)
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def is_withdrawn(path: Path | str) -> bool:
    key = _key(path)
    reg = load_registry()
    return key in reg or Path(key).name in {Path(k).name for k in reg}


def assert_not_withdrawn(path: Path | str) -> None:
    if is_withdrawn(path):
        reg = load_registry()
        key = _key(path)
        reason = reg.get(key) or next(
            (v for k, v in reg.items() if Path(k).name == Path(key).name), "")
        raise WithdrawnArtifact(
            f"{key} is WITHDRAWN and must not be consumed.\n  reason: {reason}\n"
            "  A withdrawn number may be inspected by a human reading the "
            "registry; it may not be loaded by code, because that is how it "
            "re-entered a second experiment and the manifest.")


def load_result(path: Path | str) -> str:
    """Read a result file, refusing withdrawn ones. Use this, not open()."""
    assert_not_withdrawn(path)
    return Path(path).read_text()
