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
    ax.set_title("Macro-F1 along the label-salience ladder")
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
    ax.set_title("Drift: degradation and recovery")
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
    ax.set_title("Label-free drift monitors (reference: 2024-07)")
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

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
