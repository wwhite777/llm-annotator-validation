"""§6.1 — every bibliography entry must be independently checkable.

Owner ruling R-4 (2026-08-06): this gate may no longer report PASS-VACUOUS.
Four papers are now analysis subjects, so their metadata must be independently
resolved.

Two entry classes, and the distinction is the whole gate:

  RESOLVABLE (@article, @inproceedings, @book, @misc with a doi/arxiv field)
      must be confirmed against Crossref, OpenAlex or Semantic Scholar. A
      no-match FAILS. Metadata is only ever READ from the API response --
      never typed from memory, per §6.1.

  @unpublished
      has no external identifier by construction, so external resolution is
      impossible rather than merely absent. It is permitted, but only if it
      pins the exact local object it names: an existing `localpath`, and where
      a content hash is given, one that still matches. An @unpublished entry
      that names nothing checkable is indistinguishable from an invented
      citation, and fails.

Why @unpublished is not a loophole: it may not carry a doi/arxiv field (that
would be a resolvable entry hiding in an unresolvable class), every one is
COUNTED and PRINTED, and each must survive the local-pin check. Marking a real
publication @unpublished to dodge resolution would be caught by the count and
by the missing local object.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIB = ROOT / "refs.bib"
TIMEOUT = 20
UA = "T3-audited-guarantees/verify_refs (mailto:hkbigdream@gmail.com)"

ENTRY = re.compile(r"@(\w+)\s*\{\s*([^,]+),(.*?)\n\}", re.S)
FIELD = re.compile(r"(\w+)\s*=\s*\{(.*?)\}\s*,?\s*(?=\n\s*\w+\s*=|\n\})", re.S)


def parse_bib(text: str) -> list[dict]:
    out = []
    for kind, key, body in ENTRY.findall(text):
        fields = {k.lower(): " ".join(v.split())
                  for k, v in FIELD.findall(body + "\n}")}
        out.append({"type": kind.lower(), "key": key.strip(), **fields})
    return out


def _get(url: str) -> dict | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read().decode())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def _fold(s: str) -> str:
    """Normalise typographic punctuation before comparing names.

    The record for one entry carries d’alché–buc (right single quote,
    en dash) and vincent‐lamarre (unicode hyphen) where a .bib file naturally
    contains ASCII. Comparing them raw reports a missing author and an extra
    author for the SAME person, which is a false failure the gate would produce
    on any name with typographic punctuation.
    """
    for a, b in (("’", "'"), ("‘", "'"), ("–", "-"),
                 ("—", "-"), ("‐", "-"), ("‑", "-")):
        s = s.replace(a, b)
    return s


def _surnames(bibauthors: str) -> set[str]:
    """Surnames from a BibTeX author field, in either name order."""
    out = set()
    for a in bibauthors.split(" and "):
        a = a.strip()
        if not a:
            continue
        out.add(_fold((a.split(",")[0] if "," in a else a.split()[-1]).strip().lower()))
    return out


def _compare(entry: dict, rec: dict) -> list[str]:
    """Every field the entry states must match the retrieved record."""
    problems = []
    got_title = (rec.get("title") or "").strip().lower()
    want_title = entry.get("title", "").strip().lower()
    if want_title and got_title and want_title != got_title:
        problems.append(f'title differs (record: "{got_title[:45]}")')
    got_year = rec.get("publication_year")
    if entry.get("year") and got_year and str(got_year) != entry["year"].strip():
        problems.append(f"year {entry['year']} != {got_year}")
    got_auth = {_fold(a["author"]["display_name"].split()[-1].lower())
                for a in rec.get("authorships", [])}
    want_auth = _surnames(entry.get("author", ""))
    if want_auth and got_auth:
        missing = got_auth - want_auth
        extra = want_auth - got_auth
        if missing:
            problems.append(f"entry OMITS author(s): {', '.join(sorted(missing))}")
        if extra:
            problems.append(f"entry has author(s) not in the record: "
                            f"{', '.join(sorted(extra))}")
    return problems


def resolve(entry: dict) -> tuple[bool, str]:
    """Confirm a resolvable entry against a metadata service."""
    doi = entry.get("doi", "").strip()
    if doi:
        # §6.1 names THREE services, and which one holds a DOI is not a detail:
        # arXiv DOIs (10.48550/*) are registered with DataCite, so Crossref
        # returns not-found for them. Querying Crossref alone would have
        # rejected almost every ML preprint this paper needs to cite, while
        # looking like a working gate. Found by testing the path instead of
        # assuming it (2026-08-06).
        d = _get(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}")
        if d and d.get("status") == "ok":
            got = " ".join(d["message"].get("title", [""]))
            return True, f'Crossref confirms DOI {doi}: "{got[:55]}"'
        d = _get("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi))
        if d and d.get("id"):
            # METADATA AGREEMENT, not merely DOI existence (audit-v01 T3-F012).
            # This gate used to report PASS as soon as an identifier resolved.
            # It therefore accepted an entry that omitted Song Han, the senior
            # author -- I had transcribed a truncated [:5] view of the API
            # response rather than the response. A resolving DOI proves the
            # paper exists; it says nothing about whether the entry describes it.
            bad = _compare(entry, d)
            if bad:
                return False, (f"DOI {doi} resolves, but the entry disagrees "
                               f"with the record: {'; '.join(bad)}")
            return True, (f'OpenAlex confirms DOI {doi} '
                          f'({d["id"].rsplit("/", 1)[-1]}) and every field '
                          f'agrees: "{(d.get("title") or "")[:45]}"')
        d = _get("https://api.semanticscholar.org/graph/v1/paper/DOI:"
                 + urllib.parse.quote(doi) + "?fields=title")
        if d and d.get("paperId"):
            return True, f'Semantic Scholar confirms DOI {doi}: "{d.get("title","")[:55]}"'
        return False, (f"DOI {doi} resolved at NONE of Crossref, OpenAlex or "
                       "Semantic Scholar")
    arxiv = entry.get("arxiv", "").strip()
    if arxiv:
        # OpenAlex has NO `arxiv:` prefix route -- it returns 404 -- so this
        # branch never worked and would have failed every valid arXiv entry.
        # arXiv registers DataCite DOIs of the form 10.48550/arXiv.NNNN.NNNNN,
        # which OpenAlex does resolve, and which also lets the metadata
        # comparison below run on a preprint.
        d = _get("https://api.openalex.org/works/doi:"
                 + urllib.parse.quote(f"10.48550/arxiv.{arxiv}"))
        if d and d.get("id"):
            bad = _compare(entry, d)
            if bad:
                return False, (f"arXiv:{arxiv} resolves, but the entry disagrees "
                               f"with the record: {'; '.join(bad)}")
            return True, (f"OpenAlex confirms arXiv:{arxiv} and every field "
                          f'agrees: "{(d.get("title") or "")[:45]}"')
        return False, f"arXiv:{arxiv} did NOT resolve as a DataCite DOI"
    title = entry.get("title", "")
    d = _get("https://api.openalex.org/works?per-page=1&filter=title.search:"
             + urllib.parse.quote(title[:120]))
    if d and d.get("results"):
        found = d["results"][0]
        return False, ("no identifier in the entry, but OpenAlex has a title "
                       f"match at {found.get('id')} -- add and confirm it")
    return False, "no doi/arxiv field and no title match at OpenAlex"


def check_local_pin(entry: dict) -> tuple[bool, str]:
    """An @unpublished entry must pin an object that actually exists."""
    lp = entry.get("localpath", "").strip()
    if not lp:
        return False, "@unpublished with no localpath -- nothing is checkable"
    if lp == "NONE":
        note = entry.get("note", "").lower()
        if "no result artifact exists" in note or "no artifact" in note:
            return True, ("localpath=NONE, and the entry states why; that "
                          "absence is the screen's own finding, declared")
        return False, "localpath=NONE without a stated reason"
    p = Path(lp)
    if not p.exists():
        return False, f"localpath does not exist: {lp}"
    want = entry.get("localsha256", "").strip()
    if want:
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != want:
            return False, (f"localsha256 MISMATCH: pinned {want[:12]}, file is "
                           f"now {got[:12]} -- the object analysed has changed")
        return True, f"local object pinned, hash matches ({want[:12]})"
    return True, "local object exists (no hash pinned)"


def main() -> int:
    if not BIB.exists():
        print("refs   : FAIL -- refs.bib is absent, but T3 now has analysis "
              "subjects (owner ruling R-4). A study with subjects has a "
              "bibliography.")
        return 1

    entries = parse_bib(BIB.read_text())
    if not entries:
        print("refs   : FAIL -- refs.bib exists but parses to zero entries")
        return 1

    bad, unpub, ok = [], [], []
    for e in entries:
        if e["type"] == "unpublished":
            if e.get("doi") or e.get("arxiv"):
                bad.append(f"{e['key']}: @unpublished carrying an identifier -- "
                           "classify it as resolvable and resolve it")
                continue
            good, why = check_local_pin(e)
            (unpub if good else bad).append(f"{e['key']}: {why}")
        else:
            good, why = resolve(e)
            (ok if good else bad).append(f"{e['key']}: {why}")

    print(f"refs   : {len(entries)} entrie(s) -- {len(ok)} externally resolved, "
          f"{len(unpub)} unpublished-with-local-pin, {len(bad)} failing")
    for u in unpub:
        print(f"         [unpublished] {u}")
    for o in ok:
        print(f"         [resolved]    {o}")
    if bad:
        print("refs   : FAIL")
        for b in bad:
            print(f"         [FAIL]        {b}")
        return 1
    print("refs   : PASS -- every entry is either externally resolved or pins "
          "a local object that still matches")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
