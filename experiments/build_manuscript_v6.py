"""T3 manuscript v6 — reframed as a methods paper after audit-v02.

Single data source (F001): v18/v19 and the audit-corrected artifacts only. No
irr_v15, no v12. Every figure is read at build time so the deliverable cannot
drift from the evidence — which is what F006's new gate now enforces.
"""
import csv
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
OUT = R / "T3_eight-instruments_manuscript_v6.docx"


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
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(10.5)


def h(t, l=1): doc.add_heading(t, level=l)
def p(t, i=False, b=False, sz=None):
    par = doc.add_paragraph(); r = par.add_run(t); r.italic, r.bold = i, b
    if sz: r.font.size = Pt(sz)
    return par
def tab(hd, rows, w=None):
    t = doc.add_table(rows=1, cols=len(hd)); t.style = "Light Grid Accent 1"
    for i, c in enumerate(t.rows[0].cells):
        c.text = hd[i]
        for pr in c.paragraphs:
            for r in pr.runs: r.bold = True; r.font.size = Pt(9)
    for row in rows:
        cs = t.add_row().cells
        for i, v in enumerate(row):
            cs[i].text = str(v)
            for pr in cs[i].paragraphs:
                for r in pr.runs: r.font.size = Pt(9)
    if w:
        for r in t.rows:
            for i, x in enumerate(w): r.cells[i].width = Inches(x)
    doc.add_paragraph()


ti = doc.add_heading("What Eight Successive Instruments Got Wrong About One "
                     "Reporting Practice", 0)
ti.alignment = WD_ALIGN_PARAGRAPH.CENTER
for line, it in [("Woncheol Jeong¹ and Hayoung Oh²*", False),
                 ("¹ Intelligent Digital Therapeutics Research Center, "
                  "Sungkyunkwan University · hkbigdream@gmail.com", True),
                 ("² Department of Applied AI, Sungkyunkwan University · "
                  "hyoh79@skku.edu  (*corresponding author)", True)]:
    q = p(line, i=it, sz=9.5); q.alignment = WD_ALIGN_PARAGRAPH.CENTER

h("Abstract", 1)
p("Automated screening is increasingly used to characterise how a literature "
  "reports something. We attempted one such measurement — whether a paper "
  "publishes a resource total decomposed into named components — and report that "
  "eight successive instruments failed, each in a direction its own validation "
  "could not detect. Four automated coders read one quantity repeated across "
  "subjects as a decomposition. A sampling frame returned "
  f"{ho('heldout_found')} of {ho('heldout_known_positives')} instances already "
  "known to have the property. A scoped extractor recovered both cases it was "
  "calibrated on and none held out. The reference set against which all of these "
  f"were validated itself missed {ref('v09_false_negatives')} of "
  f"{ref('candidates')} papers when two blind coders re-derived it. An external "
  "blind audit then found that the deliverable lay outside the verification "
  "perimeter entirely, that a phrase-matching defect had suppressed "
  f"{rc('matches_suppressed_by_f003')} of {rc('positive_set_n')} retrieval "
  "matches, and that a headline could not be recomputed from its own evidence — "
  "which, on repair, revealed three fabricated data points. We report each "
  "failure with its artifact and the check that eventually caught it. The "
  "measurement itself, obtained by two blind coders reading full text, is "
  f"{m('k_recomputed')} of {m('n_usable_recomputed')} papers "
  f"({m('pct_recomputed')}%); we present it as a bounded observation and not as "
  "a rate.")
p("Keywords: automated screening · known-item validation · inter-rater "
  "reliability · instrument validity · research-on-research", i=True, sz=9.5)

h("1  Introduction", 1)
p("A growing body of work characterises literatures by machine: what fraction "
  "of papers report a statistic, release code, or state a limitation. The "
  "instruments are rarely the subject. We report a case in which they were "
  "forced to be, because eight of them failed in sequence and each repair "
  "revealed the next.")
p("The property we set out to measure is binary and checkable by reading: does "
  "a paper state a resource total and break it into named components that sum "
  "to it? We chose it because it looked easy. It is not, and the ways it is not "
  "generalise beyond the case.")
p("Contributions.", b=True)
p("(i) A failure taxonomy across eight instruments, each with the artifact that "
  "records it and the pre-committed check that eventually caught it (§3).")
p("(ii) Three failures in our own validation apparatus rather than in the "
  "instruments: an unaudited reference set, two blind coders agreeing on a wrong "
  "answer, and fabricated data introduced while repairing a finding about "
  "unverifiable data (§4).")
p("(iii) The measurement, reported with the caveats the failures earned (§5).")

h("2  The case and the rule", 1)
p("A paper qualifies if all four conditions hold: a resource total is STATED, "
  "not inferred; at least two named components are given with quantities; those "
  "components sum to the total within 5%; and the components are parts of one "
  "artifact rather than one quantity measured across models or configurations. "
  "The last condition carries most of the difficulty, and every automated coder "
  "we built failed it.")

