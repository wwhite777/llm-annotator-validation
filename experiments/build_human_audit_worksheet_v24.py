"""A blind worksheet for independent HUMAN verification of the decisive labels.

Both external reviews converged on this as the highest-value remaining work,
and it is the one thing the builder cannot do. Every label in this study came
from sessions of one model; another agent checking them would be the correlated
error §5.2 already documents, not a check on it. It needs a human.

The worksheet is BLIND: it carries the paper, where to get it, and the hash of
the file that was coded, and it does NOT carry any model label, flag, quotation
or agreement status. Those live in results/human_audit_v24_KEY.csv, which the
verifier must not open until their own codes are recorded.

Selection follows the reviewer's minimum-credible set, and every stratum is
named so nobody has to reverse-engineer why a paper is here:

  positive_union     every paper either session called TERM_LEVEL   -- the headline
  disagreement       the two sessions differed                      -- the hard cases
  retest_flip        a code changed between the two runs            -- instability
  cross_run_conflict agreed positive in one frozen run, agreed      -- the two the
                     negative in another                               paper excludes
  known_item         the seven verified positives                   -- the reference set
  stable_negative    randomly drawn from papers both sessions        -- the control:
                     agreed were negative and nothing contradicts       are the easy
                                                                        calls easy?

The stable negatives are drawn with a FIXED SEED recorded in the stamp, so the
draw is reproducible and cannot be quietly re-rolled if the result is
inconvenient.

Out: results/human_audit_v24_worksheet.csv   (blind -- give this to the verifier)
     results/human_audit_v24_KEY.csv         (labels -- do not open until done)
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

OUT = ROOT / "results"
POSITIVE = "TERM_LEVEL"
SEED = 20260828
N_STABLE_NEGATIVES = 12

# The reference set and negative controls are keyed by short name, the main
# study by OpenAlex id. Without this map seven rows reached the verifier with
# no title, no link and no hash -- i.e. asking someone to re-check a paper we
# had not told them how to find.
NAME_TO_ID = {
    "ZeRO": "W3129831491", "ZeRO-Offload": "W3121562065",
    "ActRecompute": "W4280611847", "Sublinear": "W2338908902",
    "TinyTL": "W3098071563", "MicroNets": "W3094136258",
    "GaLore": "W4392575839", "MCUNet": "W3044604993",
}


def main() -> int:
    vectors = list(csv.DictReader((OUT / "v18_coder_vectors.csv").open()))
    meta = {r["openalex_id"]: r
            for r in csv.DictReader((OUT / "screen_v11_codes.csv").open())}
    retest = {r["id"]: r["code"]
              for r in csv.DictReader((OUT / "evidence_v21_test_retest.csv").open())}
    spec_rows = list(csv.DictReader((OUT / "specificity_v23_rows.csv").open()))
    refset = list(csv.DictReader((OUT / "evidence_v18_reference_set.csv").open()))

    strata: dict[str, set[str]] = {}
    strata["positive_union"] = {r["openalex_id"] for r in vectors
                                if POSITIVE in (r["coderA"], r["coderB"])}
    strata["disagreement"] = {r["openalex_id"] for r in vectors
                              if r["coderA"] != r["coderB"]}
    strata["retest_flip"] = {r["openalex_id"] for r in vectors
                             if r["openalex_id"] in retest
                             and retest[r["openalex_id"]] != r["coderA"]}
    strata["cross_run_conflict"] = {r["paper"] for r in spec_rows
                                    if r["state"] == "CONTRADICTED"}
    strata["known_item"] = {r["paper"] for r in refset
                            if r["A"] == POSITIVE and r["B"] == POSITIVE}

    claimed = set().union(*strata.values())
    stable = sorted({r["openalex_id"] for r in vectors
                     if r["coderA"] == r["coderB"] != POSITIVE
                     and r["openalex_id"] not in claimed})
    rng = random.Random(SEED)
    strata["stable_negative"] = set(rng.sample(stable, min(N_STABLE_NEGATIVES,
                                                           len(stable))))

    # one row per paper; a paper in several strata keeps them all, so the
    # verifier can see why it was selected without seeing what was decided
    rows, key = [], []
    for pid in sorted(set().union(*strata.values())):
        why = ",".join(sorted(s for s, ids in strata.items() if pid in ids))
        m = meta.get(pid) or meta.get(NAME_TO_ID.get(pid, ""), {})
        rows.append({
            "openalex_id": NAME_TO_ID.get(pid, pid),
            "study_label": pid, "selected_because": why,
            "title": (m.get("title") or "")[:120],
            "doi": m.get("doi", ""),
            # Reference-set papers were fetched in a different run and are not
            # in screen_v11_codes.csv, so they have no stored URL or hash. Give
            # a locator that always resolves rather than an empty cell, and say
            # the hash is absent instead of leaving the verifier to guess.
            "url": m.get("pdf_url") or f"https://openalex.org/{NAME_TO_ID.get(pid, pid)}",
            "pdf_sha256_as_coded": (m.get("pdf_sha256")
                                    or "NOT RECORDED (reference-set corpus)"),
            "T1_stated_total_Y_N": "", "T2_two_named_components_Y_N": "",
            "T3_components_sum_within_5pct_Y_N": "", "T4_one_artifact_Y_N": "",
            "your_code": "", "supporting_quote": "", "your_arithmetic": "",
            "notes": "",
        })
        v = next(r for r in vectors if r["openalex_id"] == pid) \
            if any(r["openalex_id"] == pid for r in vectors) else {}
        key.append({"openalex_id": pid, "selected_because": why,
                    "sessionA": v.get("coderA", "(not in main study)"),
                    "sessionB": v.get("coderB", "(not in main study)"),
                    "retest": retest.get(pid, "")})

    w = OUT / "human_audit_v24_worksheet.csv"
    with w.open("w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
        wr.writeheader(); wr.writerows(rows)
    stamp(w, config={"seed": SEED, "strata": {k: len(v) for k, v in strata.items()},
                     "blind": "carries no model label, flag or quotation"},
          seed=SEED, generator=Path(__file__).name)

    k = OUT / "human_audit_v24_KEY.csv"
    with k.open("w", newline="") as fh:
        wr = csv.DictWriter(fh, fieldnames=list(key[0]))
        wr.writeheader(); wr.writerows(key)
    stamp(k, config={"warning": "DO NOT OPEN until the worksheet is filled in"},
          seed=SEED, generator=Path(__file__).name)

    print(f"  {len(rows)} papers selected for human verification\n")
    for s, ids in sorted(strata.items()):
        print(f"    {s:20s} {len(ids):3d}")
    print(f"\n  blind worksheet : {w.relative_to(ROOT)}")
    print(f"  key (SEALED)    : {k.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
