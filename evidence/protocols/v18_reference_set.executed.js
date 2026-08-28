export const meta = {
  name: 't3-v18-reference-set',
  description: 'Re-derive the reference set: 16 candidates, full text, two blind coders each',
  phases: [
    { title: 'CoderA', detail: '16 papers, blind, full text' },
    { title: 'CoderB', detail: '16 papers, independently, same rule' },
    { title: 'Reliability', detail: 'kappa and positive-class Jaccard vs the v14 floors' },
  ],
}

const RULE = `Read the file named at the end with the Read tool. It is the full text of one academic paper. Use ONLY the Read tool. Do not search the web. Do not look the paper up.

Decide whether this paper publishes a RESOURCE DECOMPOSITION, by applying four tests:

T1. STATED TOTAL — does the paper state a total/overall/peak memory or model-state figure for the system it studies? It must be stated in the text or in a table/figure it describes, not inferred by you. A hardware capacity ("a V100 with 32GB", "a board with 4GB RAM") is a platform specification, NOT a system total.
T2. TWO OR MORE NAMED COMPONENTS — does it name at least two parts of that total, each with its own quantity? Quantities may be absolute (bytes/KB/MB/GB), per-parameter, or symbolic (e.g. "2 bytes per parameter", "4Psi bytes", "2 + 2 + K = 16 bytes").
T3. ADDITIVITY — do the components account for the total, within about 5%? Do the arithmetic. If parts are named but never given quantities anywhere, T3 FAILS.
T4. ONE ARTIFACT — are the components parts of ONE thing, rather than the same quantity measured for several models, configurations, or before/after states? Several models' sizes listed together is NOT a decomposition; one model's memory split into weights/gradients/optimizer/activations IS.

Look in the appendices and in figure captions as well as the body. A decomposition may be a numbered list, a table, a figure with named segments, or a sentence.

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

const PAPERS = [
  'ZeRO', 'ZeRO-Offload', 'Megatron-LM', 'GPipe', 'ActRecompute',
  'Sohoni-LowMemory', 'Checkmate', 'vDNN', 'MONeT', 'Sublinear',
  'MCUNet', 'MCUNetV3-256KB', 'TinyTL', 'MicroNets', 'LoRA', 'GaLore',
]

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

const code = (name, who) =>
  agent(RULE + `/tmp/ref_${name}.txt`, {
    label: `${who}:${name}`, phase: who, schema: SCHEMA,
  }).then((r) => ({ paper: name, ...(r || { code: 'ERROR', flags: '', total_quote: '', components: '', sum_check: '' }) }))

const [A, B] = await Promise.all([
  parallel(PAPERS.map((n) => () => code(n, 'CoderA'))),
  parallel(PAPERS.map((n) => () => code(n, 'CoderB'))),
])

phase('Reliability')
const a = new Map(A.filter(Boolean).map((r) => [r.paper, r]))
const b = new Map(B.filter(Boolean).map((r) => [r.paper, r]))
const ids = PAPERS.filter((p) => a.has(p) && b.has(p))

const ca = ids.map((p) => a.get(p).code)
const cb = ids.map((p) => b.get(p).code)
const n = ids.length
const po = ids.filter((p) => a.get(p).code === b.get(p).code).length / n
const cats = [...new Set([...ca, ...cb])]
const cnt = (arr, c) => arr.filter((x) => x === c).length
const pe = cats.reduce((s, c) => s + (cnt(ca, c) / n) * (cnt(cb, c) / n), 0)
const kappa = pe < 1 ? (po - pe) / (1 - pe) : NaN

const pa = new Set(ids.filter((p) => a.get(p).code === 'TERM_LEVEL'))
const pb = new Set(ids.filter((p) => b.get(p).code === 'TERM_LEVEL'))
const inter = [...pa].filter((x) => pb.has(x))
const union = [...new Set([...pa, ...pb])]
const jac = union.length ? inter.length / union.length : null

log(`kappa=${kappa.toFixed(3)} agreement=${(po * 100).toFixed(1)}%`)
log(`positive Jaccard=${jac === null ? 'undefined' : jac.toFixed(2)} (${inter.length} of ${union.length})`)
log(`A positives: ${[...pa].join(', ') || 'none'}`)
log(`B positives: ${[...pb].join(', ') || 'none'}`)

const passes = kappa >= 0.6 && (jac === null || jac >= 0.5)
log(`v14 §4 requires BOTH -> ${passes ? 'PASS: a reference set exists' : 'FAIL: no reference set; recall figures withdrawn'}`)

return {
  kappa: Number(kappa.toFixed(4)), agreement: Number(po.toFixed(4)),
  positive_jaccard: jac === null ? null : Number(jac.toFixed(4)),
  agreed_positives: inter, union_positives: union, passes, n,
  disagreements: ids.filter((p) => a.get(p).code !== b.get(p).code)
    .map((p) => ({ paper: p, A: a.get(p).code, Aflags: a.get(p).flags, B: b.get(p).code, Bflags: b.get(p).flags })),
  rows: ids.map((p) => ({
    paper: p, A: a.get(p).code, B: b.get(p).code,
    Aflags: a.get(p).flags, Bflags: b.get(p).flags,
    quote: (a.get(p).total_quote || '').slice(0, 150),
    components: (a.get(p).components || '').slice(0, 160),
    sum: (a.get(p).sum_check || '').slice(0, 150),
  })),
}
