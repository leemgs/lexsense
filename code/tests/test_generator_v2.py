"""Tests for the GovSense-1k v2 generator (determinism, composition, leakage)."""

import json
from collections import Counter

from lexsense.ingest import generator_govsense2 as gen


def test_generator_is_deterministic(generate_v2):
    a = generate_v2("medium", seed=7)
    b = generate_v2("medium", seed=7)
    assert (a / "govsense_v2.jsonl").read_bytes() == (b / "govsense_v2.jsonl").read_bytes()


def test_different_seeds_differ(generate_v2):
    a = generate_v2("medium", seed=7)
    b = generate_v2("medium", seed=8)
    assert (a / "govsense_v2.jsonl").read_bytes() != (b / "govsense_v2.jsonl").read_bytes()


def test_class_and_split_totals(generate_v2):
    out = generate_v2("medium")
    meta = json.loads((out / "meta.json").read_text(encoding="utf-8"))
    assert meta["items"] == 1320
    assert meta["main_items"] == 1200
    assert meta["stress_items"] == 120
    assert meta["labels"] == {"governance": 430, "contract": 330,
                              "lawsuit": 280, "asset": 280}
    assert sum(meta["splits"].values()) == meta["items"]


def test_month_composition_shifts(generate_v2):
    out = generate_v2("medium")
    items = [json.loads(line) for line in
             (out / "govsense_v2.jsonl").read_text(encoding="utf-8").splitlines()]
    share = {}
    for month in gen.MONTHS:
        rows = [i for i in items if i["month"] == month and i["language"] in gen.LANGS_MAIN]
        share[month] = Counter(i["category"] for i in rows)["lawsuit"] / len(rows)
    assert share["2024-09"] > share["2024-07"] + 0.15


def test_titles_do_not_leak_the_label(v2_corpus):
    """Titles must be class-neutral, otherwise any lexical baseline scores ~1.0."""
    titles_by_label = {}
    for item in v2_corpus:
        titles_by_label.setdefault(item["category"], set()).add(
            item["title"].split("] ")[1].split("No.")[0])
    merged = set().union(*titles_by_label.values())
    # Three language-specific titles + three stress titles, and every class uses
    # exactly the same set, so the title carries no class information.
    assert len(merged) == 6
    for label, titles in titles_by_label.items():
        assert titles == merged, label


def test_drift_era_only_in_last_month(generate_v2):
    out = generate_v2("medium", drift_rate=1.0)
    items = [json.loads(line) for line in
             (out / "govsense_v2.jsonl").read_text(encoding="utf-8").splitlines()]
    main = [i for i in items if i["language"] in gen.LANGS_MAIN]
    assert all(i["era"] == "old" for i in main if i["month"] != gen.MONTHS[-1])
    assert all(i["era"] == "new" for i in main if i["month"] == gen.MONTHS[-1])


def test_salience_controls_signposting(generate_v2):
    rates = {}
    for difficulty in gen.DIFFICULTY_PRESETS:
        out = generate_v2(difficulty)
        items = [json.loads(line) for line in
                 (out / "govsense_v2.jsonl").read_text(encoding="utf-8").splitlines()]
        main = [i for i in items if i["language"] in gen.LANGS_MAIN]
        rates[difficulty] = sum(i["signposted"] for i in main) / len(main)
    assert rates["easy"] > rates["medium"] > rates["hard"]
    for difficulty, expected in gen.DIFFICULTY_PRESETS.items():
        assert abs(rates[difficulty] - expected["salience"]) < 0.05


def test_stress_items_carry_no_class_signal(generate_v2):
    """Low-resource stress items are phrase lists: their body is label-independent."""
    out = generate_v2("medium")
    items = [json.loads(line) for line in
             (out / "govsense_v2.jsonl").read_text(encoding="utf-8").splitlines()]
    stress = [i for i in items if i["language"] in gen.LANGS_STRESS]
    for item in stress:
        assert item["signposted"] is False
        assert item["title"].split("] ")[1] == gen.STRESS_TITLE[item["language"]]
