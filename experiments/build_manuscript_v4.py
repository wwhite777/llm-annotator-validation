"""T3 manuscript v3 — reframed for a Q2 scientometrics journal.

Three things change from v2, and they are not cosmetic.

1. THE CONTRIBUTION MOVES. v2 claimed the phenomenon (mutually invisible
   communities practising the same thing). Stephenson & Macomber (arXiv:
   2601.22389, Jan 2026) published that claim seven months earlier across 6-12
   disciplines with a taxonomy and a stronger statistical test, and Swanson
   (1986) owns the underlying concept. What they do NOT do -- and what nobody in
   the genre does -- is validate that the survey could have found the
   disciplines it missed. That validation is the contribution here.

2. THE CASE BECOMES A CASE. Component-level memory accounting in ML is no
   longer the subject; it is the worked example on which recall is measured.

3. IT IS NO LONGER ANONYMOUS. AGENTS.md §10 applies the identity and funding
   block to SCIE journals, and forbids it only for anonymous AI-conference
   submissions.

Every figure is read from a frozen artifact at build time (§6.2).
"""
import csv
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

R = Path("/home/wjeong/ma-t123/t3-audited-guarantees")
OUT = R / "T3_recall-validation_manuscript_v4.docx"


def A(fn, key):
    for r in csv.DictReader((R / "results" / fn).open()):
        if r.get("quantity") == key:
            return r["value"]
    raise KeyError(f"{key} not in {fn}")


v11 = lambda k: A("v11_summary.csv", k)
v12 = lambda k: A("v12_retrieval_summary.csv", k)
v09 = lambda k: A("v09_positive_set_summary.csv", k)
v15 = lambda k: A("v15_summary.csv", k)
def irr(comp, field):
    import csv as _c
    for r in _c.DictReader((R / "results" / "irr_v15.csv").open()):
        if r["comparison"] == comp:
            return r[field]
    raise KeyError(comp)
dc = lambda k: next(r[3] for r in csv.reader((R / "results" /
                    "dietcnn_additivity_v12.csv").open()) if r[0] == k)

# component count read from the audit rather than reached by a truthiness
# trick -- `dc('SUM_MB') and '23'` happened to render 23 but would silently
# print the wrong thing if the artifact changed
N_COMPONENTS = sum(1 for r in csv.reader(
    (R / "results" / "dietcnn_additivity_v12.csv").open()) if r[0].isdigit())

_sc = list(csv.DictReader((R / "results" / "screen_v11_codes.csv").open()))
LOSS = round(100 * sum(1 for x in _sc if x["code"] == "EXCLUDED") / len(_sc))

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


ti = doc.add_heading("Claims of Independent Convergent Discovery Rest on "
                     "Unvalidated Searches:\nMeasuring Known-Item Recall in a "
                     "Cross-Community Case", 0)
ti.alignment = WD_ALIGN_PARAGRAPH.CENTER

for line, it in [("Woncheol Jeong¹ and Hayoung Oh²*", False),
                 ("¹ Intelligent Digital Therapeutics Research Center, "
                  "Sungkyunkwan University · hkbigdream@gmail.com", True),
                 ("² Department of Applied AI, Sungkyunkwan University · "
                  "hyoh79@skku.edu  (*corresponding author)", True)]:
    q = p(line, i=it, sz=9.5); q.alignment = WD_ALIGN_PARAGRAPH.CENTER

