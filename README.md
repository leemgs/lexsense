# LexSense: Multilingual AI for Inclusive Access to Legal and Government Information

LexSense is a multilingual AI framework that helps **non-experts and multilingual
communities** access legal, regulatory, and government information that is otherwise
hard to reach because of complex terminology, fragmented sources, and language barriers.
It **collects, classifies, analyzes, and summarizes** governance-related information
across jurisdictions and languages, integrating automated change detection, multilingual
natural language processing, concept-drift monitoring, evidence-grounded analysis, and
large language model (LLM)-based reporting into a single pipeline.

This repository contains the **paper manuscript (`paper/`)**, the **reference
implementation and reproducibility code (`code/`)**, and the **GovSense-1k v2 diagnostic
benchmark**.

> **Scope of the evidence.** Every number reported in the manuscript is measured on the
> synthetic benchmark produced by the released generator and on the released reference
> implementation. Those numbers characterise the pipeline and the drift-monitoring
> protocol; they are **not** estimates of accuracy on real legal documents, and the paper
> does not claim otherwise. What real annotated corpora, multilingual encoders, LLM-based
> summarisation and user studies must still supply is listed in
> [`paper/REVIEWER_ACCEPT_TODO.md`](paper/REVIEWER_ACCEPT_TODO.md).

---

## 📁 Repository Layout

```
lexsense/
├── README.md      # (this file) project overview and folder descriptions
├── paper/         # LaTeX manuscript, results, and submission documents
└── code/          # reference implementation, benchmark generator, experiments, tests
```

---

## 📄 `paper/` — Manuscript (LaTeX)

A LaTeX manuscript prepared for **Language Resources and Evaluation** (Springer, SCIE,
hybrid journal: the subscription route carries no APC and no page charges). The
submission package is `paper/lre/` — a **single** `.tex` file on Springer's official
`sn-jnl` template, with `sn-basic` author-year references, the `.bbl`, the figures and a
cover letter. Because LRE reviews single-blind, the author is named in the manuscript.
The same section files also build an `elsarticle` preprint (`paper/main.pdf`), so the two
outputs cannot drift apart:

```bash
cd paper && python tools/make_lre_manuscript.py && cd lre && tectonic -X compile manuscript.tex
cd paper && pdflatex main && pdflatex main        # author preprint
```

The paper now contains a formal section (Propositions 1–4 and Lemma 1 with proofs),
2024–2026 literature throughout, and two new experiment groups (E9: theory checks,
E10: permutation-calibrated monitors). `JOURNAL_SELECTION.md` records the 2026-12-18
IP&M desk rejection, the Elsevier transfer suggestions and the ₩0 SCIE comparison.

> **Submitted to Language Resources and Evaluation on 2026-12-19 09:51 KST** — Springer
> Nature SNAPP Submission ID `27935d94-03c6-411d-9b31-11fed6c5e20c` (v1.0, article type
> Research, subscription route, no APC). Status: technical check. Record and evidence:
> [`submission_evidence/lre/SUBMISSION_STATE.md`](submission_evidence/lre/SUBMISSION_STATE.md).

| File | Contents |
|------|----------|
| `main.tex` | Document class/packages, section assembly, declarations |
| `001_title.tex` | Title |
| `title_page.tex` | Separate title page: author, affiliation, corresponding author, acknowledgements, declarations |
| `010_abstract.tex` · `011_keywords.tex` | Abstract (146 words, within the 250 limit) and keywords (5) |
| `020_introduction.tex` | Problem framing, gap, five contributions (C1–C5), scope statement |
| `040_background.tex` | Prior approaches, 2024–2026 legal NLP, benchmark validity, drift monitoring, factuality, positioning table |
| `050_design.tex` | Five-module design, and the mapping between design and released code |
| `045_theory.tex` | Salience decomposition and ceiling, re-terming bound, PSI refinement monotonicity, label-share contraction, structure-blind audit — with proofs and tests |
| `065_evaluation.tex` | Benchmark construction (difficulty ladder, injected drift, splits) and measured results |
| `067_extended_evaluation.tex` | Drift and label-free monitors, retraining recovery, auditability experiment |
| `070_discussion.tex` | What the measurements establish, implications for information access research and practice, threats to validity |
| `075_ethical_impact.tex` | Fairness (language gap), transparency, privacy, surveillance risk, oversight |
| `085_limitation.tex` | Data, method, drift, audit and human-factor requirements; research agenda |
| `090_conclusion.tex` | Contributions and next steps |
| `reference-data.bib` · `095_references.tex` | 52 verified entries and the generated APA 7th reference list (`tools/make_references.py`) |
| `lre/` | LRE submission package: `manuscript.tex`/`.pdf`/`.bbl`, `sn-jnl.cls`, `sn-basic.bst`, figures, `cover_letter.tex`/`.pdf`, `CHECKLIST.md` |
| `main.tex` (preamble) | Elsevier `elsarticle` class, single column 12pt, author–year citations |
| `fig-system_architecture.pdf` | Architecture diagram (vector) |
| `fig-difficulty.png` · `fig-concept_drift.png` · `fig-drift_monitors.png` | Measured figures (300 dpi) |
| `results/results.json` · `results/RESULTS.md` | Machine- and human-readable results behind every number |
| `JOURNAL_SELECTION.md` | Journal choice with official publisher evidence (SCIE, ₩0 route, limits) |
| `COMPLIANCE_REPORT.md` | Checklist against the journal's submission guidelines |
| `DATA_PROVENANCE_REVIEW.md` | Which claims are supported by which artefact; unsupported claims removed |
| `REVIEWER_ACCEPT_TODO.md` | Reviewer objections and the P0/P1/P2 work that closes them |
| `REPRODUCIBILITY.md` | Commands, environment, hashes, experiment-to-section map |
| `REFERENCE_VERIFICATION.md` | Generated report of the Crossref/arXiv check for all 52 references |
| `tools/make_references.py` | Generates the APA 7th reference list from `reference-data.bib` |
| `tools/make_lre_manuscript.py` | Flattens the section files into the single-file LRE manuscript |
| `tools/verify_refs.py` | Reference verification script |
| `tools/check_pdf.py` | Checks every page for content that leaves the text area |
| `tools/make_architecture_figure.py` | Draws the vector architecture figure |

