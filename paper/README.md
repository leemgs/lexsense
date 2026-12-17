# `paper/` — Manuscript (Information Systems Frontiers)

LaTeX manuscript of *LexSense: A Reproducible Framework and Diagnostic Benchmark for
Multilingual Access to Legal and Government Information*, prepared for **Information
Systems Frontiers** (Springer; SCIE; hybrid journal whose subscription route carries no
APC and no page charges).

## Build

```bash
cd paper
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex > build.log

python tools/check_pdf.py main.pdf      # page box / margins: OK
python tools/verify_refs.py             # 33 references against Crossref/arXiv: 0 problems
```

Requirements: `pdflatex`, `bibtex`, and the class/bst files that ship in this directory
(`sn-jnl.cls`, `sn-basic.bst`). The English version compiles with `pdflatex` alone; the
Korean version (`\newcommand{\lang}{ko}`) additionally needs `kotex`.

## What is in this directory

| File | Purpose |
|---|---|
| `main.tex`, `001`–`095_*.tex` | The manuscript; `main.tex` `\input`s the sections in order |
| `reference-data.bib` | 33 references, each with a DOI or canonical URL |
| `sn-jnl.cls`, `sn-basic.bst` | Springer Nature class and author–year bibliography style |
| `fig-system_architecture.pdf` | Vector architecture figure (`tools/make_architecture_figure.py`) |
| `fig-difficulty.png`, `fig-concept_drift.png`, `fig-drift_monitors.png` | Measured figures (300 dpi) |
| `results/results.json`, `results/RESULTS.md` | Results produced by `code/experiments/run_all.py`; every number in the text comes from here |
| `JOURNAL_SELECTION.md` | Why this journal, with official publisher evidence (SCIE, ₩0 route, abstract/page rules) |
| `COMPLIANCE_REPORT.md` | Item-by-item check against the journal's submission guidelines |
| `DATA_PROVENANCE_REVIEW.md` | Provenance of every claim, and the list of unsupported claims that were removed |
| `REVIEWER_ACCEPT_TODO.md` | Reviewer objections with P0/P1/P2 remediation items |
| `REPRODUCIBILITY.md` | Environment, commands, hashes, and the experiment-to-section map |
| `REFERENCE_VERIFICATION.md` | Generated reference check report |
| `tools/` | `verify_refs.py`, `check_pdf.py`, `make_architecture_figure.py` |
| `note/`, `trash/` | Author's working notes and superseded material (not part of the submission) |

## Editorial state

- Abstract 146 words (limit 100–150), 5 keywords, author–year references.
- 22 pages, `Overfull \hbox` 0, undefined citations/references 0, no page content outside
  the margins.
- All quantitative claims are measured on the synthetic GovSense-1k v2 benchmark; the
  manuscript states this in the abstract, in §4.2 and in §8, and lists the evidence that
  real data must supply.
