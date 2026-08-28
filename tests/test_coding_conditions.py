"""The coding conditions must be a property of the record, not a description.

Backlog R-M01 was the strongest open objection to this paper: the statistics
were recomputable but nothing established that two independent blind coders
read full text and that the author coded nothing. "Blind" was attested by the
author's account of a procedure, and a referee is entitled to ask how that
differs from one rater run twice with a different label.

It differs in ways the run record can be checked for, and these tests check
them. The blinding argument is structural: the prompt is a fixed rule plus a
file path, it names no other coder and carries no prior code, and the two roles
are dispatched concurrently with no data passed between them. There is no
channel through which one could see the other.
"""
from __future__ import annotations

import csv
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COND = ROOT / "results" / "coding_conditions_v22.csv"
ROWS = ROOT / "results" / "evidence_coding_conditions.csv"
PROTO = ROOT / "evidence" / "protocols" / "v18_main_study.executed.js"


def c(key: str) -> int:
    for r in csv.DictReader(COND.open()):
        if r["quantity"] == key:
            return int(r["value"])
    raise KeyError(key)


def test_each_paper_was_coded_by_two_different_agents():
    """The objection this exists to answer: one rater run twice."""
    assert c("papers_where_one_agent_did_both") == 0
    assert c("papers_coded_twice_by_DIFFERENT_agents") == 59
    assert c("distinct_agent_ids") == c("agents_in_run") == 118


def test_no_coder_was_told_anything_about_the_other():
    """Blinding is the absence of a channel, and the channel would have to be
    the prompt -- it is the only thing an agent receives."""
    assert c("rule_mentions_other_coder") == 0
    rule = PROTO.read_text().split("const RULE = `", 1)[1].split("`", 1)[0]
    for forbidden in ("coderA", "coderB", "other coder", "previous code",
                      "prior code", "agreed", "disagree"):
        assert forbidden.lower() not in rule.lower(), \
            f"the coding rule leaks {forbidden!r}"


def test_both_coders_received_a_byte_identical_prompt_per_paper():
    """Two samples of one procedure, not two procedures.

    The first version of this check was
        len({(coder, prompt_hash), ...}) // 2 == 1
    which returns 1 for {(A, X), (B, Y)} -- two DIFFERENT prompts. It could not
    fail in the way it was written to detect. The comparison is now made per
    paper, between the two coders, on the FULL prompt reconstructed from the
    frozen protocol rather than on a 401-character preview.
    """
    assert c("papers_where_the_two_prompts_DIFFERED") == 0
    assert c("papers_where_both_coders_got_an_IDENTICAL_full_prompt") == 59


def test_the_records_match_the_frozen_protocol():
    """Every agent's stored prompt preview must be a prefix of the prompt the
    protocol says it was given. This is what ties the run record to the
    protocol; without it the protocol is just a file that happens to be in the
    repository."""
    assert c("agent_previews_NOT_matching_the_protocol") == 0
    assert c("agent_previews_matching_the_frozen_protocol") == c("agents_in_run")


def test_the_rule_requires_full_text_and_forbids_lookup():
    assert c("rule_instructs_full_text_only") == 1
    assert c("rule_forbids_external_lookup") == 1


def test_every_agent_completed_and_made_a_call_beyond_its_answer():
    """What the record supports, and no more.

    This test asserted that every agent "actually read something", from
    tool_calls >= 1. It does not follow: the records carry a COUNT and
    lastToolName, which is StructuredOutput for all 118 -- the call that
    returns the answer. There is no per-call log, so no Read event exists to
    point at, and one tool call is consistent with answering without opening
    anything.

    What does follow is weaker: every agent made at least one call BESIDES the
    answer call, and the only other tool the rule permits is Read. That is an
    inference from the count plus the instruction, not a logged read, and the
    manuscript now says so.
    """
    assert c("agents_that_did_not_complete") == 0
    assert c("agents_whose_only_call_was_the_answer_call") == 0
    assert c("min_tool_calls") >= 2
    rows = list(csv.DictReader(ROWS.open()))
    assert len(rows) == 118
    assert all(r["last_tool"] == "StructuredOutput" for r in rows)


def test_the_absence_of_a_tool_event_log_is_recorded_not_omitted():
    """A limit that is not written down is indistinguishable from one nobody
    looked for."""
    assert c("per_tool_event_log_available") == 0


def test_the_author_supplied_no_code():
    """Every code in the study carries an agent id. There is no row whose
    judgement came from anywhere else."""
    rows = list(csv.DictReader(ROWS.open()))
    assert all(r["agent_id"].strip() for r in rows)
    coded = {r["openalex_id"] for r in rows}
    vectors = {r["openalex_id"] for r in
               csv.DictReader((ROOT / "results" / "v18_coder_vectors.csv").open())}
    assert vectors == coded, "a coded paper has no agent behind it"


def test_the_shared_model_family_is_still_a_limitation():
    """This is NOT closed by any of the above, and the paper must keep saying
    so: both coders are the same model, so correlated error is possible and
    §5.2 shows it actually happened."""
    assert c("distinct_models") == 1


@pytest.mark.parametrize("phase", ["CoderA", "CoderB"])
def test_the_protocol_declares_both_roles(phase):
    assert phase in PROTO.read_text()
