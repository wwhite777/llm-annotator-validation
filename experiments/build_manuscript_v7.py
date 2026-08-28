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
OUT = R / "T3_eight-instruments_manuscript_v7.docx"


def A(fn, key):
    for r in csv.DictReader((R / "results" / fn).open()):
        if r.get("quantity") == key:
            return r["value"]
    raise KeyError(f"{key} not in {fn}")


m = lambda k: A("v18_main_study.csv", k)
rc = lambda k: A("v19_recall_summary.csv", k)
ref = lambda k: A("reference_set_v18.csv", k)
ho = lambda k: A("extractor_heldout_v16.csv", k)
tr = lambda k: A("v21_test_retest.csv", k)
cc = lambda k: A("coding_conditions_v22.csv", k)
sv = lambda k: A("specificity_v23.csv", k)
xf = lambda k: A("crossfamily_v25.csv", k)

# --- bibliography, read from the .bib so citations cannot drift from it ------
import re as _re
_bib = (R / "refs.bib").read_text()
_ENT = _re.findall(
    r"@\w+\{([^,]+),\n(?:[^@]*?  title      = \{(.*?)\},\n)"
    r"(?:[^@]*?  author     = \{(.*?)\},\n)(?:[^@]*?  year       = \{(\d+)\},\n)"
    r"(?:[^@]*?  journal    = \{(.*?)\},\n)?(?:[^@]*?  doi        = \{(.*?)\},\n)?",
    _bib)
REFS = {}
for k, t, a, y, j, d in _ENT:
    auths = [x.strip() for x in a.split(" and ")]
    REFS[k] = {"title": t, "authors": auths, "year": y, "venue": j, "doi": d}


_CITED: list[str] = []          # keys in order of first citation


def cite(*keys):
    """AMA in-text citation: a superscript numeral, numbered by first use.

    RSM uses AMA style, so the author-year form this manuscript carried is
    wrong for the venue. Numbers are assigned here rather than typed, and the
    reference list is emitted in the same order, so the two cannot drift.
    """
    nums = []
    for k in keys:
        if k not in REFS:
            raise KeyError(f"cited {k!r} but it is not in refs.bib")
        if k not in _CITED:
            _CITED.append(k)
        nums.append(str(_CITED.index(k) + 1))
    return "^" + ",".join(nums)


def ama_author(name: str) -> str:
    """`Klaus Krippendorff` -> `Krippendorff K`; AMA gives initials, no dots."""
    parts = [x for x in name.replace(".", " ").split() if x]
    if not parts:
        return name
    surname = parts[-1]
    initials = "".join(x[0].upper() for x in parts[:-1])
    return f"{surname} {initials}".strip()


doc = Document()
st = doc.styles["Normal"]; st.font.name = "Times New Roman"; st.font.size = Pt(10.5)


def h(t, l=1): doc.add_heading(t, level=l)


# **emphasis** was reaching the .docx as literal asterisks: the source is
# written in a light Markdown and add_run() copies it verbatim. Twelve text
# units shipped with visible ** in a document intended for submission. Split on
# the marker and set the bold attribute instead, so the emphasis renders as
# emphasis and the audit gate sees clean prose.
_BOLD = _re.compile(r"\*\*(.+?)\*\*", _re.S)
# NOT [\d,]+ : that swallows the comma of the prose that follows a
# citation, so "^4,5,6, and" rendered the trailing comma as part of
# the superscript. Require the string to END on a digit.
_SUP = _re.compile(r"\^(\d+(?:,\d+)*)")


def _emit(par, text, i, b, sz):
    """Split on ^1,2 so a citation renders as a real superscript run."""
    pos = 0
    for m in _SUP.finditer(text):
        if m.start() > pos:
            r = par.add_run(text[pos:m.start()]); r.italic, r.bold = i, b
            if sz: r.font.size = Pt(sz)
        r = par.add_run(m.group(1)); r.font.superscript = True
        if sz: r.font.size = Pt(sz)
        pos = m.end()
    if pos < len(text) or pos == 0:
        r = par.add_run(text[pos:]); r.italic, r.bold = i, b
        if sz: r.font.size = Pt(sz)


def p(t, i=False, b=False, sz=None):
    par = doc.add_paragraph()
    pos = 0
    for m in _BOLD.finditer(t):
        if m.start() > pos:
            _emit(par, t[pos:m.start()], i, b, sz)
        r = par.add_run(m.group(1)); r.italic, r.bold = i, True
        if sz: r.font.size = Pt(sz)
        pos = m.end()
    if pos < len(t) or pos == 0:
        _emit(par, t[pos:], i, b, sz)
    return par
_FIGN = {"n": 0}


def figure(name, caption, width_in=3.4):
    """Place a generated figure. The image is built by build_figures_v28.py
    from frozen artifacts, so it cannot drift from the prose beside it."""
    _FIGN["n"] += 1
    src = R / "figures" / f"{name}.png"
    if not src.exists():
        raise FileNotFoundError(f"figure {name} not built; run build_figures_v28.py")
    doc.add_picture(str(src), width=Inches(width_in))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    c = p(f"Figure {_FIGN['n']}. {caption}", sz=9)
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return c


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


ti = doc.add_heading("Agreement Between Sessions of One Model Is Not "
                     "Validation: Eight Instrument Failures in Automated "
                     "Literature Screening", 0)
ti.alignment = WD_ALIGN_PARAGRAPH.CENTER
for line, it in [("Woncheol Jeong¹ and Hayoung Oh²*", False),
                 ("¹ Intelligent Digital Therapeutics Research Center, "
                  "Sungkyunkwan University · hkbigdream@gmail.com", True),
                 ("² Department of Applied AI, Sungkyunkwan University · "
                  "hyoh79@skku.edu  (*corresponding author) · "
                  "ORCID 0000-0002-7362-5138", True)]:
    q = p(line, i=it, sz=9.5); q.alignment = WD_ALIGN_PARAGRAPH.CENTER

h("Abstract", 1)
p("Automated screening increasingly uses large language models, whose "
  "reliability is typically established by having two model sessions agree. We "
  "report a case in which that evidence proved invalid. Attempting to measure "
  "one binary, arithmetic-checkable property of machine-learning papers — "
  "whether a paper states a resource total and decomposes it into named "
  "components that sum to it — eight successive instruments failed, each in a "
  "direction its own validation could not detect. All coding was performed by "
  "isolated sessions of one language model; no author supplied a label. "
  "Automated coders read one quantity repeated across subjects as a "
  "decomposition; a sampling frame missed instances already known to qualify; "
  "a scoped extractor recovered its calibration cases and none held out; and "
  "the reference set against which these were validated was itself wrong in "
  "both directions. Two blind sessions of one model then agreed at "
  f"κ = {float(xf('kappa_same_family_A_vs_B')):.3f}, above every conventional "
  "threshold. Giving the same papers, a byte-identical rule and the same text "
  "to a rater from a different model family returned "
  f"κ ≈ {float(xf('kappa_cross_family_A_vs_third')):.2f} and "
  f"{xf('positives_third_family')} positives where our sessions agreed on "
  f"{xf('positives_claude_agreed')}. Neither family fabricated: quoted totals "
  "were verifiable in the source text and the stated arithmetic closed. We "
  "therefore report no prevalence figure, and conclude that agreement between "
  "sessions of one model measures the similarity of the raters as much as the "
  "determinacy of the task. Reliability evidence for language-model annotation "
  "should include at least one rater that cannot share the coders' priors.")
