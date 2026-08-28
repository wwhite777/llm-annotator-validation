# WITHDRAWN ARTIFACTS — do not quote, do not re-index

Moved here 2026-08-05 (audit v03). These files were still being written and still
entering `MANIFEST.json` after their contents had been withdrawn in prose. A
prose withdrawal does not stop an invalid artifact being produced; only a
fail-closed gate does.

- `a5_instrumented_peak_v1.csv`, `a5_measured_trace_v1.csv` — A5's ledger-scope
  peak (913.04 KiB, later 1222.04). The subtraction
  `measured_peak - (baseline - opt_bytes)` assumes `baseline == params +
  optimizer`; it is off by ~16.7 MB of retained cuDNN workspace and CUDA context.
  Neither number estimates one quantity; both are artifacts of an invalid
  decomposition. `a5_instrumented_peak.py` now aborts rather than writing.
- `a5b_cpu_peak_v1.csv` — preserved 913.04 as a `trusted` GPU value, re-publishing
  a withdrawn number through a second experiment.

The manifest glob `results/**/*.csv` still reaches this directory. That is
deliberate: the hashes stay recorded so the withdrawal is auditable, but the
`kind`/`trusted` columns and this file mark them unusable.
