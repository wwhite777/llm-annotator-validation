"""§6.4 — every result file is stamped with commit, config hash, and seed.

An artifact without a stamp cannot answer the only question that matters when
its number is disputed: *which code, on which configuration, produced this?*
This project has already lost that argument twice -- 512.8 has no source, and
E9's frozen CSVs stayed green while the code that made them had a SyntaxError,
because nothing tied the artifact to a revision.

ON SELF-REFERENCE. A manifest recording its own commit is impossible: the file
is inside the object it describes, so writing the hash changes the hash. That
defect was removed from build_manifest.py on 2026-08-05. A *result* recording
the commit it was GENERATED AT is the opposite case -- ordinary provenance,
knowable at run time. It going stale after the next commit is the signal, not a
bug: a stale stamp says the artifact predates the current code and should be
regenerated before anyone quotes it.

`dirty` is recorded, and is not a failure. Generating a result from an
uncommitted tree is normal during development; silently forgetting that you did
is what is not.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any


def _git(root: Path, *args: str) -> str | None:
    """Git output, or None. Never a sentinel string.

    Returning "<unavailable>" here would be the exact defect found on
    2026-08-05, where a truthy error sentinel was hashed as if it were data.
    A missing value must be missing.
    """
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True,
                           text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def config_sha256(config: Any) -> str:
    """Stable digest of a configuration. Key order must not change the hash."""
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, default=str).encode()
    ).hexdigest()


def stamp(path: Path, *, config: Any, seed: int | None,
          generator: str) -> Path:
    """Write `<path-without-suffix>.stamp.json` beside a result artifact.

    Returns the stamp path. `seed` may be None only for a computation with no
    stochastic component, and None is recorded explicitly rather than omitted
    -- an absent key and a deliberate absence must not look identical.
    """
    path = Path(path)
    root = Path(__file__).resolve().parents[2]
    commit = _git(root, "rev-parse", "HEAD")
    status = _git(root, "status", "--porcelain")

    payload = {
        "artifact": path.name,
        "git_commit": commit,
        "dirty": None if status is None else bool(status),
        "config_sha256": config_sha256(config),
        "config": config,
        "seed": seed,
        "generator": generator,
    }
    out = path.with_suffix(".stamp.json")
    out.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return out
