"""Render reference-data.bib as an APA 7th-style reference list for IP&M.

IP&M's Guide for Authors asks for APA 7th in-text citations and an alphabetical
reference list.  BibTeX styles shipped with elsarticle (elsarticle-harv) are
Harvard, so the reference list is generated here from the verified .bib file
instead of from a .bst, and emitted as a natbib-compatible thebibliography.

Usage:  python3 tools/make_references.py        (writes 095_references.tex)
"""
from __future__ import annotations

import re
from pathlib import Path

from pybtex.database import parse_file

HERE = Path(__file__).resolve().parent.parent
BIB = HERE / "reference-data.bib"
OUT = HERE / "095_references.tex"

# Words whose capitalisation must survive sentence casing (acronyms, proper nouns).
PROTECT = {
    "AI", "BERT", "LEGAL-BERT", "LexGLUE", "LegalBench", "CUAD", "MultiEURLEX",
    "XTREME", "mT5", "T5", "GPT", "GPT-4", "Llama", "NLP", "PSI", "EU", "ACM",
    "NeurIPS", "JMLR", "Muppets", "Kolmogorov-Smirnov", "English", "Language",
    "LLM", "LLMs", "GDPR", "DSA", "RAG", "RAGTruth", "MINICHECK",
}

TITLE_OVERRIDES = {
    "aletras2016echr": "Predicting judicial decisions of the European Court of Human Rights: A natural language processing perspective",
    "bender2021stochastic": "On the dangers of stochastic parrots: Can language models be too big?",
    "bommasani2021foundation": "On the opportunities and risks of foundation models",
    "brown2020gpt3": "Language models are few-shot learners",
    "chalkidis2020legalbert": "LEGAL-BERT: The muppets straight out of law school",
    "chalkidis2021multieurlex": "MultiEURLEX \u2013 A multi-lingual and multi-label legal document classification dataset for zero-shot cross-lingual transfer",
    "chalkidis2022lexglue": "LexGLUE: A benchmark dataset for legal language understanding in English",
    "conneau2020xlmr": "Unsupervised cross-lingual representation learning at scale",
    "devlin2019bert": "BERT: Pre-training of deep bidirectional transformers for language understanding",
    "EUAIAct2024": "Regulation (EU) 2024/1689 of the European Parliament and of the Council laying down harmonised rules on artificial intelligence (Artificial Intelligence Act)",
    "gama2014drift": "A survey on concept drift adaptation",
    "gretton2012mmd": "A kernel two-sample test",
    "guha2023legalbench": "LegalBench: A collaboratively built benchmark for measuring legal reasoning in large language models",
    "hendrycks2021cuad": "CUAD: An expert-annotated NLP dataset for legal contract review",
    "hu2020xtreme": "XTREME: A massively multilingual multi-task benchmark for evaluating cross-lingual generalization",
    "ji2023hallucination": "Survey of hallucination in natural language generation",
    "lewis2020rag": "Retrieval-augmented generation for knowledge-intensive NLP tasks",
    "massey1951ks": "The Kolmogorov\u2013Smirnov test for goodness of fit",
    "maynez2020faithfulness": "On faithfulness and factuality in abstractive summarization",
    "mitchell2019modelcards": "Model cards for model reporting",
    "niklaus2023multilegal": "MultiLegalPile: A 689GB multilingual legal corpus",
    "nllb2022": "No language left behind: Scaling human-centered machine translation",
    "openai2023gpt4": "GPT-4 technical report",
    "ouyang2022instructgpt": "Training language models to follow instructions with human feedback",
    "pineau2021reproducibility": "Improving reproducibility in machine learning research (A report from the NeurIPS 2019 Reproducibility Program)",
    "raffel2020t5": "Exploring the limits of transfer learning with a unified text-to-text transformer",
    "reimers2019sbert": "Sentence-BERT: Sentence embeddings using Siamese BERT-networks",
    "reimers2020multilingual": "Making monolingual sentence embeddings multilingual using knowledge distillation",
    "touvron2023llama2": "Llama 2: Open foundation and fine-tuned chat models",
    "weidinger2021taxonomy": "Ethical and social risks of harm from language models",
    "xue2021mt5": "mT5: A massively multilingual pre-trained text-to-text transformer",
    "yurdakul2020psi": "Statistical properties of the population stability index",
    "zhong2020legalai": "How does NLP benefit legal system: A summary of legal artificial intelligence",
    # --- 2024-2026 additions (revised manuscript) ---
    "fei2024lawbench": "LawBench: Benchmarking legal knowledge of large language models",
    "li2025legalagentbench": "LegalAgentBench: Evaluating LLM agents in legal domain",
    "niklaus2025lawinstruct": "LawInstruct: A resource for studying language model adaptation to the legal domain",
    "pipitone2024legalbenchrag": "LegalBench-RAG: A benchmark for retrieval-augmented generation in the legal domain",
    "guldimann2024complai": "COMPL-AI framework: A technical interpretation and LLM benchmarking suite for the EU Artificial Intelligence Act",
    "galli2026aiact": "Approaching the AI Act... with AI: LLMs and knowledge graphs to extract and analyse obligations",
    "dalpont2025lost": "\u201cLost in EU regulation? Don\u2019t worry, AI found the obligation\u201d: Extracting and representing legal obligations in the GDPR, the DSA and the AI Act",
    "yun2024citizen": "Improving citizen-government interactions with generative artificial intelligence: Novel human-computer interaction strategies for policy understanding through large language models",
    "yang2025polisbench": "POLIS-Bench: Towards multi-dimensional evaluation of LLMs for bilingual policy tasks in governmental scenarios",
    "sharma2025fauxpolyglot": "Faux Polyglot: A study on information disparity in multilingual large language models",
    "reuel2024betterbench": "BetterBench: Assessing AI benchmarks, uncovering issues, and establishing best practices",
    "eriksson2025trust": "Can we trust AI benchmarks? An interdisciplinary review of current issues in AI evaluation",
    "pacchiardi2024cleverhans": "Leaving the barn door open for Clever Hans: Simple features predict LLM benchmark answers",
    "lipton2018labelshift": "Detecting and correcting for label shift with black box predictors",
    "hinder2024drift": "One or two things we know about concept drift\u2014A survey on monitoring in evolving environments. Part A: Detecting concept drift",
    "jang2024driftwatch": "DriftWatch: A tool that automatically detects data drift and extracts representative examples affected by drift",
    "naveed2025monitoring": "Monitoring machine learning systems: A multivocal literature review",
    "niu2024ragtruth": "RAGTruth: A hallucination corpus for developing trustworthy retrieval-augmented language models",
    "tang2024minicheck": "MiniCheck: Efficient fact-checking of LLMs on grounding documents",
}


