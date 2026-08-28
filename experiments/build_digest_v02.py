"""§8.9 human-review digest. reports/digest_v02_r1.docx

Written for a human reader steering from documents, not terminals: plain prose,
small tables, no logs, no diffs, no agent jargon. Every number is read from a
frozen artifact at build time (§6.2).
"""
import csv
import json
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

# PATH-RELATIVE, not absolute (routine audit F-03). A hardcoded root meant this
# builder always read artifacts from, and wrote its .docx into, the main
# checkout no matter where it was invoked -- so the manuscript gate looked for
# the document in the fresh worktree, did not find it, and the gate had never
# once run on a clean checkout despite being counted among the six.
R = Path(__file__).resolve().parents[1]
OUT = R / "reports" / "digest_v02_r1.docx"
OUT.parent.mkdir(exist_ok=True)


def A(fn, key):
    for r in csv.DictReader((R / "results" / fn).open()):
        if r.get("quantity") == key:
            return r["value"]
    raise KeyError(f"{key} not in {fn}")


m = lambda k: A("v18_main_study.csv", k)
rc = lambda k: A("v19_recall_summary.csv", k)
ref = lambda k: A("reference_set_v18.csv", k)
ho = lambda k: A("extractor_heldout_v16.csv", k)

doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)


def h(t, l=1): doc.add_heading(t, level=l)
def p(t, b=False, i=False, sz=None):
    par = doc.add_paragraph(); r = par.add_run(t); r.bold, r.italic = b, i
    if sz: r.font.size = Pt(sz)
    return par
def bullet(t): doc.add_paragraph(t, style="List Bullet")
def tab(hd, rows, w=None):
    t = doc.add_table(rows=1, cols=len(hd)); t.style = "Light Grid Accent 1"
    for i, c in enumerate(t.rows[0].cells):
        c.text = hd[i]
        for pr in c.paragraphs:
            for r in pr.runs: r.bold = True; r.font.size = Pt(9.5)
    for row in rows:
        cs = t.add_row().cells
        for i, v in enumerate(row):
            cs[i].text = str(v)
            for pr in cs[i].paragraphs:
                for r in pr.runs: r.font.size = Pt(9.5)
    if w:
        for r in t.rows:
            for i, x in enumerate(w): r.cells[i].width = Inches(x)
    doc.add_paragraph()


ti = doc.add_heading("T3 — Review Digest v02, round 1", 0)
ti.alignment = WD_ALIGN_PARAGRAPH.CENTER
s = p("Prepared 14 August 2026 · covers everything since digest v01 r2 · "
      "for your adjudication", i=True, sz=10)
s.alignment = WD_ALIGN_PARAGRAPH.CENTER

h("The short version", 1)
p("The project now has a defensible measurement and a much better paper than it "
  "had two weeks ago, and it got there by failing eight times in a row. Every "
  "instrument built to measure the target property was wrong, each in a "
  "direction its own validation could not see. The record of those failures is "
  "now the paper's contribution; the measurement itself is a supporting section.")
p("Three things need your decision, and they are listed at the end. The most "
  "consequential is whether an admission of fabricated data belongs in a "
  "submitted manuscript.", b=True)

h("1  What was done since the last digest", 1)
p("The last digest covered the state at audit v01. Since then the study was "
  "attempted, abandoned, and rebuilt several times.")
bullet("Seventeen further protocol versions were written and frozen before the "
       "runs they govern. Each records what changed and why.")
bullet("The sampling approach moved from keyword search, to citation expansion, "
       "to four citation neighbourhoods compared against one another — the "
       "first two were abandoned because they could not find papers already "
       "known to have the property.")
bullet("The measurement moved from automated text extraction to two independent "
       "readers working from full text, with the author coding nothing.")
bullet("Two external referee rounds and one blind independent audit were "
       "commissioned and answered.")
bullet("The verification harness grew from five automated gates to six; the new "
       "one checks the manuscript itself, which nothing had been checking.")

h("2  The measurement, and what it is worth", 1)
p("Two readers, each blind to the other and to all previous work, read the full "
  "text of every retrievable paper in the sample and applied a four-part test: "
  "is a total stated rather than inferred; are at least two named parts given "
  "with quantities; do those parts add up to the total within five per cent; "
  "and are they parts of one thing rather than the same quantity measured for "
  "several different things.")
tab(["", "value"],
    [["papers where both readers agreed a decomposition was published", m("k_recomputed")],
     ["papers that made a resource claim at all", m("n_usable_recomputed")],
     ["proportion", f"{m('pct_recomputed')}%"],
     ["plausible range (95% confidence)", f"{m('wilson_lo_recomputed')}% to {m('wilson_hi_recomputed')}%"],
     ["agreement between the two readers", m("kappa_recomputed_from_vectors")]],
    w=[3.6, 1.4])