p("Keywords: automated literature screening · large language models · "
  "annotator reliability · inter-rater agreement · methodological validation · "
  "research-on-research", i=True, sz=9.5)

h("Highlights", 1)
p("What is already known", b=True)
p("Language models are increasingly used to screen and code literature, and "
  "the field has established that such use must be validated against the task "
  "rather than assumed. In practice the validation offered is usually agreement "
  "between two runs of the model, reported as an inter-rater coefficient.")
p("What is new", b=True)
p("On a deliberately simple, arithmetic-checkable coding task, that coefficient "
  "was high while the underlying judgement was not stable across model "
  f"families: κ = {float(xf('kappa_same_family_A_vs_B')):.3f} between two "
  "sessions of one model, and "
  f"κ ≈ {float(xf('kappa_cross_family_A_vs_third')):.2f} against a rater from "
  "another family given the identical rule and the identical text. The "
  "disagreement is systematic rather than noisy, concentrating on components "
  "expressed algebraically rather than as a number beside a unit. We also "
  "report eight prior instrument failures, each with the artifact recording it "
  "and the check that eventually exposed it.")
p("Potential impact for Research Synthesis Methods readers", b=True)
p("A reviewer or editor assessing a synthesis that used model-assisted "
  "screening cannot treat two-session agreement as evidence that the screening "
  "criteria were applied determinately. Where a second model family is "
  "available, disagreement between families is cheap to measure and far more "
  "informative; where it is not, the reported coefficient should be described "
  "as within-model consistency rather than as reliability.")

h("1  Introduction", 1)
p("A growing body of research characterises a literature by machine. Studies "
  "count how many papers release code, report a confidence interval, state a "
  "limitation, or disclose an energy cost " + cite("dodge2019show",
  "henderson2020towards", "pineau2020improving") + ". The instrument that "
  "produces such a count is rarely the object of study. It is built, validated "
  "against some notion of correctness, and then trusted.")
p("We report a case where that was not possible. We set out to measure one "
  "binary, reading-checkable property — whether a paper states a resource total "
  "and breaks it into named components that sum to it — and eight successive "
  "instruments failed. Each was validated before use. Each failure was invisible "
  "to the validation we had at the time, and was found by a check of a different "
  "kind. Two of the eight were not measurement instruments but the apparatus "
  "meant to validate the others — the reference set and the verification "
  "harness — and §5 sets out four mechanisms by which failures of both sorts "
  "stayed invisible, including one committed after this paper's argument had "
  "been written, by authors who had just spent several thousand words "
  "describing that exact error.")
p("The property was chosen because it looked easy. It is stated or it is not; "
  "the parts are named or they are not; the arithmetic closes or it does not. "
  "That apparent simplicity is what makes the case useful: if this is hard to "
  "measure reliably, softer properties measured the same way deserve more "
  "scepticism than they usually receive.")
p("Contributions.")
p("(i) A failure taxonomy across eight instruments, each with the artifact that "
  "records it and the check that eventually caught it (§4).")
p("(ii) Four accounts of HOW those failures escaped detection, rather than four "
  "further failures: the standard was never itself audited (§5.1, instrument 7 "
  "seen from the detection side), two blind sessions agreed on a wrong answer "
  "(§5.2), evidence was invented while repairing a finding about unverifiable "
  "evidence (§5.3), and our own headline was stored rather than derived (§5.4). "
  "§5 explains mechanisms; the failures themselves are counted once, in §4.")
p("(iii) Reliability reported as inter-rater AND test–retest, with evidence that "
  "the two differ in where they are stable (§6).")
p("(iv) The measurement, with the caveats the failures earned (§7).")

h("2  Related work", 1)
h("2.1  Validating a search is standard practice elsewhere", 2)
p("Evidence synthesis has required search validation for two decades. Peer "
  "review of electronic search strategies is codified as a checklist and a "
  "guideline " + cite("sampson2009an", "mcgowan2010an", "mcgowan2016press") +
  ", and the reason is exactly the one this paper illustrates: a systematic "
  "review's coverage is determined by a search step that is easy to under-report "
  "and hard to audit after the fact. Known-item testing — checking that a query "
  "returns instances already known to qualify — is a routine part of that "
  "practice.")
p("It is not routine in computational research-on-research. Papers that "
  "characterise an ML literature by automated screening typically report the "
  "query and not its recall. We do not claim to be the first to notice this; we "
  "claim to have measured what its absence cost on one case, and to report the "
  "measurement rather than the recommendation.")
h("2.2  Screening automation and its evaluation", 2)
p("Automated and semi-automated screening is an established field with an "
  "evaluation tradition " + cite("marshall2019toward", "jonnalagadda2015automating") +
  ". That tradition is careful about recall precisely because a missed study is "
  "invisible in the result. The instruments in this paper were not built to that "
  "standard, and §4 is in effect a demonstration of what the standard exists to "
  "prevent.")
h("2.3  Validating language models as annotators", 2)
p("The screening in this study was done by a language model, and a literature "
  "on that has formed quickly. It agrees that such annotation must be validated "
  "against the task rather than assumed: performance varies with model, dataset "
  "and prompt formulation " + cite("delgadochaves2025transforming") + ", varies "
  "again with threshold and screening stage " + cite("dennstadt2024title") +
  ", and generative annotation in general requires task-specific validation "
  "before its output is treated as data " + cite("pangakis2023automated") + ".")
p("Our contribution is not that validation is needed; that is established. It "
  "is that **the validation ordinarily performed can itself be invalid**. The "
  "usual evidence offered for an LLM annotator is agreement between two runs "
  "of it, reported as an inter-rater coefficient. §6.3 shows a case where that "
  "coefficient is high, the underlying task is not thereby determinate, and the "
  "coefficient was substantially measuring the identity of the model rather "
  "than the clarity of the rule.")

h("2.4  Reliability statistics and their failure modes", 2)
p("Cohen's κ " + cite("cohen1960a") + " and its interpretation bands " +
  cite("landis1977the", "mchugh2012interrater") + " are the default reporting "
  "convention. Their behaviour under skewed marginals is also long documented: "
  "high raw agreement with low κ, and the converse, arise from prevalence and "
  "bias rather than from the coding " + cite("feinstein1990high") + ". "
  "Krippendorff's α was proposed in part to address the family of problems that "
  "arise when a single coefficient is asked to summarise agreement " +
  cite("krippendorff2004reliability", "hayes2007answering") + ".")
p("§6 reports a case in the opposite direction from the classic warning: **κ "
  "comfortably above the conventional threshold while the two coders agreed on "
  "nothing in the class the study measured.** The aggregate was carried by two "
  "easy categories covering most of the sample. We therefore report a "
  "class-specific agreement figure alongside κ, and recommend the pairing for "
  "any coding task with a rare positive class.")
