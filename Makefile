# AGENTS.md §6 — `make verify` is the definition of done.
# "42 passed" was never the bar; these six gates are.
# Each gate touches verification/.gate_<name> as its LAST action, so the
# summary can require evidence that a gate ran rather than asserting it
# did (audit-v02 F007). A failing gate stops make before its marker.
PY := /home/wjeong/envs/wjeong_audited_guarantees/bin/python
export PYTHONPATH := src

.PHONY: verify refs numbers spec eval figures manuscript test clean-reports clean-markers

verify: clean-markers refs numbers spec eval figures manuscript
	@$(PY) scripts/verify_summary.py

refs:            ## §6.1 every bibliography entry resolves to a real DOI/arXiv
	@$(PY) scripts/verify_refs.py
	@mkdir -p verification && touch verification/.gate_refs

numbers:         ## §6.2 every reported number traces to a logged result file
	@$(PY) scripts/numbers_audit.py
	@mkdir -p verification && touch verification/.gate_numbers

spec:            ## §6.3 spec<->code: shapes, domains, equation->function map
	@$(PY) -m pytest tests/ -q
	@$(PY) scripts/check_notation_map.py
	@mkdir -p verification && touch verification/.gate_spec

eval:            ## §6.4 exactly ONE evaluation path; results stamped
	@$(PY) scripts/check_eval_path.py
	@mkdir -p verification && touch verification/.gate_eval

figures:         ## §6.5 figures regenerate from frozen data
	@$(PY) scripts/check_figures.py
	@mkdir -p verification && touch verification/.gate_figures

manuscript:
	@PYTHONPATH=src $(PY) scripts/manuscript_audit.py
	@mkdir -p verification && touch verification/.gate_manuscript

clean-markers:
	@rm -f verification/.gate_*