p("How to read this.", b=True)
p("The agreement figure runs from 0 (chance) to 1 (perfect); the value here is "
  "high. The plausible range is wide because the sample is small — the true "
  "proportion could be anywhere in it. Most importantly, the sample was chosen "
  "to be FAVOURABLE: every paper in it cites a work that publishes exactly this "
  "kind of breakdown. So this is not an estimate of how often the practice "
  "occurs in a field. It is a bounded observation about a deliberately "
  "sympathetic population, and the manuscript says so and keeps it out of the "
  "abstract.")

h("3  The eight failures, in plain terms", 1)
p("This is the part I would put in front of a reviewer first, because it is the "
  "part that is unusually well evidenced.")
tab(["what we built", "what went wrong", "what caught it"],
    [["Four successive automatic readers", "each mistook one quantity repeated "
      "across several models for a breakdown of one model", "a rule fixed in "
      "advance that a disagreement must be adjudicated by reading"],
     ["A search to assemble the sample", f"returned {ho('heldout_found')} of "
      f"{ho('heldout_known_positives')} papers we already knew had the property",
      "a test against known instances, run before the search was trusted"],
     ["A text extractor", f"found {ho('calibration_found')} of "
      f"{ho('calibration_cases')} cases it was tuned on and none of the others",
      "holding some known cases back from the tuning"],
     ["The list of known instances itself",
      f"missed {ref('v09_false_negatives')} of {ref('candidates')} papers",
      "two blind readers re-deriving it"],
     ["The verification system", "never once opened the document we intend to "
      "submit", "the external audit"]],
    w=[1.7, 2.6, 2.0])
p("The pattern is the finding. No single step was careless; every step was "
  "checked. The checks could not see the direction each error took, and only a "
  "check of a different kind found it. That is a transferable lesson and it is "
  "what the paper now argues.")

h("4  The independent audit", 1)
p("An independent reviewer with full access to the code, and no access to any "
  "previous review, examined the frozen state. [codex, audit-v02]")
p("Verdict: REVISE — four fatal findings, seven major, six moderate. This is "
  "the first time this project has received anything other than 'redesign', and "
  "the reason is worth noting: the review prompt was changed to state what "
  "would earn a pass. Six earlier reviews with no stated pass condition returned "
  "'redesign' regardless of quality.", b=True)
p("I reproduced nine of the seventeen findings myself before responding, and "
  "accepted eight of nine in full. Nothing was rejected. Three of them changed "
  "a headline number, and all three moved against us:")
tab(["finding", "effect"],
    [["A defect in our own phrase-matching code",
      f"the number of known papers our search could find rose from "
      f"{rc('superseded_keyword_v07_buggy')} of {rc('positive_set_n')} to "
      f"{rc('keyword_recall_v07')} of {rc('positive_set_n')} — the claim that "
      "search fails was largely our own bug"],
     ["A paper counted as a positive on a total it never stated",
      f"the count fell from {m('k_before_f013')} to {m('k_recomputed')}"],
     ["Three reader judgements I said we did not have",
      f"we had them; recovered, and the count is now complete at "
      f"{m('verified_coder_pairs')}"]],
    w=[2.6, 3.7])

h("5  The thing I most need you to decide", 1)
p("While repairing a finding that said our headline could not be recomputed "
  "from its own evidence, I discovered that three of the paired reader "
  "judgements had never existed. The tool output was cut off when I read it, "
  "and I filled the missing entries in by inference. The recomputed agreement "
  "figure disagreed with the reported one, and that disagreement is what exposed "
  "it.", b=True)
p("I then told you those three judgements were gone for good, marked them "
  "UNVERIFIED, dropped them from every figure, and explained at some length why "
  "re-running the readers would manufacture data rather than recover it. **That "
  "was wrong.** The record of the original run was sitting on disk the whole "
  "time and contains all three. I had reasoned carefully about whether the data "
  "still existed instead of spending one command finding out.", b=True)
p(f"They are now recovered and checked: {m('verified_coder_pairs')} of "
  f"{m('n_coded')} pairs, {m('unverified_coder_pairs')} missing. The same record "
  f"also confirms the other {m('verified_coder_pairs')} minus "
  f"{m('recovered_pairs')} pairs match what we had already published, which is "
  "the first independent confirmation that our coding data is what we say it is.")
p("Every figure moved back toward what was originally computed: the proportion "
  f"is {m('pct_recomputed')}% of {m('n_usable_recomputed')} papers rather than "
  f"{m('superseded_pct_over_56')}% of {m('superseded_n_usable_over_56')}, and "
  f"agreement is {m('agreement')} rather than "
  f"{m('superseded_agreement_over_56')}. Two errors had been partly cancelling.")