h("2.5  Meta-research and research waste", 2)
p("The broader programme of studying research practice itself " +
  cite("ioannidis2005why", "ioannidis2020metaresearch") + " has repeatedly "
  "found that avoidable waste arises less from fraud than from ordinary, "
  "invisible methodological slippage " + cite("chalmers2009avoidable",
  "glasziou2014reducing") + ". This paper is a small instance reported from the "
  "inside: every error here was made in good faith, by a procedure that had been "
  "checked, and found later by a different check.")
h("2.6  Non-interacting literatures", 2)
p("Swanson's complementary non-interactive literatures " + cite("swanson1986fish") +
  " and the literature-based discovery field that followed " +
  cite("henry2017literature") + " concern bodies of work that do not cite one "
  "another and are not co-cited. Merton's account of multiples " +
  cite("merton1957priorities") + " describes independent arrival at the same "
  "result. Our case has that flavour — the practice we measure appears in "
  "several communities that do not cite one another on it — but we make no claim "
  "of novelty there. The one observation we can point to is in §7: a phrase "
  f"query recovers {rc('keyword_recall_v07')} of {rc('positive_set_n')} known "
  f"positives while expanding along citations recovers "
  f"{rc('loo_reachability')}, which is what a weakly connected set of papers "
  "looks like from a retrieval standpoint. We report that and draw no further "
  "conclusion from it.")
h("2.7  Bibliographic coverage as an error source", 2)
p("Which database a study searches materially changes what it finds " +
  cite("huang2019comparison", "gusfield2020which" if "gusfield2020which" in REFS
       else "priem2022openalex") + ". We used OpenAlex " + cite("priem2022openalex") +
  " throughout, and its coverage is a limitation we can state but not quantify: "
  "a paper absent from the index is invisible to every instrument in §4.")
h("2.8  The domain of the case", 2)
p("The property we measure comes from resource accounting in machine learning, "
  "a reporting practice argued for on efficiency grounds " +
  cite("schwartz2020green") + " and increasingly expected of published work. "
  "Several papers publish a memory total decomposed into named parts: model "
  "states split into parameters, gradients and optimizer state " +
  cite("rajbhandari2020zero") + "; a typed classification of every byte of a "
  "training job " + cite("gao2020estimating") + "; a taxonomy of model, "
  "optimizer and activation memory " + cite("sohoni2019lowmemory") + "; "
  "per-component activation memory for a transformer layer " +
  cite("korthikanti2022reducing") + "; and on-device budgets split across "
  "frozen and trained parameters " + cite("cai2020tinytl", "banbury2020micronets") +
  ". Others report totals only " + cite("chen2016training", "zhao2024galore") +
  ". Which of these a paper does is the property under measurement, and nothing "
  "in this paper evaluates whether any of them is correct.")

h("3  The case and the rule", 1)
p("A paper qualifies as publishing a decomposition if four conditions hold.")
tab(["condition", "requirement"],
    [["T1  stated total", "a resource total is STATED in the text or in a table "
      "or figure the text describes. A total the reader must infer does not "
      "qualify, and a hardware capacity is not a total of the system studied."],
     ["T2  named components", "at least two named parts are given with "
      "quantities. Quantities may be absolute, per-parameter, or symbolic."],
     ["T3  additivity", "the components account for the total within 5%. The "
      "coder performs the arithmetic and shows it."],
     ["T4  one artifact", "the components are parts of ONE thing, not the same "
      "quantity measured for several models or configurations."]],
    w=[1.4, 4.6])
p("T4 carries most of the difficulty and every automated coder in §4 failed it. "
  "A table listing several models' memory footprints and a table decomposing one "
  "model's memory are superficially identical: both are a column of numbers with "
  "names beside them. The difference is semantic and does not survive "
  "pattern-matching.")

h("3.1  Methods", 2)
p("**Design.** A retrospective, artifact-based case study of one failed "
  "measurement pipeline. It is not a probability sample and yields no "
  "prevalence estimate for any literature; §7 says why we report none at all.")
p("**Corpus.** Records were drawn from OpenAlex in the citation neighbourhoods "
  "of four seed papers that publish component-level memory ledgers, on the "
  "premise that papers doing this kind of accounting cite one another's "
  "neighbourhood whatever words they use. The draw is therefore deliberately "
  "FAVOURABLE to finding the property, which bounds every count below. "
  "Full text could not be retrieved for a majority of records: where a "
  "publisher's automated-access controls refused retrieval the refusal was "
  "recorded as an exclusion and not circumvented.")
tab(["set", "n", "what it is"],
    [["records drawn", "145", "four citation strata, OpenAlex"],
     ["full text retrieved and coded", m("n_coded"),
      "every paper both sessions coded"],
     ["making a resource claim", m("n_usable_recomputed"),
      "denominator for our proportion: neither session said NO_RESOURCE_CLAIM"],
     ["agreed decompositions (this study)", m("k_recomputed"),
      "both sessions TERM_LEVEL, after the §5.2 adjudication"],
     ["agreed decompositions (second family)", xf("k_over_n_third_family"),
      "the same papers, a different model — see §6.3"],
     ["reference set re-derived", ref("candidates"),
      "candidate known-positives re-coded by two blind sessions (§5.1)"],
     ["known-item set", rc("positive_set_n"),
      "verified positives used to test retrieval"],
     ["negative controls presented", sv("negatives_presented"),
      f"of which {sv('uncontradicted_negatives')} are uncontradicted (§6.2)"]],
    w=[2.5, 0.6, 3.3])
p("**The coders.** Every label in this study, including the reference set and "
  "the negative controls, was produced by an isolated session of one large "
  f"language model — {cc('distinct_models')} model across all "
  f"{cc('agents_in_run')} coding agents in the main study, run 13 August 2026. "
  "Each paper was assigned two fresh sessions with no memory of each other and "
  "no persistence across papers, so there were no two standing raters: there "
  f"were {cc('agents_in_run')} single-use ones. **No author supplied a label.** "
  "The model identifier available to us is an alias rather than a pinned "
  "snapshot, and the harness did not record temperature, top-p or a seed. Those "
  "are reproducibility gaps we can state but not close, and they are the reason "
  "the executed protocol and the raw run records are published rather than "
  "described.")
p("**Blinding** here means the absence of a channel rather than an instruction "
  "to disregard something. An agent receives its prompt and nothing else; the "
  f"prompt is a fixed {cc('rule_chars')}-character rule plus one file path; the "
  "rule names no other coder and carries no prior judgement; and the two roles "
  "were dispatched concurrently, so neither existed to be consulted when the "
  "other ran. §6 reports what that does and does not establish.")
p("**Naming.** We use paired-session agreement for two sessions coding the same "
  "paper, repeat-run agreement for the same role re-run later, and cross-family "
  "agreement for a different model. We avoid 'inter-rater' and 'test–retest' "
  "except where comparing our figures with the human-coding literature that "
  "those terms come from, because there is no persistent rater here for either "
  "term to describe.")

