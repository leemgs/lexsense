# LexSense (Reference Implementation) — Reproducible Framework & GovSense-1k v2 Benchmark

This directory is the **reference implementation** of the LexSense framework described in
the manuscript, together with the **GovSense-1k v2 diagnostic benchmark**, the experiment
scripts that produce every number in the paper, and the test suite.

What is here:

- **Benchmark generator** for GovSense-1k v2: difficulty ladder (label salience) and
  injected drift (vocabulary re-terming + class-mix shift), deterministic by seed.
- **Reference baseline**: TF-IDF + logistic regression for 4-way classification, with
  comparing configurations (unigram, char n-gram, linear SVM, complement naive Bayes).
- **Utilities**: concept-drift statistic (PSI), factuality-audit stub, structured
  reporter.
- **Experiments** (`experiments/run_all.py`): E1 difficulty ladder, E2 ablation, E3 drift
  and monitors, E4 run time, E5 audit code path and injected faults, E6 error analysis and
  bootstrap, E7 seed sensitivity, E8 drift-strength and PSI-binning sensitivity.
- **Tests** (`tests/`, 24 tests) and a one-command reproduction script
  (`scripts/reproduce.sh`).
- **Dockerfile** for a containerised run.

> The benchmark is **synthetic**. Its numbers characterise the code path and the
> monitoring protocol; they are not estimates of performance on real legal documents.
> See `../paper/REPRODUCIBILITY.md` and `../paper/REVIEWER_ACCEPT_TODO.md`.

## Quick Start

```bash
cd code
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1) regenerate the benchmark (three difficulty levels, deterministic)
for d in easy medium hard; do
  PYTHONPATH=src python -m lexsense.ingest.generator_govsense2 \
      --out data/govsense_v2/$d --difficulty $d
done

# 2) train and evaluate the reference baseline
PYTHONPATH=src python -m lexsense.train_classifier \
    --data_dir data/govsense_v2/medium --out_dir .cache/model
PYTHONPATH=src python -m lexsense.evaluate \
    --data_dir data/govsense_v2/medium --model_dir .cache/model

# 3) all experiments reported in the paper (writes ../paper/results/)
PYTHONPATH=src python experiments/run_all.py

# 4) tests
PYTHONPATH=src python -m pytest tests -q
```

or simply

```bash
bash scripts/reproduce.sh
```

which also rebuilds the PDF and runs the PDF-margin and reference checks.

## Dataset: GovSense-1k v2 (synthetic, for diagnostics)

- **Total**: 1,320 items per difficulty = 1,200 core + 120 low-resource stress
- **Labels**: `governance` (400), `contract` (300), `lawsuit` (250), `asset` (250)
- **Core languages**: `en`, `ko`, `fr` (paired with jurisdiction EU/US/KR/FR)
- **Stress languages**: `es`, `ar`, `vi` (40 each, 10 per category)
- **Fields**: `id`, `title`, `body`, `category`, `jurisdiction`, `language`, `timestamp`,
  `month`, `era`, `signposted`, `difficulty`, `url`, `evidence_spans`
- **Difficulty**: label salience 0.95 / 0.75 / 0.55 with 0 / 2 / 3 neutral distractors
- **Drift**: month-3 re-terming rate 0.7; litigation share 10% → 36%
- **Splits**: class-stratified 70/15/15 (`train` 840, `dev` 179, `test` 301)

Each directory contains `govsense_v2.jsonl`, `train/dev/test.jsonl`, `labels.csv` and
`meta.json` (all generator settings, so any run can be reproduced).

> `data/govsense_1k/` (v1) is legacy. Its titles state the label, so a bag-of-words model
> reaches 100% accuracy; it is kept only as a smoke test of the code path. Use v2 for any
> measurement.

## Project Layout

```
experiments/run_all.py             # E1-E8 -> ../paper/results/{results.json,RESULTS.md}, figures
scripts/reproduce.sh              # data -> experiments -> tests -> PDF -> checks
scripts/generate_govsense_1k.py   # legacy v1 generator wrapper
src/lexsense/
  ingest/generator_govsense2.py   # v2 generator (difficulty ladder + drift)
  ingest/generator_govsense.py    # v1 generator (legacy)
  taxonomy.py                     # label taxonomy & mapping
  preprocess.py                   # text cleaning
  train_classifier.py             # TF-IDF + logistic regression baseline
  evaluate.py                     # metrics and report
  drift.py                        # Population Stability Index
  audit.py                        # factuality-audit stub (length/evidence based)
  reporter.py                     # structured report renderer
tests/                            # pytest suite (24 tests)
```

## Docker

```bash
cd code
docker build -t lexsense:starter .
docker run --rm -it -v "$PWD":/app lexsense:starter \
  python -m lexsense.train_classifier --data_dir data/govsense_v2/medium --out_dir .cache/model
```

## License

Apache-2.0 — see `LICENSE`.
