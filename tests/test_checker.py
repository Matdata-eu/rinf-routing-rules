"""The site's checker gives the expected result for every case of every rule (rules/tests)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml
from rdflib import Graph

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from checker import Checker  # noqa: E402

CHECKER = Checker(Graph().parse(ROOT / "rules" / "rules.ttl"), str)
CASES = [
    pytest.param(path.stem, case, id=f"{path.stem}-{i}")
    for path in sorted((ROOT / "rules" / "tests").glob("*.yaml"))
    for i, case in enumerate(yaml.safe_load(path.read_text())["cases"], 1)
]


@pytest.mark.parametrize("key, case", CASES)
def test_case(key, case):
    found = CHECKER.check(key, case["track"], case["train"], incomplete=case.get("incomplete", False))
    assert found.result == case["expect"], f"{case['why']}: {found}"
    if "level" in case:
        assert found.level == case["level"], f"{case['why']}: {found}"
    if "says" in case:
        assert found.text == case["says"]