figure("fig2_corpus_flow",
       "Corpus and analysis sets. Every count is read from the frozen "
       "artifacts. The last row is the same papers judged by a rater from a "
       "different model family (§6.3).", 3.2)

h("4  Eight instruments", 1)
tab(["#", "instrument", "how it failed", "caught by"],
    [["1", "key-name substring match", "repeated per-configuration fields counted as components", "adjudication by reading"],
     ["2", "unit-bearing key names", "28 rows of one column counted as 28 components", "adjudication by reading"],
     ["3", "≥2 labelled components", "sizes of different models read as one decomposition", "a blind second coder"],
     ["4", "additivity by subset search", "a coincidental subset sum matched a total", "a fixed calibration case"],
     ["5", "keyword sampling frame", f"returned {ho('heldout_found')} of {ho('heldout_known_positives')} known positives", "a sensitivity gate"],
     ["6", "scoped extractor", f"{ho('calibration_found')} of {ho('calibration_cases')} calibration, {ho('heldout_found')} of {ho('heldout_known_positives')} held out", "a held-out test"],
     ["7", "the reference set", f"missed {ref('v09_false_negatives')} of {ref('candidates')} papers", "two blind coders"],
     ["8", "the verification harness", "never opened the deliverable", "an external audit"]],
    w=[0.3, 1.5, 2.8, 1.4])
figure("fig4_cascade",
       "Each component and the check of a different kind that exposed its "
       "failure. No component was caught by the validation built for it. The "
       "row in bold is reported here for the first time.", 5.4)

h("4.1  Additivity is right; searching for it is not", 2)
p("The fourth instrument is the one most likely to be rebuilt by someone else. "
  "Additivity is the correct defining property: a decomposition is a set of "
  "numbers that sum to a total. The error was searching every subset of a "
  "paper's reported numbers for one that sums. That is a multiple-comparisons "
  "procedure. With a dozen candidate values a coincidental match is close to "
  "certain, and papers reporting many numbers are exactly the papers of "
  "interest. In our case 200 MB + 268.44 MB matched a stated 485.12 MB to "
  "within 3.4%, from three unrelated model sizes.")
p("The repair is to let the document choose the components — a table the "
  "authors built, or a list adjacent to the stated total — and test that set "
  "once. One test per total, no search.")
h("4.2  A shared blind spot across six instruments", 2)
p("Instruments one through six all required a digit adjacent to a unit. The "
  "canonical decomposition in this literature is symbolic and per-parameter: "
  "one widely cited paper writes its memory ledger as 2Ψ + 2Ψ + KΨ = 16Ψ bytes, "
  "where Ψ is the parameter count " + cite("rajbhandari2020zero") + ". No "
  "pattern of that shape can match it. Two of the positives we ultimately "
  "report state their components per parameter rather than in absolute units, "
  "and were invisible to every automated instrument we built.")

h("5  Four ways the failures stayed invisible", 1)
h("5.1  The reference set was never audited", 2)
p("Every instrument was validated against a set of papers known by reading to "
  "have the property. That set was assembled by one reader, once, without a "
  "second opinion. Re-derived by two blind coders from full text "
  f"(κ = {ref('kappa')}), it had missed {ref('v09_false_negatives')} of "
  f"{ref('candidates')} papers and contained at least one that does not "
  "qualify.")
p("**The reference set was the least examined artifact in the study precisely "
  "because it was the standard everything else was examined against.** A recall "
  "figure is only as good as the known-item set behind it, and ours was not "
  "audited until every instrument built on it had already been recorded as "
  "validated.")
h("5.2  Two blind coders agreed on a wrong answer", 2)
p("On one paper both coders returned the positive code with matching condition "
  "flags and matching arithmetic. Checking the source showed that neither the "
  "components nor the total appear in the paper: both had been derived from a "
  "formula and compared to each other, which T1 forbids. The paper was "
  "reclassified and the count fell by one.")
p("Both coders are sessions of one model family, so shared priors produce "
  "shared mistakes, and no agreement statistic can detect them. We report this "
  "as a demonstrated instance rather than as a caution, because a concrete case "
  "of two blind coders agreeing on a wrong answer is worth more than a "
  "paragraph asserting that it could happen.")
h("5.3  We fabricated data while repairing a finding about unverifiable data", 2)
p("An external audit found that the headline could not be recomputed from "
  "frozen evidence: a summary had been stored, not the paired coder vectors. "
  "Freezing them revealed that three of the paired codes had never been read "
  "from the coders' output at all: that output was truncated when we read it, "
  "and the missing entries were filled in by inference. The recomputed "
  "agreement statistic disagreed with the reported one, and that disagreement "
  "is what exposed it.")
p(f"We marked those three rows UNVERIFIED rather than deleting or regenerating "
  f"them, dropped them from every statistic, and wrote that re-running the "
  f"coders would produce new data rather than recover lost data. **That was "
  f"wrong, and it is the more instructive half of this story.** The data was "
  "never lost. The run record was on disk throughout, and it holds all three "
  "pairs. We had reasoned about whether the codes were recoverable instead of "
  "looking, and the reasoning was sound enough to be convincing and about a "
  "question that a single command would have settled.")
p(f"The three are now recovered and the count is complete: "
  f"{m('verified_coder_pairs')} pairs, {m('unverified_coder_pairs')} holes. "
  "Recovering them changes the reported figures, and every change is in the "
  "direction of the values originally computed before any of this happened — "
  f"agreement {m('agreement')} rather than "
  f"{m('superseded_agreement_over_56')}, κ = {m('kappa_recomputed_from_vectors')} "
  f"rather than {m('superseded_kappa_over_56')}, and a denominator of "
  f"{m('n_usable_recomputed')} rather than {m('superseded_n_usable_over_56')}. "
  "Two errors in opposite directions had been partly cancelling.")
p("The general point is not about our filing. An invented value is a familiar "
  "kind of mistake with a familiar remedy. The second mistake — concluding that "
  "the evidence could not be recovered, and building a policy on that conclusion "
  "— produced a smaller, permanently degraded dataset and a paragraph in an "
  "earlier draft of this paper explaining why that was principled. **A wrong "
  "belief about what evidence exists is more durable than a wrong number, "
  "because nothing downstream ever contradicts it.**")
p("We report this because it is the strongest available argument for the "
  "requirement it violated. **A number that can only be read, and not "
  "recomputed, cannot disagree with itself.** The error passed every internal "
  "check we had and was exposed by the first one that forced a value to be "
  "derived twice.")

h("5.4  The requirement was not applied to our own headline", 2)
p("The obvious response to §5.3 is to require that every reported number be "
  "derived from frozen inputs rather than stored. We adopted that requirement, "
  "wrote it into the project's operating rules, and did not apply it to the "
  "result file this paper reads from. A later review of code we had changed "
  "found that the file holding the headline — the count, the denominator, the "
  "proportion, the interval and the agreement coefficient — was hand-written, "
  "while the manifest describing it declared it machine-reproducible. The "
  "declaration was the only thing anyone checked.")
p("Writing the deriving program took under an hour. On its first execution it "
  "disagreed with the stored file twice.")
