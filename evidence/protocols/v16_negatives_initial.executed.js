export const meta = {
  name: 't3-v18-negatives-gate',
  description: 'Code 8 verified-negative papers from full text; gate at >1 false positive',
  phases: [
    { title: 'Code', detail: 'one blind coder per negative paper, full text' },
    { title: 'Gate', detail: 'apply the pre-stated 1-of-8 false-positive ceiling' },
  ],
}

const RULE = `Read the file given below with the Read tool. It is the full text of one academic paper. Use ONLY the Read tool. Do not search the web. Do not look up the paper.

Decide whether this paper publishes a RESOURCE DECOMPOSITION, by applying four tests:

T1. STATED TOTAL — does the paper state a total/overall/peak memory or model-state figure for the system it studies? It must be stated in the text, not inferred by you. A hardware capacity ("a V100 with 32GB", "a board with 4GB RAM") is a platform specification, NOT a system total.
T2. TWO OR MORE NAMED COMPONENTS — does it name at least two parts of that total, each with its own quantity? Quantities may be absolute (bytes/KB/MB/GB) or per-parameter or symbolic (e.g. "2 bytes per parameter", "4Ψ bytes").
T3. ADDITIVITY — do the components account for the total, within about 5%? You must be able to do the arithmetic. If the parts are named but never given quantities, T3 FAILS.
T4. ONE ARTIFACT — are the components parts of ONE thing, rather than the same quantity measured for several models, configurations, or before/after states? Several models' sizes listed together is NOT a decomposition.

ROUTING:
- no memory or parameter figures anywhere -> NO_RESOURCE_CLAIM
- T1 fails -> TOTAL_ONLY
- T1 holds, T2 fails -> TOTAL_ONLY
- T1 and T2 hold, T3 or T4 fails -> AMBIGUOUS
- all four hold -> TERM_LEVEL

The file is long. Search it for "total", "memory", "footprint", "consumed", "bytes per parameter", "states", "breakdown", and read those regions.

Output EXACTLY five lines and nothing else:
CODE: <one of TERM_LEVEL / TOTAL_ONLY / AMBIGUOUS / NO_RESOURCE_CLAIM>
FLAGS: <four characters Y or N for T1 T2 T3 T4>
TOTAL_QUOTE: <the exact sentence stating the total, or NONE>
COMPONENTS: <name=value pairs separated by " | ", or NONE>
SUM_CHECK: <your arithmetic, or NONE>

FILE: `

const NEGATIVES = [
  'MCUNet', 'TinyTL', 'MicroNets', 'Sublinear',
  'MegatronLM', 'GPipe', 'W4378942398', 'W4287558198',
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

phase('Code')
const results = await parallel(NEGATIVES.map((name) => () =>
  agent(RULE + `/tmp/neg_${name}.txt`, {
    label: `code:${name}`,
    phase: 'Code',
    schema: SCHEMA,
  }).then((r) => ({ paper: name, ...(r || { code: 'ERROR', flags: '', total_quote: '', components: '', sum_check: '' }) }))
))

phase('Gate')
const coded = results.filter(Boolean)
const falsePositives = coded.filter((r) => r.code === 'TERM_LEVEL')
log(`coded ${coded.length}/8 · TERM_LEVEL on a verified negative: ${falsePositives.length}`)

const verdict = falsePositives.length > 1 ? 'FAIL' : 'PASS'
log(`v18 §2 ceiling is 1 of 8. Result: ${verdict}`)

return {
  verdict,
  n_coded: coded.length,
  false_positives: falsePositives.length,
  ceiling: 1,
  codes: coded.map((r) => ({
    paper: r.paper, code: r.code, flags: r.flags,
    total_quote: (r.total_quote || '').slice(0, 180),
    components: (r.components || '').slice(0, 180),
    sum_check: (r.sum_check || '').slice(0, 180),
  })),
}
