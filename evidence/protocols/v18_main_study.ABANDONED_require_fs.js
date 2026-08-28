export const meta = {
  name: 't3-v18-main-study',
  description: '59 papers, full text, two independent blind coders, kappa + positive Jaccard',
  phases: [
    { title: 'CoderA', detail: '59 papers, blind, full text' },
    { title: 'CoderB', detail: '59 papers, independently, same rule' },
    { title: 'Reliability', detail: 'v14 §4 thresholds; k reported only if both hold' },
  ],
}

const RULE = `Read the file named at the end with the Read tool. It is the full text of one academic paper. Use ONLY the Read tool. Do not search the web. Do not look the paper up.

Decide whether this paper publishes a RESOURCE DECOMPOSITION, by applying four tests:

T1. STATED TOTAL — does the paper state a total/overall/peak memory or model-state figure for the system it studies? It must be stated in the text or in a table/figure it describes, not inferred by you. A hardware capacity ("a V100 with 32GB", "a board with 4GB RAM") is a platform specification, NOT a system total.
T2. TWO OR MORE NAMED COMPONENTS — does it name at least two parts of that total, each with its own quantity? Quantities may be absolute (bytes/KB/MB/GB), per-parameter, or symbolic (e.g. "2 bytes per parameter", "4Psi bytes", "11sbh").
T3. ADDITIVITY — do the components account for the total, within about 5%? Do the arithmetic. If parts are named but never given quantities anywhere, T3 FAILS.
T4. ONE ARTIFACT — are the components parts of ONE thing, rather than the same quantity measured for several models, configurations, or before/after states? Several models' sizes listed together is NOT a decomposition; one model's memory split into weights/gradients/optimizer/activations IS.

Look in appendices and figure captions as well as the body. A decomposition may be a numbered list, a table, a figure with named segments, or a sentence.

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

const IDS = require('fs').readFileSync('/tmp/study_ids.txt', 'utf8').trim().split('\n')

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

const code = (id, who) =>
  agent(RULE + `/tmp/study_${id}.txt`, { label: `${who}:${id}`, phase: who, schema: SCHEMA })
    .then((r) => ({ id, ...(r || { code: 'ERROR', flags: '', total_quote: '', components: '', sum_check: '' }) }))

const [A, B] = await Promise.all([
  parallel(IDS.map((id) => () => code(id, 'CoderA'))),
  parallel(IDS.map((id) => () => code(id, 'CoderB'))),
])

phase('Reliability')
const a = new Map(A.filter(Boolean).map((r) => [r.id, r]))
const b = new Map(B.filter(Boolean).map((r) => [r.id, r]))
const ids = IDS.filter((i) => a.has(i) && b.has(i) && a.get(i).code !== 'ERROR' && b.get(i).code !== 'ERROR')

const n = ids.length
const ca = ids.map((i) => a.get(i).code)
const cb = ids.map((i) => b.get(i).code)
const po = ids.filter((i) => a.get(i).code === b.get(i).code).length / n
const cats = [...new Set([...ca, ...cb])]
const cnt = (arr, c) => arr.filter((x) => x === c).length
const pe = cats.reduce((s, c) => s + (cnt(ca, c) / n) * (cnt(cb, c) / n), 0)
const kappa = pe < 1 ? (po - pe) / (1 - pe) : NaN

const pa = new Set(ids.filter((i) => a.get(i).code === 'TERM_LEVEL'))
const pb = new Set(ids.filter((i) => b.get(i).code === 'TERM_LEVEL'))
const agreed = [...pa].filter((x) => pb.has(x))
const union = [...new Set([...pa, ...pb])]
const jac = union.length ? agreed.length / union.length : null

const usableA = ids.filter((i) => a.get(i).code !== 'NO_RESOURCE_CLAIM')
const usableB = ids.filter((i) => b.get(i).code !== 'NO_RESOURCE_CLAIM')
const usableBoth = ids.filter((i) => a.get(i).code !== 'NO_RESOURCE_CLAIM' && b.get(i).code !== 'NO_RESOURCE_CLAIM')

function wilson(k, m) {
  if (!m) return [0, 0]
  const z = 1.96, p = k / m, d = 1 + (z * z) / m
  const c = (p + (z * z) / (2 * m)) / d
  const h = (z * Math.sqrt((p * (1 - p)) / m + (z * z) / (4 * m * m))) / d
  return [Math.max(0, c - h) * 100, Math.min(1, c + h) * 100]
}
const [lo, hi] = wilson(agreed.length, usableBoth.length)

log(`n=${n} coded by both · kappa=${kappa.toFixed(3)} · agreement=${(po * 100).toFixed(1)}%`)
log(`positives A=${pa.size} B=${pb.size} agreed=${agreed.length} union=${union.length} Jaccard=${jac === null ? 'undef' : jac.toFixed(2)}`)
log(`usable (both non-NO_RESOURCE_CLAIM) = ${usableBoth.length}`)

const passes = kappa >= 0.6 && (jac === null || jac >= 0.5)
log(passes
  ? `BOTH THRESHOLDS PASS -> k = ${agreed.length} of ${usableBoth.length}, Wilson [${lo.toFixed(1)}%, ${hi.toFixed(1)}%]`
  : `THRESHOLD FAILED -> k is NOT reported`)

return {
  n, kappa: Number(kappa.toFixed(4)), agreement: Number(po.toFixed(4)),
  positive_jaccard: jac === null ? null : Number(jac.toFixed(4)),
  positives_A: pa.size, positives_B: pb.size,
  agreed_positives: agreed, union_positives: union,
  usable_A: usableA.length, usable_B: usableB.length, usable_both: usableBoth.length,
  k: agreed.length, wilson_lo: Number(lo.toFixed(1)), wilson_hi: Number(hi.toFixed(1)),
  passes,
  disagreements: ids.filter((i) => a.get(i).code !== b.get(i).code)
    .map((i) => ({ id: i, A: a.get(i).code, Aflags: a.get(i).flags, B: b.get(i).code, Bflags: b.get(i).flags })),
  positive_evidence: union.map((i) => ({
    id: i, A: a.get(i).code, B: b.get(i).code,
    quote: (a.get(i).total_quote || b.get(i).total_quote || '').slice(0, 170),
    components: (a.get(i).components || b.get(i).components || '').slice(0, 170),
    sum: (a.get(i).sum_check || b.get(i).sum_check || '').slice(0, 170),
  })),
}