h("3  Eight instruments", 1)
tab(["#", "instrument", "how it failed", "caught by"],
    [["1", "key-name substring match", "repeated per-configuration fields counted as components", "adjudication"],
     ["2", "unit-bearing key names", "28 rows of one column counted as 28 components", "adjudication"],
     ["3", "≥2 labelled components", "sizes of different models read as one decomposition", "blind second coder"],
     ["4", "additivity, subset search", "a coincidental subset sum matched a total", "calibration case"],
     ["5", "keyword sampling frame", f"returned {ho('heldout_found')} of {ho('heldout_known_positives')} known positives", "sensitivity gate"],
     ["6", "scoped extractor", f"{ho('calibration_found')} of {ho('calibration_cases')} calibration, {ho('heldout_found')} of {ho('heldout_known_positives')} held out", "held-out test"],
     ["7", "the reference set", f"missed {ref('v09_false_negatives')} of {ref('candidates')} papers", "two blind coders"],
     ["8", "the verification harness", "never opened the deliverable", "external audit"]],
    w=[0.3, 1.5, 2.8, 1.3])
p("The fourth is the instructive one for anyone building a similar instrument. "
  "Additivity is the correct defining property — a decomposition is a set of "
  "numbers that sum to a total — but searching every subset of the reported "
  "numbers for one that sums is a multiple-comparisons procedure. With a dozen "
  "candidate values a coincidental match is close to certain, and papers "
  "reporting many numbers are exactly the ones of interest.")
p("The fifth and sixth share a cause worth naming. Every extractor required a "
  "digit adjacent to a unit, and the canonical decomposition in this literature "
  "is symbolic and per-parameter: one widely cited paper writes its memory "
  "ledger as 2Ψ + 2Ψ + KΨ = 16Ψ bytes, where Ψ is the parameter count. No "
  "pattern of that shape can match it. Two of the positives we ultimately report "
  "state their components per parameter rather than in absolute units.")

h("4  Three failures in the validation apparatus", 1)
h("4.1  The reference set was never audited", 2)
p("Every instrument was validated against a set of papers known by reading to "
  "have the property. That set was assembled by one reader without a second "
  f"opinion. Re-derived by two blind coders from full text (κ = {ref('kappa')}), "
  f"it had missed {ref('v09_false_negatives')} of {ref('candidates')} papers and "
  "contained at least one that does not qualify. **The reference set was the "
  "least examined artifact in the study precisely because it was the standard "
  "everything else was examined against.**")

h("4.2  Two blind coders agreed on a wrong answer", 2)
p("On one paper both coders returned the positive code with matching condition "
  "flags. Checking the source showed that neither the components nor the total "
  "appear in the paper: both were derived from a formula and compared to each "
  "other, which the first condition explicitly forbids. The paper was "
  "reclassified and the count fell by one.")
p("This is a concrete instance of correlated coder error. Both coders are "
  "sessions of one model family, so shared priors produce shared mistakes, and "
  f"an agreement statistic — here κ = {m('kappa_recomputed_from_vectors')} — "
  "cannot detect them. We report it as an instance rather than as a caution "
  "because a demonstrated case of two blind coders agreeing on a wrong answer "
  "is worth more than a paragraph asserting that it could happen.")

h("4.3  We fabricated data while repairing a finding about unverifiable data", 2)
p("The audit found that the headline could not be recomputed from frozen "
  "evidence: only a summary had been stored, not the paired coder vectors. "
  "Freezing them revealed that three of the paired codes had never been in our "
  "possession — the tool output was truncated when read, and the missing entries "
  "were filled in by inference. The recomputed agreement statistic disagreed "
  "with the reported one, and that disagreement is what exposed the "
  "fabrication.")
p(f"The three rows are retained in the artifact marked UNVERIFIED rather than "
  f"deleted or re-generated: {m('verified_coder_pairs')} of "
  f"{int(m('verified_coder_pairs')) + int(m('unverified_coder_pairs'))} pairs "
  "are evidence and three are a hole. Re-running those coders would produce new "
  "data, not recover lost data, and would convert a hole into a measurement.", b=True)
p("We include this because it is the strongest available argument for the "
  "requirement it violated. **A headline that can only be read, and not "
  "recomputed, cannot disagree with itself.** The error survived every internal "
  "check we had and was exposed by the first check that forced a number to be "
  "derived twice.")

h("5  The measurement", 1)
p("Two coders, each blind to the other and to all prior codes, read the full "
  "text of every retrievable paper in a sample drawn from the citation "
  "neighbourhoods of four papers that publish component ledgers. Neither coder "
  "was an author.")
tab(["quantity", "value"],
    [["paired codes verified", m("verified_coder_pairs")],
     ["paired codes unrecoverable", m("unverified_coder_pairs")],
     ["usable (a resource claim present)", m("n_usable_recomputed")],
     ["decomposed totals, agreed by both coders", m("k_recomputed")],
     ["proportion", f"{m('pct_recomputed')}%"],
     ["Wilson 95% CI", f"[{m('wilson_lo_recomputed')}%, {m('wilson_hi_recomputed')}%]"],
     ["Cohen's κ, recomputed from the vectors", m("kappa_recomputed_from_vectors")]],
    w=[3.0, 1.6])
