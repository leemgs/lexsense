"""End-to-end tests of the released reference pipeline and the experiment harness."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from lexsense.taxonomy import LABELS

CODE_ROOT = Path(__file__).resolve().parents[1]
SRC = CODE_ROOT / "src"


def _run(args, tmp_path):
    return subprocess.run([sys.executable, *args], cwd=CODE_ROOT, check=True,
                          capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": str(SRC)})


def test_cli_train_and_evaluate(tmp_path, generate_v2):
    corpus = generate_v2("easy")
    model_dir = tmp_path / "model"
    train = _run(["-m", "lexsense.train_classifier", "--data_dir", str(corpus),
                  "--out_dir", str(model_dir)], tmp_path)
    assert "DEV accuracy" in train.stdout
    assert (model_dir / "model.joblib").exists()
    evaluate = _run(["-m", "lexsense.evaluate", "--data_dir", str(corpus),
                     "--model_dir", str(model_dir)], tmp_path)
    assert "TEST accuracy" in evaluate.stdout


def test_reference_pipeline_beats_chance_on_the_easy_tier(generate_v2, tmp_path):
    """The released baseline must learn the documented easy tier (macro-F1 > 0.8)."""
    sys.path.insert(0, str(CODE_ROOT / "experiments"))
    import run_all  # noqa: E402

    out = generate_v2("easy")
    train = run_all.load(out / "train.jsonl")
    test = run_all.load(out / "test.jsonl")
    gold = [i["category"] for i in test]
    main = [k for k, i in enumerate(test) if i["language"] in run_all.MAIN_LANGS]
    _, pred = run_all.fit_eval(train, test)
    assert run_all.macro_f1([gold[k] for k in main], [pred[k] for k in main]) > 0.8
    assert set(pred) <= set(LABELS)


def test_difficulty_ladder_is_monotone(generate_v2):
    sys.path.insert(0, str(CODE_ROOT / "experiments"))
    import run_all  # noqa: E402

    scores = {}
    for difficulty in ("easy", "medium", "hard"):
        out = generate_v2(difficulty)
        train = run_all.load(out / "train.jsonl")
        test = run_all.load(out / "test.jsonl")
        gold = [i["category"] for i in test]
        main = [k for k, i in enumerate(test) if i["language"] in run_all.MAIN_LANGS]
        _, pred = run_all.fit_eval(train, test)
        scores[difficulty] = run_all.macro_f1([gold[k] for k in main], [pred[k] for k in main])
    assert scores["easy"] > scores["medium"] > scores["hard"]


def test_psi_helpers_agree_on_reference_month():
    sys.path.insert(0, str(CODE_ROOT / "experiments"))
    import run_all  # noqa: E402

    assert run_all.psi_categorical([10, 10, 10, 10], [10, 10, 10, 10]) == pytest.approx(0.0)
    assert run_all.psi_verdict(0.05) == "stable"
    assert run_all.psi_verdict(0.15) == "alert"
    assert run_all.psi_verdict(0.25) == "alarm"


def test_committed_results_match_the_documented_schema():
    results = json.loads((CODE_ROOT.parent / "paper" / "results" / "results.json")
                         .read_text(encoding="utf-8"))
    for key in ("e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "data_sha256"):
        assert key in results
    assert results["synthetic"] is True
    assert set(results["e1"]["summary"]) == {"easy", "medium", "hard"}
    assert len(results["e3"]["rows"]) == 3
    assert results["e5"]["negative_controls_detected"] <= 3
    assert 0.0 <= results["e6"]["macro_f1_bootstrap"]["mean"] <= 1.0
    assert len(results["e8"]) == 3
