#!/usr/bin/env bash
# Reproduce every number reported in the manuscript.
#
#   bash scripts/reproduce.sh
#
# Requires Python >= 3.9 with the packages in requirements.txt and a TeX
# installation (pdflatex, bibtex).  The script regenerates the benchmark,
# runs the experiments, executes the test suite, builds the PDF and checks the
# PDF for over-wide content.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/5 regenerate GovSense-1k v2 (difficulty ladder)"
for difficulty in easy medium hard; do
  PYTHONPATH=src python -m lexsense.ingest.generator_govsense2 \
      --out "data/govsense_v2/${difficulty}" --difficulty "${difficulty}"
done

echo "== 2/5 run experiments (E1-E8)"
PYTHONPATH=src python experiments/run_all.py

echo "== 3/5 run unit tests"
PYTHONPATH=src python -m pytest tests -q

echo "== 4/5 build the manuscript (elsarticle, Elsevier submission build)"
( cd ../paper && python3 tools/make_references.py >/dev/null \
  && pdflatex -interaction=nonstopmode main.tex >/dev/null \
  && pdflatex -interaction=nonstopmode main.tex > build.log \
  && pdflatex -interaction=nonstopmode title_page.tex >/dev/null )

echo "== 5/5 checks (Overfull boxes, undefined references, page width, references)"
! grep -q "Overfull \\\\hbox" ../paper/build.log
grep -q "Output written" ../paper/build.log
python ../paper/tools/check_pdf.py ../paper/main.pdf
python ../paper/tools/verify_refs.py --bib ../paper/reference-data.bib --out ../paper/REFERENCE_VERIFICATION.md

echo "done."