p("This is a bounded observation, not a rate. The population is a deliberately "
  "favourable one — every paper in it cites a work that publishes a ledger — the "
  "interval is wide, and the coders are demonstrably capable of correlated "
  "error, as §4.2 records. We report it in this section and not in the abstract "
  "for those reasons.")
p("On retrieval, one sentence is warranted. A nine-phrase query recovers "
  f"{rc('keyword_recall_v07')} of {rc('positive_set_n')} known positives while "
  f"citation expansion recovers {rc('loo_reachability')} of "
  f"{rc('positive_set_n')}: these papers are findable by vocabulary and not by "
  "citation. **That figure is descriptive and not an unbiased recall estimate**, "
  "because the query was broadened after observing misses on the same known-item "
  "set it is measured against. An earlier version of this manuscript reported a "
  "much lower figure and a corresponding claim that retrieval fails; that claim "
  "was an artifact of a phrase-matching defect in our own code and is withdrawn.")

h("6  Limitations", 1)
p("Both coders are sessions of one model family; §4.2 shows this is not a "
  "hypothetical concern. The sample is a citation neighbourhood, not a field. "
  "Three coder pairs are unrecoverable. The known-item set is seven papers, "
  "which supports the statement that an instrument can miss known instances and "
  "not a general claim about how often. Our comparison to related practice rests "
  "on the works we located and not on a bounded genre search, so we claim only "
  "that we did not find this reported, listing what we searched. Finally, one "
  "preregistered stopping rule was overridden: a test was declared final, it "
  "failed, and the study continued. We report that rather than presenting the "
  "continuation as planned.")

h("7  Conclusion", 1)
p("Every instrument we built to measure this property failed, and every failure "
  "was invisible to the validation we had at the time. The pattern was not "
  "carelessness in any single step; each step was checked, and the check could "
  "not see the direction the error took. What eventually caught them was a "
  "combination of pre-committed thresholds, held-out known instances, blind "
  "second coders, and an external audit reading code rather than prose — and the "
  "last of those found defects the first three had passed over for weeks.")

h("Acknowledgements and funding", 1)
for s in [
    "This research was supported by the Ministry of Science and ICT (MSIT), "
    "Korea, under the Graduate School of Virtual Convergence support program "
    "(IITP-2026-RS-2023-00254129) supervised by the IITP.",
    "This research was supported by the Ministry of Science and ICT (MSIT), "
    "Korea, under the Global Scholars Invitation Program (RS-2024-00459638), "
    "also supervised by the IITP.",
    "This research was supported by the Sports and Tourism R&D Program through "
    "the Korea Creative Content Agency (KOCCA), funded by the Ministry of "
    "Culture, Sports and Tourism (RS-2024-00344893).",
    "This research was supported by an IITP grant funded by the Korea "
    "government (MSIT) (RS-2025-25442569, AI Star Fellowship Support Program).",
    "This work was supported by a KOITA grant funded by MSIT (S-2025-1855-000).",
    "This research was supported by RISE through the Seoul RISE Center, funded "
    "by the Ministry of Education and the Seoul Metropolitan Government "
    "(2026-RISE-01-018-05).",
    "This work was supported by industry collaboration with Emotionwave.",
    "This research was supported by an IITP grant funded by the Korea "
    "government (MSIT) (RS-2026-25520944, Development of XR Content Agent "
    "Technology Based on Emotion and Sensibility Reasoning).",
]:
    p(s, sz=9.5)

h("References", 1)
for r in [
    "Gao, Y., Liu, Y., Zhang, H., Li, Z., Zhu, Y., Lin, H., & Yang, M. (2020). "
    "Estimating GPU memory consumption of deep learning models. ESEC/FSE 2020. "
    "https://doi.org/10.1145/3368089.3417050",
    "Merton, R. K. (1957). Priorities in scientific discovery: A chapter in the "
    "sociology of science. American Sociological Review. "
    "https://doi.org/10.2307/2089193",
    "Sampson, M., McGowan, J., Cogo, E., Grimshaw, J., Moher, D., & Lefebvre, "
    "C. (2009). An evidence-based practice guideline for the peer review of "
    "electronic search strategies. Journal of Clinical Epidemiology. "
    "https://doi.org/10.1016/j.jclinepi.2008.10.012",
    "Stephenson, B., & Macomber, R. (2026). Convergent discovery of critical "
    "phenomena mathematics across disciplines. arXiv:2601.22389.",
    "Swanson, D. R. (1986). Fish oil, Raynaud's syndrome, and undiscovered "
    "public knowledge. Perspectives in Biology and Medicine. "
    "https://doi.org/10.1353/pbm.1986.0087",
]:
    p(r, sz=9.5)

doc.save(OUT)
print(f"wrote {OUT.name} ({OUT.stat().st_size:,} bytes)")