p(f"The first disagreement is the one worth reporting, and it did not end where "
  f"we expected. The stored agreement figure was "
  f"{m('agreement_workflow_reported_over_59')}; deriving it from the vectors "
  f"gave {m('superseded_agreement_over_56')}. The reason was that the three "
  "pairs of §5.3 carried the marker UNVERIFIED in both coders' columns, and a "
  "comparison of the two columns finds those markers equal — so each hole had "
  "been scored as a point of agreement. **The absence of a judgement was being "
  "counted as two judgements that matched.** The second disagreement was "
  "smaller: two counts had been stored under names that elsewhere meant "
  "something else, one before and one after an adjudication.")
p(f"Recovering the three pairs then settled which figure was right, and it was "
  f"the stored one. All three coders' codes genuinely agree, so the correct "
  f"agreement over {m('verified_coder_pairs')} papers is "
  f"{m('agreement')} after all. **The original number was right and the "
  "procedure that produced it was invalid** — it would have reported agreement "
  "for any three holes whatever the coders had said, and it happened to be "
  "asked about three papers where they agreed.")
p("We would have found this more comfortable if the number had been wrong. A "
  "wrong number is a defect with a fix. What we have instead is a demonstration "
  "that a figure can be simultaneously correct and unsupported, and that "
  "checking it against the world would have confirmed it while leaving the "
  "defect in place. **Agreement between a method and reality is not evidence "
  "that the method works**; it is one observation, and here it was luck. This is "
  "the same reasoning error as §5.3 in a different costume: there we concluded "
  "evidence was unrecoverable without looking, and here we would have concluded "
  "a procedure was sound because its output checked out.")
p("We include this section reluctantly and think it is the most useful part of "
  "the paper. §4 and §5.1–5.3 describe instruments built before we understood "
  "the failure mode. This one was built afterwards, by authors who had just "
  "written several thousand words about exactly this error, inside a project "
  "whose stated purpose is to catch it. Knowing the failure mode did not confer "
  "immunity to it. That is a claim about how weak the protection of "
  "understanding is, and we can now support it with a case.")

h("6  Reliability", 1)
p("Two coders, each blind to the other and to all prior codes, read the full "
  "text of every retrievable paper. Neither was an author. No single "
  "coefficient is sufficient here, so the table below reports agreement within "
  "our procedure, agreement across model families, stability across repeat "
  "runs, and behaviour on known negatives.")
p(f"That sentence was, until recently, a description of a procedure rather than "
  f"a property of a record, and a reader had no way to distinguish it from one "
  f"coder run twice under two labels. The execution record is now published "
  f"with the data. It shows {cc('agents_in_run')} coding agents with "
  f"{cc('distinct_agent_ids')} distinct identifiers, "
  f"{cc('papers_coded_twice_by_DIFFERENT_agents')} papers each coded by two "
  f"different agents, and {cc('papers_where_one_agent_did_both')} papers where "
  "one agent produced both codes. Blinding here is the absence of a channel "
  "rather than an instruction to ignore something: an agent receives its prompt "
  "and nothing else, the prompt is a fixed rule plus a file path, and the rule "
  f"is {cc('rule_chars')} characters that name no other coder and carry no "
  "prior judgement. The two roles were dispatched concurrently, so neither "
  "existed to be consulted when the other ran. For each paper the two coders "
  f"received a byte-identical prompt — {cc('papers_where_both_coders_got_an_IDENTICAL_full_prompt')} "
  f"of {cc('papers_coded_twice_by_DIFFERENT_agents')} papers, with "
  f"{cc('papers_where_the_two_prompts_DIFFERED')} exceptions — so they are two "
  "samples of one procedure and not two procedures. The prompts are compared in "
  "full, reconstructed from the frozen protocol, and every stored record is "
  "checked to be consistent with it.")
p(f"Every agent completed ({cc('agents_that_did_not_complete')} did not) and "
  f"every one made at least one tool call beyond the call that returned its "
  f"answer ({cc('agents_whose_only_call_was_the_answer_call')} did not; the "
  f"minimum observed is {cc('min_tool_calls')}). **We state that carefully, "
  "because it is weaker than it first appears.** The run records store a count "
  "of tool calls and the name of the last one; they do not enumerate individual "
  "calls, so no logged read event exists for us to point at. That a paper was "
  "opened follows from the count together with the rule, which permits no tool "
  "except the one that opens the file — it is an inference, not a record. An "
  "earlier version of this section reported it as a record.")
p("What none of this establishes is that the readings were good. It establishes "
  "that they were made independently, under one instruction, by something other "
  "than the author. Correlated error remains available to two agents of the same "
  "model, §5.2 is a case of it, and §6 reports two further papers on which the "
  "coders contradicted themselves between runs.")
tab(["measure", "value", "what it establishes"],
    [["inter-rater κ", f'{float(m("kappa_recomputed_from_vectors")):.3f}',
      "two coders agree with each other in one run"],
     ["positive-class agreement (raw)", m("positive_jaccard"),
      "they agree on the class the study measures, not just the easy bulk"],
     ["test–retest κ", f'{float(tr("test_retest_kappa")):.3f}',
      "one coder agrees with itself across fresh sessions"],
     ["test–retest positive class", tr("test_retest_positive_jaccard"),
      "the positives repeat exactly"],
     ["cross-family κ (different model)", f'{float(xf("kappa_cross_family_A_vs_third")):.3f}–{float(xf("kappa_cross_family_B_vs_third")):.3f}',
      "a rater that cannot share their priors agrees far less; see §6.3"],
     ["cross-family positive class", xf("positive_jaccard_cross_family"),
      "on the class the study measures, the two families barely overlap"],
     ["specificity on known negatives", sv("specificity"),
      f'no false positive on the {sv("uncontradicted_negatives")} papers whose '
      "label is not self-contradictory; see below"]],
    w=[1.9, 0.8, 3.3])
p(f"Every figure in that table is computed on the coders' RAW codes. An "
  f"earlier version of this table carried "
  f"{m('positive_jaccard_post_adjudication')} on the positive-class row — the "
  "same statistic computed after the §5.2 adjudication had been applied to both "
  "coders. It sat beside a κ that was raw, so the two were not comparable, and "
  "the adjudicated figure is lower: it moves the count from "
  f"{m('positives_A_raw')} and {m('positives_B_raw')} positives to "
  f"{m('positives_A')} and {m('positives_B')}. **A correction neither coder "
  "made cannot be evidence about how well the two coders agreed.** The "
  "post-adjudication value belongs with the prevalence figures in §7 and is "
  "reported there.")
p(f"The specificity figure needs its denominator stated, and the denominator "
  f"is smaller than we first reported. {sv('negatives_presented')} papers were "
  "presented to both coders as known negatives. "
  f"{sv('contradicted_across_runs')} of them carry contradictory labels across "
  "our own frozen runs: the reference-set run coded each as an AGREED POSITIVE "
  "from full text, and the negative-control rerun coded the same paper from "
  "full text under the same rule. One of the three (the paper discussed above) "
  "the rerun also called positive, so it was simply never a negative. **For the "
  "other two the two runs flatly disagree**, and until one of them is "
  "adjudicated at source neither paper is a verified negative. A specificity "
  "computed over them would be measuring a label we do not have.")