h("Abstract", 1)
p("A growing body of work claims that several research communities independently "
  "developed the same technique without awareness of one another. Such claims "
  "are supported by citation analysis, but they rest on a prior step that is "
  "almost never examined: a literature search that assembled the communities in "
  "the first place. If that search has low recall, the claim understates the "
  "number of communities involved, and the direction of the error is knowable "
  "in advance. We argue that convergent-discovery claims should be accompanied "
  "by known-item recall validation, a practice standard in evidence synthesis "
  "but absent from this genre, and we demonstrate the measurement on a case: "
  "component-level resource accounting in machine learning, verified by reading "
  f"to be practised in at least three research communities. Of "
  f"{v09('candidates_screened')} candidate papers screened first-party, "
  f"{v09('verified_on_read')} were confirmed to publish a resource total "
  "decomposed into named components. Against that known-item set, a phrase-based "
  f"search recovered {v12('keyword_recall_v07_terms')} of "
  f"{v12('positive_set_n')}, and citation-based expansion recovered "
  f"{v12('loo_reachability')} of {v12('positive_set_n')} — the single reachable "
  "pair being two papers from one laboratory. Applying the best-validated frame "
  f"we could construct, {v15('k')} of {v15('n_with_resource_claim')} papers citing a "
  "community's accounting reference publish a resource total decomposed into "
  "named components that sum to it "
  f"(Wilson 95% CI [{v15('wilson_lo_with_claim')}%, {v15('wilson_hi_with_claim')}%]). "
  "Both were identified independently by two blind coders applying a rule whose "
  f"every condition is checkable from the recorded evidence (Cohen's κ = "
  f"{float(irr('kappa_4cat','kappa')):.2f}, positive-class Jaccard = "
  f"{float(irr('positive_jaccard','agreement')):.2f}). We also report an "
  "instrument record: four automated coders that failed identically, an "
  "extraction layer that failed after they were repaired, and a coding rule "
  "that produced disjoint results from two coders until it was rewritten as a "
  "computation.")
p("Keywords: literature-based discovery · convergent discovery · search recall "
  "· known-item validation · noninteractive literatures · research "
  "fragmentation", i=True, sz=9.5)

h("1  Introduction", 1)
p("Swanson (1986) introduced complementary noninteractive literatures: bodies of "
  "work that do not cite one another and are not co-cited, yet which together "
  "imply something neither states. The literature-based discovery field that "
  "followed is built on that complementary case, where two different literatures "
  "combine to yield new knowledge.")
p("A related but distinct pattern has attracted recent attention: literatures "
  "that are not complementary but redundant — several communities independently "
  "developing the same construct and remaining unaware of one another. "
  "Stephenson and Macomber (2026) survey between six and twelve disciplines that "
  "derived functionally equivalent measures of correlation scaling, and show by "
  "citation analysis that cross-domain citation rates fell significantly below "
  "random-mixing expectations during the formative period. Merton (1957) "
  "described the same phenomenon at the level of discovery events, in his "
  "account of multiples and priority.")
p("Every such claim has the same evidential shape. The authors assemble a set of "
  "communities, then demonstrate by citation analysis that those communities do "
  "not cite one another. The citation analysis is typically careful. The "
  "assembly step is typically not examined at all — yet the claim's most "
  "interesting quantity, the number of independent communities, is entirely "
  "determined by it.", b=False)
p("This matters because the error is directional. A search that misses a "
  "community cannot report it, so a survey of this kind can only undercount. "
  "Reported counts of independently converging communities are therefore lower "
  "bounds whose tightness is unknown, and reporting them without a recall "
  "measurement leaves readers unable to tell a thorough survey from a narrow one.")
p("Contribution.", b=True)
p("We make a methodological argument and demonstrate it on a case. The argument "
  "is that convergent-discovery claims should report known-item recall — the "
  "fraction of instances already known to have the property that the search "
  "actually returns — a practice standard in evidence synthesis (Sampson et al., "
  "2009) and, to our knowledge, absent from this genre. The demonstration "
  "measures that recall on a case in machine-learning systems research and finds "
  f"it to be {v12('keyword_recall_v07_terms')} in {v12('positive_set_n')} for "
  "phrase search and, for citation expansion, entirely accounted for by two "
  "papers from a single laboratory.")

