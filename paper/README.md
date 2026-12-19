# `paper/` — Manuscript

LaTeX manuscript of *LexSense: A Reproducible Framework and Diagnostic Benchmark for
Multilingual Access to Legal and Government Information*.

Current target: **Language Resources and Evaluation** (Springer; SCIE; hybrid journal
whose subscription route carries no APC). The previous target, *Information Processing &
Management*, returned a desk rejection on 2026-12-18 citing insufficient originality and
theoretical contribution and a disconnect from recent advances; `JOURNAL_SELECTION.md`
records that decision, the Elsevier transfer suggestions and the case for LRE.

## Two builds, one source

The section files (`001`–`090`) are the single source of truth for both builds.

| Build | Command | Output |
|---|---|---|
| **LRE submission** (Springer `sn-jnl`, single `.tex`, author named) | `python tools/make_lre_manuscript.py` then `cd lre && tectonic -X compile manuscript.tex` | `lre/manuscript.pdf` (38 pages) + `lre/manuscript.bbl` |
| Author preprint (Elsevier `elsarticle`) | `pdflatex main.tex` twice | `main.pdf` (47 pages) |

`lre/` is the submission package: single-file manuscript, bibliography, template files,
figures, cover letter and `CHECKLIST.md`.

## Build

```bash
cd paper
python tools/make_references.py          # APA 7th list for the elsarticle build
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex > build.log

python tools/make_lre_manuscript.py      # lre/manuscript.tex (single file)
cd lre && tectonic -X compile manuscript.tex && cd ..

python tools/check_pdf.py main.pdf
python tools/check_pdf.py lre/manuscript.pdf
python tools/verify_refs.py              # 52 references: 0 problems
```

Requirements: `pdflatex` with `elsarticle` for the preprint; `tectonic` (or `pdflatex`
with a TeX installation that has `cuted.sty`) for the Springer class.

## What is in this directory

| File | Purpose |
|---|---|
| `main.tex` | Elsevier `elsarticle` preprint: front matter, section assembly, declarations, reference list |
| `001_title.tex`, `010_abstract.tex`, `011_keywords.tex` | Title, abstract (233 words; LRE limit 150–250), keywords (6; LRE limit 4–6) |
| `020_introduction.tex` | Introduction, contributions C1–C5, positioning against 2024–2026 work |
| `040_background.tex` | Related work in five strands + positioning table (Table 2) |
| `050_design.tex` | Framework design and what the release implements (Table 3) |
| `045_theory.tex` | **Theory**: Propositions 1–4 and Lemma 1, with proofs and tests (Tables 4–7) |
| `065_evaluation.tex` | Benchmark construction, task, reference implementation, results |
| `067_extended_evaluation.tex` | Drift, calibrated monitors (Table 8), audit |
| `070_discussion.tex`, `075_ethical_impact.tex`, `085_limitation.tex`, `090_conclusion.tex` | Discussion, ethics, limitations, conclusion |
| `reference-data.bib` | 52 references, each with a DOI or canonical URL |
| `095_references.tex` | **Generated** APA 7th list for the preprint — do not edit by hand |
| `lre/` | LRE submission package (`manuscript.tex/.pdf/.bbl`, `sn-jnl.cls`, `sn-basic.bst`, figures, `cover_letter.tex/.pdf`, `CHECKLIST.md`) |
| `title_page.tex`, `highlights.tex` | Files of the superseded IP&M submission (kept for the record) |
| `fig-system_architecture.pdf` | Vector architecture figure (`tools/make_architecture_figure.py`) |
| `fig-difficulty.png`, `fig-concept_drift.png`, `fig-drift_monitors.png` | Measured figures (300 dpi) |
| `results/results.json`, `results/RESULTS.md` | Output of `code/experiments/run_all.py` (E1–E10); every number in the text comes from here |
| `JOURNAL_SELECTION.md` | Journal choice with official evidence (SCIE, ₩0 route, transfer suggestions, alternatives) |
| `COMPLIANCE_REPORT.md` | Item-by-item check against the LRE submission guidelines |
| `DATA_PROVENANCE_REVIEW.md` | Provenance of every claim |
| `REVIEWER_ACCEPT_TODO.md` | Reviewer objections with P0/P1/P2 remediation items |
| `REPRODUCIBILITY.md` | Environment, commands, hashes, experiment-to-section map |
| `REFERENCE_VERIFICATION.md` | Generated reference check report |
| `tools/` | `make_references.py`, `make_lre_manuscript.py`, `verify_refs.py`, `check_pdf.py`, `make_architecture_figure.py` |
| `note/`, `trash/` | Author's working notes and superseded material (not part of the submission) |

## Editorial state (2026-12-19)

- LRE build: 38 pages, `Overfull \hbox` 0, undefined citations/references 0, no content
  outside the text area, 52 references all verified against Crossref/arXiv/publisher.
- Abstract 233 words, 6 keywords, author-year citations with an alphabetical list,
  DOIs as full links.
- Theory tested on the released benchmark: accuracy tracks the salience ceiling to
  within 0.005; the re-terming identity closes with residual < 1e-8; nested PSI chains
  are monotone; the label-shift counterfactual respects the contraction bound.
- Test suite 29/29; every number reproduced by `python experiments/run_all.py`.
- All quantitative claims are measured on the synthetic GovSense-1k v2 benchmark; the
  manuscript states this in the abstract, in §5.2 and in the limitations.
