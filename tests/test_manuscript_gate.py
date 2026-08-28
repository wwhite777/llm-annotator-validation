"""Adversarial fixtures for the manuscript number gate (routine audit F-04).

The gate is the only thing standing between a wrong number and the document we
submit, and its first version could be defeated two ways the audit demonstrated
by construction:

  1. a number was "traced" if it collided with any scalar in ANY manifested CSV,
     including artifacts the manifest itself lists as superseded. Values 73,
     267.22 and 468.44 exist only in retired files and were accepted;
  2. the withdrawal exemption fired on a whole PARAGRAPH window, so an invented
     999999 went unaudited merely because a neighbouring paragraph contained the
     word "withdrawn".

Both are absence-of-enforcement defects, which is the class this manuscript
argues is hardest to see: the gate reported PASS in exactly the cases it was
supposed to catch. These tests fail if either hole reopens.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import manuscript_audit as mg  # noqa: E402


# --- 1. superseded artifacts must not supply provenance ---------------------

def test_superseded_artifacts_are_excluded_from_the_value_pool(tmp_path, monkeypatch):
    live = tmp_path / "results" / "live.csv"
    dead = tmp_path / "results" / "dead.csv"
    live.parent.mkdir(parents=True)
    live.write_text("quantity,value\nkept,11.5\n")
    dead.write_text("quantity,value\nretired,267.22\n")
    (tmp_path / "MANIFEST.json").write_text(json.dumps({
        "artifacts": {"results/live.csv": {}, "results/dead.csv": {}},
        "superseded": ["results/dead.csv"],
    }))
    monkeypatch.setattr(mg, "ROOT", tmp_path)

    vals, n_live, n_dead = mg.artifact_values()
    assert 11.5 in vals, "a live artifact must supply provenance"
    assert 267.22 not in vals, "a superseded artifact must not supply provenance"
    assert (n_live, n_dead) == (1, 1)


def test_a_number_found_only_in_a_superseded_artifact_does_not_trace(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir(parents=True)
    (tmp_path / "results" / "dead.csv").write_text("quantity,value\nx,468.44\n")
    (tmp_path / "MANIFEST.json").write_text(json.dumps({
        "artifacts": {"results/dead.csv": {}}, "superseded": ["results/dead.csv"]}))
    monkeypatch.setattr(mg, "ROOT", tmp_path)

    vals, _, _ = mg.artifact_values()
    assert not mg.traces(468.44, 2, vals)


def test_raw_evidence_records_may_not_certify_a_number(tmp_path, monkeypatch):
    """evidence/ is what results are checked AGAINST, not a source that may
    certify them.

    Admitting it took the pool from 518 values to 1436 in one commit; the extra
    thousand were workflow telemetry -- token totals, tool-call counts,
    progress counters. A figure that "traces" to an agent's token count has not
    been traced. The gate kept printing PASS while checking a third as much,
    which is the failure mode this whole project is about.
    """
    (tmp_path / "results").mkdir(parents=True)
    (tmp_path / "evidence").mkdir(parents=True)
    (tmp_path / "results" / "r.csv").write_text("quantity,value\nreal,12.5\n")
    (tmp_path / "evidence" / "run.csv").write_text("quantity,value\ntokens,98765\n")
    (tmp_path / "MANIFEST.json").write_text(json.dumps({
        "artifacts": {"results/r.csv": {}, "evidence/run.csv": {}}}))
    monkeypatch.setattr(mg, "ROOT", tmp_path)

    vals, n_live, _ = mg.artifact_values()
    assert 12.5 in vals
    assert 98765.0 not in vals, "a raw evidence record certified a number"
    assert n_live == 1


def test_prose_columns_do_not_supply_provenance(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir(parents=True)
    (tmp_path / "results" / "e.csv").write_text(
        "openalex_id,coderA,sum_check\nW1,TERM_LEVEL,179\n")
    (tmp_path / "MANIFEST.json").write_text(json.dumps({
        "artifacts": {"results/e.csv": {}}}))
    monkeypatch.setattr(mg, "ROOT", tmp_path)

    vals, _, _ = mg.artifact_values()
    assert 179.0 not in vals, "a coder's working certified a number"


def test_retired_instruments_are_excluded_too(tmp_path, monkeypatch):
    (tmp_path / "results").mkdir(parents=True)
    (tmp_path / "results" / "r.csv").write_text("quantity,value\nx,73\n")
    (tmp_path / "MANIFEST.json").write_text(json.dumps({
        "artifacts": {"results/r.csv": {}}, "retired_instruments": ["results/r.csv"]}))
    monkeypatch.setattr(mg, "ROOT", tmp_path)

    vals, n_live, _ = mg.artifact_values()
    assert n_live == 0 and 73.0 not in vals


# --- 2. the withdrawal exemption must not leak across sentences -------------

def _exempt(text: str, needle: str) -> bool:
    spans = mg.sentence_spans(text)
    return mg.withdrawn_here(text.index(needle), text, spans)


def test_withdrawal_does_not_exempt_a_live_number_in_an_adjacent_sentence():
    t = ("The corrected value is 999999. An earlier estimate was withdrawn.")
    assert not _exempt(t, "999999"), \
        "a live figure must not inherit the neighbouring sentence's withdrawal"


def test_withdrawal_exempts_only_its_own_sentence():
    t = ("An earlier version reported 0.777 on a rule since replaced. "
         "The current value is 0.857.")
    assert _exempt(t, "0.777")
    assert not _exempt(t, "0.857")


def test_leading_markup_does_not_defeat_a_sentence_boundary():
    """The real regression: '**That' hid a boundary and merged two sentences,
    so a live figure inherited a withdrawal marker three sentences away."""
    t = ("Citation expansion recovers 3 of 7. **That figure is descriptive.** "
         "An earlier version is withdrawn.")
    assert not _exempt(t, "3 of 7")


def test_table_cells_are_segmented_independently():
    t = "kappa | 0.857 | current  |  earlier draft | 0.777 | withdrawn"
    assert not _exempt(t, "0.857")


@pytest.mark.parametrize("word", ["withdrawn", "superseded", "retired"])
def test_each_withdrawal_marker_is_honoured(word):
    assert _exempt(f"The value 1234 is {word}.", "1234")
