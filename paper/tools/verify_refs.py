"""Verify every entry of reference-data.bib against Crossref, arXiv, or the
publisher's own page.

    python paper/tools/verify_refs.py

Resolution order for each entry:
  1. an explicit ``doi`` field  -> https://api.crossref.org/works/{doi}
  2. an arXiv URL               -> http://export.arxiv.org/api/query
  3. any other URL              -> fetched and searched for the title tokens
     (JMLR articles, the EU AI Act on EUR-Lex)

The authoritative title, year, container, volume, pages and DOI are compared
with the entry and written to paper/REFERENCE_VERIFICATION.md.  The script exits
non-zero if any entry cannot be resolved or if a title/author/year disagrees.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CROSSREF = "https://api.crossref.org/works"
ARXIV = "http://export.arxiv.org/api/query"
UA = {"User-Agent": "lexsense-refcheck/1.0 (mailto:leemgs@gmail.com)"}


def http_get(url: str, tries: int = 4) -> str:
    last = ""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as exc:  # pragma: no cover - network dependent
            last = f"{type(exc).__name__}: {exc}"
            time.sleep(1.5 * (attempt + 1))
    return f"__ERROR__ {last}"


def parse_bib(text: str):
    """Line-based BibTeX reader (robust to a last field without a comma)."""
    entries, current, depth = [], None, 0
    for line in text.splitlines():
        if current is None:
            m = re.match(r"@(\w+)\{\s*([^,]+),\s*$", line)
            if m:
                current = {"kind": m.group(1), "key": m.group(2).strip(), "body": []}
                depth = 1
            continue
        if line.strip() == "}":
            fields = {}
            body = "\n".join(current["body"])
            for f in re.finditer(r"(\w+)\s*=\s*\{(.*?)\}\s*,?\s*$", body, re.M | re.S):
                fields[f.group(1).lower()] = re.sub(r"\s+", " ", f.group(2)).strip()
            entries.append({"kind": current["kind"], "key": current["key"], "fields": fields})
            current = None
            continue
        current["body"].append(line)
    return entries


def norm_tokens(s: str):
    s = re.sub(r"\\[a-z]+", " ", s or "")
    s = re.sub(r"[{}]", "", s).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return [t for t in s.split() if len(t) > 1]


def similarity(a: str, b: str) -> float:
    ta, tb = set(norm_tokens(a)), set(norm_tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta), len(tb))


def containment(a: str, b: str) -> float:
    """Share of the shorter title's tokens that appear in the longer one."""
    ta, tb = set(norm_tokens(a)), set(norm_tokens(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def crossref(doi: str):
    body = http_get(f"{CROSSREF}/{urllib.parse.quote(doi)}")
    if body.startswith("__ERROR__"):
        return None, body
    try:
        msg = json.loads(body)["message"]
    except Exception:
        return None, "unparsable Crossref payload"
    return {
        "title": (msg.get("title") or [""])[0],
        "year": str((msg.get("issued", {}).get("date-parts") or [[None]])[0][0]),
        "container": (msg.get("container-title") or [""])[0],
        "volume": msg.get("volume") or "",
        "issue": msg.get("issue") or "",
        "pages": msg.get("page") or "",
        "doi": msg.get("DOI") or "",
        "authors": [a.get("family", "") for a in (msg.get("author") or [])],
    }, ""


def arxiv(aid: str):
    body = http_get(f"{ARXIV}?id_list={aid}")
    if body.startswith("__ERROR__"):
        return None, body
    entry = re.search(r"<entry>(.*?)</entry>", body, re.S)
    if not entry:
        return None, "no arXiv entry"
    block = entry.group(1)
    title = re.sub(r"\s+", " ", re.search(r"<title>(.*?)</title>", block, re.S).group(1)).strip()
    published = re.search(r"<published>(\d{4})", block)
    authors = re.findall(r"<name>(.*?)</name>", block)
    return {"title": title, "year": published.group(1) if published else "",
            "container": "arXiv", "doi": f"10.48550/arXiv.{aid}",
            "authors": [a.split()[-1] for a in authors]}, ""


def web(url: str, needle: str):
    body = http_get(url)
    if body.startswith("__ERROR__"):
        return None, body
    text = re.sub(r"<[^>]+>", " ", body)
    text = re.sub(r"\s+", " ", text)
    hits = sum(1 for token in set(norm_tokens(needle)) if token in text.lower())
    total = max(len(set(norm_tokens(needle))), 1)
    return {"title": needle, "year": "", "container": url,
            "doi": "", "authors": [], "keyword_hits": hits, "keyword_total": total}, ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bib", default="paper/reference-data.bib")
    ap.add_argument("--out", default="paper/REFERENCE_VERIFICATION.md")
    args = ap.parse_args()
    bib_path = Path(args.bib)
    entries = parse_bib(bib_path.read_text(encoding="utf-8"))

    rows, problems = [], []
    for entry in entries:
        f = entry["fields"]
        title = f.get("title", "")
        url = f.get("url", "")
        doi = f.get("doi", "")
        record = {
            "key": entry["key"], "kind": entry["kind"], "title": title,
            "bib_year": f.get("year", ""),
            "bib_container": f.get("booktitle") or f.get("journal", ""),
            "bib_volume": f.get("volume", ""), "bib_pages": f.get("pages", ""),
            "bib_doi": doi, "bib_author1": (f.get("author", "").split(" and ")[0]).split(",")[0].strip("{}"),
        }
        found, error, method = None, "", ""
        if doi:
            found, error = crossref(doi)
            method = f"Crossref DOI {doi}"
        if found is None:
            m = re.search(r"arxiv\.org/abs/([\w.\-/]+)", url) or re.search(r"arXiv:([\w.\-/]+)", f.get("journal", ""))
            if m:
                found, error = arxiv(m.group(1))
                method = f"arXiv {m.group(1)}"
        if found is None:
            check_url = f.get("verifyurl") or url
            if check_url:
                found, error = web(check_url, title)
                method = f"publisher page {check_url}"

        if found is None:
            record["status"] = "UNRESOLVED"
            record["detail"] = error or "no resolvable registry record"
            problems.append(f"`{entry['key']}`: unresolved ({error})")
        else:
            score = max(similarity(title, found.get("title", "")),
                        containment(title, found.get("title", "")))
            record.update({
                "method": method,
                "found_title": found.get("title", ""),
                "found_year": found.get("year", ""),
                "found_container": found.get("container", ""),
                "found_volume": found.get("volume", ""),
                "found_pages": found.get("pages", ""),
                "found_doi": found.get("doi", ""),
                "title_similarity": round(score, 3),
            })
            issues = []
            if score < 0.9:
                issues.append(f"title similarity {score:.2f}")
            if record["bib_year"] and record["found_year"] and record["bib_year"] != record["found_year"]:
                issues.append(f"year {record['bib_year']} vs {record['found_year']}")
            if record["bib_pages"] and record["found_pages"] and \
                    record["bib_pages"].replace("--", "-") != record["found_pages"].replace("--", "-"):
                issues.append(f"pages {record['bib_pages']} vs {record['found_pages']}")
            first_bib = re.sub(r"[^a-z]", "", record["bib_author1"].lower())
            if found.get("authors"):
                first_found = re.sub(r"[^a-z]", "", found["authors"][0].lower())
                if first_bib and first_found and first_bib not in first_found and first_found not in first_bib \
                        and not first_found.startswith(first_bib[:4]):
                    issues.append(f"first author {record['bib_author1']} vs {found['authors'][0]}")
            if found.get("keyword_hits") is not None and found["keyword_hits"] < found["keyword_total"] - 2:
                issues.append(f"page keyword hits {found['keyword_hits']}/{found['keyword_total']}")
            record["issues"] = issues
            record["status"] = "OK" if not issues else "MISMATCH"
            if issues:
                problems.append(f"`{entry['key']}`: " + "; ".join(issues))
        rows.append(record)
        time.sleep(0.3)

    ok = sum(1 for r in rows if r["status"] == "OK")
    lines = ["# Reference verification", "",
             f"Bib file: `{bib_path}` — **{len(rows)} entries**, {ok} verified, {len(problems)} problem(s).", "",
             "Generated by `paper/tools/verify_refs.py`. Each entry is resolved through its DOI "
             "(Crossref, `https://api.crossref.org/works/{doi}`), its arXiv identifier "
             "(`export.arxiv.org/api/query`), or the publisher page URL, and the registry metadata is "
             "compared with the BibTeX entry (title, year, pages, first author).", "",
             "| # | key | status | resolution | registry title | year | container | DOI |",
             "|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(
            f"| {i} | `{r['key']}` | {r['status']} | {r.get('method','')} | "
            f"{(r.get('found_title','') or '')[:60]} | {r.get('found_year','')} | "
            f"{(r.get('found_container','') or '')[:34]} | {r.get('found_doi','')} |")
    lines += ["", "## Problems", ""]
    lines += [f"- {p}" for p in problems] if problems else ["- none — every entry resolves and agrees with the registry."]
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