def clean(text: str) -> str:
    text = text.strip()
    while text.startswith("{") and text.endswith("}"):
        text = text[1:-1].strip()
    text = re.sub(r"\{([^{}]*)\}", r"\1", text)
    text = text.replace("--", "\u2013").replace("~", " ")
    return re.sub(r"\s+", " ", text).strip()


def sentence_case(text: str) -> str:
    words = text.split(" ")
    out = []
    for i, word in enumerate(words):
        core = word.strip('.,:;()[]')
        keep = (
            i == 0
            or core in PROTECT
            or re.search(r"[A-Z]{2,}", core)
            or re.search(r"\d", core)
            or (out and out[-1].endswith(":"))
        )
        if keep:
            out.append(word)
        else:
            out.append(word[0].lower() + word[1:] if word else word)
    return " ".join(out)


def _hyphen_join(given: str) -> str:
    """Initials in APA form: 'Ming-Wei' -> 'M.-W.', 'Marta R.' -> 'M. R.'."""
    out = []
    for token in given.split():
        subs = [s[0] + "." for s in token.split("-") if s]
        out.append("-".join(subs))
    return " ".join(out)


def fmt_author(person) -> str:
    last = " ".join(person.prelast_names + person.last_names).strip()
    first = " ".join(person.first_names).strip()
    if person.middle_names:
        first = (first + " " + " ".join(person.middle_names)).strip()
    if not first:
        return last
    return f"{last}, {_hyphen_join(first)}"