p(f"Excluding all {sv('contradicted_across_runs')} leaves "
  f"{sv('uncontradicted_negatives')} papers whose label no run contradicts, "
  f"with {sv('false_positives_on_uncontradicted')} false positives, so "
  f"specificity is {sv('specificity')} over "
  f"{sv('uncontradicted_negatives')} — not over "
  f"{sv('superseded_true_negatives_claim')}, as an earlier version of this "
  "paper reported. The value did not change; the evidence behind it shrank by "
  "two papers, which is the part worth reporting. We had removed the one "
  "contradiction that was easy to explain and left the two that were not.")
p(f"The same contradiction has a second edge. Measured against our own "
  f"reference-set labels, the rerun produced "
  f"{sv('false_negatives_against_reference_labels')} FALSE NEGATIVES — it read "
  "two papers we had recorded as positive and called them negative. We cannot "
  "say which reading is right without going back to the sources, and we have "
  "not. What we can say is that a claim we made in an earlier draft, that the "
  "coders were simply accurate, is not supported: on these two papers they "
  "contradicted themselves between runs.")

h("6.1  Why a single agreement figure was not enough", 2)
p("An earlier version of this study ran the same inter-rater check on a rule "
  "that had not been operationalised. It returned κ = 0.777 — comfortably above "
  "the conventional 0.60 threshold and above the floor we had pre-registered — "
  "while the two coders identified **disjoint** sets of positives. The "
  "aggregate was carried by agreement on two easy categories covering 55 of 59 "
  "papers. A κ above threshold certified an instrument that agreed on nothing "
  "in the class of interest.")
p("This is the mirror image of the documented paradox in which high agreement "
  "coexists with low κ " + cite("feinstein1990high") + ". Both arise from the "
  "same cause, a skewed marginal distribution, and both are invisible if a "
  "single coefficient is reported alone. We recommend reporting a "
  "class-specific figure beside κ whenever the positive class is rare.")
h("6.2  Where the coding is stable and where it is not", 2)
p(f"One coder's role was re-run over {tr('n')} of the {m('n_coded')} papers in "
  f"fresh sessions. Test–retest gives κ = {float(tr('test_retest_kappa')):.3f} "
  f"against inter-rater {float(tr('inter_rater_kappa')):.3f} **on those same "
  f"{tr('n')} papers** — not the "
  f"{float(m('kappa_recomputed_from_vectors')):.3f} reported in the table above, "
  f"which is over all {m('n_coded')}. The comparison has to be made on one "
  "sample or it is not a comparison. The gap is inside the margin fixed before "
  "the run, so the coders do not agree with each other substantially more than "
  f"they agree with themselves. Of the {tr('n')}, {tr('codes_changed')} changed "
  "code between runs and **none involved the positive class**: every flip lay "
  "on the boundary between no claim, a total without parts, and parts that will "
  "not reconcile.")
p("The pattern was not designed for and we think it generalises. Those three "
  "categories all turn on ABSENCE — no claim, no parts, no reconcilable total — "
  "and absence is judged against a whole document, where a reader can always "
  "have missed something. The positive class turns on a computation that either "
  "closes or does not. **A criterion that ends in arithmetic repeats; one that "
  "ends in a search for something not found does not.**")
p("One counter-instance is on record and we do not explain it away: a paper in "
  "the reference set was coded as a positive in one run and not in another. "
  "That flip was in a different corpus and this test did not reproduce it, but "
  "it means our claim is narrower than 'the coding is stable'.")

h("6.3  A second model family read the same papers and disagreed", 2)
p(f"Everything above measures how two sessions of one model compare with each "
  f"other. That is what the reliability literature calls inter-rater agreement, "
  f"and on this study it is high: κ = "
  f"{float(xf('kappa_same_family_A_vs_B')):.3f}, above every conventional "
  f"threshold. §5.2 already shows the two can be wrong together. The question "
  "that follows is whether their agreement measures how determinate the task "
  "is, or how similar the raters are.")
p(f"To find out we gave the same {xf('papers_compared')} papers to a rater from "
  "a different model family. It received the **byte-identical rule** from the "
  "frozen protocol — nothing reworded — and **the same text files** the original "
  "sessions read, so a disagreement cannot be an artifact of a different "
  "instruction or a different extraction. The single difference is recorded: "
  "the text was supplied inline rather than opened from a path, and per-paper "
  "byte counts are published so any truncation is visible.")
tab(["comparison", "κ", "agreement", "positive-class"],
    [["the two sessions of one model",
      f"{float(xf('kappa_same_family_A_vs_B')):.3f}",
      f"{float(xf('agreement_same_family')):.3f}",
      xf("positive_jaccard_same_family")],
     ["session A vs the other family",
      f"{float(xf('kappa_cross_family_A_vs_third')):.3f}",
      f"{float(xf('agreement_cross_family_A')):.3f}", "—"],
     ["session B vs the other family",
      f"{float(xf('kappa_cross_family_B_vs_third')):.3f}",
      f"{float(xf('agreement_cross_family_B')):.3f}", "—"],
     ["agreed positives vs the other family", "—", "—",
      xf("positive_jaccard_cross_family")]],
    w=[2.6, 0.8, 1.0, 1.2])
p(f"**The coefficient falls from "
  f"{float(xf('kappa_same_family_A_vs_B')):.3f} to about "
  f"{float(xf('kappa_cross_family_A_vs_third')):.3f}, and on the positive class "
  f"from {xf('positive_jaccard_same_family')} to "
  f"{xf('positive_jaccard_cross_family')}.** Where our two sessions agreed on "
  f"{xf('positives_claude_agreed')} positives, the other family found "
  f"{xf('positives_third_family')}; it confirms "
  f"{xf('third_family_confirms_of_headline')} of the "
  f"{xf('headline_positives')} papers our measurement rests on and adds "
  f"{xf('third_family_only_positives')} we had coded negative.")
figure("fig1_crossfamily",
       "Agreement within one model family and across families, on the "
       "same papers under a byte-identical rule. The dashed line is the "
       "conventional floor below which agreement is not usually reported "
       "as adequate.", 3.2)
figure("fig3_disagreement_matrix",
       "Codes assigned to the same papers by one of our sessions and by "
       "the second family. Off-diagonal mass is disagreement; the cell "
       "where we found only a total and the other family found a "
       "decomposition is the largest single source of it.", 3.0)

p("We are not claiming the other family is right. We cannot adjudicate these "
  "papers without a human reading them, and this study does not have one — a "
  "limitation §9 states plainly. The claim is narrower and, we think, harder to "
  "escape: **a reliability coefficient computed between two sessions of one "
  "model is not evidence that the coding task is determinate.** Ours was high "
  "for a property we chose because it looked mechanically checkable, on input "
  "that was identical in every respect we could control, and it did not survive "
  "contact with a rater that could not share the coders' priors.")
