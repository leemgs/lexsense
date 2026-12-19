#!/usr/bin/env bash
# Reproduce every number reported in the manuscript and rebuild both PDFs.
#
#   bash scripts/reproduce.sh
#
# Requires Python >= 3.9 with the packages in requirements.txt and a TeX
# installation.  The script regenerates the benchmark, runs the experiments
# (E1-E10), executes the test suite, builds the elsarticle preprint, builds the
# Language Resources and Evaluation submission (Springer sn-jnl) and checks both
# PDFs for over-wide content.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 1/6 regenerate GovSense-1k v2 (difficulty ladder)"
for difficulty in easy medium hard; do
  PYTHONPATH=src python -m lexsense.ingest.generator_govsense2 \
      --out "data/govsense_v2/${difficulty}" --difficulty "${difficulty}"
done

echo "== 2/6 run experiments (E1-E10)"
PYTHONPATH=src python experiments/run_all.py

echo "== 3/6 run unit tests"
PYTHONPATH=src python -m pytest tests -q

echo "== 4/6 build the author preprint (elsarticle)"
( cd ../paper && python3 tools/make_references.py >/dev/null \
  && pdflatex -interaction=nonstopmode main.tex >/dev/null \
  && pdflatex -interaction=nonstopmode main.tex > build.log )

echo "== 5/6 build the LRE submission (Springer sn-jnl, single .tex)"
( cd ../paper && python3 tools/make_lre_manuscript.py >/dev/null )
if command -v tectonic >/dev/null 2>&1; then
  ( cd ../paper/lre && tectonic -X compile manuscript.tex >/dev/null )
elif command -v pdflatex >/dev/null 2>&1; then
  ( cd ../paper/lre && pdflatex -interaction=nonstopmode manuscript >/dev/null \
    && bibtex manuscript >/dev/null \
    && pdflatex -interaction=nonstopmode manuscript >/dev/null \
    && pdflatex -interaction=nonstopmode manuscript > manuscript.log )
fi

echo "== 6/6 checks (Overfull boxes, page boxes, references)"
! grep -q "Overfull \\\\hbox" ../paper/build.log
grep -q "Output written" ../paper/build.log
python ../paper/tools/check_pdf.py ../paper/main.pdf
if [ -f ../paper/lre/manuscript.pdf ]; then
  python ../paper/tools/check_pdf.py ../paper/lre/manuscript.pdf
fi
python ../paper/tools/verify_refs.py --bib ../paper/reference-data.bib --out ../paper/REFERENCE_VERIFICATION.md

echo "done."
