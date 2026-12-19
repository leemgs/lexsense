"""Reproduce every number reported in the LexSense manuscript.

Usage
-----
    cd code
    PYTHONPATH=src python experiments/run_all.py

The script regenerates the GovSense-1k v2 corpus from its generator (so the
numbers do not depend on committed data files), runs the five experiments of
the paper, and writes

    paper/results/results.json   machine-readable results (all tables/figures)
    paper/results/RESULTS.md     human-readable summary of the same numbers
    paper/fig-difficulty.png     Figure: macro-F1 vs. label salience
    paper/fig-concept_drift.png  Figure: drift degradation, recovery, PSI alarms

Nothing here fabricates or imputes a value: every number is computed from the
generated corpus and the released reference implementation.  The corpus is
synthetic (see ``lexsense.ingest.generator_govsense2``), so the numbers
characterise the pipeline and the diagnostic protocol, not the performance of
any system on real legal text.
"""

from __future__ import annotations

import hashlib
import json
import zlib
import platform
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_recall_fscore_support
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from lexsense.audit import factuality_audit  # noqa: E402
from lexsense.ingest import generator_govsense2 as gen  # noqa: E402
from lexsense.reporter import render_structured_report  # noqa: E402
from lexsense.taxonomy import LABELS  # noqa: E402

DIFFICULTIES = ["easy", "medium", "hard"]
MAIN_LANGS = set(gen.LANGS_MAIN)
PSI_ALERT = 0.1
PSI_ALARM = 0.2


SENSITIVITY_DIR = ROOT / ".cache" / "sensitivity"


def load(path: Path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def text_of(item: dict) -> str:
    return f"{item['title']} {item['body']}"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:16]


def make_pipeline(kind: str, analyzer: str, ngram) -> Pipeline:
    vectorizer = TfidfVectorizer(analyzer=analyzer, ngram_range=ngram)
    if kind == "lr":
        clf = LogisticRegression(max_iter=1000)
    elif kind == "svc":
        clf = LinearSVC()
    elif kind == "nb":
        clf = ComplementNB()
    else:  # pragma: no cover - defensive
        raise ValueError(kind)
    return Pipeline([("tfidf", vectorizer), ("clf", clf)])


def fit_eval(train, test, kind="lr", analyzer="word", ngram=(1, 2)):
    model = make_pipeline(kind, analyzer, ngram)
    model.fit([text_of(i) for i in train], [i["category"] for i in train])
    pred = model.predict([text_of(i) for i in test])
    return model, pred


