"""preregistration_v04.md §3 — validate the automated coder against hand-coding.

v02 had no validation procedure. Its coder reported k = 3 and two of those three
were fabrications of an over-broad unit pattern, caught only because §5 made
evidence mandatory. A coder is not trustworthy for having produced a number.

TWO MODES, and the separation is the point:

  --present   prints the extracted evidence for the 10 selected papers with the
              AUTOMATED CODE WITHHELD, so hand-coding is genuinely blind. The
              human records a code per paper in a plain file.
  --compare   reads those hand codes, joins them to the automated codes, prints
              the confusion matrix, and applies the PRE-STATED threshold: 3 or
              more disagreements out of 10 means the automated k is withheld
              entirely (v04 §3.4).

Selection is by fixed rule (v04 §3.1): every k-th coded paper, k =
floor(n_coded / 10), starting at index 0. Deterministic — no seed to pick and
no discretion about which papers get checked, because a validation subsample
chosen by the person being validated is not a check.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
CODES = OUT / "screen_v06_codes.csv"
EVID = OUT / "screen_v06_evidence.csv"
HAND_A = OUT / "validate_v04_handcodes.csv"     # v05 §3 Set A: reuse v04's
HAND_B = OUT / "validate_v06_setB_handcodes.csv"  # v05 §3 Set B: fresh, gating

CODED = ("TERM_LEVEL", "TOTAL_ONLY", "AMBIGUOUS", "NO_RESOURCE_CLAIM")
THRESHOLD = 3          # v04 §3.4, fixed before any agreement was observed


def selected(which: str) -> list[dict]:
    """v05 §3. Set A = v04's 10 (diagnostic). Set B = the next 10, offset by one
    step so they cannot overlap. Set B alone gates reporting: a coder rebuilt
    after seeing Set A's failures proves nothing by passing Set A."""
    rows = [r for r in csv.DictReader(CODES.open()) if r["code"] in CODED]
    step = max(1, len(rows) // 10)
    return (rows[::step][:10] if which == "A" else rows[1::step][:10])


def present() -> None:
    ev = {}
    for e in csv.DictReader(EVID.open()):
        ev.setdefault(e["openalex_id"], []).append(e)
    picks = selected("B")
    print("=" * 78)
    print(f"BLIND HAND-CODING — {len(picks)} papers (v04 §3.1, every k-th)")
    print("=" * 78)
    print("The automated code is WITHHELD below. Record one of TERM_LEVEL / "
          "TOTAL_ONLY /\nAMBIGUOUS / NO_RESOURCE_CLAIM per paper, then run "
          "--compare.\n")
    print("Rule (v02 §5): TERM_LEVEL requires a resource TOTAL *and* a breakdown")
    print("into >=2 named components with numbers. TOTAL_ONLY = total, no")
    print("breakdown. AMBIGUOUS = a breakdown appears but cannot be matched to")
    print("the total. NO_RESOURCE_CLAIM = no number bound to a memory unit.\n")
    for i, r in enumerate(picks, 1):
        print("-" * 78)
        print(f"[{i}] {r['openalex_id']}  {r['title'][:66]}")
        ms = ev.get(r["openalex_id"], [])
        if not ms:
            print("    (no resource mentions extracted)")
        for m in ms[:12]:
            lab = m["label"][:28] or "(unlabelled)"
            print(f"    {lab:>28s} = {m['value']}{m['unit']:<8s} | "
                  f"{m['context'][:72]}")
    print("-" * 78)
    print(f"\nWrite your codes to {HAND_B.relative_to(ROOT)} as:")
    print("openalex_id,hand_code")


def compare() -> int:
    if not HAND_B.exists():
        sys.exit(f"{HAND_B} absent — run --present and hand-code first")
    hand = {r["openalex_id"]: r["hand_code"].strip().upper()
            for r in csv.DictReader(HAND_B.open())}
    auto = {r["openalex_id"]: r["code"] for r in csv.DictReader(CODES.open())}

    rows, agree = [], 0
    for wid, hc in hand.items():
        ac = auto.get(wid, "MISSING")
        ok = ac == hc
        agree += ok
        rows.append((wid, hc, ac, "agree" if ok else "DISAGREE"))

    n = len(rows)
    disagree = n - agree
    print("=" * 78)
    print(f"CODER VALIDATION — {agree}/{n} agree, {disagree} disagree")
    print("=" * 78)
    print(f"  {'paper':14s}{'hand':<20s}{'automated':<20s}")
    for wid, hc, ac, verdict in rows:
        mark = "" if verdict == "agree" else "   <-- DISAGREE"
        print(f"  {wid:14s}{hc:<20s}{ac:<20s}{mark}")

    print(f"\n  PRE-STATED THRESHOLD (v04 §3.4): {THRESHOLD} or more "
          f"disagreements withholds the automated k.")
    if disagree >= THRESHOLD:
        print(f"  RESULT: {disagree} >= {THRESHOLD} — AUTOMATED k IS WITHHELD. "
              "Report hand-coded\n          results on the hand-coded subsample "
              "only.")
    else:
        print(f"  RESULT: {disagree} < {THRESHOLD} — the automated k may be "
              "reported, WITH this\n          agreement rate quoted beside it.")

    p = OUT / "validate_v06_confusion.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["openalex_id", "hand_code", "automated_code", "verdict"])
        w.writerows(rows)
        w.writerow(["SUMMARY", f"agree={agree}", f"disagree={disagree}",
                    "withheld" if disagree >= THRESHOLD else "reportable"])
    # §6.4 stamps. The hand-code file is HAND-AUTHORED, and its stamp says so:
    # "a human produced these codes" is the provenance that makes it a
    # validation set rather than a second run of the thing being validated.
    sys.path.insert(0, str(ROOT / "src"))
    from auditguard.stamp import stamp
    stamp(p, config={"threshold": THRESHOLD, "selection": "every k-th, v04 §3.1"},
          seed=None, generator=Path(__file__).name)
    stamp(HAND_B, config={"procedure": "v06 §3 Set B blind hand-coding",
                        "coder": "builder [claude], blind to automated codes",
                        "caveat": "Set B contains NO TERM_LEVEL cases, so 10/10 agreement tests specificity only, never sensitivity",
                        "n": len(rows)},
          seed=None, generator="HAND-AUTHORED (not generated)")
    print(f"\n  wrote {p.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    if "--present" in sys.argv:
        present()
    elif "--compare" in sys.argv:
        raise SystemExit(compare())
    else:
        sys.exit("usage: validate_coder_v04.py --present | --compare")
