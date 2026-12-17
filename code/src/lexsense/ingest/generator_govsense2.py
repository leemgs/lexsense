"""GovSense-1k v2: a controlled-difficulty, drift-aware synthetic benchmark.

The generator for GovSense-1k v1 (``generator_govsense.py``) emits four
title templates and four body sentences; any bag-of-words classifier
separates its classes perfectly, so the corpus cannot be used to *measure*
anything.  Version 2 keeps the same task definition, label taxonomy, size and
language mix, but adds three controlled knobs:

``--difficulty``
    ``easy``   label salience 0.95, no distractor (close to v1).
    ``medium`` label salience 0.75, two class-neutral topical distractors.
    ``hard``   label salience 0.55, three distractors plus a boilerplate
               clause: about half of the documents are not signposted and all
               classes share most of their vocabulary.

Label salience ``sigma`` is the probability that a document contains the
class-signature sentence at all; otherwise the sentence is replaced by a
class-neutral sentence that is identical across the four classes.  This is the
knob that makes the corpus progressively ambiguous for a lexical classifier.

``--drift``
    Class-conditional vocabulary changes after month 2: from month 3 onward a
    configurable fraction of items uses a *new* lexicon for the same class
    (regulatory language is re-termed), which is the distributional shift that
    a drift monitor is supposed to catch.

Everything is deterministic (``--seed``) and the generator writes a
``meta.json`` recording every knob, so any reported number can be reproduced
with one command.  The corpus is **synthetic**; it is a diagnostic probe for
the code path and for drift monitoring, not a substitute for annotated legal
texts.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter
from datetime import date
from pathlib import Path

CATS = [("governance", 400), ("contract", 300), ("lawsuit", 250), ("asset", 250)]
JURIS = ["EU", "US", "KR", "FR"]
# Jurisdiction-language pairing (an EU notice is published in en/fr, a Korean
# notice in ko), so that a document's language is not independent of its source.
JURIS_LANGS = {"EU": ["en", "fr"], "US": ["en"], "KR": ["ko"], "FR": ["fr"]}
LANGS_MAIN = ["en", "ko", "fr"]
LANGS_STRESS = ["es", "ar", "vi"]
MONTHS = ["2024-07", "2024-08", "2024-09"]
# Class composition of each month: the mix of what gets published shifts over
# time (litigation grows from 10% to 36% of items, governance and contract
# notices shrink), which is the label-shift component of the drift.  Rows sum
# to 400 items per month and columns to the class totals 400/300/250/250.
MONTH_CLASS_COUNTS = {
    "2024-07": {"governance": 150, "contract": 120, "lawsuit": 40, "asset": 90},
    "2024-08": {"governance": 135, "contract": 105, "lawsuit": 65, "asset": 95},
    "2024-09": {"governance": 115, "contract": 75, "lawsuit": 145, "asset": 65},
}

DIFFICULTY_PRESETS = {
    "easy": {"salience": 0.95, "distractors": 0},
    "medium": {"salience": 0.75, "distractors": 2},
    "hard": {"salience": 0.55, "distractors": 3},
}

# ---------------------------------------------------------------- lexicons --
# One class-signature sentence per class and language.  The "old" lexicon is
# used in months 1-2, the "new" lexicon in month 3 (drift).
SIGNATURE = {
    "governance": {
        "en": {
            "old": "The notice sets out transparency and risk-management duties for deployers.",
            "new": "The notice sets out algorithmic impact assessment and conformity assessment duties for deployers.",
        },
        "ko": {
            "old": "본 문서는 인공지능 투명성 공개와 위험관리 의무를 규정한다.",
            "new": "본 문서는 알고리즘 영향평가와 적합성 평가 절차를 규정한다.",
        },
        "fr": {
            "old": "Ce document definit les obligations de transparence et de gestion des risques.",
            "new": "Ce document definit l'evaluation d'impact algorithmique et la procedure de conformite.",
        },
    },
    "contract": {
        "en": {
            "old": "The agreement includes an audit clause, a data-processing addendum and a liability cap.",
            "new": "The agreement includes a model escrow, a training-data warranty and an indemnity carve-out.",
        },
        "ko": {
            "old": "본 계약은 감사 조항과 데이터 처리 부속서, 책임 한도 조항을 포함한다.",
            "new": "본 계약은 모델 에스크로와 학습데이터 보증, 면책 예외 조항을 포함한다.",
        },
        "fr": {
            "old": "Le contrat comprend une clause d'audit, un avenant sur les donnees et un plafond de responsabilite.",
            "new": "Le contrat comprend un sequestre de modele, une garantie sur les donnees d'entrainement et une clause d'indemnisation.",
        },
    },
    "lawsuit": {
        "en": {
            "old": "The plaintiff seeks an injunction and damages in a class action.",
            "new": "The plaintiff seeks discovery and standing in an algorithmic-discrimination claim.",
        },
        "ko": {
            "old": "원고는 집단소송을 제기하고 금지명령과 손해배상을 청구하였다.",
            "new": "원고는 알고리즘 차별 소송에서 자료 제출 명령과 당사자 적격을 주장하였다.",
        },
        "fr": {
            "old": "Le demandeur demande une injonction et des dommages dans une action collective.",
            "new": "Le demandeur invoque une discrimination algorithmique et demande la communication des pieces.",
        },
    },
    "asset": {
        "en": {
            "old": "The release notes and the dataset card describe the checkpoint and its benchmark scores.",
            "new": "The model card v2 and the evaluation harness describe the quantized checkpoint and its license audit.",
        },
        "ko": {
            "old": "이 자료는 모델 릴리스 노트와 데이터셋 카드, 체크포인트 성능을 정리한다.",
            "new": "이 자료는 모델 카드 v2와 평가 하네스, 양자화 체크포인트와 라이선스 감사를 정리한다.",
        },
        "fr": {
            "old": "Les notes de version et la fiche de jeu de donnees decrivent le point de controle et ses scores.",
            "new": "La fiche de modele v2 et le banc d'evaluation decrivent le point de controle quantifie et l'audit de licence.",
        },
    },
}

# Titles are deliberately class-neutral: a class-specific title would leak the
# label and make any lexical baseline look perfect (this is exactly the defect
# of the v1 generator, whose titles were "AI governance notice" etc.).
TITLES = {
    "en": "Regulatory and legal notice",
    "ko": "규제·법률 공고",
    "fr": "Avis reglementaire et juridique",
}

# Topical but class-neutral sentences shared by all four classes (they raise
# vocabulary overlap without inverting the label).
DISTRACTOR_POOL = {
    "en": [
        "Providers must keep technical documentation available to the authorities.",
        "The authority may request additional information within thirty days.",
        "Stakeholders submitted comments during the public consultation.",
        "Member states may adopt stricter national measures.",
        "The assessment covers accuracy, robustness and cybersecurity.",
        "A consolidated version will be published in the official journal.",
    ],
    "ko": [
        "제공자는 기술 문서를 당국이 열람할 수 있도록 유지해야 한다.",
        "당국은 30일 이내에 추가 정보를 요청할 수 있다.",
        "이해관계자는 공개 의견수렴 기간에 의견을 제출하였다.",
        "회원국은 더 엄격한 국내 조치를 채택할 수 있다.",
        "평가는 정확성, 강건성, 사이버보안을 포함한다.",
        "통합본은 관보에 게재될 예정이다.",
    ],
    "fr": [
        "Les fournisseurs doivent tenir la documentation technique a disposition des autorites.",
        "L'autorite peut demander des informations complementaires sous trente jours.",
        "Les parties prenantes ont formule des observations lors de la consultation publique.",
        "Les Etats membres peuvent adopter des mesures nationales plus strictes.",
        "L'evaluation couvre la precision, la robustesse et la cybersecurite.",
        "Une version consolidee sera publiee au journal officiel.",
    ],
}

NEUTRAL = {
    "en": "The notice sets out duties for providers and deployers in the internal market.",
    "ko": "본 문서는 내부 시장의 제공자와 배포자에 대한 의무를 규정한다.",
    "fr": "Ce document definit les obligations des fournisseurs et deployeurs du marche interieur.",
}

BOILERPLATE = {
    "en": "This summary was prepared from the published record and does not constitute legal advice.",
    "ko": "이 요약은 공개된 기록을 바탕으로 작성되었으며 법률 자문이 아니다.",
    "fr": "Ce resume est etabli a partir du dossier publie et ne constitue pas un avis juridique.",
}

# Short phrase dictionaries for the low-resource stress subset (as in v1).
PHRASES = {
    "es": ["regulacion", "contrato", "demanda", "publicacion", "actualizacion", "cumplimiento"],
    "ar": ["تنظيم", "عقد", "دعوى", "إصدار", "تحديث", "امتثال"],
    "vi": ["quy dinh", "hop dong", "kien tung", "phat hanh", "cap nhat", "tuan thu"],
}


def _distractor_pool(exclude: str):
    return [c for c in SIGNATURE if c != exclude]


STRESS_TITLE = {"es": "Aviso regulatorio", "ar": "إشعار تنظيمي", "vi": "Thong bao quy dinh"}


def make_item(index: int, cat: str, lang: str, juris: str, month: str,
              difficulty: str, drift_rate: float, rng: random.Random) -> dict:
    preset = DIFFICULTY_PRESETS[difficulty]
    n_distractors = preset["distractors"]
    salience = preset["salience"]

    if lang in LANGS_STRESS:
        # Low-resource stress items: only the language-specific phrase list, no
        # en/ko/fr sentence and no class-specific title (the title would leak
        # the label).
        body = " ".join(rng.choice(PHRASES[lang]) for _ in range(4))
        title = f"[{juris}] {STRESS_TITLE[lang]}"
        era = "old"
        signposted = False
    else:
        era = "new" if (month == MONTHS[-1] and rng.random() < drift_rate) else "old"
        signposted = rng.random() < salience
        first = SIGNATURE[cat][lang][era] if signposted else NEUTRAL[lang]
        parts = [first]
        for _ in range(n_distractors):
            parts.append(rng.choice(DISTRACTOR_POOL[lang]))
        parts.append(BOILERPLATE[lang])
        body = " ".join(parts)
        title = f"[{juris}] {TITLES[lang]} No.{index:05d}"

    year, month_num = (int(x) for x in month.split("-"))
    day = rng.randint(1, 28)
    evidence = [
        f"span:{cat}:{index:05d}:{k}" for k in range(1, 4)
    ]
    return {
        "id": f"GS2{index:05d}",
        "title": title,
        "body": body,
        "category": cat,
        "jurisdiction": juris,
        "language": lang,
        "timestamp": date(year, month_num, day).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "month": month,
        "era": era,
        "signposted": signposted,
        "difficulty": difficulty,
        "url": f"https://example.org/{juris.lower()}/{cat}/{index:05d}",
        "evidence_spans": evidence,
    }


def build(difficulty: str = "medium", drift_rate: float = 0.7,
          seed: int = 20241218, stress_per_cell: int = 10) -> list:
    rng = random.Random(seed)
    items = []
    index = 0

    for cat, n in CATS:
        for month in MONTHS:
            for _ in range(MONTH_CLASS_COUNTS[month][cat]):
                index += 1
                juris = rng.choice(JURIS)
                lang = rng.choice(JURIS_LANGS[juris])
                items.append(make_item(index, cat, lang, juris, month,
                                       difficulty, drift_rate, rng))

    # Low-resource stress subset, appended last so that the main split is stable.
    for cat, _ in CATS:
        for lang in LANGS_STRESS:
            for _ in range(stress_per_cell):
                index += 1
                juris = rng.choice(JURIS)
                month = rng.choice(MONTHS)
                items.append(make_item(index, cat, lang, juris, month,
                                       difficulty, drift_rate, rng))

    return items


def _stratified_split(items: list, seed: int, train_frac=0.7, dev_frac=0.15):
    """Class-stratified split that keeps the stress subset inside ``test``."""
    rng = random.Random(seed + 1)
    main = [it for it in items if it["language"] in LANGS_MAIN]
    stress = [it for it in items if it["language"] not in LANGS_MAIN]

    by_cat = {}
    for it in main:
        by_cat.setdefault(it["category"], []).append(it)
    train, dev, test = [], [], []
    for cat, rows in by_cat.items():
        rng.shuffle(rows)
        n = len(rows)
        n_train = int(train_frac * n)
        n_dev = int(dev_frac * n)
        train.extend(rows[:n_train])
        dev.extend(rows[n_train:n_train + n_dev])
        test.extend(rows[n_train + n_dev:])
    test.extend(stress)
    for subset in (train, dev, test):
        rng.shuffle(subset)
    return train, dev, test


def write_corpus(out_dir: Path, difficulty: str = "medium",
                 drift_rate: float = 0.7, seed: int = 20241218) -> dict:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    items = build(difficulty=difficulty, drift_rate=drift_rate, seed=seed)
    train, dev, test = _stratified_split(items, seed)

    def dump(name, rows):
        with open(out_dir / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    dump("govsense_v2", items)
    dump("train", train)
    dump("dev", dev)
    dump("test", test)

    with open(out_dir / "labels.csv", "w", newline="", encoding="utf-8") as cf:
        writer = csv.writer(cf)
        writer.writerow(["label", "count"])
        for label, count in Counter(it["category"] for it in items).most_common():
            writer.writerow([label, count])

    meta = {
        "benchmark": "GovSense-1k v2",
        "synthetic": True,
        "generator": "lexsense.ingest.generator_govsense2",
        "difficulty": difficulty,
        "label_salience": DIFFICULTY_PRESETS[difficulty]["salience"],
        "distractors": DIFFICULTY_PRESETS[difficulty]["distractors"],
        "drift_rate": drift_rate,
        "seed": seed,
        "items": len(items),
        "main_items": sum(1 for it in items if it["language"] in LANGS_MAIN),
        "stress_items": sum(1 for it in items if it["language"] in LANGS_STRESS),
        "splits": {"train": len(train), "dev": len(dev), "test": len(test)},
        "languages": LANGS_MAIN + LANGS_STRESS,
        "months": MONTHS,
        "labels": dict(Counter(it["category"] for it in items)),
        "month_label_counts": {
            month: dict(Counter(it["category"] for it in items if it["month"] == month))
            for month in MONTHS
        },
    }
    with open(out_dir / "meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    return meta


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--difficulty", default="medium",
                    choices=sorted(DIFFICULTY_PRESETS))
    ap.add_argument("--drift-rate", type=float, default=0.7,
                    help="fraction of month-3 items that use the new lexicon")
    ap.add_argument("--seed", type=int, default=20241218)
    args = ap.parse_args()
    meta = write_corpus(Path(args.out), args.difficulty, args.drift_rate, args.seed)
    print(f"Wrote {meta['items']} items to {args.out} "
          f"(difficulty={args.difficulty}, drift_rate={args.drift_rate})")


if __name__ == "__main__":
    main()
