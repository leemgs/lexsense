"""Tests for the drift utility, the audit stub and the report renderer."""

import numpy as np

from lexsense.audit import factuality_audit
from lexsense.drift import psi
from lexsense.reporter import render_structured_report


def test_psi_is_zero_for_identical_samples():
    data = np.linspace(0, 1, 500)
    value, edges = psi(data, data)
    assert abs(value) < 1e-9
    assert len(edges) == 11


def test_psi_detects_a_shifted_distribution():
    rng = np.random.default_rng(0)
    reference = rng.normal(0.0, 1.0, 5000)
    shifted = rng.normal(3.0, 1.0, 5000)
    small = rng.normal(0.05, 1.0, 5000)
    assert psi(reference, shifted)[0] > 0.2
    assert psi(reference, small)[0] < psi(reference, shifted)[0]


def test_audit_flags_long_sentences_and_missing_evidence():
    results = factuality_audit(["short claim.", "x" * 400], ["span a"])
    assert results[0]["verdict"] == "ok"
    assert results[1]["verdict"] == "needs_review"


def test_audit_flags_missing_evidence_span():
    results = factuality_audit(["a claim that is short."], [])
    assert results[0]["verdict"] == "needs_review"
    assert results[0]["confidence"] < 0.5


def test_audit_stub_cannot_detect_a_numeric_error():
    """Documented limitation: the released stub is length/evidence based."""
    verdict = factuality_audit(["Fines reach 30 million euro."], ["No figure is given."])[0]
    assert verdict["verdict"] == "ok"  # blind spot, asserted so it stays visible


def test_reporter_keeps_provenance(v2_corpus):
    item = v2_corpus[0]
    report = render_structured_report(item, prediction=item["category"], confidence=0.87)
    assert report["detected_category"] == item["category"]
    assert report["url"] == item["url"]
    assert report["provenance"] == item["evidence_spans"][:3]
    assert report["confidence"] == 0.87
