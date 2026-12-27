"""Every rule has its four test cases (docs/rules.md, "Test cases").

The cases in rules/tests/<key>.yaml are data: a Turtle track and a train per result. This test
checks they are complete and well formed, and that each rule's messages render with both
values. tests/test_checker.py runs them, and so does ViaFerra's evaluator.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import RDF, SH

ROOT = Path(__file__).resolve().parents[1]
COMPAT = Namespace("http://w3id.org/tripletrail/compat#")
RR = Namespace("http://w3id.org/rinf-routing/ns#")
TRACK_PREFIXES = """PREFIX era: <http://data.europa.eu/949/>
PREFIX lclc: <http://data.europa.eu/949/concepts/load-capability-line-categories/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""
RESULTS = {"pass", "fail", "unknown", "not_checked"}

RULES = Graph().parse(ROOT / "rules" / "rules.ttl", format="turtle")
INPUTS = {str(RULES.value(r, RR.key)) for r in RULES.subjects(RDF.type, RR.Input)}
KEYS = sorted(str(RULES.value(r, RR.key)) for r in RULES.subjects(RDF.type, COMPAT.Rule))


def _rule(key: str):
    return next(r for r in RULES.subjects(RDF.type, COMPAT.Rule) if str(RULES.value(r, RR.key)) == key)


def test_every_case_file_names_a_rule():
    files = {p.stem for p in (ROOT / "rules" / "tests").glob("*.yaml")}
    assert files == set(KEYS)


def _never_fails(rule) -> bool:
    options = list(RULES.objects(rule, RR.option))
    every = {x for o in options for p in (RR.matches, RR.maybe) for x in RULES.objects(o, p)}
    return bool(options) and all(
        RULES.value(o, RR.anyTrack) is not None
        or {x for p in (RR.matches, RR.maybe) for x in RULES.objects(o, p)} >= every
        for o in options
    )


@pytest.mark.parametrize("key", KEYS)
def test_four_cases(key):
    doc = yaml.safe_load((ROOT / "rules" / "tests" / f"{key}.yaml").read_text())
    assert doc["rule"] == key
    # a rule whose missing track value is not applicable (rr:whenMissing) shows that instead of unknown
    want = RESULTS
    if RULES.value(_rule(key), RR.whenMissing) == RR.NotApplicable:
        want = (RESULTS - {"unknown"}) | {"not_applicable"}
    if (_rule(key), RR.trafficCodes, None) in RULES:  # a train without a service is not concerned
        want = (RESULTS - {"not_checked"}) | {"not_applicable"}
    if RULES.value(_rule(key), RR.checkOnly) is not None or _never_fails(_rule(key)):  # never fails (#212, #214)
        want = want - {"fail"}
    assert {c["expect"] for c in doc["cases"]} >= want
    for c in doc["cases"]:
        track = Graph().parse(data=TRACK_PREFIXES + c["track"], format="turtle")
        assert len(track) > 0, c
        # a rule with rr:noneFrom also reads the train's value for that rule (power supply)
        others = {str(RULES.value(r, RR.key)) for r in RULES.objects(_rule(key), RR.noneFrom)}
        # and a rule with rr:anyOf the values of its alternatives (ETCS or class B)
        group = RULES.value(_rule(key), RR.anyOf)
        others |= {str(RULES.value(r, RR.key)) for r in RULES.subjects(RR.anyOf, group)} if group else set()
        # and one with rr:notApplicableWhen [ rr:rule ] the value for the rule checked instead
        instead = [RULES.value(n, RR.rule) for n in RULES.objects(_rule(key), RR.notApplicableWhen)]
        others |= {str(RULES.value(r, RR.key)) for r in instead if r is not None}
        assert set(c["train"]) <= {key, *INPUTS} | others, c
        # a braking distance can run on the declared stopping distance alone (rr:declaredFrom, #316)
        own = [key] + [
            str(RULES.value(i, RR.key))
            for b in RULES.objects(_rule(key), RR.brakingDistance)
            for p in (RR.declaredFrom, RR.stoppingDistanceFrom)
            for i in RULES.objects(b, p)
        ]
        own += [str(RULES.value(i, RR.key)) for i in RULES.objects(_rule(key), RR.valueFrom)]
        if c["expect"] == "not_applicable" and (_rule(key), RR.trafficCodes, None) in RULES:
            continue  # also for a train that states no service
        if c["expect"] == "not_checked":
            void = {str(v) for v in RULES.objects(_rule(key), RR.unknownValue)}
            own = c["train"].get(key) or []
            assert c.get("incomplete") or not own or set(own) <= void  # a value that says nothing
        else:
            # rr:messageWhenEmpty: a train that leaves this value empty and has one for the group
            empty = c["expect"] == "unknown" and (_rule(key), RR.messageWhenEmpty, None) in RULES and c["train"]
            assert empty or any(c["train"].get(k) not in (None, [], "") for k in own), c


@pytest.mark.parametrize("key", KEYS)
def test_messages_render_with_both_values(key):
    rule = _rule(key)
    values = {"edge": "EDGE", "vehicle": "TRAIN", "setBy": "Wagon 12", "element": "track 1"}
    values |= {"edgeParts": "EDGE", "vehicleParts": "TRAIN"}
    msg = next(m for m in RULES.objects(rule, SH.message) if m.language == "en")
    text = str(msg).format_map(values)
    yes_no = (
        all(isinstance(m, Literal) for o in RULES.objects(rule, RR.option) for m in RULES.objects(o, RR.matches))
        and (rule, RR.option, None) in RULES
    )
    if (rule, RR.requires, None) in RULES:  # equipment: yes or no, the sentence says which
        assert "Wagon 12" in text
    elif yes_no:  # a yes/no track value (severe weather, #213): the sentence says which
        assert "TRAIN" in text and "Wagon 12" in text
    elif (rule, RR.brakingDistance, None) in RULES or (rule, RR.trafficCodes, None) in RULES:
        # the train's side is a deceleration or a declared distance: the estimate's note names it (#316)
        assert "EDGE" in text
    elif len(list(RULES.objects(rule, COMPAT.field))) > 1:
        # a record compares several values at once (raised pantographs and their spacing): each has its
        # part in the sentence, for a bare list of them reads as nonsense
        assert "{edgeParts}" in msg and "{vehicleParts}" in msg and "Wagon 12" in text
    else:
        assert "EDGE" in text and "TRAIN" in text
    missing = next(m for m in RULES.objects(rule, RR.messageWhenMissing) if m.language == "en")
    assert "{" not in str(missing).format_map(values)
