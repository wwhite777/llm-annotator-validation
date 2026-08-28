"""preregistration_v08.md §4 — the leave-one-out reachability gate.

Seeding retrieval from the known positives and then checking that the positives
are found tests that a set contains itself. This instead asks, for each positive
P, whether P is reachable from the OTHER three seeds — which is the premise the
frame actually rests on: that papers doing component-level memory accounting
cite one another's neighbourhood, whatever words they use.

PRE-STATED (v08 §4): at least 3 of 4 must be reachable. Below that the frame is
rejected and NO DRAW HAPPENS.

Out: results/loo_gate_v08.csv
"""
from __future__ import annotations

import csv
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402
from auditguard.net import get_json  # noqa: E402

OUT = ROOT / "results"
UA = "T3-audited-guarantees/loo_gate (mailto:hkbigdream@gmail.com)"
THRESHOLD = 3          # v08 §4, fixed before the gate was run

SEEDS = {
    "ZeRO": "W3129831491",
    "DNNMem": "W3035078899",
    "Sohoni": "W2941620283",
    "MCUNet": "W3044604993",
}


def get(url: str) -> dict:
    """Fetch, or raise. Routine audit 2026-08-27, F5.

    This returned None on any failure and the caller read None as an
    observation, so a rate limit was recorded as "not found". The policy lives
    in src/auditguard.net; a private copy here is how the same defect survived
    in six scripts after being fixed in one.
    """
    return get_json(url, ua=UA)


def cited_by(wid: str) -> set[str]:
    """Every work citing wid, paged out."""
    out, cursor = set(), "*"
    while cursor:
        d = get("https://api.openalex.org/works?per-page=200&select=id"
                f"&cursor={urllib.parse.quote(cursor)}&filter=cites:{wid}")
        if not d or not d.get("results"):
            break
        out |= {r["id"].rsplit("/", 1)[-1] for r in d["results"]}
        cursor = (d.get("meta") or {}).get("next_cursor")
    return out


def references(wid: str) -> set[str]:
    d = get(f"https://api.openalex.org/works/{wid}?select=referenced_works")
    return {w.rsplit("/", 1)[-1] for w in (d or {}).get("referenced_works", [])}


def main() -> None:
    print("=" * 78)
    print("LEAVE-ONE-OUT REACHABILITY GATE — v08 §4")
    print("=" * 78)
    print("  For each positive: is it reachable from the OTHER three seeds?")
    print("  A paper is reachable if it CITES a seed or is CITED BY a seed.\n")

    citers = {n: cited_by(w) for n, w in SEEDS.items()}
    refs = {n: references(w) for n, w in SEEDS.items()}
    for n in SEEDS:
        print(f"    {n:8s} cited by {len(citers[n]):4d} works · references "
              f"{len(refs[n]):3d}")
    print()

    rows, reachable = [], 0
    for held, hid in SEEDS.items():
        others = [n for n in SEEDS if n != held]
        # held is reachable if it cites one of the others (so it appears in
        # that other's citer set), or one of the others cites it
        via_citing = [o for o in others if hid in citers[o]]
        via_cited = [o for o in others if SEEDS[o] in refs[held]]
        ok = bool(via_citing or via_cited)
        reachable += ok
        how = (f"cites {', '.join(via_cited)}" if via_cited else "") + \
              (" | " if via_cited and via_citing else "") + \
              (f"cited by {', '.join(via_citing)}" if via_citing else "")
        rows.append({"held_out": held, "openalex_id": hid,
                     "reachable": int(ok), "how": how or "NOT REACHABLE",
                     "seeds_used": " ".join(others)})
        print(f"  hold out {held:8s} -> {'REACHABLE' if ok else 'NOT REACHABLE':14s}"
              f" {how}")

    n = len(rows)
    print("\n" + "-" * 78)
    print(f"  REACHABLE: {reachable}/{n}   (gate needs >= {THRESHOLD})")
    passed = reachable >= THRESHOLD
    print(f"  GATE: {'PASS -- the draw may proceed' if passed else 'FAIL -- NO DRAW HAPPENS (v08 §4)'}")
    print("-" * 78)

    OUT.mkdir(exist_ok=True)
    p = OUT / "loo_gate_v08.csv"
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader(); w.writerows(rows)
        w.writerow({"held_out": "GATE", "openalex_id": "", "reachable": reachable,
                    "how": "pass" if passed else "fail",
                    "seeds_used": f"threshold {THRESHOLD} of {n}"})
    stamp(p, config={"seeds": SEEDS, "threshold": THRESHOLD,
                     "rule": "v08 §4 leave-one-out reachability"},
          seed=None, generator=Path(__file__).name)
    print(f"\n  wrote {p.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