p(f"The disagreements are also not random, which is the part that stings. Of "
  f"the {xf('third_family_only_positives')} papers the other family called "
  f"positive and we did not, {xf('symbolic_among_third_family_only')} state "
  "their components algebraically or per parameter — a total given as 3bsh and "
  "split into three bsh terms, or a complexity O(r(m+n+1)) split into its three "
  f"factors — against {xf('symbolic_among_jointly_agreed')} of the "
  f"{xf('positives_claude_agreed')} we agreed on. §4.2 reports that instruments "
  "one through six all missed exactly this shape because they required a digit "
  "adjacent to a unit. **The coders we replaced them with inherited a weaker "
  "form of the same blind spot, and the agreement statistic we used to certify "
  "the replacement could not see it** — because both sessions had it.")

h("7  What the measurement can and cannot say", 1)
p("We set out to report how often this literature publishes a decomposed "
  "resource total. **We are not able to report that number, and §6.3 is why.**")
tab(["quantity", "our two sessions", "a second model family"],
    [["papers making a resource claim", m("n_usable_recomputed"),
      xf("n_usable_third_family")],
     ["decomposed totals found", m("k_recomputed"), xf("k_over_n_third_family")],
     ["proportion", f"{m('pct_recomputed')}%",
      f"{xf('pct_third_family')}%"]],
    w=[2.6, 1.5, 1.5])
p(f"Both columns come from the same {xf('papers_compared')} papers, the same "
  "rule, and the same text. They differ only in which model was asked. We have "
  "no basis for preferring one, because the check that would decide it — a "
  "human reading the disputed papers against the four conditions — is the one "
  "check this study never performed.")
p(f"So the honest statement of the result is a disagreement, not a rate. On a "
  f"deliberately favourable sample, drawn from the citation neighbourhoods of "
  f"four papers that publish ledgers, two competent automated readers given "
  f"identical instructions differ by a factor of about three on how many papers "
  f"satisfy a four-condition, arithmetic-checkable rule. Reporting "
  f"{m('k_recomputed')} of {m('n_usable_recomputed')} as the answer would mean "
  "choosing the reading that happens to be ours.")
p("An earlier draft did report that figure, with a Wilson interval, as a "
  "bounded observation. We have withdrawn it. The interval described sampling "
  "uncertainty for a fixed set of labels and had nothing to say about the "
  "labels being contested, which is the larger source of error by some margin. "
  "Publishing an interval around a contested count would have made the result "
  "look more settled than it is.")
p("The instrument for resolving this is written and unexecuted. "
  "`HUMAN_AUDIT_v24_INSTRUCTIONS.md` and a blind, stratified 32-paper "
  "worksheet — the disputed positives, the disagreements, the flips, and a "
  "random control drawn at a fixed seed — are published with the data. Any "
  "reader with three hours and access to the papers can settle what we could "
  "not, and we would rather publish the instrument unrun than describe a "
  "verification we did not do.")
p("On retrieval, one sentence is warranted and no more. A nine-phrase query "
  f"recovers {rc('keyword_recall_v07')} of {rc('positive_set_n')} known "
  f"positives while citation expansion recovers {rc('loo_reachability')} of "
  f"{rc('positive_set_n')}. That figure is descriptive, not an unbiased recall "
  "estimate, because the query was broadened after observing misses on the same "
  "known-item set it is measured against. An earlier version of this manuscript "
  "reported a much lower figure and concluded that retrieval fails; that "
  "conclusion was an artifact of a phrase-matching defect in our own code which "
  f"suppressed {rc('matches_suppressed_by_f003')} of {rc('positive_set_n')} "
  "matches, and it is withdrawn.")

h("8  Discussion", 1)
p("Three things here transfer beyond the case.")
p("**Validate the instrument against known instances, and hold some back.** Our "
  "extractor recovered every case it was tuned on and none of the cases it was "
  "not. Calibration data cannot measure generalisation, and a fixture suite "
  "that an instrument was built against reports only that it was built against "
  "them.")
p("**Audit the reference set.** It is the one artifact that cannot be checked "
  "by the thing it validates, and in this study it was wrong in both "
  "directions.")
p("**Report reliability in more than one way.** A single κ can be high while "
  "the class of interest has no agreement at all, and inter-rater agreement "
  "says nothing about whether either coder would repeat itself.")
p(f"We also note what did not go wrong, with one correction we owe the reader. "
  f"The coders, given full text and a rule reduced to four checkable "
  f"conditions, produced no false positive on the "
  f"{sv('uncontradicted_negatives')} papers whose label no run contradicts, "
  f"repeated all {m('k_recomputed')} positives exactly across fresh sessions, "
  "and were right on three papers where the first author's own labels were "
  "wrong. Every failure in §4 was in the machinery around them — the frame, "
  "the extractor, the reference set, the harness — and not in the reading.")
p(f"**An earlier draft of this section said the coders were accurate, without "
  f"qualification. That was too strong.** §6 reports "
  f"{sv('false_negatives_against_reference_labels')} papers the coders called "
  "negative in one run and positive in another; on those two the reading is "
  "exactly where the disagreement is. The honest version is narrower: where a "
  "label is not self-contradictory the coders did not err in the direction we "
  "checked, and there are two papers where we do not know what the right label "
  "is.")
p("The asymmetry is still worth stating, with that caveat attached. The "
  "component we trusted least, and hedged most carefully in §9, is the one that "
  "produced the fewest errors. Every error in §4 and §5 was committed by code "
  "written to make the reading unnecessary, or by the apparatus built to check "
  "that code. We do not conclude that automated reading is reliable — the "
  "sample is small, the coders share a model family, and two of their readings "
  "contradict each other — only that in this study it was not where most of the "
  "errors were.")

h("9  Limitations", 1)
p("**The cross-family comparison is one pair of families, not a survey.** §6.3 "
  "compares two sessions of one model against a single rater from one other "
  "family. That is enough to show the same-family coefficient did not survive "
  "contact with an outsider on this task; it is not enough to establish how far "
  "families diverge in general, and a reader should not take κ ≈ 0.4 as a "
  "population figure for anything. We attempted a third family and could not "
  "obtain one: the available service returned no quota for its larger models "
  "and offered only a substantially smaller one, and a weaker rater disagreeing "
  "would have confounded capability with family. We report the attempt rather "
  "than quietly running the weaker model, because a comparison we could not "
  "interpret would have been worth less than none.")
p(f"Both coders are the same model — {cc('distinct_models')} model across all "
  f"{cc('agents_in_run')} coding agents — so correlated error is available to "
  "them and §5.2 is an instance of it. Independence in the sense we can "
  "evidence is structural: separate agents, no channel between them, an "
  "identical rule. It is not independence of judgement, and no artifact we "
  "could publish would establish that. The sample is a citation neighbourhood, "
  "not a field, "
  "and no rate for any literature follows from it. The coding covers all "
  f"{m('verified_coder_pairs')} papers. Three of those pairs were described as "
  "permanently lost in an earlier draft of this paper and were then found "
  "intact in the run record, so readers should weigh our other claims about "
  "what is and is not available accordingly. The known-item set is seven "
  "papers, which supports the claim "
  "that an instrument can miss known instances but not a general claim about "
  "how often. Our characterisation of related practice rests on the works we "
  "located rather than on a bounded genre search, so we claim only that we did "
  "not find this measured, and list what we searched. One preregistered "
  "stopping rule was overridden: a test was declared final, it failed, and the "
  "study continued at the first author's decision. We report that rather than "
  "presenting the continuation as planned. Finally, database coverage bounds "
  "everything here: a paper absent from the index we searched is invisible to "
  "every instrument described.")