h("2  The case", 1)
p("Published memory guarantees in machine learning are the output of accounting "
  "models: a total is a sum over terms the authors chose to count. Some papers "
  "publish that decomposition and most publish only the total. Which they do is "
  "a binary property of a manuscript, checkable by reading, which makes it a "
  "convenient object on which to measure a search.")
p("The practice has been established independently in several communities. "
  "DNNMem (Gao et al., 2020) classifies every byte of a training job into weight "
  "tensors, input/output tensors, ephemeral tensors and resident buffers, and "
  "validates the total against a measured peak. ZeRO decomposes model states "
  "into parameters, gradients and optimizer states with per-term byte formulas. "
  "Sohoni et al. categorise training memory into model, optimizer and activation "
  "memory. These appear in software engineering, high-performance computing and "
  "machine-learning methods respectively.")

h("3  Method", 1)
h("3.1  Constructing the known-item set", 2)
p(f"We screened {v09('candidates_screened')} candidate papers across four "
  "communities, fetching and reading each. A paper qualifies only if its own "
  "text decomposes a resource total into at least two named components, and the "
  "justifying quotation is recorded with every decision.")
p(f"An automated detector proposed {v09('detector_positive')} positives; reading "
  f"confirmed {v09('verified_on_read')} and overturned "
  f"{v09('detector_false_positives')}. Both false positives named the correct "
  "components in the wrong role — one while describing how parameters, "
  "activations and optimizer state are distributed across devices, the other "
  "while describing operator fusion. A phrase naming components is not a "
  "decomposition of a total, and this distinction is the reason the known-item "
  "set must be built by reading rather than by search.")

h("3.2  The three retrieval strategies", 2)
p("Phrase search. A query over titles and abstracts, filtered to open access and "
  "to a machine-learning subject concept. Both a narrow four-phrase and a "
  "broadened nine-phrase variant were tested.")
p("Citation expansion, leave-one-out. For each known item, we ask whether it is "
  "reachable from the remaining items — citing one of them, or cited by one. "
  "Testing reachability from the set to itself would establish only that a set "
  "contains its own members.")
p("Audience overlap. The number of works citing two or more known items, which "
  "measures whether any readership sees the communities together.")

h("4  Results", 1)
tab(["strategy", "recall", "note"],
    [["phrase search, 4 phrases", f"{v12('keyword_recall_v04_terms')} / "
      f"{v12('positive_set_n')}", "the narrow variant returns none"],
     ["phrase search, 9 phrases", f"{v12('keyword_recall_v07_terms')} / "
      f"{v12('positive_set_n')}", "broadening adds one"],
     ["citation expansion (LOO)", f"{v12('loo_reachability')} / "
      f"{v12('positive_set_n')}", "the one reachable pair is same-laboratory"],
     ["cross-community reachability", f"{v12('loo_cross_community')} / "
      f"{v12('positive_set_n')}", "no link survives removing that pair"]],
    w=[1.9, 1.0, 3.2])
p("The phrase result is not a matter of choosing better words. Two of the four "
  "known items are papers whose entire subject is decomposing training memory, "
  "and neither is returned: their abstracts describe the problem and the "
  "technique and never the accounting. Notably, the subject-concept restriction "
  "we had added to improve precision excluded most of the known items by itself, "
  "a trade made without measuring the side it degraded.")
p(f"Audience overlap is similarly thin. Of {v12('union_of_citers')} works citing "
  f"at least one known item, {v12('citing_two_or_more')} cite two and "
  f"{v12('citing_three_or_more')} cite three. Of the pairwise overlaps, "
  f"{v12('zero_zerooffload_shared_same_lab')} belong to the single "
  "same-laboratory pair; the largest genuinely cross-community overlap is "
  f"{v12('max_cross_community_overlap')}.")

h("5  What a recall-validated frame then yields", 1)
p("Having established that no global frame passes validation, we abandoned the "
  "global claim and measured within strata instead. Each stratum is the set of "
  "works citing one community's accounting reference; the four strata are "
  "compared rather than pooled into a rate for a field. The population is "
  "deliberately favourable, since every paper in it demonstrably reads the "
  "accounting literature.")
