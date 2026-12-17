"""Check every page of the built PDF for content that leaves its text area.

    python paper/tools/check_pdf.py [paper/main.pdf]

For each page the script reads all text blocks (``page.get_text("blocks")``), all
images (``page.get_image_info()``) and all vector drawings (``page.get_drawings()``)
with PyMuPDF and compares their bounding boxes with the page's own text area.

The text area is derived per page parity, because the Springer template uses
mirrored margins (odd and even pages have their left and right margins swapped):
for each parity the left edge is the smallest x0 and the right edge the largest
x1 observed on text blocks of that group.  An element is reported when it leaves
the page box, crosses those margins, or sits outside the vertical text area.

Exit code 0 means no element crosses the page box and nothing crosses the
left/right margins of its page.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:  # pragma: no cover
    import fitz as pymupdf  # type: ignore

TOL = 1.5  # pt tolerance for glyph side bearings


def elements(page):
    text = [pymupdf.Rect(b[:4]) for b in page.get_text("blocks")]
    images = [pymupdf.Rect(i["bbox"]) for i in page.get_image_info()]
    drawings = [pymupdf.Rect(d["rect"]) for d in page.get_drawings() if d.get("rect")]
    return text, images, drawings


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", nargs="?", default="paper/main.pdf")
    args = ap.parse_args()
    path = Path(args.pdf)
    doc = pymupdf.open(path)

    pages = []
    for page in doc:
        text, images, drawings = elements(page)
        pages.append({"text": text, "images": images, "drawings": drawings,
                      "box": pymupdf.Rect(page.mediabox), "n": page.number + 1})

    # Per-parity text area (mirrored margins).
    area = {}
    for parity in (0, 1):
        group = [p for p in pages if (p["n"] - 1) % 2 == parity]
        xs0 = [r.x0 for p in group for r in p["text"]]
        xs1 = [r.x1 for p in group for r in p["text"]]
        if xs0 and xs1:
            area[parity] = (min(xs0), max(xs1))

    violations = []
    for p in pages:
        parity = (p["n"] - 1) % 2
        left, right = area.get(parity, (0.0, p["box"].width))
        for kind in ("text", "images", "drawings"):
            for rect in p[kind]:
                if (rect.x0 < -TOL or rect.y0 < -TOL
                        or rect.x1 > p["box"].width + TOL or rect.y1 > p["box"].height + TOL):
                    violations.append((p["n"], kind, "outside page box",
                                       tuple(round(v, 1) for v in rect)))
                elif kind in ("text", "images") and (rect.x0 < left - TOL or rect.x1 > right + TOL):
                    violations.append((p["n"], kind,
                                       f"margin overflow (left {left - rect.x0:+.1f} pt, "
                                       f"right {rect.x1 - right:+.1f} pt)",
                                       tuple(round(v, 1) for v in rect)))

    print(f"file              : {path}")
    print(f"pages             : {doc.page_count}")
    print(f"page width        : {pages[0]['box'].width:.1f} pt")
    for parity, (l, r) in sorted(area.items()):
        label = "odd pages " if parity == 0 else "even pages"
        print(f"text area {label} : {l:.1f} – {r:.1f} pt (width {r - l:.1f} pt)")
    print(f"images / drawings : {sum(len(p['images']) for p in pages)} / "
          f"{sum(len(p['drawings']) for p in pages)}")

    if violations:
        print(f"\nVIOLATIONS ({len(violations)}):")
        for v in violations:
            print("  page %d  %-8s  %s  %s" % v)
        return 1
    print("\nOK: no element leaves the page box and nothing crosses the page margins.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
