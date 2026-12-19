"""Flatten the section files into a single Springer Nature manuscript for LRE.

Language Resources and Evaluation (Springer) asks for a submission prepared with
the Springer Nature LaTeX template and for the manuscript to be a *single*
.tex document ("Please do not use \\input{...}").  This script therefore
concatenates the section files that also drive the elsarticle build, so the two
builds cannot drift apart.

Usage
-----
    python tools/make_lre_manuscript.py            # writes lre/manuscript.tex
    cd lre && pdflatex manuscript && bibtex manuscript && \
        pdflatex manuscript && pdflatex manuscript

The class file (sn-jnl.cls) and the bibliography style (sn-basic.bst) of the
Springer Nature template are kept in this directory.
"""

from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent           # paper/
OUT_DIR = HERE / "lre"
OUT = OUT_DIR / "manuscript.tex"

TITLE = "LexSense: A Reproducible Framework and Diagnostic Benchmark for Multilingual Access to Legal and Government Information"

AUTHOR_BLOCK = r"""\author*[1]{\fnm{Geunsik} \sur{Lim}}\email{leemgs@g.skku.edu}
\equalcont{ORCID: 0000-0003-1845-7132}

\affil*[1]{\orgdiv{Department of Electrical and Computer Engineering}, \orgname{Sungkyunkwan University}, \orgaddress{\street{2066 Seobu-ro, Jangan-gu}, \city{Suwon}, \postcode{16419}, \state{Gyeonggi-do}, \country{South Korea}}}
"""

SECTIONS = [
    ("Introduction", "020_introduction.tex", "sec:introduction"),
    ("Background and Related Work", "040_background.tex", "sec:background"),
    ("LexSense: Design and Implementation", "050_design.tex", "sec:lexsense"),
    ("A Theory of Salience, Re-terming and Monitorability", "045_theory.tex", "sec:theory"),
    ("Benchmark and Evaluation", "065_evaluation.tex", "sec:evaluation"),
    ("Extended Evaluation: Drift, Monitors and Auditability", "067_extended_evaluation.tex", "sec:extended"),
    ("Discussion", "070_discussion.tex", "sec:discussion"),
    ("Ethical and Societal Impact", "075_ethical_impact.tex", "sec:ethics"),
    ("Limitations and Future Directions", "085_limitation.tex", "sec:limitations"),
    ("Conclusion", "090_conclusion.tex", "sec:conclusion"),
]

PREAMBLE = r"""%Version 3.1 December 2024 of the Springer Nature LaTeX authoring template.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Language Resources and Evaluation (Springer; SCIE; hybrid journal whose
% subscription route carries no APC). Submission prepared on 2026-12-19.
%
% Journal facts used for this build, from the publisher's own pages:
%   * SCIE: Web of Science Core Collection, Science Citation Index Expanded
%     (https://link.springer.com/journal/10579 ; Clarivate Master Journal List,
%     ISSN 1574-020X / 1574-0218).
%   * Publishing model: Hybrid. "Authors can also choose to publish under the
%     subscription publishing model (no APC charges apply)" - How to publish
%     with us. Open access APC GBP 2,590 / USD 3,590 / EUR 2,890 is optional.
%   * Abstract 150-250 words; 4-6 keywords; name-year citations with an
%     alphabetical reference list (APA 7 encouraged); single-blind review, so
%     the author is named in the manuscript.
%   * Reference style: Basic Springer Nature, author-year -> sn-basic.bst.
%   * Figures: vector preferred (EPS); charts at least 300 dpi.
%   * Statements and Declarations block is mandatory.
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\documentclass[pdflatex,sn-basic]{sn-jnl}% Basic Springer Nature Reference Style

%%%% Standard Packages
\usepackage{graphicx}%
\usepackage{multirow}%
\usepackage{amsmath,amssymb,amsfonts}%
\usepackage{amsthm}%
\usepackage{xcolor}%
\usepackage{booktabs}%
\usepackage{array}%
\usepackage[title]{appendix}%
\usepackage{natbib}
\usepackage{url}

\hypersetup{colorlinks=true,urlcolor=blue,linkcolor=black,citecolor=black}
\raggedbottom

\theoremstyle{thmstyleone}%
\newtheorem{theorem}{Theorem}%
\newtheorem{proposition}{Proposition}%
\newtheorem{lemma}{Lemma}%
\newtheorem{corollary}{Corollary}%

\theoremstyle{thmstyletwo}%
\newtheorem{example}{Example}%
\newtheorem{remark}{Remark}%

\theoremstyle{thmstylethree}%
\newtheorem{definition}{Definition}%

\begin{document}

\title[LexSense]{""" + TITLE + r"""}

"""