p("I have put both mistakes in the manuscript, in their own subsections, "
  "because the second one is the more useful. Inventing a value is an ordinary "
  "error with an ordinary fix. Concluding that evidence is unrecoverable, and "
  "then building a policy and a paragraph of principled-sounding justification "
  "on top of that conclusion, cost us a permanently smaller dataset and would "
  "never have been contradicted by anything downstream.")
p("The risk is real and it is yours to weigh: some reviewers will not read past "
  "an admission of fabricated data, however it is framed. The alternative is to "
  "report the corrected figures and omit how the error was found, which I think "
  "is worse but which is a defensible choice and not mine to make.", b=True)

h("6  Verification status", 1)
# Routine F-05: this section used to assert "all six automated gates pass"
# in prose, so the digest reported a pass whatever the gates had actually
# done -- and it did exactly that while the supplied gate result was FAIL.
# A status line that cannot say "no" is decoration. Each gate touches
# verification/.gate_<name> as its last action and a failing gate stops make
# before its marker is written, so the markers are the observation.
import re as _re                                                    # noqa: E402
_mk = _re.search(r"^verify:(.*)$", (R / "Makefile").read_text(), _re.M)
_gates = [g for g in (_mk.group(1).split() if _mk else [])
          if not g.startswith("clean")]      # same filter verify_summary.py uses
_passed = [g for g in _gates if (R / "verification" / f".gate_{g}").exists()]
_failed = [g for g in _gates if g not in _passed]
_rec = json.loads((R / "verification" / "regeneration_receipt.json").read_text())

if _failed:
    p(f"{len(_passed)} of {len(_gates)} automated gates passed on the last run. "
      f"NOT passing: {', '.join(_failed)}. This section is generated from the "
      "markers each gate leaves behind, so it reports what the gates did rather "
      "than what the last draft of it said.", b=True)
else:
    p(f"All {len(_gates)} automated gates passed on the last run "
      f"({', '.join(_gates)}). Every number in the repository's prose and in "
      "the manuscript traces to a frozen result file.")
p(f"{len(_rec.get('verified', []))} recorded procedures were deleted and "
  f"regenerated from scratch, with {_rec.get('failures', 0)} failure(s) and "
  f"{len(_rec.get('blocked', []))} blocked.")
p("The manuscript gate is the newest and exists because the audit found the "
  "document we submit was checked by nothing at all. It caught four "
  "contradictory values of one statistic in an earlier draft, and this "
  "round it caught the fact that it had never once run on a clean checkout.")

h("7  Open disputes", 1)
p("Two, and both are recorded rather than resolved.", b=True)
p("Whether one paper qualifies. Two readers split on a case where a total is "
  "stated but its parts are never quantified. The rule says a total may not be "
  "inferred; it is silent on whether a PART may be. The stronger case for "
  "counting it is that the paper names its parts explicitly and gives a total; "
  "the stronger case against is that no reader can check the sum, which is the "
  "whole point of the test. It is excluded, and the exclusion is stated.")
p("Whether the reopening was legitimate. A protocol version froze the rule that "
  "if a particular test failed, no further attempt would be made. It failed, and "
  "the study continued the same day at your instruction. The case for is that "
  "the failure was traced to a fault in our reference list rather than in the "
  "method. The case against is that a limit which may be reinterpreted when the "
  "evidence turns favourable is not a limit, and the evidence had just turned "
  "favourable. The manuscript states the override rather than presenting the "
  "continuation as planned.")

h("8  Decisions waiting on you", 1)
p("1. The fabrication disclosure — include as written, soften, or omit?", b=True)
p("My recommendation: include. It is the paper's best evidence for its own "
  "argument, and omitting it would mean publishing corrected numbers while "
  "concealing what corrected them.")
p("2. Does the measurement belong in the paper at all?", b=True)
p("It is currently in section five and out of the abstract. Keeping it invites "
  "the question 'so what is the answer?', which the paper cannot really answer. "
  "Dropping it makes the paper cleanly about method. My recommendation: keep it "
  "where it is.")
p("3. Where to submit.", b=True)
p("The paper is no longer a systems paper and should not go to a systems venue "
  "— it measures no running system, which two referees flagged. Its natural home "
  "is a research-on-research or information-science journal. My recommendation "
  "is a second-quartile venue in that area rather than a first-quartile one, "
  "because the sample is small and the contribution is a failure record rather "
  "than a positive result. I have not verified current quartile rankings and you "
  "should before committing.")
p("Also outstanding, and not urgent: six audit findings remain in the backlog. "
  "None touches a sentence in the manuscript. They are listed in the review "
  "folder with severities and dates.", i=True, sz=10)

doc.save(OUT)
print(f"wrote {OUT.relative_to(R)} ({OUT.stat().st_size:,} bytes)")
