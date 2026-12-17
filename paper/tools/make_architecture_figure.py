"""Draw the LexSense architecture figure at its final print size.

    python paper/tools/make_architecture_figure.py

The figure is drawn on a 4.9 x 2.4 inch canvas, which is the size at which it is
included in the manuscript (\linewidth of the Springer single-column layout), so
the font sizes below are the sizes that appear in print.  Output is a vector PDF
(plus a 600 dpi PNG for quick inspection), which satisfies the journal's
artwork requirement for line art.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

MODULES = ["1 Detect", "2 Collect", "3 Analyse", "4 Report", "5 Interface"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outdir", default="paper")
    args = ap.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(4.9, 2.4))
    ax.set_xlim(0, 4.9)
    ax.set_ylim(0, 2.4)
    ax.axis("off")

    width, height, y = 0.82, 0.52, 1.42
    xs = [0.10, 1.06, 2.02, 2.98, 3.94]
    for title, x in zip(MODULES, xs):
        ax.add_patch(FancyBboxPatch((x, y), width, height,
                                    boxstyle="round,pad=0.015,rounding_size=0.06",
                                    linewidth=0.8, edgecolor="#2f4f6f", facecolor="#e8eef5"))
        ax.text(x + width / 2, y + height / 2, title, ha="center", va="center",
                fontsize=7.2, fontweight="bold", color="#1d3448")
    for i in range(len(xs) - 1):
        ax.add_patch(FancyArrowPatch((xs[i] + width + 0.01, y + height / 2),
                                     (xs[i + 1] - 0.01, y + height / 2),
                                     arrowstyle="-|>", mutation_scale=7,
                                     linewidth=0.8, color="#2f4f6f"))

    # Evidence store feeding analysis and reporting.
    ax.add_patch(FancyBboxPatch((2.02, 0.95), 1.78, 0.30,
                                boxstyle="round,pad=0.015,rounding_size=0.05",
                                linewidth=0.7, edgecolor="#7a5c2f", facecolor="#f6efe1",
                                linestyle="--"))
    ax.text(2.91, 1.10, "evidence spans, provenance, audit log", ha="center", va="center",
            fontsize=5.8, color="#5a421f")
    for x in (2.02 + width / 2, 2.98 + width / 2):
        ax.add_patch(FancyArrowPatch((x, y - 0.01), (x, 1.28), arrowstyle="<|-|>",
                                     mutation_scale=6, linewidth=0.7, color="#7a5c2f"))

    # Human feedback: interface -> down -> left -> up into analysis.
    loop_y = 0.48
    style = dict(color="#3d6b45", linewidth=0.7, linestyle=(0, (3, 1.5)))
    ax.plot([4.35, 4.35], [y - 0.02, loop_y], **style)
    ax.plot([4.35, 2.43], [loop_y, loop_y], **style)
    ax.add_patch(FancyArrowPatch((2.43, loop_y), (2.43, y - 0.01), arrowstyle="-|>",
                                 mutation_scale=7, **style))
    ax.text(3.39, loop_y + 0.09, "expert corrections feed retraining", ha="center",
            va="center", fontsize=5.8, color="#3d6b45")

    ax.text(0.10, 2.22, "in: statutes, notices, contracts, case law, releases", fontsize=6.0,
            color="#33475c")
    ax.text(0.10, 2.05, "out: evidence-linked structured reports, auditable trail", fontsize=6.0,
            color="#33475c")

    fig.tight_layout(pad=0.1)
    fig.savefig(out / "fig-system_architecture.pdf", bbox_inches="tight")
    fig.savefig(out / "fig-system_architecture.png", dpi=600, bbox_inches="tight")
    print("wrote", out / "fig-system_architecture.pdf", "and .png (600 dpi)")


if __name__ == "__main__":
    main()
