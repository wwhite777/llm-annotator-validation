"""An API failure is never a negative observation (backlog R-12).

audit-v02 F003 established this and fixed it in one file. Two weeks later three
sibling scripts still returned `None` on a failed lookup, and every caller read
`None` as "no more results" and stopped. When OpenAlex rate-limited us on
2026-08-27 the stratified draw ended early; it crashed only because it happened
to collect zero rows, and **a truncated draw that collected some rows would have
been written and exited 0**.

So these tests check the property at the level where it can actually be
maintained: one shared policy, no private copies, and no write path that can
record an empty result.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from auditguard.net import RetrievalError, require_rows  # noqa: E402

# DISCOVERED, not listed. The first version of this file hardcoded three
# scripts and asserted in its docstring that they were every metadata caller.
# Six more live producers still had private urlopen paths returning None, and a
# hand-maintained list is exactly the mechanism that let the original defect
# survive in one script after being fixed in another (routine audit F5).
#
# A PDF fetcher is deliberately NOT a metadata caller: a publisher refusing an
# automated download is a real observation, recorded as an exclusion and not
# circumvented (DATA_PROVENANCE.md section 2). Those keep their own handling
# and are enumerated here so the exemption is explicit rather than implied.
PDF_FETCHERS = {
    "experiments/expand_known_items_v16.py",
    "experiments/screen_sample_v06.py",
    "experiments/screen_strata_v11.py",
    "experiments/verify_positives_v09.py",
}


def live_producers() -> list[str]:
    man = json.loads((ROOT / "MANIFEST.json").read_text())
    return sorted({r["script"] for r in man["regeneration_records"]
                   if r["script"].startswith("experiments/")
                   and (ROOT / r["script"]).exists()})


def metadata_callers() -> list[str]:
    """Live producers that talk to a metadata API and are not PDF fetchers."""
    out = []
    for rel in live_producers():
        if rel in PDF_FETCHERS:
            continue
        t = (ROOT / rel).read_text()
        if re.search(r"api\.openalex\.org|api\.crossref\.org", t):
            out.append(rel)
    return out


API_SCRIPTS = metadata_callers()


def test_the_discovery_actually_finds_something():
    """A discovered list that comes back empty would make every test below
    vacuous -- which is the failure mode this repository keeps producing."""
    assert len(API_SCRIPTS) >= 6, API_SCRIPTS


@pytest.mark.parametrize("rel", API_SCRIPTS)
def test_every_metadata_caller_uses_the_shared_policy(rel):
    src = (ROOT / rel).read_text()
    assert "from auditguard.net import" in src, \
        f"{rel} talks to a metadata API without the shared fetch policy"


@pytest.mark.parametrize("rel", API_SCRIPTS)
def test_no_metadata_caller_keeps_a_private_urlopen(rel):
    src = (ROOT / rel).read_text()
    assert "urllib.request.urlopen" not in src, \
        f"{rel} still opens the network itself; a 429 there becomes an observation"


@pytest.mark.parametrize("rel", sorted(PDF_FETCHERS))
def test_pdf_fetchers_are_real_and_still_exempt(rel):
    """If one of these stops fetching PDFs the exemption must be revisited,
    not inherited."""
    p = ROOT / rel
    if not p.exists():
        pytest.skip(f"{rel} is not in this checkout")
    assert ".pdf" in p.read_text()


@pytest.mark.parametrize("rel", API_SCRIPTS)
def test_no_metadata_caller_swallows_a_transport_failure(rel):
    """The defect is not the `| None` in a signature -- it is turning an
    exception into a datum.

    An earlier version of this test forbade the return type outright, which
    fired on build_bibliography_v20.crossref(): that function legitimately
    returns None when the API answered and the answer contained no acceptable
    match. "No match" is the observation this script exists to make. "The
    request failed" is not, and must raise.
    """
    src = (ROOT / rel).read_text()
    swallow = re.search(r"except\s+(Exception|BaseException|:)[^\n]*:\s*\n"
                        r"\s*return\s+None", src)
    assert not swallow, (
        f"{rel} converts an exception into None, so a rate limit becomes an "
        "observation")


def test_require_rows_refuses_an_empty_result():
    with pytest.raises(RetrievalError) as e:
        require_rows([], "the stratified draw", "draw_strata_v11.py")
    assert "empty" in str(e.value).lower()
    assert require_rows([{"a": 1}], "x", "y") == [{"a": 1}]


@pytest.mark.parametrize("rel,call", [
    ("experiments/draw_strata_v11.py", "require_rows(rows,"),
    ("experiments/draw_sample_v04.py", "require_rows(considered,"),
    ("experiments/draw_sample_v04.py", "require_rows(included,"),
])
def test_draws_cannot_write_an_empty_result(rel, call):
    assert call in (ROOT / rel).read_text(), \
        f"{rel} can still write {call.split('(')[1]} without checking it is non-empty"


def test_the_downstream_screen_names_its_producer():
    """screen_strata_v11 failed with IndexError two steps from the cause, and
    then -- once removal-first deleted the file its blocked producer never
    recreated -- with a bare FileNotFoundError. Both read as a reproduction
    failure. It must handle BOTH the missing and the empty input, and mark
    itself blocked-upstream rather than failed."""
    src = (ROOT / "experiments" / "screen_strata_v11.py").read_text()
    assert "does not exist" in src and "is empty" in src, \
        "only one of the missing/empty input cases is handled"
    assert src.count("BLOCKED_UPSTREAM") >= 2
    assert "draw_strata_v11.py" in src


def test_the_runner_treats_blocked_upstream_as_blocked():
    """The runner this repository SHIPS must have the behaviour, not the copy
    upstairs that happens to be on my machine.

    Written as `ROOT.parent / "verify_regeneration.py"`, this reached the
    umbrella-level copy — which is the one I had been editing and running all
    day. Two consequences, both bad. In a fresh worktree the path resolved to
    /tmp/verify_regeneration.py, the read raised FileNotFoundError, and the
    whole suite failed; since the suite IS the `spec` gate, `make verify` went
    red on a clean checkout. And in the main tree it passed by reading a file
    the repository does not contain, hiding the fact that the tracked runner
    was 101 lines behind and still had the false-pass defect fixed that
    morning. **A test that passes by looking outside the repository is not
    testing the repository.**
    """
    runner = ROOT / "verify_regeneration.py"
    assert runner.exists(), "this repository must ship the runner it documents"
    src = runner.read_text()
    assert "BLOCKED_UPSTREAM" in src, \
        "the shipped runner counts a never-ran record as a reproduction failure"
    assert "seen_repos" in src, \
        "the shipped runner can still report a pass having verified nothing"


def test_pdf_retrieval_is_deliberately_not_covered():
    """A publisher refusing an automated download IS an observation, recorded
    as an exclusion and not circumvented. Making it raise would turn a
    documented limitation into a crash."""
    src = (ROOT / "experiments" / "screen_strata_v11.py").read_text()
    assert "def fetch(" in src and "return None, \"\"" in src
    from auditguard import net
    assert "PDF retrieval is deliberately NOT covered" in net.__doc__
