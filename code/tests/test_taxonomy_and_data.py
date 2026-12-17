"""Tests for the taxonomy, preprocessing and release artefacts."""

from lexsense.taxonomy import ID_TO_LABEL, LABEL_TO_ID, LABELS
from lexsense.preprocess import clean_text


def test_four_labels_in_fixed_order():
    assert LABELS == ["governance", "contract", "lawsuit", "asset"]


def test_label_mapping_round_trip():
    for label in LABELS:
        assert ID_TO_LABEL[LABEL_TO_ID[label]] == label


def test_clean_text_collapses_whitespace_and_invisibles():
    assert clean_text("  AI\u200b\trules\n\n") == "AI rules"
    assert clean_text("\xa0contract\xa0") == "contract"


def test_v1_corpus_matches_documented_proportions(v1_corpus):
    assert len(v1_corpus) == 1320  # 1,200 core documents + 120 stress documents
    labels = [item["category"] for item in v1_corpus]
    assert labels.count("governance") == 430
    assert labels.count("contract") == 330
    assert labels.count("lawsuit") == 280
    assert labels.count("asset") == 280


def test_every_item_carries_provenance_fields(v1_corpus):
    required = {"id", "title", "body", "category", "jurisdiction", "language",
                "timestamp", "url", "evidence_spans"}
    for item in v1_corpus:
        assert required <= set(item), item["id"]
        assert item["evidence_spans"], item["id"]
