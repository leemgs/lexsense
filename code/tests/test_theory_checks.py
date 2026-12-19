"""Tests for the formal propositions reported in the manuscript (Section 4).

The propositions are also checked on the committed experimental output (E9);
these tests cover the general mathematical properties independently of the
particular synthetic corpus, plus the invariants of the committed results.
"""

import json
from pathlib import Path

import numpy as np

from lexsense.audit import factuality_audit

CODE_ROOT = Path(__file__).resolve().parents[1]


def _run_all():
    import sys

    exp = str(CODE_ROOT / "experiments")
    if exp not in sys.path:
        sys.path.insert(0, exp)
    import run_all  # noqa: E402

    return run_all


def _tv(a, b):
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    return float(0.5 * np.abs(a / a.sum() - b / b.sum()).sum())


def test_salience_ceiling_formula():
    """Proposition 1: A*(sigma) = sigma + (1-sigma) * pi_max under H0."""
    sigma, pi_max = 0.75, 1.0 / 3.0
    assert abs(sigma + (1 - sigma) * pi_max - 5.0 / 6.0) < 1e-12
    # With sigma = 1 the ceiling is 1; with sigma = 0 it is the majority prior.
    assert sigma + (1 - sigma) * pi_max <= 1.0
    assert 0.0 + (1.0 - 0.0) * pi_max == pi_max


def test_psi_is_monotone_under_bin_refinement():
    """Proposition 3: refinement of a common binning cannot decrease PSI."""
    run_all = _run_all()
    rng = np.random.default_rng(3)
    ref = rng.normal(0.0, 1.0, 4000)
    cur = rng.normal(0.35, 1.15, 4000)
    # Equal-width grids with 5, 10, 20 and 40 bins are nested (edges nest).
    values = [run_all.psi(ref, cur, bins=b) for b in (5, 10, 20, 40)]
    assert all(a <= b + 1e-12 for a, b in zip(values, values[1:]))
    # Non-nested grids are not ordered by refinement.
    assert run_all.psi(ref, cur, bins=10) != run_all.psi(ref, cur, bins=16)


def test_predicted_label_share_is_a_contraction_of_label_shift():
    """Proposition 4: TV(M p, M q) <= TV(p, q) for column-stochastic M."""
    rng = np.random.default_rng(7)
    for _ in range(20):
        M = rng.random((4, 4))
        M = M / M.sum(axis=0, keepdims=True)  # column-stochastic
        p = rng.dirichlet(np.ones(4) * 2)
        q = rng.dirichlet(np.ones(4) * 2)
        assert _tv(M @ p, M @ q) <= _tv(p, q) + 1e-12


def test_structure_blind_audit_gives_the_same_verdict_to_opposite_claims():
    """Lemma 1: a (length, evidence-presence) rule cannot separate truth/falsehood.

    The evidence states the amount; one claim repeats it (entailed) and the other
    contradicts it. Both have the same length and the same span, so the stub
    returns the same verdict for an entailment and for a contradiction.
    """
    evidence = ["Fines reach 30 million euro from July 2024."]
    entailed = "Fines reach 30 million euro from July 2024."
    contradicted = "Fines reach 80 million euro from July 2024."
    assert len(entailed) == len(contradicted)
    a = factuality_audit([entailed], evidence)[0]
    b = factuality_audit([contradicted], evidence)[0]
    assert a["verdict"] == b["verdict"] == "ok"


def test_committed_theory_checks_hold():
    results = json.loads(
        (CODE_ROOT.parent / "paper" / "results" / "results.json").read_text(encoding="utf-8")
    )
    e9 = results["e9"]

    # (a) decomposition identity and zero residual at every difficulty
    ladder = e9["ladder_decomposition"]
    assert set(ladder) == {"easy", "medium", "hard"}
    for row in ladder.values():
        assert row["decomposition_residual"] < 1e-6
        assert row["accuracy_signposted"] <= 1.0
        assert row["headroom"] >= 0.0
    pooled = e9["pooled_ladder"]
    assert abs(pooled["accuracy_unsignposted"] - pooled["pi_max"]) < 0.02

    # (b) re-terming decomposition and effective salience
    months = {row["month"]: row for row in e9["drift_decomposition"]}
    sep = months["2024-09"]
    assert sep["decomposition_residual"] < 1e-6
    assert 0.0 < sep["effective_salience"] < sep["sigma"]
    assert sep["accuracy_retermed_signposted"] is not None
    assert sep["carry_over_excess"] > 0.0  # shared vocabulary leaks some signal

    # (c) nested PSI chains are non-decreasing
    chains = e9["psi_refinement"]["chains"]
    assert all(ch["monotone_nondecreasing"] for ch in chains.values())

    # (d) label-share monitor: predicted-share PSI stays stable while the
    # oracle (gold-share) PSI crosses the alarm threshold; the label-shift-only
    # counterfactual respects the contraction bound.
    monthly = {row["month"]: row for row in e9["label_share_monitor"]["monthly"]}
    assert monthly["2024-09"]["psi_pred_share"] < 0.1
    assert monthly["2024-09"]["psi_gold_share_oracle"] > 0.2
    assert all(cf["holds_contraction_bound"]
               for cf in e9["label_share_monitor"]["label_shift_counterfactual"])
