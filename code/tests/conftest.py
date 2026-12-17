"""Shared fixtures for the LexSense test suite."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

CODE_ROOT = Path(__file__).resolve().parents[1]
SRC = CODE_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


def load_jsonl(path: Path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


@pytest.fixture(scope="session")
def code_root() -> Path:
    return CODE_ROOT


@pytest.fixture(scope="session")
def v1_corpus():
    return load_jsonl(CODE_ROOT / "data" / "govsense_1k" / "govsense_1k.jsonl")


@pytest.fixture(scope="session")
def v2_corpus():
    return load_jsonl(CODE_ROOT / "data" / "govsense_v2" / "medium" / "govsense_v2.jsonl")


@pytest.fixture(scope="session")
def v2_splits():
    base = CODE_ROOT / "data" / "govsense_v2" / "medium"
    return {name: load_jsonl(base / f"{name}.jsonl") for name in ("train", "dev", "test")}


@pytest.fixture(scope="session")
def generate_v2(tmp_path_factory):
    """Generate a fresh corpus with the documented generator command."""
    def _generate(difficulty="medium", drift_rate=0.7, seed=20241218):
        out = tmp_path_factory.mktemp(f"govsense_v2_{difficulty}")
        cmd = [sys.executable, "-m", "lexsense.ingest.generator_govsense2",
               "--out", str(out), "--difficulty", difficulty,
               "--drift-rate", str(drift_rate), "--seed", str(seed)]
        subprocess.run(cmd, cwd=CODE_ROOT, check=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(SRC)},
                       capture_output=True)
        return out
    return _generate