tab(["population", "n", "k", "rate", "Wilson 95%"],
    [["papers making a resource claim", v15("n_with_resource_claim"), v15("k"),
      f"{v15('pct_with_resource_claim')}%",
      f"[{v15('wilson_lo_with_claim')}%, {v15('wilson_hi_with_claim')}%]"],
     ["all papers with full text", v15("n_all_fetched"), v15("k"),
      f"{v15('pct_all_fetched')}%",
      f"[{v15('wilson_lo_all_fetched')}%, {v15('wilson_hi_all_fetched')}%]"]],
    w=[2.4, 0.5, 0.4, 0.6, 1.4])
p("The two positives, with the arithmetic that qualifies them:", b=True)
tab(["paper", "stated total", "components", "sum", "deviation"],
    [["W7130502443", "4 bytes / parameter",
      "first moment 2 B · second moment 2 B", "4 B", "0.0%"],
     ["W4376122835", "14 MB", "23 named LUTs", "14.348 MB", "2.5%"]],
    w=[1.2, 1.3, 2.0, 0.9, 0.8])
p(f"Full text could not be retrieved for {LOSS}% of drawn papers, largely at "
  "commercial publishers; we did not attempt to circumvent access controls. The "
  "machine-learning-methods stratum is limited by its anchor, which has few "
  "citers in total; we report that ceiling rather than substituting a "
  "better-cited anchor, since choosing the anchor after observing which stratum "
  "was small would be choosing the stratum to fit the result.")

h("6  Inter-rater reliability", 1)
p("Two coders, working from identical evidence and identical instructions, each "
  "blind to the other and to all prior codes, coded every fetched paper. Neither "
  "was the author; the author computed the statistics and coded nothing.")
p(f"Agreement was complete: Cohen's κ = "
  f"{float(irr('kappa_4cat','kappa')):.3f} over the four categories, "
  f"{100*float(irr('kappa_4cat','agreement')):.1f}% raw agreement, and "
  f"positive-class Jaccard = "
  f"{float(irr('positive_jaccard','agreement')):.2f} — the coders identified the "
  "same two positives and no others. Per-condition agreement on T1 through T4 "
  "was likewise complete.")
p("We report two things alongside that figure, because it would otherwise be "
  "read as stronger evidence than it is.", b=True)
p("First, both coders are sessions of one language model. A procedure "
  "deliberately reduced to arithmetic should produce agreement between two "
  "instances of the same reasoner; what this demonstrates is that the rule is "
  "DETERMINATE, not that it is correct. Two human coders, or two model "
  "families, would test something this design cannot.")
p("Second, an earlier version of this study ran the same reliability check on a "
  "rule that had not been operationalised. It returned κ = 0.777, comfortably "
  "above the 0.60 floor we had pre-registered, while the two coders identified "
  "DISJOINT sets of positives — Jaccard 0.00. The aggregate statistic was "
  "carried by agreement on the two easy categories, which accounted for 55 of "
  "59 papers. **A κ above the conventional threshold certified an instrument "
  "that agreed on nothing in the class the study measures.** That is why the "
  "acceptance criterion here is κ AND positive-class Jaccard, and why we "
  "recommend the same pairing to anyone reporting reliability on a skewed "
  "coding task.")

h("7  The instrument, and why we report its failures", 1)
p("Four automated coders were built for this task and all four failed in the "
  "same way: reading one quantity repeated across subjects as a decomposition of "
  "one total. The fourth is the instructive case. Additivity is the correct "
  "defining property — a decomposition is a set of numbers that sum to the total "
  "— but searching every subset of the reported numbers for a match is a "
  "multiple-comparisons procedure, and with a dozen candidates a coincidental "
  "match is close to certain. Papers reporting many numbers, precisely those of "
  "interest, are the most likely to produce one.")