### Building the paper

```bash
cd paper
python tools/make_references.py        # APA 7th list from reference-data.bib
pdflatex main && pdflatex main         # author preprint -> main.pdf
python tools/make_lre_manuscript.py    # single-file LRE manuscript
cd lre && tectonic -X compile manuscript.tex   # -> manuscript.pdf + .bbl
python ../tools/check_pdf.py manuscript.pdf    # margins / page box: OK
cd .. && python tools/verify_refs.py   # 52 references, 0 problems
```

---

## 💻 `code/` — Implementation, benchmark and experiments

```
code/
├── README.md                         # usage guide
├── Dockerfile                        # containerized runtime
├── pyproject.toml / requirements.txt # dependencies
├── experiments/run_all.py            # E1-E10, writes paper/results/*
├── scripts/reproduce.sh              # one command: data -> results -> tests -> PDF -> checks
├── scripts/generate_govsense_1k.py   # legacy v1 generator wrapper
├── src/lexsense/
│   ├── taxonomy.py                   # label taxonomy and mapping
│   ├── preprocess.py                 # text cleaning
│   ├── ingest/generator_govsense.py  # GovSense-1k v1 generator (legacy, trivial)
│   ├── ingest/generator_govsense2.py # GovSense-1k v2: difficulty ladder + injected drift
│   ├── train_classifier.py           # TF-IDF + logistic regression baseline
│   ├── evaluate.py                   # metrics and report
│   ├── drift.py                      # PSI utility
│   ├── audit.py                      # factuality-audit stub
│   └── reporter.py                   # structured report renderer
├── tests/                            # 29 unit and end-to-end tests
└── data/
    ├── govsense_1k/                  # v1 (legacy): titles leak the label → 100% accuracy
    └── govsense_v2/{easy,medium,hard}/  # v2 benchmark used in the paper
```

### GovSense-1k v2

- **Size**: 1,320 items per difficulty = 1,200 core + 120 low-resource stress documents
- **Labels**: `governance` (400), `contract` (300), `lawsuit` (250), `asset` (250)
- **Languages**: English, Korean, French (core, paired with jurisdiction) plus Spanish,
  Arabic, Vietnamese (stress, 40 each)
- **Difficulty ladder**: label salience `σ` = 0.95 / 0.75 / 0.55, with 0 / 2 / 3 neutral
  distractor sentences. Unsignposted documents receive a class-neutral sentence, so the
  category can only be inferred from context.
- **Injected drift**: month-3 vocabulary re-terming (rate 0.7 by default) and a class-mix
  shift (litigation 10% → 36%)
- **Splits**: class-stratified 70/15/15; stress documents only in the test split
  (840 / 179 / 301)

`data/govsense_1k` (v1) is kept only as a code-path smoke test: its titles state the
class ("AI governance notice"), so any bag-of-words model scores 100% and the corpus
cannot support any performance claim.

### Quick Start

```bash
cd code
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# regenerate the benchmark (deterministic, seed 20241218)
for d in easy medium hard; do
  PYTHONPATH=src python -m lexsense.ingest.generator_govsense2 --out data/govsense_v2/$d --difficulty $d
done

# train and evaluate the reference baseline
PYTHONPATH=src python -m lexsense.train_classifier --data_dir data/govsense_v2/medium --out_dir .cache/model
PYTHONPATH=src python -m lexsense.evaluate --data_dir data/govsense_v2/medium --model_dir .cache/model

# every number in the paper
PYTHONPATH=src python experiments/run_all.py
PYTHONPATH=src python -m pytest tests -q
```

### Docker

```bash
cd code
docker build -t lexsense:starter .
docker run --rm -it -v "$PWD":/app lexsense:starter \
  python -m lexsense.train_classifier --data_dir data/govsense_v2/medium --out_dir .cache/model
```

> See [`code/README.md`](code/README.md) and [`paper/REPRODUCIBILITY.md`](paper/REPRODUCIBILITY.md) for details.

---

## 📌 Citation

> Geunsik Lim. *LexSense: A Reproducible Framework and Diagnostic Benchmark for Multilingual Access to Legal and Government Information.*

## 📝 License

The code is released under the **Apache-2.0** license (see `code/LICENSE`).