def macro_f1(gold, pred) -> float:
    return float(f1_score(gold, pred, average="macro", labels=LABELS, zero_division=0))


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index between two 1-D distributions."""
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)
    edges = np.histogram_bin_edges(expected, bins=bins)
    e_hist, _ = np.histogram(expected, bins=edges)
    a_hist, _ = np.histogram(actual, bins=edges)
    e_ratio = (e_hist + 1e-12) / max(e_hist.sum(), 1e-12)
    a_ratio = (a_hist + 1e-12) / max(a_hist.sum(), 1e-12)
    return float(np.sum((e_ratio - a_ratio) * np.log(e_ratio / a_ratio)))


def psi_categorical(ref_counts, cur_counts, n_labels: int = 4) -> float:
    """PSI on a categorical distribution (fixed bins, one per class)."""
    ref = np.asarray(ref_counts, dtype=float)
    cur = np.asarray(cur_counts, dtype=float)
    ref = (ref + 1e-12) / ref.sum()
    cur = (cur + 1e-12) / cur.sum()
    return float(np.sum((ref - cur) * np.log(ref / cur)))


def psi_verdict(value: float) -> str:
    if value < PSI_ALERT:
        return "stable"
    if value < PSI_ALARM:
        return "alert"
    return "alarm"


def ensure_corpus(difficulty: str) -> Path:
    out = ROOT / "data" / "govsense_v2" / difficulty
    meta_path = out / "meta.json"
    if not meta_path.exists():
        gen.write_corpus(out, difficulty=difficulty)
    return out


# --------------------------------------------------------------------------
# E1: difficulty sweep
# --------------------------------------------------------------------------
def experiment_difficulty():
    rows = {}
    per_lang = {}
    per_class = {}
    corpus_meta = {}
    for difficulty in DIFFICULTIES:
        out = ensure_corpus(difficulty)
        corpus_meta[difficulty] = json.loads((out / "meta.json").read_text(encoding="utf-8"))
        train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
        model, pred = fit_eval(train, test)
        gold = [i["category"] for i in test]
        main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]
        stress = [k for k, i in enumerate(test) if i["language"] not in MAIN_LANGS]
        p, r, f, _ = precision_recall_fscore_support(
            [gold[k] for k in main], [pred[k] for k in main], labels=LABELS, zero_division=0
        )
        rows[difficulty] = {
            "n_test": len(test),
            "n_test_main": len(main),
            "n_test_stress": len(stress),
            "macro_f1_main": macro_f1([gold[k] for k in main], [pred[k] for k in main]),
            "accuracy_main": float(np.mean([gold[k] == pred[k] for k in main])),
            "macro_f1_stress": macro_f1([gold[k] for k in stress], [pred[k] for k in stress]),
            "accuracy_stress": float(np.mean([gold[k] == pred[k] for k in stress])),
            "label_salience": corpus_meta[difficulty]["label_salience"],
        }
        per_class[difficulty] = {
            label: {"precision": float(p[i]), "recall": float(r[i]), "f1": float(f[i])}
            for i, label in enumerate(LABELS)
        }
        by_lang = {}
        for lang in sorted({i["language"] for i in test}):
            idx = [k for k, i in enumerate(test) if i["language"] == lang]
            by_lang[lang] = {
                "n": len(idx),
                "macro_f1": macro_f1([gold[k] for k in idx], [pred[k] for k in idx]),
            }
        per_lang[difficulty] = by_lang
    return {"summary": rows, "per_class": per_class, "per_language": per_lang,
            "corpus": {d: {k: corpus_meta[d][k] for k in
                           ("items", "splits", "label_salience", "distractors", "drift_rate", "seed")}
                       for d in DIFFICULTIES}}


# --------------------------------------------------------------------------
# E2: feature / classifier ablation at medium difficulty
# --------------------------------------------------------------------------
def experiment_ablation():
    out = ensure_corpus("medium")
    train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
    gold = [i["category"] for i in test]
    main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]
    configs = [
        ("TF-IDF word 1-2gram + LR (reference)", "lr", "word", (1, 2)),
        ("TF-IDF word 1gram + LR", "lr", "word", (1, 1)),
        ("TF-IDF char 3-5gram + LR", "lr", "char_wb", (3, 5)),
        ("TF-IDF word 1-2gram + LinearSVC", "svc", "word", (1, 2)),
        ("TF-IDF word 1-2gram + ComplementNB", "nb", "word", (1, 2)),
    ]
    rows = []
    for name, kind, analyzer, ngram in configs:
        _, pred = fit_eval(train, test, kind=kind, analyzer=analyzer, ngram=ngram)
        rows.append({
            "configuration": name,
            "macro_f1_main": macro_f1([gold[k] for k in main], [pred[k] for k in main]),
            "accuracy_main": float(np.mean([gold[k] == pred[k] for k in main])),
        })
    return rows


# --------------------------------------------------------------------------
# E3: drift — degradation, monitors, recovery
# --------------------------------------------------------------------------
def confidence_of(model, items):
    X = [text_of(i) for i in items]
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(X)
    else:  # LinearSVC has no predict_proba; use a logistic temper of margins
        proba = model.decision_function(X)
        proba = np.exp(proba) / np.exp(proba).sum(axis=1, keepdims=True)
    return proba


def experiment_drift():
    out = ensure_corpus("medium")
    corpus = [i for i in load(out / "govsense_v2.jsonl") if i["language"] in MAIN_LANGS]
    months = gen.MONTHS
    by_month = {m: [i for i in corpus if i["month"] == m] for m in months}

    base = by_month[months[0]]
    model = make_pipeline("lr", "word", (1, 2))
    model.fit([text_of(i) for i in base], [i["category"] for i in base])

    labels_gold = {m: [i["category"] for i in by_month[m]] for m in months}
    labels_pred = {m: list(model.predict([text_of(i) for i in by_month[m]])) for m in months}

    # Monitors, all label-free:
    #  (i)  feature PSI on the first principal component of TF-IDF,
    #  (ii) PSI on the distribution of the predicted class probability
    #       (confidence), (iii) PSI on the predicted label share.
    svd = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
        ("svd", TruncatedSVD(n_components=1, random_state=0)),
    ]).fit([text_of(i) for i in base])
    proj = {m: svd.transform([text_of(i) for i in by_month[m]]).ravel() for m in months}
    conf = {m: confidence_of(model, by_month[m]).max(axis=1) for m in months}
    label_counts = {m: [labels_pred[m].count(l) for l in LABELS] for m in months}

    drift_rows = []
    for m in months:
        gold, pred = labels_gold[m], labels_pred[m]
        per_class_recall = precision_recall_fscore_support(
            gold, pred, labels=LABELS, zero_division=0
        )[1]
        drift_rows.append({
            "month": m,
            "n": len(gold),
            "macro_f1": macro_f1(gold, pred),
            "accuracy": float(np.mean([g == p for g, p in zip(gold, pred)])),
            "per_class_recall": {l: float(per_class_recall[i]) for i, l in enumerate(LABELS)},
            "psi_feature_pc1": psi(proj[months[0]], proj[m]),
            "psi_confidence": psi(conf[months[0]], conf[m]),
            "psi_pred_label_share": psi_categorical(label_counts[months[0]], label_counts[m]),
            "gold_label_share": {l: float(share_gold) for l, share_gold in
                                 zip(LABELS, [labels_gold[m].count(l) / len(labels_gold[m]) for l in LABELS])},
        })
    for row in drift_rows:
        row["alarm"] = {
            "feature_pc1": psi_verdict(row["psi_feature_pc1"]),
            "confidence": psi_verdict(row["psi_confidence"]),
            "pred_label_share": psi_verdict(row["psi_pred_label_share"]),
        }

    # Recovery: retrain on months 1-2, test on month 3; ceiling: month-3-trained.
    first_two = by_month[months[0]] + by_month[months[1]]
    retrained = make_pipeline("lr", "word", (1, 2))
    retrained.fit([text_of(i) for i in first_two], [i["category"] for i in first_two])
    pred_retrained = list(retrained.predict([text_of(i) for i in by_month[months[2]]]))
    ceiling = make_pipeline("lr", "word", (1, 2))
    ceiling.fit([text_of(i) for i in by_month[months[2]]], labels_gold[months[2]])
    pred_ceiling = list(ceiling.predict([text_of(i) for i in by_month[months[2]]]))

    before = drift_rows[-1]["macro_f1"]
    after = macro_f1(labels_gold[months[2]], pred_retrained)
    return {
        "months": months,
        "rows": drift_rows,
        "recovery": {
            "macro_f1_month3_before_retraining": before,
            "macro_f1_month3_after_retraining": after,
            "macro_f1_month3_in_domain_ceiling": macro_f1(labels_gold[months[2]], pred_ceiling),
            "delta": after - before,
        },
        "thresholds": {"alert": PSI_ALERT, "alarm": PSI_ALARM},
    }


# --------------------------------------------------------------------------
# E4: run time of the reference implementation
# --------------------------------------------------------------------------
def experiment_latency(repeats: int = 3):
    out = ensure_corpus("medium")
    train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
    fit_times, infer_ms = [], []
    for _ in range(repeats):
        t0 = time.perf_counter()
        model, _ = fit_eval(train, test)
        fit_times.append(time.perf_counter() - t0)
        X = [text_of(i) for i in test]
        t0 = time.perf_counter()
        model.predict(X)
        infer_ms.append((time.perf_counter() - t0) / len(X) * 1000)
    return {
        "n_train": len(train),
        "n_test": len(test),
        "fit_seconds_median": round(statistics.median(fit_times), 2),
        "infer_ms_per_item_median": round(statistics.median(infer_ms), 3),
        "infer_ms_per_item_min": round(min(infer_ms), 3),
        "infer_ms_per_item_max": round(max(infer_ms), 3),
        "repeats": repeats,
        "machine": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor() or "unknown",
        },
    }


# --------------------------------------------------------------------------
# E5: evidence-linked reporting and factuality-audit protocol (code path)
# --------------------------------------------------------------------------
def experiment_audit():
    out = ensure_corpus("medium")
    train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
    model, pred = fit_eval(train, test)
    proba = confidence_of(model, test)
    verdicts = Counter()
    reports = []
    for item, label, prob in zip(test, pred, proba):
        report = render_structured_report(item, prediction=label, confidence=float(prob.max()))
        summary = report["summary"].split(". ")
        audited = factuality_audit(summary, item["evidence_spans"])
        verdicts.update(a["verdict"] for a in audited)
        reports.append({"id": item["id"], "spans": len(report["provenance"]),
                        "verdicts": [a["verdict"] for a in audited]})
    total = sum(verdicts.values())

    # Negative controls: the released audit stub decides on sentence length and
    # on whether an evidence span exists, so it cannot see a factual error.
    controls = [
        ("numeric mismatch", "Fines reach 30 million euro from July 2024.",
         ["The notice sets out transparency duties.", "No figure is given."]),
        ("missing evidence", "The authority must publish the register every month.", []),
        ("short false claim", "Data may be sold.", ["Processing is limited to audit purposes."]),
    ]
    control_results = []
    for name, sentence, spans in controls:
        verdict = factuality_audit([sentence], spans)[0]
        control_results.append({"control": name, "verdict": verdict["verdict"],
                                "detected": verdict["verdict"] != "ok"})

    return {
        "negative_controls": control_results,
        "negative_controls_detected": sum(c["detected"] for c in control_results),
        "n_documents": len(test),
        "n_sentences_audited": total,
        "verdict_counts": dict(verdicts),
        "share_ok": round(verdicts.get("ok", 0) / total, 3) if total else None,
        "share_needs_review": round(verdicts.get("needs_review", 0) / total, 3) if total else None,
        "mean_evidence_spans_per_report": round(
            statistics.mean(r["spans"] for r in reports), 2) if reports else None,
    }


# --------------------------------------------------------------------------
# E6: error analysis at medium difficulty
# --------------------------------------------------------------------------
def experiment_error_analysis():
    out = ensure_corpus("medium")
    train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
    model, pred = fit_eval(train, test)
    gold = [i["category"] for i in test]
    main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]

    confusion = {g: {p: 0 for p in LABELS} for g in LABELS}
    for k in main:
        confusion[gold[k]][pred[k]] += 1

    by_signpost = {}
    for flag in (True, False):
        idx = [k for k in main if bool(test[k].get("signposted")) is flag]
        if idx:
            by_signpost["signposted" if flag else "not signposted"] = {
                "n": len(idx),
                "accuracy": float(np.mean([gold[k] == pred[k] for k in idx])),
                "macro_f1": macro_f1([gold[k] for k in idx], [pred[k] for k in idx]),
            }

    # Where do mistakes go?  Top confusions and the recall they cost.
    confusions = []
    for g in LABELS:
        for p_l in LABELS:
            if g != p_l and confusion[g][p_l]:
                confusions.append({"gold": g, "predicted": p_l, "count": confusion[g][p_l]})
    confusions.sort(key=lambda r: -r["count"])

    # Bootstrap CI of the headline metric (1,000 resamples of the test set).
    rng = np.random.default_rng(0)
    scores = []
    gold_m = [gold[k] for k in main]
    pred_m = [pred[k] for k in main]
    for _ in range(1000):
        idx = rng.integers(0, len(gold_m), len(gold_m))
        scores.append(macro_f1([gold_m[i] for i in idx], [pred_m[i] for i in idx]))
    return {
        "n_main": len(main),
        "confusion": confusion,
        "top_confusions": confusions[:5],
        "by_signposting": by_signpost,
        "macro_f1_bootstrap": {
            "mean": float(np.mean(scores)),
            "ci95_low": float(np.percentile(scores, 2.5)),
            "ci95_high": float(np.percentile(scores, 97.5)),
            "resamples": len(scores),
        },
    }


# --------------------------------------------------------------------------
# E7: seed and generator sensitivity
# --------------------------------------------------------------------------
def experiment_seed_sensitivity(seeds=(20241218, 11, 22, 33, 44)):
    rows = {}
    for difficulty in DIFFICULTIES:
        values = []
        for seed in seeds:
            out = SENSITIVITY_DIR / f"{difficulty}_seed{seed}"
            if not (out / "meta.json").exists():
                gen.write_corpus(out, difficulty=difficulty, seed=seed)
            train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
            gold = [i["category"] for i in test]
            main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]
            _, pred = fit_eval(train, test)
            values.append(macro_f1([gold[k] for k in main], [pred[k] for k in main]))
        rows[difficulty] = {
            "seeds": list(seeds),
            "values": [round(v, 4) for v in values],
            "mean": round(float(np.mean(values)), 4),
            "sd": round(float(np.std(values, ddof=1)), 4),
        }
    return rows


# --------------------------------------------------------------------------
# E8: sensitivity of the drift result to the injected drift rate and to the
#     PSI binning
# --------------------------------------------------------------------------
def experiment_drift_sensitivity(rates=(0.3, 0.7, 1.0), bin_grid=(5, 10, 20)):
    results = []
    months = gen.MONTHS
    for rate in rates:
        out = SENSITIVITY_DIR / f"drift{int(rate*100)}"
        if not (out / "meta.json").exists():
            gen.write_corpus(out, difficulty="medium", drift_rate=rate)
        corpus = [i for i in load(out / "govsense_v2.jsonl") if i["language"] in MAIN_LANGS]
        by_month = {m: [i for i in corpus if i["month"] == m] for m in months}
        base = by_month[months[0]]
        model = make_pipeline("lr", "word", (1, 2))
        model.fit([text_of(i) for i in base], [i["category"] for i in base])
        f1s = {m: macro_f1([i["category"] for i in by_month[m]],
                           list(model.predict([text_of(i) for i in by_month[m]])))
               for m in months}
        svd = Pipeline([("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
                        ("svd", TruncatedSVD(n_components=1, random_state=0))]).fit(
            [text_of(i) for i in base])
        proj = {m: svd.transform([text_of(i) for i in by_month[m]]).ravel() for m in months}
        psi_values = {bins: round(psi(proj[months[0]], proj[months[2]], bins=bins), 3)
                      for bins in bin_grid}
        results.append({
            "drift_rate": rate,
            "macro_f1": {m: round(v, 4) for m, v in f1s.items()},
            "drop": round(f1s[months[2]] - f1s[months[0]], 4),
            "psi_feature_by_bins": psi_values,
        })
    return results


# --------------------------------------------------------------------------
# E9: tests of the formal propositions (salience ceiling, re-terming
#     decomposition, PSI refinement monotonicity, label-share contraction)
# --------------------------------------------------------------------------
def experiment_theory_checks():
    from sklearn.metrics import confusion_matrix

    # (a) Salience decomposition and ceiling over the difficulty ladder.
    ladder = {}
    pooled = {"n": 0, "n_sign": 0, "correct_sign": 0, "n_unsign": 0,
              "class_counts": {l: 0 for l in LABELS}}
    for difficulty in DIFFICULTIES:
        out = ensure_corpus(difficulty)
        train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
        _, pred = fit_eval(train, test)
        gold = [i["category"] for i in test]
        main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]
        idx_sign = [k for k in main if test[k].get("signposted")]
        idx_unsign = [k for k in main if not test[k].get("signposted")]
        acc_sign = float(np.mean([gold[k] == pred[k] for k in idx_sign])) if idx_sign else None
        acc_unsign = float(np.mean([gold[k] == pred[k] for k in idx_unsign])) if idx_unsign else None
        n_main = len(main)
        sigma_hat = len(idx_sign) / n_main
        counts = Counter(gold[k] for k in main)
        pi_max = max(counts.values()) / n_main
        acc = float(np.mean([gold[k] == pred[k] for k in main]))
        # Proposition 1: A*(sigma) <= sigma + (1 - sigma) * pi_max.
        bound_empirical = sigma_hat * 1.0 + (1.0 - sigma_hat) * pi_max
        decomposition = sigma_hat * acc_sign + (1.0 - sigma_hat) * acc_unsign
        headroom = sigma_hat * (1.0 - acc_sign) + (1.0 - sigma_hat) * max(pi_max - acc_unsign, 0.0)
        ladder[difficulty] = {
            "n_main": n_main,
            "n_signposted": len(idx_sign),
            "n_unsignposted": len(idx_unsign),
            "sigma_design": json.loads((out / "meta.json").read_text(encoding="utf-8"))["label_salience"],
            "sigma_empirical": round(sigma_hat, 4),
            "accuracy": round(acc, 4),
            "accuracy_signposted": round(acc_sign, 4) if acc_sign is not None else None,
            "accuracy_unsignposted": round(acc_unsign, 4) if acc_unsign is not None else None,
            "pi_max": round(pi_max, 4),
            "ceiling_bound_empirical": round(bound_empirical, 4),
            "decomposition": round(decomposition, 4),
            "decomposition_residual": round(abs(decomposition - acc), 8),
            "headroom": round(headroom, 4),
        }
        pooled["n"] += n_main
        pooled["n_sign"] += len(idx_sign)
        pooled["correct_sign"] += sum(gold[k] == pred[k] for k in idx_sign)
        pooled["n_unsign"] += len(idx_unsign)
        for l in LABELS:
            pooled["class_counts"][l] += counts.get(l, 0)
    pooled["accuracy_signposted"] = round(pooled["correct_sign"] / pooled["n_sign"], 4)
    # Unsignposted accuracy over the pooled core test split, recomputed exactly
    # from the per-difficulty predictions (no rounding in intermediate steps).
    correct_unsign = 0
    for difficulty in DIFFICULTIES:
        out = ensure_corpus(difficulty)
        train, test = load(out / "train.jsonl"), load(out / "test.jsonl")
        _, pred = fit_eval(train, test)
        gold = [i["category"] for i in test]
        main = [k for k, i in enumerate(test) if i["language"] in MAIN_LANGS]
        correct_unsign += sum(gold[k] == pred[k] for k in main if not test[k].get("signposted"))
    pooled["accuracy_unsignposted"] = round(correct_unsign / pooled["n_unsign"], 4)
    pooled["pi_max"] = round(max(pooled["class_counts"].values()) / pooled["n"], 4)
    # Design-level ceiling for the medium tier: sigma + (1 - sigma) * pi_max.
    medium = ladder["medium"]
    pooled["medium_bound_design"] = round(0.75 + 0.25 * medium["pi_max"], 4)

    # (b) Re-terming decomposition on the three drift months (medium tier).
    out = ensure_corpus("medium")
    corpus = [i for i in load(out / "govsense_v2.jsonl") if i["language"] in MAIN_LANGS]
    months = gen.MONTHS
    by_month = {m: [i for i in corpus if i["month"] == m] for m in months}
    model = make_pipeline("lr", "word", (1, 2))
    model.fit([text_of(i) for i in by_month[months[0]]],
              [i["category"] for i in by_month[months[0]]])
    drift_decomp = []
    for m in months:
        items = by_month[m]
        pred = list(model.predict([text_of(i) for i in items]))
        gold = [i["category"] for i in items]
        n = len(items)
        sigma_m = float(np.mean([bool(i.get("signposted")) for i in items]))
        idx_old_sign = [k for k, i in enumerate(items) if i.get("signposted") and i.get("era") == "old"]
        idx_new_sign = [k for k, i in enumerate(items) if i.get("signposted") and i.get("era") == "new"]
        idx_neutral = [k for k, i in enumerate(items) if not i.get("signposted")]
        acc_old = float(np.mean([gold[k] == pred[k] for k in idx_old_sign])) if idx_old_sign else None
        acc_new = float(np.mean([gold[k] == pred[k] for k in idx_new_sign])) if idx_new_sign else None
        acc_neutral = float(np.mean([gold[k] == pred[k] for k in idx_neutral])) if idx_neutral else None
        rho_hat = (len(idx_new_sign) / (len(idx_old_sign) + len(idx_new_sign))
                   if (idx_old_sign or idx_new_sign) else 0.0)
        counts = Counter(gold)
        pi_max_m = max(counts.values()) / n
        acc_m = float(np.mean([gold[k] == pred[k] for k in range(n)]))
        if acc_new is not None:
            retern_acc = sigma_m * ((1.0 - rho_hat) * acc_old + rho_hat * acc_new) \
                         + (1.0 - sigma_m) * acc_neutral
            eff_salience = sigma_m * (1.0 - rho_hat)
            disjoint_bound = eff_salience + (1.0 - eff_salience) * pi_max_m
            carry_excess = acc_new - acc_neutral
        else:
            retern_acc = sigma_m * acc_old + (1.0 - sigma_m) * acc_neutral
            eff_salience = sigma_m
            disjoint_bound = sigma_m + (1.0 - sigma_m) * pi_max_m
            carry_excess = None
        drift_decomp.append({
            "month": m,
            "n": n,
            "sigma": round(sigma_m, 4),
            "rho_hat": round(rho_hat, 4),
            "effective_salience": round(eff_salience, 4),
            "accuracy": round(acc_m, 4),
            "accuracy_old_signposted": round(acc_old, 4) if acc_old is not None else None,
            "accuracy_retermed_signposted": round(acc_new, 4) if acc_new is not None else None,
            "accuracy_unsignposted": round(acc_neutral, 4) if acc_neutral is not None else None,
            "carry_over_excess": round(carry_excess, 4) if carry_excess is not None else None,
            "pi_max": round(pi_max_m, 4),
            "disjoint_lexicon_bound": round(disjoint_bound, 4),
            "decomposition": round(retern_acc, 4),
            "decomposition_residual": round(abs(retern_acc - acc_m), 8),
        })

    # (c) PSI refinement monotonicity on the first principal component.
    svd = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
        ("svd", TruncatedSVD(n_components=1, random_state=0)),
    ]).fit([text_of(i) for i in by_month[months[0]]])
    proj = {m: svd.transform([text_of(i) for i in by_month[m]]).ravel() for m in months}
    bin_grid = [2, 4, 5, 8, 10, 16, 20, 40]
    psi_by_bins = {str(b): round(psi(proj[months[0]], proj[months[2]], bins=b), 4) for b in bin_grid}
    chains = {
        "powers_of_two": {"bins": [2, 4, 8, 16],
                          "values": [psi_by_bins[str(b)] for b in [2, 4, 8, 16]]},
        "five_times_powers_of_two": {"bins": [5, 10, 20, 40],
                                     "values": [psi_by_bins[str(b)] for b in [5, 10, 20, 40]]},
    }
    for ch in chains.values():
        ch["monotone_nondecreasing"] = all(a <= b + 1e-12 for a, b in zip(ch["values"], ch["values"][1:]))
    non_nested = {"bins_10": psi_by_bins["10"], "bins_16": psi_by_bins["16"],
                  "explanation": "equal-width grids that do not nest are not ordered by refinement"}

    # (c') Null calibration: PSI between two random halves of the reference month,
    # i.e. two samples that come from the same distribution by construction.
    rng = np.random.default_rng(0)
    ref_proj = proj[months[0]]
    null_calibration = {}
    for b in bin_grid:
        draws = []
        for _ in range(100):
            idx = rng.permutation(len(ref_proj))
            half = len(ref_proj) // 2
            draws.append(psi(ref_proj[idx[:half]], ref_proj[idx[half:]], bins=b))
        draws = np.asarray(draws)
        null_calibration[str(b)] = {
            "mean": round(float(draws.mean()), 4),
            "p95": round(float(np.percentile(draws, 95)), 4),
            "share_at_or_above_alert_0_1": round(float(np.mean(draws >= 0.1)), 4),
            "share_at_or_above_alarm_0_2": round(float(np.mean(draws >= 0.2)), 4),
        }
    # Sample-size scaling of the same null (10 bins): PSI grows as the sample shrinks.
    null_by_size = {}
    for side in (50, 100, 200):
        draws = []
        for _ in range(100):
            idx = rng.permutation(len(ref_proj))
            draws.append(psi(ref_proj[idx[:side]], ref_proj[idx[side:2 * side]], bins=10))
        draws = np.asarray(draws)
        null_by_size[str(side)] = {"mean": round(float(draws.mean()), 4),
                                   "p95": round(float(np.percentile(draws, 95)), 4)}

    # (d) Label-share monitor contraction (predicted share vs gold share).
    def _tv(a, b):
        a = np.asarray(a, dtype=float)
        b = np.asarray(b, dtype=float)
        return float(0.5 * np.abs(a / a.sum() - b / b.sum()).sum())

    gold_counts = {m: [sum(1 for i in by_month[m] if i["category"] == l) for l in LABELS]
                   for m in months}
    pred_counts = {}
    for m in months:
        pl = list(model.predict([text_of(i) for i in by_month[m]]))
        pred_counts[m] = [pl.count(l) for l in LABELS]

    # Expected confusion matrix of the reference-month model (rows predicted, cols gold).
    ref_gold = [i["category"] for i in by_month[months[0]]]
    ref_pred = list(model.predict([text_of(i) for i in by_month[months[0]]]))
    cm = confusion_matrix(ref_gold, ref_pred, labels=LABELS)  # rows gold, cols pred
    M = (cm / cm.sum(axis=1, keepdims=True)).T  # rows pred, columns gold, columns sum to 1
    label_monitor = []
    for m in months:
        label_monitor.append({
            "month": m,
            "gold_share": [round(c / sum(gold_counts[m]), 4) for c in gold_counts[m]],
            "pred_share": [round(c / sum(pred_counts[m]), 4) for c in pred_counts[m]],
            "psi_gold_share_oracle": round(psi_categorical(gold_counts[months[0]], gold_counts[m]), 4),
            "psi_pred_share": round(psi_categorical(pred_counts[months[0]], pred_counts[m]), 4),
            "tv_gold_share": round(_tv(gold_counts[months[0]], gold_counts[m]), 4),
            "tv_pred_share": round(_tv(pred_counts[months[0]], pred_counts[m]), 4),
        })
    counterfactual = []
    pi_ref = np.asarray(gold_counts[months[0]], dtype=float)
    pi_ref = pi_ref / pi_ref.sum()
    for m in months[1:]:
        pi_m = np.asarray(gold_counts[m], dtype=float)
        pi_m = pi_m / pi_m.sum()
        q_ref, q_m = M @ pi_ref, M @ pi_m
        tv_gold = _tv(pi_ref, pi_m)
        tv_cf = _tv(q_ref, q_m)
        counterfactual.append({
            "month": m,
            "tv_gold_share": round(tv_gold, 4),
            "tv_pred_share_label_shift_only": round(tv_cf, 4),
            "contraction_ratio": round(tv_cf / tv_gold, 4) if tv_gold else None,
            "holds_contraction_bound": bool(tv_cf <= tv_gold + 1e-12),
        })

    return {
        "ladder_decomposition": ladder,
        "pooled_ladder": pooled,
        "drift_decomposition": drift_decomp,
        "psi_refinement": {"by_bins": psi_by_bins, "chains": chains, "non_nested": non_nested,
                           "null_calibration_same_month_halves": null_calibration,
                           "null_by_side_size_10_bins": null_by_size},
        "label_share_monitor": {
            "monthly": label_monitor,
            "confusion_matrix_pred_by_gold": np.round(M, 4).tolist(),
            "label_shift_counterfactual": counterfactual,
        },
    }


# --------------------------------------------------------------------------
# E10: permutation-calibrated monitors (the threshold verdict, replaced by a
# test that controls the false-alarm rate for the actual sample sizes)
# --------------------------------------------------------------------------
def experiment_calibrated_monitors(n_perm: int = 500, bins: int = 10,
                                   seed: int = 20241219):
    out = ensure_corpus("medium")
    corpus = [i for i in load(out / "govsense_v2.jsonl") if i["language"] in MAIN_LANGS]
    months = gen.MONTHS
    by_month = {m: [i for i in corpus if i["month"] == m] for m in months}
    base = by_month[months[0]]
    model = make_pipeline("lr", "word", (1, 2))
    model.fit([text_of(i) for i in base], [i["category"] for i in base])
    svd = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2))),
        ("svd", TruncatedSVD(n_components=1, random_state=0)),
    ]).fit([text_of(i) for i in base])
    proj = {m: svd.transform([text_of(i) for i in by_month[m]]).ravel() for m in months}
    conf = {m: confidence_of(model, by_month[m]).max(axis=1) for m in months}
    pred = {m: list(model.predict([text_of(i) for i in by_month[m]])) for m in months}
    counts = {m: [pred[m].count(l) for l in LABELS] for m in months}
    rng = np.random.default_rng(seed)

    def permutation_p(ref_values, cur_values, statistic, tag=""):
        """Permutation p-value; the draw sequence depends only on ``tag``.

        Seeding each test from its own tag keeps a reported p-value stable when
        other experiments are added or reordered, which matters for a paper that
        claims its numbers are reproducible.
        """
        obs = statistic(ref_values, cur_values)
        pool = np.concatenate([np.asarray(ref_values), np.asarray(cur_values)])
        n_ref = len(ref_values)
        local = np.random.default_rng([seed, zlib.crc32(tag.encode("utf-8"))])
        null = []
        for _ in range(n_perm):
            idx = local.permutation(len(pool))
            null.append(statistic(pool[idx[:n_ref]], pool[idx[n_ref:]]))
        null = np.asarray(null)
        return {
            "observed": round(float(obs), 4),
            "null_mean": round(float(null.mean()), 4),
            "null_p95": round(float(np.percentile(null, 95)), 4),
            "p_value": round(float(np.mean(null >= obs)), 4),
            "permutations": n_perm,
        }

    # Feature monitor at several binnings first, so that the 10-bin entry of the
    # table and the "feature_psi" column of the summary are the same test.
    by_bins = {}
    for b in (5, bins, 20):
        by_bins[str(b)] = {}
        for m in months:
            test = permutation_p(proj[months[0]], proj[m], lambda a, c, b=b: psi(a, c, bins=b),
                                 tag=f"feature-{b}-{m}")
            test["fixed_threshold_verdict"] = psi_verdict(test["observed"])
            test["significant_at_0_05"] = bool(test["p_value"] <= 0.05)
            by_bins[str(b)][m] = test

    rows = []
    for m in months:
        bin_counts = np.histogram(proj[m], bins=np.histogram_bin_edges(proj[m], bins=bins))[0]
        rows.append({
            "month": m,
            "feature_psi": by_bins[str(bins)][m],
            "confidence_psi": permutation_p(
                conf[months[0]], conf[m], lambda a, b: psi(a, b, bins=bins),
                tag=f"confidence-{m}"),
            "pred_label_share_psi": permutation_p(
                pred[months[0]], pred[m],
                lambda a, b: psi_categorical([list(a).count(l) for l in LABELS],
                                             [list(b).count(l) for l in LABELS]),
                tag=f"label-share-{m}"),
            "empty_feature_bins_in_month": int((bin_counts == 0).sum()),
        })
    # For the reference month the observed statistic is zero by construction; the
    # permutation p-value there is 1.0 and is reported as a sanity check.
    for row in rows:
        for key in ("feature_psi", "confidence_psi", "pred_label_share_psi"):
            row[key]["significant_at_0_05"] = bool(row[key]["p_value"] <= 0.05)

    # The fixed verdict and the calibrated verdict can disagree in both directions;
    # see the per-binning table computed above.
    return {"bins": bins, "n_perm": n_perm, "rows": rows,
            "feature_psi_by_bins": by_bins,
            "alarm": {m: psi_verdict(psi(proj[months[0]], proj[m], bins=bins))
                      for m in months},
            "thresholds": {"alert": PSI_ALERT, "alarm": PSI_ALARM}}


# --------------------------------------------------------------------------
# Figures
# --------------------------------------------------------------------------
def make_figures(results, paper_dir: Path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.titlesize": 11, "axes.labelsize": 10,
                         "xtick.labelsize": 9, "ytick.labelsize": 9, "legend.fontsize": 9})

    # Panel (a): macro-F1 across the difficulty ladder.
    diffs = DIFFICULTIES
    main_f1 = [results["e1"]["summary"][d]["macro_f1_main"] for d in diffs]
    stress_f1 = [results["e1"]["summary"][d]["macro_f1_stress"] for d in diffs]
    salience = [results["e1"]["summary"][d]["label_salience"] for d in diffs]
    x = np.arange(len(diffs))
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    ax.bar(x - 0.18, main_f1, width=0.36, label="en/ko/fr (core)", color="#2f6fb0")
    ax.bar(x + 0.18, stress_f1, width=0.36, label="es/ar/vi (stress)", color="#b0762f")
    ax.set_xticks(x, [f"{d}\n(salience {s:.2f})" for d, s in zip(diffs, salience)])
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("macro-F1 (test)")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    for xi, v in zip(x - 0.18, main_f1):
        ax.text(xi, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
    for xi, v in zip(x + 0.18, stress_f1):
        ax.text(xi, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(paper_dir / "fig-difficulty.png", dpi=300)
    plt.close(fig)

    # Panel (b): drift — macro-F1 per month plus the retraining point.
    rows = results["e3"]["rows"]
    months = [r["month"][-2:] for r in rows]
    f1s = [r["macro_f1"] for r in rows]
    xs = np.arange(len(rows))
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    ax.plot(xs, f1s, marker="o", color="#2f6fb0", label="trained on 2024-07")
    rec = results["e3"]["recovery"]
    ax.scatter([xs[-1]], [rec["macro_f1_month3_after_retraining"]], marker="*", s=150,
               color="#1a7f37", label="retrained on 2024-07/08")
    ax.scatter([xs[-1]], [rec["macro_f1_month3_in_domain_ceiling"]], marker="s", s=50,
               color="#7a7a7a", label="in-domain ceiling (trained on 2024-09)")
    ax.set_xticks(xs, [f"2024-{m}" for m in months])
    ax.set_ylabel("macro-F1")
    ax.grid(axis="y", alpha=0.3)
    ax.legend(frameon=False, fontsize=7, loc="lower left")
    for xi, v in zip(xs, f1s):
        ax.text(xi, v + 0.012, f"{v:.2f}", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(paper_dir / "fig-concept_drift.png", dpi=300)
    plt.close(fig)

    # Drift monitors.
    fig, ax = plt.subplots(figsize=(7.0, 3.4))
    names = [("psi_feature_pc1", "feature PSI (PC1)", "#2f6fb0"),
             ("psi_confidence", "confidence PSI", "#b0762f"),
             ("psi_pred_label_share", "predicted-label-share PSI", "#1a7f37")]
    width = 0.26
    for i, (key, label, color) in enumerate(names):
        values = [r[key] for r in rows]
        ax.bar(xs + (i - 1) * width, values, width=width, label=label, color=color)
    ax.axhline(PSI_ALERT, color="#7a7a7a", linestyle="--", linewidth=0.8)
    ax.axhline(PSI_ALARM, color="#b00020", linestyle=":", linewidth=0.8)
    ax.text(len(rows) - 0.5, PSI_ALARM + 0.005, "alarm (0.2)", fontsize=7, color="#b00020", ha="right")
    ax.text(len(rows) - 0.5, PSI_ALERT + 0.005, "alert (0.1)", fontsize=7, color="#7a7a7a", ha="right")
    ax.set_xticks(xs, [f"2024-{m}" for m in months])
    ax.set_ylabel("PSI vs. reference month")
    ax.legend(frameon=False, fontsize=7)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(paper_dir / "fig-drift_monitors.png", dpi=300)
    plt.close(fig)


def main():
    out_dir = ROOT.parent / "paper" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    paper_dir = ROOT.parent / "paper"

    results = {
        "generated_by": "code/experiments/run_all.py",
        "synthetic": True,
        "e1": experiment_difficulty(),
        "e2": experiment_ablation(),
        "e3": experiment_drift(),
        "e4": experiment_latency(),
        "e5": experiment_audit(),
        "e6": experiment_error_analysis(),
        "e7": experiment_seed_sensitivity(),
        "e8": experiment_drift_sensitivity(),
        "e9": experiment_theory_checks(),
        "e10": experiment_calibrated_monitors(),
    }
    results["data_sha256"] = {
        d: sha256(ROOT / "data" / "govsense_v2" / d / "govsense_v2.jsonl")
        for d in DIFFICULTIES
    }

    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    make_figures(results, paper_dir)
    write_markdown(results, out_dir / "RESULTS.md")
    print(json.dumps({k: results[k] for k in ("e1",)}, indent=2)[:2000])
    print("wrote", out_dir / "results.json")


def write_markdown(results, path: Path):
    e1, e2, e3, e4, e5 = (results[k] for k in ("e1", "e2", "e3", "e4", "e5"))
    e6, e7, e8 = results["e6"], results["e7"], results["e8"]
    lines = ["# LexSense — measured results (auto-generated)", "",
             "Generated by `code/experiments/run_all.py`. The corpus is synthetic "
             "(GovSense-1k v2, generator seed recorded in each `meta.json`); these numbers "
             "characterise the reference implementation and the drift-monitor protocol, "
             "not performance on real legal text.", "",
             "## E1. Difficulty ladder (test split)", "",
             "| difficulty | salience | n(main) | macro-F1 en/ko/fr | acc en/ko/fr | macro-F1 es/ar/vi | acc es/ar/vi |",
             "|---|---|---|---|---|---|---|"]
    for d in DIFFICULTIES:
        s = e1["summary"][d]
        lines.append(f"| {d} | {s['label_salience']:.2f} | {s['n_test_main']} | "
                     f"{s['macro_f1_main']:.3f} | {s['accuracy_main']:.3f} | "
                     f"{s['macro_f1_stress']:.3f} | {s['accuracy_stress']:.3f} |")
    lines += ["", "### Per class (medium)", "",
              "| class | precision | recall | F1 |", "|---|---|---|---|"]
    for label, m in e1["per_class"]["medium"].items():
        lines.append(f"| {label} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |")
    lines += ["", "### Per language (medium)", "", "| language | n | macro-F1 |", "|---|---|---|"]
    for lang, m in e1["per_language"]["medium"].items():
        lines.append(f"| {lang} | {m['n']} | {m['macro_f1']:.3f} |")

    lines += ["", "## E2. Feature/classifier ablation (medium)", "",
              "| configuration | macro-F1 | accuracy |", "|---|---|---|"]
    for row in e2:
        lines.append(f"| {row['configuration']} | {row['macro_f1_main']:.3f} | {row['accuracy_main']:.3f} |")

    lines += ["", "## E3. Drift", "",
              "| month | n | macro-F1 | feature PSI (PC1) | confidence PSI | label-share PSI |",
              "|---|---|---|---|---|---|"]
    for row in e3["rows"]:
        lines.append(f"| {row['month']} | {row['n']} | {row['macro_f1']:.3f} | "
                     f"{row['psi_feature_pc1']:.3f} ({row['alarm']['feature_pc1']}) | "
                     f"{row['psi_confidence']:.3f} ({row['alarm']['confidence']}) | "
                     f"{row['psi_pred_label_share']:.3f} ({row['alarm']['pred_label_share']}) |")
    rec = e3["recovery"]
    lines += ["", f"- month-3 macro-F1 without adaptation: {rec['macro_f1_month3_before_retraining']:.3f}",
              f"- after retraining on 2024-07/08: {rec['macro_f1_month3_after_retraining']:.3f} "
              f"(delta {rec['delta']:+.3f})",
              f"- in-domain ceiling (trained on 2024-09): {rec['macro_f1_month3_in_domain_ceiling']:.3f}"]

    lines += ["", "## E4. Reference implementation run time", "",
              f"- fit: {e4['fit_seconds_median']} s for {e4['n_train']} documents",
              f"- inference: {e4['infer_ms_per_item_median']} ms/document "
              f"(min {e4['infer_ms_per_item_min']}, max {e4['infer_ms_per_item_max']})",
              f"- {e4['machine']['platform']}, Python {e4['machine']['python']}"]

    lines += ["", "## E5. Evidence-linked reporting / factuality-audit code path", "",
              f"- documents: {e5['n_documents']}, audited sentences: {e5['n_sentences_audited']}",
              f"- verdicts: {e5['verdict_counts']}",
              f"- share ok: {e5['share_ok']}, needs_review: {e5['share_needs_review']}",
              f"- mean evidence spans per report: {e5['mean_evidence_spans_per_report']}",
              f"- negative controls detected: {e5['negative_controls_detected']}/3"]
    lines += ["", "| negative control | verdict | detected |", "|---|---|---|"]
    for c in e5["negative_controls"]:
        lines.append(f"| {c['control']} | {c['verdict']} | {'yes' if c['detected'] else 'no'} |")

    lines += ["", "## E6. Error analysis (medium, en/ko/fr)", "",
              f"- bootstrap macro-F1: {e6['macro_f1_bootstrap']['mean']:.3f} "
              f"[{e6['macro_f1_bootstrap']['ci95_low']:.3f}, {e6['macro_f1_bootstrap']['ci95_high']:.3f}] "
              f"({e6['macro_f1_bootstrap']['resamples']} resamples)", "",
              "| signposting | n | accuracy | macro-F1 |", "|---|---|---|---|"]
    for name, m in e6["by_signposting"].items():
        lines.append(f"| {name} | {m['n']} | {m['accuracy']:.3f} | {m['macro_f1']:.3f} |")
    lines += ["", "| gold | predicted | n |", "|---|---|---|"]
    for c in e6["top_confusions"]:
        lines.append(f"| {c['gold']} | {c['predicted']} | {c['count']} |")

    lines += ["", "## E7. Seed sensitivity (5 generator seeds)", "",
              "| difficulty | mean macro-F1 | sd | min | max |", "|---|---|---|---|---|"]
    for d, m in e7.items():
        lines.append(f"| {d} | {m['mean']:.3f} | {m['sd']:.3f} | {min(m['values']):.3f} | {max(m['values']):.3f} |")

    lines += ["", "## E8. Drift-rate and PSI-bin sensitivity", "",
              "| drift rate | F1 month 1 | F1 month 3 | drop | PSI(5 bins) | PSI(10) | PSI(20) |",
              "|---|---|---|---|---|---|---|"]
    for r in e8:
        values = list(r["macro_f1"].values())
        m1, m3 = values[0], values[-1]
        p5, p10, p20 = (r["psi_feature_by_bins"][int(k)] for k in (5, 10, 20))
        lines.append(f"| {r['drift_rate']} | {m1:.3f} | {m3:.3f} | {r['drop']:+.3f} | {p5} | {p10} | {p20} |")

    e9 = results.get("e9")
    if e9:
        lines += ["", "## E9. Theory checks (Propositions 1–4)", "",
                  "### E9a. Salience decomposition and ceiling (core test split)", "",
                  "| difficulty | sigma_design | sigma_emp | acc(signposted) | acc(unsignposted) | accuracy | pi_max | ceiling bound (empirical) | headroom |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for d in DIFFICULTIES:
            row = e9["ladder_decomposition"][d]
            lines.append(
                f"| {d} | {row['sigma_design']} | {row['sigma_empirical']} | "
                f"{row['accuracy_signposted']} | {row['accuracy_unsignposted']} | {row['accuracy']} | "
                f"{row['pi_max']} | {row['ceiling_bound_empirical']} | {row['headroom']} |")
        pl = e9["pooled_ladder"]
        lines += ["",
                  f"- pooled: signposted accuracy {pl['accuracy_signposted']} (n={pl['n_sign']}), "
                  f"unsignposted accuracy {pl['accuracy_unsignposted']} (n={pl['n_unsign']}) vs prior pi_max {pl['pi_max']}",
                  f"- medium design ceiling sigma + (1-sigma)*pi_max = {pl['medium_bound_design']}", "",
                  "### E9b. Re-terming decomposition (medium tier, model trained on 2024-07)", "",
                  "| month | sigma | rho | effective salience | acc | acc(old signposted) | acc(re-termed signposted) | acc(unsignposted) | carry-over excess | pi_max | disjoint-lexicon bound | decomposition |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for row in e9["drift_decomposition"]:
            lines.append(
                f"| {row['month']} | {row['sigma']} | {row['rho_hat']} | {row['effective_salience']} | "
                f"{row['accuracy']} | {row['accuracy_old_signposted']} | {row['accuracy_retermed_signposted']} | "
                f"{row['accuracy_unsignposted']} | {row['carry_over_excess']} | {row['pi_max']} | "
                f"{row['disjoint_lexicon_bound']} | {row['decomposition']} |")
        pr = e9["psi_refinement"]
        lines += ["", "### E9c. PSI under bin refinement (medium, 2024-09 vs 2024-07, PC1)", "",
                  "| bins | PSI |", "|---|---|"]
        for b in [2, 4, 5, 8, 10, 16, 20, 40]:
            lines.append(f"| {b} | {pr['by_bins'][str(b)]} |")
        for name, ch in pr["chains"].items():
            lines.append(f"- {name}: bins {ch['bins']} -> {ch['values']} ; monotone={ch['monotone_nondecreasing']}")
        lines.append(f"- non-nested grids (10 vs 16 bins): {pr['non_nested']['bins_10']} vs {pr['non_nested']['bins_16']}")
        lines += ["", "Null calibration: PSI between two random halves of the reference month "
                  "(same distribution by construction, n=200 per half).", "",
                  "| bins | null mean | null p95 | share >= alert (0.1) | share >= alarm (0.2) |",
                  "|---|---|---|---|---|"]
        for b in [2, 4, 5, 8, 10, 16, 20, 40]:
            nc = pr["null_calibration_same_month_halves"][str(b)]
            lines.append(f"| {b} | {nc['mean']} | {nc['p95']} | {nc['share_at_or_above_alert_0_1']} | "
                         f"{nc['share_at_or_above_alarm_0_2']} |")
        lines.append("")
        lines.append("Null mean and 95th percentile at 10 bins as a function of documents per side "
                     "(PSI grows as the sample shrinks): " +
                     "; ".join(f"{k} per side: {v['mean']} / {v['p95']}"
                               for k, v in pr["null_by_side_size_10_bins"].items()))
        lm = e9["label_share_monitor"]
        lines += ["", "### E9d. Label-share monitor contraction (medium tier)", "",
                  "| month | gold share | predicted share | gold-share PSI (oracle) | predicted-share PSI | TV gold | TV pred |",
                  "|---|---|---|---|---|---|---|"]
        for row in lm["monthly"]:
            lines.append(
                f"| {row['month']} | {row['gold_share']} | {row['pred_share']} | "
                f"{row['psi_gold_share_oracle']} | {row['psi_pred_share']} | "
                f"{row['tv_gold_share']} | {row['tv_pred_share']} |")
        lines += ["", "| pure label-shift counterfactual | TV gold | TV pred (M pi) | contraction | bound |",
                  "|---|---|---|---|---|"]
        for row in lm["label_shift_counterfactual"]:
            lines.append(
                f"| {row['month']} | {row['tv_gold_share']} | {row['tv_pred_share_label_shift_only']} | "
                f"{row['contraction_ratio']} | {row['holds_contraction_bound']} |")

    e10 = results.get("e10")
    if e10:
        lines += ["", "## E10. Permutation-calibrated monitors (500 permutations, 10 bins)", "",
                  "| month | feature PSI (obs / p95 / p) | confidence PSI (obs / p95 / p) | label-share PSI (obs / p95 / p) | empty feature bins |",
                  "|---|---|---|---|---|"]
        for row in e10["rows"]:
            f, c, l = row["feature_psi"], row["confidence_psi"], row["pred_label_share_psi"]
            lines.append(
                f"| {row['month']} | {f['observed']} / {f['null_p95']} / {f['p_value']} | "
                f"{c['observed']} / {c['null_p95']} / {c['p_value']} | "
                f"{l['observed']} / {l['null_p95']} / {l['p_value']} | {row['empty_feature_bins_in_month']} |")
        lines += ["", "Feature monitor across binnings (observed PSI / permutation p / fixed verdict / calibrated verdict):", "",
                  "| bins | month | observed | p | fixed verdict | significant |", "|---|---|---|---|---|---|"]
        for b, per_month in e10["feature_psi_by_bins"].items():
            for m, t in per_month.items():
                lines.append(f"| {b} | {m} | {t['observed']} | {t['p_value']} | "
                             f"{t['fixed_threshold_verdict']} | {t['significant_at_0_05']} |")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