BACKMATTER = r"""
\backmatter

\bmhead{Acknowledgements}
The author thanks Seungkeun Lee, Jaewon Kim, Chanwoo Choi, Inki Dae, HyoYoung Kim, and Dongseob Park for their constructive comments and valuable feedback that improved this work.

\section*{Statements and Declarations}

\bmhead{Funding}
This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.

\bmhead{Competing interests}
The author declares that he has no financial or non-financial interests that are directly or indirectly related to the work submitted for publication.

\bmhead{Ethics approval}
Not applicable. The study used no human participants, no animal experiments and no personal data; the corpus is produced by a released generator.

\bmhead{Consent to participate and for publication}
Not applicable.

\bmhead{Data availability}
The benchmark generator, the reference implementation, the experiment scripts that produce every number in this paper, and the machine-readable result files are archived in the project repository at \url{https://github.com/leemgs/lexsense}. The corpus is regenerated deterministically from a seed with \texttt{python -m lexsense.ingest.generator\_govsense2 --out <dir> --difficulty <level>}, and all reported results are reproduced with \texttt{python experiments/run\_all.py}. The repository is private while the manuscript is under review --- reviewers and editors may obtain access on request to the corresponding author --- and will be made public on acceptance, in line with the journal's request that described resources be available to readers.

\bmhead{Author contributions}
Geunsik Lim: conceptualization, methodology, software, formal analysis, validation, investigation, data curation, visualization, writing -- original draft, writing -- review and editing.

\bmhead{Use of generative AI and AI-assisted technologies}
Generative AI assistants were used for language editing, code scaffolding and the preparation of tables from the measured result files. All numerical results were produced by executing the released scripts; the author reviewed and edited all content and takes full responsibility for it.

\bibliography{reference-data}

\end{document}
"""


def read(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8").strip()


def abstract() -> str:
    body = read("010_abstract.tex")
    return f"\\abstract{{{body}}}\n"


def keywords() -> str:
    body = read("011_keywords.tex")
    inner = re.search(r"\\begin\{keyword\}(.*?)\\end\{keyword\}", body, re.S).group(1)
    items = [k.strip() for k in inner.split("\\sep") if k.strip()]
    return f"\\keywords{{{', '.join(items)}}}\n"


def clean_bib() -> None:
    """Copy reference-data.bib without the URL that merely repeats the DOI.

    Springer's sn-basic prints a DOI link and a URL; when both fields carry the
    same DOI the reference shows it twice, so the duplicate URL is dropped.
    Entries whose URL is not a DOI link (arXiv, JMLR, EUR-Lex) keep it.
    """
    text = read("reference-data.bib")
    blocks = text.split("\n\n")
    out = []
    for block in blocks:
        m = re.search(r"doi\s*=\s*\{([^}]*)\}", block)
        if m:
            doi = m.group(1).strip().lower()
            block = re.sub(r"\n\s*url\s*=\s*\{https?://(dx\.)?doi\.org/" + re.escape(doi) + r"\},?", "",
                           block, flags=re.I)
            block = block.replace(",\n}", "\n}").replace(",\n\n}", "\n}")
        out.append(block)
    (OUT_DIR / "reference-data.bib").write_text("\n\n".join(out), encoding="utf-8")


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    clean_bib()
    parts = [PREAMBLE, AUTHOR_BLOCK, abstract(), keywords(), "\\maketitle\n"]
    for title, filename, label in SECTIONS:
        body = read(filename)
        parts.append(f"\\section{{{title}}}\\label{{{label}}}\n{body}\n")
    parts.append(BACKMATTER)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT} ({len(OUT.read_text(encoding='utf-8').splitlines())} lines)")


if __name__ == "__main__":
    main()