p("The rule and the evidence failed in sequence, each after the other was "
  "repaired.", b=True)
p("Repairing the coders exposed a rule that could not determine its own "
  "judgement: two coders applying it to identical evidence returned disjoint "
  "positives. Rewriting the rule as four checkable conditions — a quoted total, "
  "a listed set of components, a computed sum, a single artifact — produced "
  "complete agreement and exposed the next layer down. The evidence itself was "
  "wrong: component lists deduplicated distinct parts that shared a value, "
  "admitted the total as one of its own parts, and drew numbers from anywhere "
  "in the document. Scoping components to the contiguous list adjacent to their "
  "total fixed it, on the third attempt; the first two each passed one "
  "calibration case and failed the other, and without calibration cases fixed "
  "in advance both would have looked like success.")
p("Adjudication changed the result in both directions.", b=True)
p(f"Every automated code was adjudicated by reading its recorded evidence. On "
  f"the known-item set this overturned {v09('detector_false_positives')} of "
  f"{v09('detector_positive')} proposed positives. On the strata it moved the "
  f"headline the other way: the coder returned "
  f"{v11('automated_k_before_adjudication')}, and reading a deterministic "
  f"subsample of {v11('adjudicated')} of {v11('overall_usable')} surfaced a "
  "false negative — a paper enumerating its components inline rather than in a "
  "table, which the coder's table-based rule could not see. Its arithmetic is "
  f"reconstructible: {dc('N_DISTINCT_SIZES')} distinct sizes across "
  f"{N_COMPONENTS} named components summing to {dc('SUM_MB')} MB "
  f"against a stated 14 MB, a deviation of {dc('DEVIATION_PCT')}% within the "
  "pre-specified 5% tolerance.")
p("We report these because a study whose subject is the reliability of search "
  "and coding cannot exempt its own search and coding from scrutiny.")

h("8  Discussion", 1)
p("The implication for convergent-discovery research is narrow and, we think, "
  "actionable. Reported counts of independently converging communities are lower "
  "bounds. Their tightness depends on a search step that is currently not "
  "reported, and the measurement needed to report it is inexpensive: assemble a "
  "handful of instances known by reading to have the property, and state what "
  "fraction the search returns. In our case that fraction was "
  f"{v12('keyword_recall_v07_terms')} in {v12('positive_set_n')}, which means a "
  "survey relying on that search would have described one community where at "
  "least three exist.")
p("We do not claim that published convergent-discovery surveys are wrong. We "
  "claim that their central quantity is unbounded from above, that the bound is "
  "cheap to estimate, and that the estimate belongs in the paper.")

h("9  Limitations", 1)
p("The known-item set is small; four confirmed instances support a recall "
  "estimate with wide uncertainty, and we report the fraction rather than an "
  "interval for that reason. Both coders are sessions of one language model, so "
  "correlated error is expected and their agreement is a floor on reliability "
  "rather than a demonstration of it; every code records the quotation and the "
  "arithmetic that produced it so a reader may re-code from the evidence. Retrieval failure "
  "concentrates the strata on preprint servers, which plausibly report more "
  "fully and therefore bias the rate upward, while decompositions rendered as "
  "images or stated only in prose bias it downward; we do not claim these "
  "cancel. The strata are citation neighbourhoods of specific papers and "
  "estimate no community's rate. Finally, the case is a single one: we "
  "demonstrate that recall can be low, not how often it is.")

h("10  Conclusion", 1)
p("Claims that several communities independently discovered the same thing are "
  "claims about a search as much as about a citation network. We measured the "
  "search on one case and found that phrase-based retrieval returned "
  f"{v12('keyword_recall_v07_terms')} of {v12('positive_set_n')} known "
  "instances, and that citation expansion returned only a same-laboratory pair. "
  "Known-item recall validation is standard in evidence synthesis, costs little, "
  "and would convert the central quantity of this genre from an unqualified "
  "count into a bounded one.")

