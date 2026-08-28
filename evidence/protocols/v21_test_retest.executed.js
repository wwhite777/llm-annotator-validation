export const meta = {
  name: 't3-v21-test-retest',
  description: 'Re-run the coder-A role over its own 56 papers to measure test-retest stability',
  phases: [
    { title: 'Retest', detail: '56 papers, fresh sessions, unchanged rule' },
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

Output EXACTLY two lines and nothing else:
CODE: <TERM_LEVEL / TOTAL_ONLY / AMBIGUOUS / NO_RESOURCE_CLAIM>
FLAGS: <four characters Y or N for T1 T2 T3 T4>

FILE: `

const IDS = Array.isArray(args) ? args : String(args).match(/W\d+/g) || []

const SCHEMA = {
  type: 'object',
  properties: {
    code: { type: 'string', enum: ['TERM_LEVEL', 'TOTAL_ONLY', 'AMBIGUOUS', 'NO_RESOURCE_CLAIM'] },
    flags: { type: 'string' },
  },
  required: ['code', 'flags'],
}

phase('Retest')
const out = await parallel(IDS.map((id) => () =>
  agent(RULE + `/tmp/study_${id}.txt`, { label: `retest:${id}`, phase: 'Retest', schema: SCHEMA })
    .then((r) => ({ id, code: r ? r.code : 'ERROR', flags: r ? r.flags : '' }))))

const rows = out.filter(Boolean).filter((r) => r.code !== 'ERROR')
log(`retested ${rows.length} of ${IDS.length}`)
return { n: rows.length, codes: rows.map((r) => ({ id: r.id, code: r.code, flags: r.flags })) }