def fmt_authors(entry) -> str:
    persons = list(entry.persons.get("author", []))
    others = any(str(p).strip().lower() == "others" for p in persons)
    persons = [p for p in persons if str(p).strip().lower() != "others"]
    names = [fmt_author(p) for p in persons]
    if not names:
        return ""
    if others:
        return ", ".join(names) + " et al."
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", \\& " + names[-1]
    return ", ".join(names[:19]) + ", ... " + names[-1]


def bibitem_label(entry, year: str) -> str:
    persons = [p for p in entry.persons.get("author", []) if str(p).strip().lower() != "others"]
    if not persons:
        return f"Anonymous({year})"
    last = " ".join(persons[0].prelast_names + persons[0].last_names).strip()
    if len(persons) == 1:
        return f"{last}({year})"
    if len(persons) == 2:
        last2 = " ".join(persons[1].prelast_names + persons[1].last_names).strip()
        return f"{last} \\& {last2}({year})"
    return f"{last} et al.({year})"


def sort_key(entry):
    persons = [p for p in entry.persons.get("author", []) if str(p).strip().lower() != "others"]
    last = (persons[0].last_names[-1] if persons and persons[0].last_names else "zzz").lower()
    return (last, entry.fields.get("year", ""))


def stop(text: str) -> str:
    """Add the sentence-final period unless the title already ends a sentence."""
    return text if text.rstrip().endswith(("?", "!")) else text + "."


def render(key: str, entry) -> str:
    f = entry.fields
    year = f.get("year", "n.d.")
    title = clean(TITLE_OVERRIDES.get(key) or sentence_case(clean(f.get("title", ""))))
    authors = fmt_authors(entry)
    label = bibitem_label(entry, year)
    doi = f.get("doi", "").strip()
    url = f.get("url", "").strip()
    link = f"\\url{{https://doi.org/{doi}}}" if doi else (f"\\url{{{url}}}" if url else "")
    tail = f" {link}" if link else ""
    kind = entry.type

    if kind == "article":
        journal = clean(f.get("journal", ""))
        volume = f.get("volume", "").strip()
        number = f.get("number", "").strip()
        pages = clean(f.get("pages", ""))
        if journal.lower().startswith("arxiv"):
            arx = re.search(r"arXiv:(\S+)", journal)
            ident = arx.group(1) if arx else ""
            body = f"\\textit{{{title}}} [Preprint]. arXiv."
            if not link and ident:
                tail = f" \\url{{https://arxiv.org/abs/{ident}}}"
        else:
            body = f"{stop(title)} \\textit{{{journal}}}"
            if volume:
                body += f", \\textit{{{volume}}}"
            if number:
                body += f"({number})"
            if pages:
                body += f", {pages}"
            body += "."
    elif kind == "inproceedings":
        book = clean(f.get("booktitle", ""))
        pages = clean(f.get("pages", ""))
        body = f"{stop(title)} In \\textit{{{book}}}"
        if pages:
            body += f" (pp. {pages})"
        body += "."
        publisher = clean(f.get("publisher", ""))
        if publisher:
            body += f" {publisher}."
    elif kind == "misc":
        how = clean(f.get("howpublished", ""))
        body = f"\\textit{{{title}}}."
        if how:
            body += f" {how}."
    else:
        body = f"{title}."

    who = f"{authors} " if authors else ""
    text = f"{who}({year}). {body}{tail}"
    return f"\\bibitem[{label}]{{{key}}} {text}"


def main() -> None:
    bib = parse_file(str(BIB))
    entries = sorted(bib.entries.items(), key=lambda kv: sort_key(kv[1]))
    lines = [
        "% Generated by tools/make_references.py from reference-data.bib.",
        "% APA 7th-style list, alphabetical, natbib-compatible labels.",
        "\\begin{thebibliography}{99}",
        "",
    ]
    for key, entry in entries:
        lines.append(render(key, entry))
        lines.append("")
    lines.append("\\end{thebibliography}")
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT} with {len(entries)} entries")


if __name__ == "__main__":
    main()
