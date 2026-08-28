export const meta = {
  name: 't3-f016-negatives-both-coders',
  description: 'Re-run the eight verified negatives through BOTH main-study coders',
  phases: [
    { title: 'CoderA', detail: '8 negatives, full text' },
    { title: 'CoderB', detail: '8 negatives, independently' },
    { title: 'Specificity', detail: 'false-positive rate per coder and agreed' },
  ],
}

const RULE = `Read the file named at the end with the Read tool. It is the full text of one academic paper. Use ONLY the Read tool. Do not search the web. Do not look the paper up.

Decide whether this paper publishes a RESOURCE DECOMPOSITION, by applying four tests:

T1. STATED TOTAL — does the paper state a total/overall/peak memory or model-state figure for the system it studies? It must be stated in the text or in a table/figure it describes, not inferred by you. A hardware capacity ("a V100 with 32GB", "a board with 4GB RAM") is a platform specification, NOT a system total.
T2. TWO OR MORE NAMED COMPONENTS — does it name at least two parts of that total, each with its own quantity? Quantities may be absolute (bytes/KB/MB/GB), per-parameter, or symbolic (e.g. "2 bytes per parameter", "4Psi bytes", "11sbh").
T3. ADDITIVITY — do the components account for the total, within about 5%? Do the arithmetic. If parts are named but never given quantities anywhere, T3 FAILS.
T4. ONE ARTIFACT — are the components parts of ONE thing, rather than the same quantity measured for several models, configurations, or before/after states?

Look in appendices and figure captions as well as the body.

ROUTING:
- no memory or parameter figures anywhere -> NO_RESOURCE_CLAIM
- T1 fails -> TOTAL_ONLY
- T1 holds, T2 fails -> TOTAL_ONLY
- T1 and T2 hold, T3 or T4 fails -> AMBIGUOUS
- all four hold -> TERM_LEVEL

Output EXACTLY five lines and nothing else:
CODE: <TERM_LEVEL / TOTAL_ONLY / AMBIGUOUS / NO_RESOURCE_CLAIM>
FLAGS: <four characters Y or N for T1 T2 T3 T4>
TOTAL_QUOTE: <the exact sentence or table cell stating the total, or NONE>
COMPONENTS: <name=value pairs separated by " | ", or NONE>
SUM_CHECK: <your arithmetic, or NONE>

FILE: `

const NEG = Array.isArray(args) ? args : String(args).match(/[A-Za-z0-9]+/g) || []

const SCHEMA = {
  type: 'object',
  properties: {
    code: { type: 'string', enum: ['TERM_LEVEL', 'TOTAL_ONLY', 'AMBIGUOUS', 'NO_RESOURCE_CLAIM'] },
    flags: { type: 'string' },
    total_quote: { type: 'string' },
    components: { type: 'string' },
    sum_check: { type: 'string' },
  },
  required: ['code', 'flags', 'total_quote', 'components', 'sum_check'],
}

const code = (n, who) =>
  agent(RULE + `/tmp/neg_${n}.txt`, { label: `${who}:${n}`, phase: who, schema: SCHEMA })
    .then((r) => ({ paper: n, ...(r || { code: 'ERROR', flags: '', total_quote: '', components: '', sum_check: '' }) }))

const [A, B] = await Promise.all([
  parallel(NEG.map((n) => () => code(n, 'CoderA'))),
  parallel(NEG.map((n) => () => code(n, 'CoderB'))),
])

phase('Specificity')
const a = new Map(A.filter(Boolean).map((r) => [r.paper, r]))
const b = new Map(B.filter(Boolean).map((r) => [r.paper, r]))
const ids = NEG.filter((n) => a.has(n) && b.has(n))

const fpA = ids.filter((n) => a.get(n).code === 'TERM_LEVEL')
const fpB = ids.filter((n) => b.get(n).code === 'TERM_LEVEL')
const fpBoth = fpA.filter((n) => fpB.includes(n))

log(`coder A called TERM_LEVEL on ${fpA.length} of ${ids.length}: ${fpA.join(', ') || 'none'}`)
log(`coder B called TERM_LEVEL on ${fpB.length} of ${ids.length}: ${fpB.join(', ') || 'none'}`)
log(`BOTH agreed positive on ${fpBoth.length}: ${fpBoth.join(', ') || 'none'}`)
log(`specificity (agreed) = ${((ids.length - fpBoth.length) / ids.length * 100).toFixed(1)}%`)

return {
  n: ids.length,
  false_positives_A: fpA.length, false_positives_B: fpB.length,
  false_positives_agreed: fpBoth.length,
  agreed_specificity: Number(((ids.length - fpBoth.length) / ids.length).toFixed(4)),
  which_A: fpA, which_B: fpB, which_both: fpBoth,
  rows: ids.map((n) => ({
    paper: n, A: a.get(n).code, B: b.get(n).code,
    Aflags: a.get(n).flags, Bflags: b.get(n).flags,
    quote: (a.get(n).total_quote || '').slice(0, 130),
    sum: (a.get(n).sum_check || '').slice(0, 130),
  })),
}
