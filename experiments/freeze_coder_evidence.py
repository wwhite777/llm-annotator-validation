"""Freeze the raw coder evidence, and check it against what we already froze.

Routine audit M-01 / backlog R-M01: the coder VECTORS were frozen and every
statistic recomputes from them, but nothing in the repository recorded what the
coders actually read or wrote. "Two blind coders, full text, neither an author"
was attested by the author's description of a procedure, not by an artifact --
which is the weakest link in the measurement and the easiest thing for a referee
to press on.

The raw run records survived in the harness's task directory and are now copied
into evidence/workflow_runs/. This script reads THOSE files, not the session, so
the extraction is reproducible from the repository.

It does two things, and the second matters more than the first:

  1. extracts per-paper evidence (codes, condition flags, the quotation the
     coder gave, and its arithmetic) into results/evidence_*.csv;
  2. RECONCILES the run records against results/v18_coder_vectors.csv and fails
     loudly on any disagreement. A frozen "evidence" file that does not match the
     data the paper reports would be worse than no evidence file at all: it would
     look like corroboration while being a second, conflicting source.

What (2) found on its first run is recorded in the manuscript, not here.

Out: results/evidence_v18_main_study.csv
     results/evidence_v18_reference_set.csv
     results/evidence_f016_negatives.csv
     results/evidence_v21_test_retest.csv
     results/evidence_reconciliation.csv
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from auditguard.stamp import stamp  # noqa: E402

RUNS = ROOT / "evidence" / "workflow_runs"
OUT = ROOT / "results"

MAIN = "v18_main_study_20260813.json"
REFSET = "v18_reference_set_20260813.json"
NEG_RERUN = "f016_negatives_rerun_20260815.json"
RETEST = "v21_test_retest_20260815.json"
NEG_INIT = "v16_negatives_initial_20260813.json"


def load(name: str) -> dict:
    return json.loads((RUNS / name).read_text())


def sha(name: str) -> str:
    return hashlib.sha256((RUNS / name).read_bytes()).hexdigest()


def write(path: Path, rows: list[dict], config: dict) -> None:
    fields: list[str] = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    with path.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})
    stamp(path, config=config, seed=None, generator=Path(__file__).name)
    print(f"  wrote {path.relative_to(ROOT)}  ({len(rows)} rows)")


def main() -> int:
    # ---- 0. WHICH script produced this run ---------------------------------
    # Two workflow scripts named t3-v18-main-study exist. Picking the right one
    # by eye is exactly the kind of step this project has learned not to trust,
    # so it is decided by a property of the output: the abandoned draft read its
    # inputs with require('fs') -- unavailable in that runtime -- and returned
    # usable_A/usable_B but no all_codes. The executed one returns all_codes and
    # neither usable_A nor usable_B. The run record settles it.
    d = load(MAIN)
    res = d["result"]
    executed = ROOT / "evidence" / "protocols" / "v18_main_study.executed.js"
    abandoned = ROOT / "evidence" / "protocols" / "v18_main_study.ABANDONED_require_fs.js"
    if "all_codes" not in res or "usable_A" in res:
        print("FAIL -- the run record does not match the script recorded as "
              f"executed ({executed.name}). Do not treat either as evidence.")
        return 1
    if "require(" in executed.read_text():
        print(f"FAIL -- {executed.name} uses a filesystem call that runtime "
              "does not provide, so it cannot be the script that ran.")
        return 1
    assert abandoned.exists(), "the abandoned draft is kept as part of the record"
    ev = {e["id"]: e for e in res["positive_evidence"]}
    dis = {e["id"]: e for e in res["disagreements"]}

    main_rows = []
    for row in res["all_codes"]:
        i = row["id"]
        e, x = ev.get(i, {}), dis.get(i, {})
        main_rows.append({
            "openalex_id": i,
            "coderA": row["A"],
            "coderB": row["B"],
            "coderA_flags": e.get("Aflags", "") or x.get("Aflags", ""),
            "coderB_flags": e.get("Bflags", "") or x.get("Bflags", ""),
            "total_quote": e.get("quote", ""),
            "components": e.get("components", ""),
            "sum_check": e.get("sum", ""),
            # Be explicit about coverage. Quotations were captured for the
            # positives and flags for the disagreements; the agreed negatives
            # carry a code and nothing else. Claiming per-paper evidence for
            # all 59 would be the same overclaim this paper is about.
            "evidence_captured": ("quote+components+sum" if i in ev
                                  else "flags only" if i in dis
                                  else "code only"),
        })

    # ---- 2. reconciliation against the HAND-COPIED vectors -----------------
    # Not against results/v18_coder_vectors.csv: this script now WRITES that
    # file (step 6), so comparing to it would be comparing the output to
    # itself -- a check that cannot fail, which is the kind this project keeps
    # finding in its own machinery. Removal-first made the mistake visible
    # immediately by deleting the file before the run, and the script died
    # rather than silently reconciling nothing.
    #
    # The comparison that means something is against the superseded hand-copied
    # transcription, kept frozen for exactly this purpose. It is what the paper
    # reported for two weeks, and the discrepancy between it and the run record
    # is the finding in §5.3.
    frozen = {r["openalex_id"]: r for r in csv.DictReader(
        (OUT / "v18_coder_vectors_handcopied_superseded.csv").open())}
    recon, mismatches, recoverable = [], 0, 0
    for r in main_rows:
        i = r["openalex_id"]
        f = frozen.get(i)
        if f is None:
            state, mismatches = "ABSENT_FROM_FROZEN", mismatches + 1
        elif "UNVERIFIED" in (f["coderA"], f["coderB"]):
            # The run record HAS these codes. They were never lost.
            state, recoverable = "RECOVERABLE", recoverable + 1
        elif (f["coderA"], f["coderB"]) == (r["coderA"], r["coderB"]):
            state = "MATCH"
        else:
            state, mismatches = "MISMATCH", mismatches + 1
        recon.append({"openalex_id": i, "frozen_A": (f or {}).get("coderA", ""),
                      "frozen_B": (f or {}).get("coderB", ""),
                      "run_record_A": r["coderA"], "run_record_B": r["coderB"],
                      "state": state})

    n_match = sum(1 for r in recon if r["state"] == "MATCH")
    print(f"\n  reconciliation: {n_match} match · {recoverable} recoverable · "
          f"{mismatches} MISMATCH")
    if mismatches:
        print("  FAIL -- the run record and the frozen vectors disagree. Do not "
              "publish either until this is resolved.")
        for r in recon:
            if r["state"] == "MISMATCH":
                print(f"     {r['openalex_id']}: frozen "
                      f"({r['frozen_A']},{r['frozen_B']}) vs run record "
                      f"({r['run_record_A']},{r['run_record_B']})")
        return 1

    OUT.mkdir(exist_ok=True)
    write(OUT / "evidence_v18_main_study.csv", main_rows,
          {"source": MAIN, "source_sha256": sha(MAIN),
           "agents": d.get("agentCount"),
           "note": "59 papers x 2 blind coders, full text; author coded nothing"})

    # ---- 3. the reference set ---------------------------------------------
    d2 = load(REFSET)
    write(OUT / "evidence_v18_reference_set.csv", d2["result"]["rows"],
          {"source": REFSET, "source_sha256": sha(REFSET),
           "agents": d2.get("agentCount"),
           "note": "16 candidates re-derived by two blind coders (§5.1)"})

    # ---- 4. the negatives, both runs --------------------------------------
    d3 = load(NEG_RERUN)
    write(OUT / "evidence_f016_negatives.csv", d3["result"]["rows"],
          {"source": NEG_RERUN, "source_sha256": sha(NEG_RERUN),
           "agents": d3.get("agentCount"),
           "note": "8 verified negatives re-run through both main-study coders"})

    d5 = load(NEG_INIT)
    init = d5["result"]["codes"] if isinstance(d5["result"], dict) else d5["result"]
    write(OUT / "evidence_v16_negatives_initial.csv", init,
          {"source": NEG_INIT, "source_sha256": sha(NEG_INIT),
           "agents": d5.get("agentCount"), "note": "first negatives pass"})

    # ---- 5. test-retest ----------------------------------------------------
    d4 = load(RETEST)
    write(OUT / "evidence_v21_test_retest.csv", d4["result"]["codes"],
          {"source": RETEST, "source_sha256": sha(RETEST),
           "agents": d4.get("agentCount"),
           "note": "coder-A role re-run over its own 56 papers, fresh sessions"})

    write(OUT / "evidence_reconciliation.csv", recon,
          {"compares": ["v18_coder_vectors.csv", MAIN],
           "match": n_match, "recoverable": recoverable, "mismatch": mismatches})

    # ---- 5b. the CONDITIONS each code was produced under (R-M01) ----------
    # The vectors say what each coder returned. This says how. Every agent in
    # the run carries its own id, model, state, tool-call count and the prompt
    # it was given, so the claim "two independent blind coders read full text"
    # stops being a description of a procedure and becomes a property of a
    # record that can be checked.
    # The FULL prompt, reconstructed from the frozen protocol rather than
    # hashed from the 401-character promptPreview the record stores. The
    # protocol dispatches `agent(RULE + "/tmp/study_<id>.txt")`, so the exact
    # bytes each agent received are recoverable; the preview is then checked to
    # be a prefix of that reconstruction, which is what ties the record to the
    # protocol. Hashing the preview instead compared the first 401 characters
    # of a 1962-character instruction and called it a prompt digest.
    prot_text = (ROOT / "evidence" / "protocols" /
                 "v18_main_study.executed.js").read_text()
    rule = prot_text.split("const RULE = `", 1)[1].split("`", 1)[0]

    def full_prompt(pid: str) -> str:
        return rule + f"/tmp/study_{pid}.txt"

    cond, ids_by_paper, prompt_by_paper = [], {}, {}
    preview_mismatch = 0
    for a in (x for x in d["workflowProgress"] if x.get("type") == "workflow_agent"):
        role, pid = a["label"].split(":", 1)
        ids_by_paper.setdefault(pid, {})[role] = a["agentId"]
        fp = full_prompt(pid)
        digest = hashlib.sha256(fp.encode()).hexdigest()
        prompt_by_paper.setdefault(pid, {})[role] = digest
        preview = a.get("promptPreview", "")
        # the ellipsis marks truncation; strip it before prefix-testing
        core = preview.rstrip("…").rstrip()
        ok_prefix = bool(core) and fp.startswith(core)
        preview_mismatch += (not ok_prefix)
        cond.append({
            "openalex_id": pid, "coder": role, "agent_id": a["agentId"],
            "model": a.get("model", ""), "state": a.get("state", ""),
            "attempt": a.get("attempt", ""), "tool_calls": a.get("toolCalls", 0),
            "tokens": a.get("tokens", 0), "duration_ms": a.get("durationMs", 0),
            "last_tool": a.get("lastToolName", ""),
            "full_prompt_sha256": digest[:16],
            "preview_is_prefix_of_full_prompt": int(ok_prefix),
        })
    write(OUT / "evidence_coding_conditions.csv", cond,
          {"source": MAIN, "source_sha256": sha(MAIN),
           "note": "per-agent conditions for every code in the main study"})

    # The structural facts, computed rather than asserted.
    two_distinct = sum(1 for v in ids_by_paper.values()
                       if len(v) == 2 and len(set(v.values())) == 2)
    # DIRECT per-paper comparison of the two coders' prompts. The previous
    # check was len({(role, digest), ...}) // 2, which returns 1 for
    # {(A, X), (B, Y)} -- two DIFFERENT prompts -- and so could not fail in the
    # way it was written to detect. Compare the pair, per paper.
    identical_pair = sum(1 for v in prompt_by_paper.values()
                         if len(v) == 2 and len(set(v.values())) == 1)
    unequal_pair = sum(1 for v in prompt_by_paper.values()
                       if len(v) == 2 and len(set(v.values())) != 1)
    # What the record CANNOT establish, recorded as a zero rather than omitted.
    # The agent entries carry a tool-call COUNT and lastToolName (always
    # StructuredOutput, the call that returns the answer). There is no per-call
    # log, so no Read event exists to point at. `tool_calls >= 1` was being
    # treated as proof the paper was opened; it is not. What follows from the
    # count is weaker and is stated as such: every agent made at least one call
    # BESIDES the one that returned its answer, and the only other tool the
    # rule permits is Read.
    only_answer_call = sum(1 for c in cond if int(c["tool_calls"]) <= 1)
    checks = [
        ("agents_in_run", len(cond)),
        ("distinct_agent_ids", len({c["agent_id"] for c in cond})),
        ("papers_coded_twice_by_DIFFERENT_agents", two_distinct),
        ("papers_where_one_agent_did_both", sum(
            1 for v in ids_by_paper.values()
            if len(v) == 2 and len(set(v.values())) == 1)),
        ("agents_that_did_not_complete",
         sum(1 for c in cond if c["state"] != "done")),
        ("papers_where_both_coders_got_an_IDENTICAL_full_prompt", identical_pair),
        ("papers_where_the_two_prompts_DIFFERED", unequal_pair),
        ("agent_previews_matching_the_frozen_protocol",
         len(cond) - preview_mismatch),
        ("agent_previews_NOT_matching_the_protocol", preview_mismatch),
        ("agents_whose_only_call_was_the_answer_call", only_answer_call),
        ("min_tool_calls", min(int(c["tool_calls"]) for c in cond)),
        ("per_tool_event_log_available", 0),
        ("distinct_models", len({c["model"] for c in cond})),
        ("rule_mentions_other_coder",
         int(any(w in rule.lower() for w in
                 ("codera", "coderb", "other coder", "previous code",
                  "prior code", "the other rater")))),
        ("rule_instructs_full_text_only",
         int("full text" in rule.lower() and "only the read tool" in rule.lower())),
        ("rule_forbids_external_lookup",
         int("do not search the web" in rule.lower())),
        ("rule_chars", len(rule)),
    ]
    p = OUT / "coding_conditions_v22.csv"
    with p.open("w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["quantity", "value"]); w.writerows(checks)
    stamp(p, config={"protocol": "evidence/protocols/v18_main_study.executed.js",
                     "protocol_sha256": hashlib.sha256(prot_text.encode()).hexdigest(),
                     "note": "structural conditions, computed from the run record; "
                             "prompts reconstructed in full from the protocol"},
          seed=None, generator=Path(__file__).name)
    print(f"  wrote {p.relative_to(ROOT)}")
    for q, v in checks:
        print(f"      {q:44s} {v}")

    # ---- 6. the coder vectors, now DERIVED from the run record ------------
    # These were hand-transcribed from a truncated screenful of workflow output,
    # and three rows that could not be read off that screen were filled in by
    # inference, then -- once that was caught -- marked UNVERIFIED and dropped
    # from every statistic as unrecoverable. They were never unrecoverable. The
    # run record was on disk the whole time and holds all three.
    #
    # So the vectors stop being a hand-copied summary of an artifact and become
    # an extraction FROM that artifact. The human judgement is the run record;
    # transcribing it is mechanical, and mechanical steps should be executed
    # rather than performed by eye.
    vec = [{"openalex_id": r["openalex_id"], "coderA": r["coderA"],
            "coderB": r["coderB"]} for r in main_rows]
    write(OUT / "v18_coder_vectors.csv", vec,
          {"source": MAIN, "source_sha256": sha(MAIN),
           "note": "extracted from the run record; supersedes the hand-copied "
                   "version in which 3 of 59 pairs were marked UNVERIFIED"})

    print(f"\n  {n_match} of {len(recon)} frozen coder pairs are confirmed "
          "byte-identical to the run record.")
    if recoverable:
        print(f"  {recoverable} pair(s) marked UNVERIFIED in the frozen file are "
              "PRESENT in the run record and were never lost.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
