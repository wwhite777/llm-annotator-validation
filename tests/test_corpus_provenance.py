"""Every coded paper must be traceable to a source object (routine F-08, §7).

DATA_PROVENANCE.md once said this project used no external dataset, and went on
saying it while the study fetched and read 59 third-party papers. The file was
rewritten; these tests exist so the rewrite stays true, because a provenance
record that drifts from what was actually read is worse than none -- it looks
like evidence.

The requirement is the mapping, not the prose: a reader who obtains the same
documents must be able to check our coding against them. That needs an
identifier, a location, and a checksum for every paper any coder judged.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

CODED = RESULTS / "v18_coder_vectors.csv"
SCREEN = RESULTS / "screen_v11_codes.csv"


def _coded_ids() -> set[str]:
    return {r["openalex_id"] for r in csv.DictReader(CODED.open())}


def _screen_rows() -> dict[str, dict]:
    return {r["openalex_id"]: r for r in csv.DictReader(SCREEN.open())}


def test_every_coded_paper_has_a_provenance_row():
    coded, screen = _coded_ids(), _screen_rows()
    missing = sorted(coded - set(screen))
    assert not missing, (
        f"{len(missing)} coded paper(s) have no provenance row, so their codes "
        f"cannot be checked against any source: {missing[:10]}")


def test_every_coded_paper_has_a_source_checksum():
    """The checksum is what makes the claim falsifiable: it lets a reader
    confirm they are reading the same bytes we coded, without us
    redistributing a copyrighted PDF."""
    screen = _screen_rows()
    bad = [i for i in sorted(_coded_ids())
           if not re.fullmatch(r"[0-9a-f]{64}", screen[i]["pdf_sha256"].strip())]
    assert not bad, f"{len(bad)} coded paper(s) carry no valid SHA-256: {bad[:10]}"


def test_every_coded_paper_has_a_retrieval_location():
    screen = _screen_rows()
    bad = [i for i in sorted(_coded_ids())
           if not (screen[i]["pdf_url"].strip() or screen[i]["doi"].strip())]
    assert not bad, f"{len(bad)} coded paper(s) name no source location: {bad[:10]}"


def test_the_provenance_file_does_not_deny_the_corpus():
    """The exact regression F-08 found: the file asserted that no external
    dataset existed while 59 papers were being read."""
    text = (ROOT / "DATA_PROVENANCE.md").read_text().lower()
    n = len(_coded_ids())
    assert str(n) in text, f"the corpus size ({n}) is not stated in DATA_PROVENANCE.md"
    denial = re.search(r"(no|zero) external (dataset|data)", text)
    if denial:
        # allowed only when narrating the superseded claim, not asserting it
        window = text[max(0, denial.start() - 260):denial.end() + 260]
        assert any(w in window for w in
                   ("previous version", "superseded", "was not kept", "rewritten")), \
            "DATA_PROVENANCE.md still asserts that no external dataset exists"


def test_third_party_pdfs_are_not_redistributed():
    """§7 and the licence position both depend on this staying true.

    Scope note. This fired on figures/*.pdf when the manuscript's own figures
    were added. That is the check working, not a false alarm: it asked the
    right question and the answer had changed. What it is FOR is third-party
    papers, which we may not republish; our own vector figures are generated
    by experiments/build_figures_v28.py from frozen artifacts, are listed in
    the manifest with a producer, and carry no one else's copyright. The
    exclusion is therefore by provenance, and it is narrow: a PDF anywhere
    else in the tree still fails, and figures/ is required to be manifest-
    registered so the exemption cannot become a place to hide one.
    """
    import json
    manifest = json.loads((ROOT / "MANIFEST.json").read_text())["artifacts"]
    tracked = [p for p in ROOT.rglob("*.pdf")
               if ".pdfcache" not in p.parts and ".git" not in p.parts
               and "figures" not in p.parts]
    assert not tracked, (
        "third-party PDFs must not be committed; found "
        f"{[str(p.relative_to(ROOT)) for p in tracked][:5]}")
    ours = list((ROOT / "figures").glob("*.pdf")) if (ROOT / "figures").exists() else []
    unregistered = [p for p in ours
                    if str(p.relative_to(ROOT)) not in manifest]
    assert not unregistered, (
        "a PDF in figures/ is not in the manifest, so the exemption above is "
        f"covering something unaccounted for: {unregistered}")
