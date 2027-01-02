"""The outlines of the "Compare gauges" page (scripts/gauge_outlines.yaml) against rule:gaugingProfile."""

import sys
from pathlib import Path

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import gauges  # noqa: E402

RULES = Graph().parse(ROOT / "rules" / "rules.ttl")
LABELS = Graph().parse(ROOT / "ontology" / "era-labels.ttl")
DATA = gauges.load()
LABEL = {g["id"]: str(LABELS.value(URIRef(gauges.GAUGINGS + g["id"]), SKOS.prefLabel)) for g in DATA["outlines"]}
BY_LABEL = {LABEL[g["id"]]: g for g in DATA["outlines"]}


@pytest.mark.parametrize("gauge", DATA["outlines"], ids=lambda g: LABEL[g["id"]])
def test_outline_is_well_formed(gauge):
    heights = [p[0] for p in gauge["points"]]
    assert heights[0] == 400 and heights == sorted(heights)
    assert gauge["method"] in DATA["methods"]
    assert gauge["source"][0] in DATA["sources"]
    assert "curves" not in gauge or gauge["curves"][1] in DATA["sources"]


def test_the_rule_and_the_outlines_agree_or_say_why():
    closed = gauges.rule_fits(RULES)
    short = set()
    drawn = [g for g in DATA["outlines"] if g["method"] == "kinematic"]
    for v in drawn:
        for t in drawn:
            if t["id"] in closed.get(v["id"], ()):
                radii = [r for r in gauges.RADII if gauges.has_radius(v, r) and gauges.has_radius(t, r)]
                if not all(gauges.fits(gauges.compare(v, t, r)) for r in radii):
                    short.add(f"{v['id']}>{t['id']}")
    assert short == {d["pair"] for d in DATA["differences"]}


@pytest.mark.parametrize(
    "vehicle, track, radius, room, fits",
    [
        ("GB", "EBV2", 0, 0, True),
        ("GB", "EBV2", 250, -65, False),  # 16.25/R at 4110 mm, where both are 1360 mm wide
        ("GA", "GB", 150, 0, True),
        ("GC", "EBV4", 150, 0, True),  # the same profile
        ("G1", "GA", 150, 0, True),
    ],
)
def test_known_comparisons(vehicle, track, radius, room, fits):
    found = gauges.compare(BY_LABEL[vehicle], BY_LABEL[track], radius)
    assert found["room"] == pytest.approx(room, abs=0.5)
    assert gauges.fits(found) is fits


def test_a_higher_roof_does_not_fit():
    found = gauges.compare(BY_LABEL["GC"], BY_LABEL["GB"], 0)
    assert found["roof"] == -350 and not gauges.fits(found)


def test_every_gauge_has_an_outline_or_a_reason():
    scheme = {str(s) for s in LABELS.subjects(SKOS.prefLabel) if str(s).startswith(gauges.GAUGINGS)}
    found = gauges.missing(DATA, RULES, LABELS, lambda u: str(u))
    listed = [x for m in found for x in m["gauges"]]
    assert len(listed) == len(set(listed))
    drawn = {gauges.GAUGINGS + g["id"] for g in DATA["outlines"]}
    assert set(listed) | drawn | {gauges.GAUGINGS + "GaugingProfiles"} == scheme