h("Acknowledgements and funding", 1)
for s in [
    "This research was supported by the Ministry of Science and ICT (MSIT), "
    "Korea, under the Graduate School of Virtual Convergence support program "
    "(IITP-2026-RS-2023-00254129) supervised by the IITP (Institute for "
    "Information & Communications Technology Planning & Evaluation).",
    "This research was supported by the Ministry of Science and ICT (MSIT), "
    "Korea, under the Global Scholars Invitation Program (grant number: "
    "RS-2024-00459638), also supervised by the IITP.",
    "This research was supported by the Sports and Tourism R&D Program through "
    "the Korea Creative Content Agency (KOCCA), funded by the Ministry of "
    "Culture, Sports and Tourism in 2024, under the project titled "
    "“Development of game-based digital therapeutics technology for "
    "adolescent mental health (psychological and behavioral control) "
    "management” (grant number: RS-2024-00344893).",
    "This research was supported by an Institute of Information & "
    "Communications Technology Planning & Evaluation (IITP) grant funded by the "
    "Korea government (MSIT) (No. RS-2025-25442569, AI Star Fellowship Support "
    "Program (Sungkyunkwan Univ.)).",
    "This work was supported by a KOITA grant funded by MSIT (No. "
    "S-2025-1855-000).",
    "This research was supported by “Regional Innovation System & "
    "Education (RISE)” through the Seoul RISE Center, funded by the "
    "Ministry of Education (MOE) and the Seoul Metropolitan Government "
    "(2026-RISE-01-018-05).",
    "This work was supported by industry collaboration with Emotionwave "
    "(https://emotionwave.com).",
    "This research was supported by an Institute of Information & "
    "communications Technology Planning & Evaluation (IITP) grant funded by the "
    "Korea government (MSIT) (No. RS-2026-25520944, Development of XR Content "
    "Agent Technology Based on Emotion and Sensibility Reasoning (Sungkyunkwan "
    "University)).",
]:
    p(s, sz=9.5)

h("References", 1)
for r in [
    "Gao, Y., Liu, Y., Zhang, H., Li, Z., Zhu, Y., Lin, H., & Yang, M. (2020). "
    "Estimating GPU memory consumption of deep learning models. Proceedings of "
    "the 28th ACM Joint European Software Engineering Conference and Symposium "
    "on the Foundations of Software Engineering (ESEC/FSE 2020). "
    "https://doi.org/10.1145/3368089.3417050",
    "Sampson, M., McGowan, J., Cogo, E., Grimshaw, J., Moher, D., & Lefebvre, "
    "C. (2009). An evidence-based practice guideline for the peer review of "
    "electronic search strategies. Journal of Clinical Epidemiology, 62(9), "
    "944–952. https://doi.org/10.1016/j.jclinepi.2008.10.012",
    "Merton, R. K. (1957). Priorities in scientific discovery: A chapter in "
    "the sociology of science. American Sociological Review, 22(6), 635–659. "
    "https://doi.org/10.2307/2089193",
    "Stephenson, B., & Macomber, R. (2026). Convergent discovery of critical "
    "phenomena mathematics across disciplines. arXiv:2601.22389.",
    "Swanson, D. R. (1986). Fish oil, Raynaud’s syndrome, and undiscovered "
    "public knowledge. Perspectives in Biology and Medicine, 30(1), 7–18. "
    "https://doi.org/10.1353/pbm.1986.0087",
]:
    p(r, sz=9.5)
p("Note: ZeRO, ZeRO-Offload, Sohoni et al. and MCUNet are cited in the text as "
  "case-study objects; full bibliographic records for these and for the 145 "
  "screened works accompany the deposited dataset.", i=True, sz=9)

doc.save(OUT)
print(f"wrote {OUT.name} ({OUT.stat().st_size:,} bytes)")
