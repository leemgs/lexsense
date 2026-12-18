# `paper/` — Manuscript (Information Processing & Management)

LaTeX manuscript of *LexSense: A Reproducible Framework and Diagnostic Benchmark for
Multilingual Access to Legal and Government Information*, prepared for **Information
Processing & Management** (Elsevier; SCIE; hybrid journal whose subscription route
carries no APC and no page charges).

The submission follows the journal's double-anonymized review policy, so the folder
builds **two PDFs**:

| File | Purpose |
|---|---|
| `main.pdf` | **Anonymized manuscript** — no author names, affiliation, acknowledgements or repository URL (28 pages) |
| `title_page.pdf` | **Title page** — author, affiliation, corresponding author, acknowledgements, CRediT, competing interest, funding, data availability |

## Build

```bash
cd paper
python tools/make_references.py                 # regenerate the APA 7th reference list
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex > build.log
pdflatex -interaction=nonstopmode title_page.tex

python tools/check_pdf.py main.pdf      # page box / margins: OK
python tools/verify_refs.py             # 33 references against Crossref/arXiv: 0 problems
```

Requirements: `pdflatex` and the Elsevier class `elsarticle` (TeX Live package
`elsarticle`; installed here with `tlmgr install elsarticle`).

## What is in this directory

| File | Purpose |
|---|---|
| `main.tex` | Elsevier `elsarticle` (preprint, 12pt, authoryear): front matter, section assembly, CRediT, declarations, reference list |
| `001_title.tex`, `010_abstract.tex`, `011_keywords.tex` | Title, abstract (146 words, limit 250), keywords (5, limit 1–7) |
| `020`–`090_*.tex` | Sections in order; each `\input` from `main.tex` |
| `reference-data.bib` | 33 references, each with a DOI or canonical URL |
| `095_references.tex` | **Generated** APA 7th reference list (natbib-compatible labels) — do not edit by hand |
| `title_page.tex`, `title_page.pdf` | Separate title page required by the double-anonymized policy |
| `highlights.tex`, `highlights.pdf` | Required highlights file (5 bullets, each within 85 characters) |
| `cover_letter.tex`, `cover_letter.pdf` | Cover letter submitted with the manuscript |
| `fig-system_architecture.pdf` | Vector architecture figure (`tools/make_architecture_figure.py`) |
| `fig-difficulty.png`, `fig-concept_drift.png`, `fig-drift_monitors.png` | Measured figures (300 dpi) |
| `results/results.json`, `results/RESULTS.md` | Results produced by `code/experiments/run_all.py`; every number in the text comes from here |
| `JOURNAL_SELECTION.md` | Why this journal, with official publisher and Clarivate evidence (SCIE, ₩0 route, abstract/page/reference rules) |
| `COMPLIANCE_REPORT.md` | Item-by-item check against the journal's submission guidelines |
| `DATA_PROVENANCE_REVIEW.md` | Provenance of every claim, and the list of unsupported claims that were removed |
| `REVIEWER_ACCEPT_TODO.md` | Reviewer objections with P0/P1/P2 remediation items |
| `REPRODUCIBILITY.md` | Environment, commands, hashes, and the experiment-to-section map |
| `REFERENCE_VERIFICATION.md` | Generated reference check report |
| `tools/` | `make_references.py`, `verify_refs.py`, `check_pdf.py`, `make_architecture_figure.py` |
| `note/`, `trash/` | Author's working notes and superseded material (not part of the submission) |

## Editorial state

- Abstract 146 words (limit 250), 5 keywords (limit 1–7), APA 7th author–year references,
  all 33 cited and every one verified against Crossref, arXiv or the publisher.
- 28 pages (single-column 12pt submission format; the journal states no page limit and
  no page charges), `Overfull \hbox` 0, undefined citations/references 0, no content
  outside the margins.
- All quantitative claims are measured on the synthetic GovSense-1k v2 benchmark; the
  manuscript states this in the abstract, in §4.2 and in §8, and lists the evidence that
  real data must supply.