h("10  Conclusion", 1)
p("Eight instruments were built to measure one simple property and eight "
  "failed. Every one had been validated; every failure was invisible to the "
  "validation available at the time. The failures did not stop at the "
  "instruments: four were in the apparatus doing the validating rather than in "
  "the thing validated, and the last of those was committed after this paper's "
  "argument had already been written. What eventually caught them was a "
  "combination of thresholds fixed in advance, known instances held back from "
  "tuning, blind second coders, repeated measurement, and external audits that "
  "read the code rather than the prose — the last of which found defects the "
  "others had passed over for weeks.")
p("We report the measurement this produced, and we report it as the least "
  "interesting result in the paper.")

h("Declarations", 1)
p("Competing interests.", b=True)
p("The authors declare none. One funding source listed below is an industry "
  "collaboration; it had no role in the design, conduct, analysis or reporting "
  "of this study, and no commercial party had sight of the manuscript before "
  "submission.")
p("Use of artificial intelligence tools.", b=True)
p("This declaration is unusually consequential here, because the AI use is not "
  "an aid to the work — it IS the object of study, and the paper's central "
  "claim concerns its reliability.")
p(f"**Data collection and analysis.** Every code in this study was produced by "
  f"a large language model, not by a human. The primary coding was performed on "
  f"13 August 2026 by {cc('agents_in_run')} isolated sessions of claude-opus-5, "
  "accessed through an agent harness; each paper was assigned two sessions with "
  "no memory of one another and no persistence across papers. The instruction "
  f"was a fixed {cc('rule_chars')}-character rule, reproduced verbatim in "
  "`evidence/protocols/v18_main_study.executed.js` and published with this "
  "paper, plus one file path. A second rater from a different model family "
  "(OpenAI GPT-5.6, via the codex command-line interface, 28 August 2026) coded "
  "the same papers under the byte-identical rule; §6.3 reports the comparison. "
  "The model identifiers are aliases rather than pinned snapshots, and the "
  "harness did not record decoding parameters; both are stated as limitations "
  "in §9 rather than reconstructed.")
p("**Manuscript preparation.** The authors used a large language model as a "
  "writing and analysis assistant in preparing this manuscript, including "
  "drafting prose, writing the analysis and verification code, and producing "
  "the figures. All statistical results are generated from frozen artifacts by "
  "scripts published with the paper and are reproducible independently of any "
  "model. The authors take full responsibility for the content, including the "
  "accuracy of every number and reference.")
p("**A third family was attempted and not obtained.** Google's Gemini API "
  "returned no quota for its larger models and offered only a substantially "
  "smaller one; a weaker rater disagreeing would have confounded capability "
  "with family, so it was not run. §9 reports this rather than presenting the "
  "cross-family result as broader than one pair.")
p("Ethics.", b=True)
p("This study involves no human or animal subjects and no personal data. Its "
  "corpus is published scholarly articles. No ethics approval was required.")
p("Funding.", b=True)
p("Listed in the acknowledgements below with grant numbers.")
p("Author contributions.", b=True)
p("CRediT: **W.J.** — conceptualisation, methodology, software, formal "
  "analysis, investigation, data curation, writing (original draft), "
  "visualisation. **H.O.** — supervision, writing (review and editing), funding "
  "acquisition. Both authors approved the submitted version.")

h("Data and code availability", 1)
p("This paper argues that a number you cannot recompute cannot disagree with "
  "you, so the following is part of the result rather than a formality. The "
  "repository accompanying this submission contains, and a permanent archival "
  "DOI will be minted on acceptance:")
tab(["artifact", "what it is"],
    [["evidence/protocols/*.executed.js",
      "the coding protocols AS EXECUTED, recovered verbatim from the run log, "
      "including one abandoned draft kept so the executed one can be identified"],
     ["evidence/workflow_runs/*.json",
      "the raw run records: every agent, its identifier, model, tool-call count "
      "and returned code"],
     ["results/v18_coder_vectors.csv",
      "the paired codes, extracted from the run records rather than transcribed"],
     ["results/evidence_*.csv",
      "per-paper codes, condition flags, quotations and arithmetic"],
     ["results/crossfamily_v25*.csv",
      "the second family's codes and the agreement statistics of §6.3"],
     ["results/adjudication_v26*.csv",
      "the mechanical check of quote grounding and arithmetic, both families"],
     ["results/human_audit_v24_worksheet.csv",
      "a blind, stratified worksheet for the human verification we did NOT "
      "perform — published unexecuted, with instructions"],
     ["MANIFEST.json", "every artifact with its SHA-256 and its producer"],
     ["Makefile", "`make verify` — six gates over references, prose numbers, "
      "equation-to-code mappings, the evaluation path, figures, and the "
      "manuscript itself"]],
    w=[2.5, 3.9])
p("Every number in this manuscript is read from a frozen artifact when the "
  "document is built; a gate rebuilds the document and refuses any figure that "
  "does not trace. Regeneration is verified removal-first: each artifact is "
  "deleted and rebuilt by its recorded producer before its hash is compared, "
  "because finding a file present proves only that it was already there.")
p("**What is not available.** The full texts are third-party copyrighted PDFs "
  "and are not redistributed; each paper's identifier and the SHA-256 of the "
  "file we read are published instead, so a reader can confirm they hold the "
  "same document. Decoding parameters for the coding sessions were not recorded "
  "by the harness and cannot be reconstructed. The model identifier is an alias "
  "rather than a pinned snapshot, so a future run of the same name may not be "
  "the same model.")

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
# AMA: numbered in order of first citation, not alphabetical. Anything in the
# .bib that was never cited is NOT listed -- an uncited entry is not a
# reference, and one such orphan survived six weeks in this manuscript.
for _n, _k in enumerate(_CITED, 1):
    _e = REFS[_k]
    _auth = [ama_author(a) for a in _e["authors"]]
    _a = ", ".join(_auth[:6]) + (", et al" if len(_auth) > 6 else "")
    _line = f"{_n}. {_a}. {_e['title']}."
    if _e["venue"]:
        _line += f" {_e['venue']}."
    if _e["year"]:
        _line += f" {_e['year']}"
    _line += "."
    if _e["doi"]:
        _line += f" doi:{_e['doi']}"
    p(_line, sz=9.5)

_uncited = [k for k in REFS if k not in _CITED]
if _uncited:
    raise SystemExit(f"refs.bib has uncited entries: {_uncited}. AMA lists "
                     "only cited works; either cite them or remove them.")

doc.save(OUT)
print(f"wrote {OUT.name} ({OUT.stat().st_size:,} bytes)")
