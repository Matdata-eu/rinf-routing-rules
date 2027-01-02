"""Build the rules explorer: a static site for Cloudflare Pages that shows what the rules say,
first in plain words (a train, a few tracks, a result), then as the SHACL that checks it.

    python scripts/explorer.py dist
    python scripts/explorer.py dist --accept    after a rule change: take the new results of the
                                                tables as the expected ones (review the diff)

Everything shown is read from rules/rules.ttl, ontology/rr.ttl and rules/tests/. The examples
run on TripleTrail itself (the `tripletrail` Python package, in process): it compiles each rule
for the example train into SHACL (rail:compatibilityShapes, as its route filter does) and
validates the example tracks against those shapes, and every result on the page comes from that
report, so the plain result and the technical one cannot drift apart. The build fails when a
result differs from what the example expects.

"Try a train" and "One rule at a time" run here, on whole tracks. The "All rules" page has examples
for every rule: scripts/examples.py lists them and scripts/checker.py works them out.
"""

from __future__ import annotations

import itertools
import json
import re
import shutil
import sys
from pathlib import Path

import yaml
import tripletrail as tt
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SH, SKOS

import examples
import gauges
import term_pages
from checker import Checker

ROOT = Path(__file__).resolve().parents[1]
RR = Namespace("http://w3id.org/rinf-routing/ns#")
RULE = Namespace("http://w3id.org/rinf-routing/rules#")
COMPAT = Namespace("http://w3id.org/tripletrail/compat#")
ERA = Namespace("http://data.europa.eu/949/")
ESS = Namespace("http://data.europa.eu/949/concepts/energy-supply-systems/")
CLS = Namespace("http://data.europa.eu/949/concepts/contact-line-systems/")
GAUGE = Namespace("http://data.europa.eu/949/concepts/nominal-track-gauges/")
GAUGING = Namespace("http://data.europa.eu/949/concepts/gaugings/")

PREFIXES = {
    "era": ERA,
    "sh": SH,
    "rdfs": RDFS,
    "rule": RULE,
    "ess": ESS,
    "cls": CLS,
    "gauge": GAUGE,
    "gauging": GAUGING,
}
PREFIX_TTL = "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in PREFIXES.items())

# The five outcome levels, worded as the app and viaferra.eu word them.
LEVELS = {
    "A": ("Compatible", "Every rule that applies was checked and passed."),
    "B": ("Data missing", "Nothing fails, but RINF or the train lacks a value a rule needs."),
    "C": (
        "Operational rules not respected",
        "The train fits the track, but needs another length, speed or stop, or a special permission.",
    ),
    "D": (
        "Exceptional transport may be possible",
        "A technical rule fails that the infrastructure manager can waive, such as the loading gauge.",
    ),
    "E": ("Not compatible", "A hard technical blocker, such as the track gauge or the power supply."),
}

RULES = Graph().parse(ROOT / "rules" / "rules.ttl")
VOCAB = Graph().parse(ROOT / "ontology" / "rr.ttl")
ERA_LABELS = Graph().parse(ROOT / "ontology" / "era-labels.ttl")  # scripts/era_labels.py
NAMES = Graph().parse(ROOT / "ontology" / "explorer-names.ttl")  # where ERA has none, or only a code
EXPECTED = ROOT / "scripts" / "examples_expected.yaml"  # the results of the tables, per train


def text(g: Graph, s, p) -> str:
    values = list(g.objects(s, p))
    for v in values:
        if isinstance(v, Literal) and v.language in (None, "en"):
            return str(v)
    return str(values[0]) if values else ""


def label(term) -> str:
    """ERA's name of a concept (or the site's, ontology/explorer-names.ttl), a vocabulary term's
    label, or the IRI's last part."""
    s = str(term)
    if isinstance(term, Literal):
        return s
    if s.startswith("urn:"):  # a made-up track's own parts
        return s.rsplit(":", 1)[-1]
    if s.startswith(str(ERA) + "concepts/"):
        name = NAMES.value(URIRef(s), SKOS.prefLabel) or ERA_LABELS.value(URIRef(s), SKOS.prefLabel)
        if name is None:
            raise SystemExit(f"no name for <{s}> in ontology/era-labels.ttl: see scripts/era_labels.py")
        return str(name)
    found = text(VOCAB, URIRef(s), RDFS.label)
    if found:
        return found
    return s.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]


def qname(term) -> str:
    s = str(term)
    for p, ns in sorted(PREFIXES.items(), key=lambda x: -len(str(x[1]))):
        if s.startswith(str(ns)):
            local = s[len(str(ns)) :]
            if local and (local[0].isalpha() or p in ("cls", "gauge", "gauging")) and "/" not in local:
                return f"{p}:{local}"
    return f"<{s}>"


def term_ttl(v) -> str:
    if isinstance(v, Literal):
        return str(v) if v.datatype and str(v.datatype).endswith(("integer", "decimal", "boolean")) else v.n3()
    if isinstance(v, (int, float)):
        return str(v)
    return qname(v)


# ---------------------------------------------------------------------------------------------
# The rules, as the catalogue shows them


def snippets() -> dict[str, str]:
    """Each rule's own lines in rules.ttl: from `rule:x a` to the blank line after it."""
    out, name, lines = {}, None, []
    for line in (ROOT / "rules" / "rules.ttl").read_text().splitlines():
        if line.startswith("rule:") and " a " in line:
            name, lines = line.split()[0][5:], [line]
        elif name and not line.strip():
            out[name], name = "\n".join(lines), None
        elif name:
            lines.append(line)
    if name:
        out[name] = "\n".join(lines)
    return out


def catalogue() -> list[dict]:
    snips, checker = snippets(), Checker(RULES, label)
    tables = examples.tables(label)
    rules = []
    for key, r in checker.by_key.items():
        name = str(r)[len(str(RULE)) :]
        case_file = ROOT / "rules" / "tests" / f"{key}.yaml"
        cases = yaml.safe_load(case_file.read_text())["cases"] if case_file.exists() else []
        if key not in tables and key not in examples.SITUATIONS:
            print(f"explorer: {key} has no table in scripts/examples.py, only its cases")
        mitigations = sorted(RULES.objects(r, RR.mitigation), key=lambda m: int(VOCAB.value(m, RR.rank) or 99))
        technical = RULES.value(r, RR.category) == RR.Technical
        derogable = str(RULES.value(r, RR.derogable)).lower() == "true"
        rules.append(
            {
                "key": key,
                "label": text(RULES, r, RDFS.label) or key,
                "comment": re.sub(r"\s*\((rr:|rinf-atlas)[^)]*\)", "", text(RULES, r, RDFS.comment)),
                "group": text(RULES, r, RR.paramGroup) or "Other",
                "order": int(RULES.value(r, RR.order) or 999),
                "level": ("D" if derogable else "E") if technical else "C",
                "mitigations": [label(m) for m in mitigations],
                "turtle": snips.get(name, ""),
                **examples.page(checker, key, cases, tables.get(key), label, NAMES, pretty),
            }
        )
    rules.sort(key=lambda x: (x["order"], x["key"]))
    groups = list(dict.fromkeys(x["group"] for x in rules))
    return sorted(rules, key=lambda x: groups.index(x["group"]))


def verify_tables(rules: list[dict], accept: bool) -> None:
    """Stop when a table's result is not the one in EXPECTED: a rule change has to be seen."""
    got = {
        x["key"]: {t["n"]: "".join(c["l"] for c in row) for t, row in zip(x["trains"], x["cells"])} for x in rules if "cells" in x
    }
    if accept:
        head = "# The level of each result in the All rules tables, track by track. Written by\n# scripts/explorer.py --accept; review the diff.\n"
        EXPECTED.write_text(head + yaml.safe_dump(got, allow_unicode=True, width=200))
        return
    want = yaml.safe_load(EXPECTED.read_text())
    wrong = [
        f"{k} / {t}: expected {want.get(k, {}).get(t)}, got {got.get(k, {}).get(t)}"
        for k in sorted({*want, *got})
        for t in {**want.get(k, {}), **got.get(k, {})}
        if want.get(k, {}).get(t) != got.get(k, {}).get(t)
    ]
    if wrong:
        raise SystemExit("\n".join(wrong) + "\nIf the rule change is meant to do this, run with --accept.")


# ---------------------------------------------------------------------------------------------
# Example trains and tracks, checked with SHACL


def path_ttl(r) -> tuple[str, list]:
    """The rule's compat:edgePath in Turtle, and as a list of predicates."""
    p = RULES.value(r, COMPAT.edgePath)
    if isinstance(p, BNode):
        items = list(Collection(RULES, p))
        return "( " + " ".join(qname(i) for i in items) + " )", items
    return qname(p), [p]


def also_fits(r, values: list) -> list:
    """The train's values with what they also fit (rr:alsoFits, transitively)."""
    steps = {}
    for node in RULES.objects(r, RR.alsoFits):
        steps.setdefault(RULES.value(node, RR.value), []).extend(sorted(RULES.objects(node, RR.fits)))
    out, todo = [], list(values)
    while todo:
        v = todo.pop(0)
        if v not in out:
            out.append(v)
            todo += steps.get(v, [])
    return out


def profile_values(key: str, train: dict):
    """What the planner's train profile writes for one rule (engine/stopgap/profiles.py), or
    None with the reason the rule does not concern the train."""
    r = rule_by_key(key)
    values = train.get(key) or []
    if not values:
        return None, "not_checked", "The train has no value for this rule."
    for node in RULES.objects(r, RR.notApplicableWhen):
        if str(RULES.value(node, RR.value)) in map(str, train.get(text(RULES, node, RR.key)) or []):
            return None, "not_applicable", text(RULES, r, RR.notApplicableReason) + "."
    nones = set(RULES.objects(r, COMPAT.noneValue))
    if nones & set(values):
        return None, "not_applicable", text(RULES, r, RR.noneReason) + "."
    return also_fits(r, values), None, ""


def rule_by_key(key: str):
    return next(r for r in RULES.subjects(RDF.type, COMPAT.Rule) if text(RULES, r, RR.key) == key)


def has_value(track_ttl: str, track: str, key: str) -> bool:
    g = Graph().parse(data=PREFIX_TTL + track_ttl, format="turtle")
    _, preds = path_ttl(rule_by_key(key))
    nodes = {URIRef(track)}
    for p in preds:
        nodes = {o for n in nodes for o in g.objects(n, p)}
    return bool(nodes)


def track_value(track_ttl: str, track: str, key: str) -> str:
    g = Graph().parse(data=PREFIX_TTL + track_ttl, format="turtle")
    _, preds = path_ttl(rule_by_key(key))
    nodes = [URIRef(track)]
    for p in preds:
        nodes = [o for n in nodes for o in g.objects(n, p)]
    return ", ".join(label(n) if not isinstance(n, Literal) else str(n) for n in nodes)


def report_ttl(results: Graph) -> str:
    """The SHACL report, trimmed to what a reader needs."""
    out = Graph()
    for p, ns in PREFIXES.items():
        out.bind(p, ns)
    for rep in results.subjects(RDF.type, SH.ValidationReport):
        out.add((rep, RDF.type, SH.ValidationReport))
        out.add((rep, SH.conforms, results.value(rep, SH.conforms)))
        for res in results.objects(rep, SH.result):
            out.add((rep, SH.result, res))
            for p in (SH.focusNode, SH.resultPath, SH.value, SH.sourceShape, SH.resultMessage, SH.sourceConstraintComponent):
                v = results.value(res, p)
                if v is not None and not (p == SH.sourceShape and isinstance(v, BNode)):
                    out.add((res, p, v))
    ttl = out.serialize(format="turtle")
    return "\n".join(line for line in ttl.splitlines() if not line.startswith("@prefix")).strip()


COMPILE = """PREFIX pgr: <http://w3id.org/tripletrail/pgr#>
PREFIX rail: <http://w3id.org/tripletrail/rail#>
INSERT { GRAPH <urn:shapes> { ?s ?p ?o } } WHERE {
  SERVICE <http://w3id.org/tripletrail/pgr> {
    [] pgr:function rail:compatibilityShapes ;
       pgr:vehicle <urn:train> ;
       pgr:rules <urn:rules:KEY> ;
       pgr:shape <urn:shape:KEY> ;
       pgr:subject ?s ; pgr:predicate ?p ; pgr:object ?o .
  }
}"""


def rule_graph(key: str) -> str:
    """One rule with its blank nodes (paths, options), as N-Triples, for its own rules graph."""
    g = RULES.cbd(rule_by_key(key))
    return g.serialize(format="nt")


def pretty(nt: str) -> str:
    """Shapes as readable Turtle: named shapes first, blank nodes and lists nested."""
    g = Graph().parse(data=nt, format="nt")

    def obj(o, ind: str) -> str:
        if isinstance(o, BNode):
            if (o, RDF.first, None) in g:
                items = list(Collection(g, o))
                inner = ind + "    "
                return "(\n" + "\n".join(inner + obj(i, inner) for i in items) + "\n" + ind + ")"
            return "[\n" + props(o, ind + "    ") + "\n" + ind + "]"
        return term_ttl(o)

    def props(sub, ind: str) -> str:
        order = {RDF.type: 0, RDFS.seeAlso: 1, SH.targetNode: 9}
        preds = sorted(set(g.predicates(sub)), key=lambda p: (order.get(p, 5), str(p)))
        lines = []
        for p in preds:
            objs = sorted(g.objects(sub, p), key=str)
            name = "a" if p == RDF.type else qname(p)
            lines.append(ind + name + " " + ", ".join(obj(o, ind) for o in objs))
        return " ;\n".join(lines)

    named = sorted({s_ for s_ in g.subjects() if isinstance(s_, URIRef)}, key=str)
    return "\n\n".join(f"<{s_}>\n" + props(s_, "    ") + " ." for s_ in named)


def check(train: dict, tracks: dict[str, str], keys: list[str], set_by: dict[str, str]) -> dict:
    """Check one train against tracks for the rules `keys` with TripleTrail: the train profile,
    the shapes TripleTrail compiles each rule to for the train (rail:compatibilityShapes), its
    SHACL report on the tracks, and per track and rule the result and its sentence."""
    data = "\n".join(tracks.values())
    stmts, notes, skipped, compiled = [], [], {}, []
    for key in keys:
        r = rule_by_key(key)
        values, result, reason = profile_values(key, train)
        vpath = qname(RULES.value(r, COMPAT.vehiclePath))
        if values is None:
            skipped[key] = (result, reason)
            notes.append(f"# {key}: nothing written. {reason}")
            continue
        compiled.append(key)
        own = train.get(key) or []
        note = f"  # {', '.join(label(v) for v in own)}, and what it fits (rr:alsoFits)" if len(values) > len(own) else ""
        stmts.append((f"{vpath} {', '.join(term_ttl(v) for v in values)}", note))
    body = ["<urn:train> a era:VehicleType" + (" ;" if stmts else " .") + "   # the train profile TripleTrail reads"]
    for i, (stmt, note) in enumerate(stmts):
        body.append(f"    {stmt}{' .' if i == len(stmts) - 1 else ' ;'}{note}")
    profile_ttl = "\n".join(body + notes)

    e = tt.Engine()
    e.load(PREFIX_TTL + data, "text/turtle", to_graph=tt.NamedNode("urn:tracks"))
    e.load(PREFIX_TTL + profile_ttl, "text/turtle")
    for key in compiled:
        e.load(rule_graph(key), "application/n-triples", to_graph=tt.NamedNode(f"urn:rules:{key}"))
        e.update(COMPILE.replace("KEY", key))
        targets = " ".join(f"<urn:shape:{key}> <{SH.targetNode}> <{t}> ." for t in tracks)
        e.update(f"INSERT DATA {{ GRAPH <urn:shapes> {{ {targets} }} }}")
    shapes_nt = e.dump(format=tt.RdfFormat.N_TRIPLES, from_graph=tt.NamedNode("urn:shapes")).decode() if compiled else ""
    failing = set()
    report_g = Graph()
    if compiled:
        report = e.validate(tt.NamedNode("urn:shapes"), data_graph=tt.NamedNode("urn:tracks"))
        report_g.parse(data=report.serialize(format=tt.RdfFormat.TURTLE).decode(), format="turtle")
        see_also = tt.NamedNode(str(RDFS.seeAlso))
        for res in report.results:
            shape = res["source_shape"]
            if isinstance(shape, tt.NamedNode) and shape.value.startswith("urn:shape:"):
                key = shape.value[len("urn:shape:") :]
            else:  # a property shape: TripleTrail names its rule with rdfs:seeAlso
                rules = e.objects(shape, see_also, tt.NamedNode("urn:shapes"))
                key = text(RULES, URIRef(rules[0].value), RR.key) if rules else None
            failing.add((res["focus_node"].value, key))
    else:
        report_g.parse(data="@prefix sh: <http://www.w3.org/ns/shacl#> . [] a sh:ValidationReport ; sh:conforms true .", format="turtle")
    per_track = {}
    for t, ttl in tracks.items():
        findings = []
        for key in keys:
            r = rule_by_key(key)
            if key in skipped:
                result, why = skipped[key]
            elif (t, key) in failing:
                result, why = "fail", ""
            elif not has_value(ttl, t, key):
                missing_na = RULES.value(r, RR.whenMissing) == RR.NotApplicable
                result = "not_applicable" if missing_na else "unknown"
                why = (text(RULES, r, RR.missingReason) + ".") if missing_na else text(RULES, r, RR.messageWhenMissing)
            else:
                result, why = "pass", ""
            unit = text(RULES, r, RR.unit)
            edge = track_value(ttl, t, key) + (f" {unit}" if unit and result in ("pass",) else "")
            vehicle = ", ".join(label(v) for v in train.get(key) or [])
            if result == "fail":
                why = text(RULES, r, SH.message).format(
                    edge=edge,
                    vehicle=vehicle,
                    setBy=set_by.get(key, "the train"),
                    element="this track",
                    edgeParts=edge,
                    vehicleParts=vehicle,
                )
            elif result == "pass":
                why = f"The track has {edge} and the train {vehicle}{' ' + unit if unit else ''}: it fits."
            cat = RULES.value(r, RR.category)
            derog = str(RULES.value(r, RR.derogable)).lower() == "true"
            level = {
                "pass": "A",
                "not_applicable": "A",
                "unknown": "B",
                "not_checked": "B",
                "fail": "C" if cat == RR.Operational else ("D" if derog else "E"),
            }[result]
            finding = {"rule": key, "label": text(RULES, r, RDFS.label), "result": result, "level": level, "text": why}
            if result in ("pass", "not_checked"):  # the rules have no sentence for these
                finding["site"] = True
            findings.append(finding)
        per_track[t] = {"level": max(f["level"] for f in findings), "findings": findings}
    return {
        "profile": profile_ttl,
        "shapes": pretty(shapes_nt) if compiled else "# no shape: no rule concerns this train",
        "report": report_ttl(report_g),
        "tracks": per_track,
    }


def track(id_: str, name: str, energy=None, not_electrified=False, gauge=None, gauging=None, length=None) -> tuple[str, str]:
    iri = f"urn:track:{id_}"
    lines = [f'<{iri}> a era:RunningTrack ; rdfs:label "{name}"']
    if gauge:
        lines.append(f"    era:wheelSetGauge {qname(gauge)}")
    if gauging:
        lines.append(f"    era:gaugingProfile {', '.join(qname(g) for g in gauging)}")
    if length:
        lines.append(f"    era:maxPermittedTrainLength {length}")
    cl = ""
    if energy or not_electrified:
        lines.append(f"    era:contactLineSystem <{iri}:cls>")
        if not_electrified:
            cl = (
                f"<{iri}:cls> era:contactLineSystemType cls:40 ;\n"
                "    # RINF says it with the contact line's type; the network loader adds the\n"
                "    # energy supply system it implies (rr:impliedValue)\n"
                "    era:energySupplySystem cls:40 ."
            )
        else:
            cl = f"<{iri}:cls> era:energySupplySystem {qname(energy)} ."
    ttl = " ;\n".join(lines) + " ."
    return iri, ttl + ("\n" + cl if cl else "")


# --- the route demo: five made-up tracks, two routes -----------------------------------------

SEGMENTS = [
    ("S1", "Harbour line", dict(energy=ESS.AC10, gauge=GAUGE["30"], gauging=[GAUGING["30"]], length=750), 12),
    ("S2", "Mountain line", dict(energy=ESS.AC10, gauge=GAUGE["30"], gauging=[GAUGING["20"]], length=600), 46),
    ("S3", "Valley main line", dict(energy=ESS.AC10, gauge=GAUGE["30"], gauging=[GAUGING["30"]], length=750), 58),
    ("S4", "Freight bypass", dict(energy=ESS.AC10, gauge=GAUGE["30"], length=750), 31),
    ("S5", "Terminal branch", dict(not_electrified=True, gauge=GAUGE["30"], gauging=[GAUGING["30"]], length=750), 9),
]
ROUTES = [
    {"id": "short", "name": "Shortest route", "segments": ["S1", "S2", "S5"]},
    {"id": "detour", "name": "Detour through the valley", "segments": ["S1", "S3", "S4", "S5"]},
]
ROUTE_KEYS = ["wheelSetGauge", "energySupplySystem", "gaugingProfile", "trainLength"]
CHOICES = {
    "traction": [
        ("diesel", "Diesel locomotive", "Own energy supply: runs with or without a contact line", [CLS["40"]]),
        ("ac25", f"Electric, {label(ESS.AC10)}", f"Needs a contact line at {label(ESS.AC10)}", [ESS.AC10]),
        ("ac15", f"Electric, {label(ESS.AC20)}", f"Needs a contact line at {label(ESS.AC20)}", [ESS.AC20]),
        ("bimode", f"Bi-mode, {label(ESS.AC10)} + diesel", "Electric where it can, diesel where it must", [ESS.AC10, CLS["40"]]),
    ],
    "gauging": [
        ("GA", f"{label(GAUGING['10'])} wagons", "Low loads: fit GA, GB and GC lines", [GAUGING["10"]]),
        ("GB", f"{label(GAUGING['20'])} wagons", "Fit GB and GC lines", [GAUGING["20"]]),
        ("GC", f"{label(GAUGING['30'])} wagons", "High cube containers or swap bodies: GC lines only", [GAUGING["30"]]),
    ],
    "length": [
        ("450", "450 m", "A short train", [450]),
        ("740", "740 m", "The TEN-T target length", [740]),
    ],
    "service": [
        ("freight", "Freight", "Length limits for freight apply", [RR.FreightService]),
        ("passenger", "Passenger", "Freight length limits do not apply", [RR.PassengerService]),
    ],
}


def facts(p: dict) -> str:
    """A track's values in a few words, for the map."""
    return " · ".join(
        [
            label(CLS["40"]) if p.get("not_electrified") else label(p["energy"]),
            "/".join(label(g) for g in p["gauging"]) if p.get("gauging") else "no profile in RINF",
            f"{p['length']} m",
        ]
    )


def route_demo() -> dict:
    tracks = {}
    for sid, name, props, _km in SEGMENTS:
        iri, ttl = track(sid, name, **props)
        tracks[iri] = ttl
    combos = {}
    names = list(CHOICES)
    for picks in itertools.product(*(CHOICES[n] for n in names)):
        sel = dict(zip(names, picks))
        train = {
            "wheelSetGauge": [GAUGE["30"]],
            "energySupplySystem": sel["traction"][3],
            "gaugingProfile": sel["gauging"][3],
            "trainLength": sel["length"][3],
            "service": sel["service"][3],
        }
        set_by = {"energySupplySystem": "the locomotive", "gaugingProfile": "the wagons", "wheelSetGauge": "every vehicle"}
        combos["|".join(p[0] for p in picks)] = check(train, tracks, ROUTE_KEYS, set_by)
    return {
        "segments": [
            {"id": f"urn:track:{sid}", "short": sid, "name": name, "km": km, "facts": facts(p), "turtle": tracks[f"urn:track:{sid}"]}
            for sid, name, p, km in SEGMENTS
        ],
        "routes": [{**r, "segments": [f"urn:track:{s}" for s in r["segments"]]} for r in ROUTES],
        "choices": {n: [{"id": c[0], "label": c[1], "help": c[2]} for c in CHOICES[n]] for n in names},
        "order": names,
        "combos": combos,
    }


# --- one rule at a time: trains x tracks ----------------------------------------------------

MATRICES = [
    {
        "key": "energySupplySystem",
        "title": "Power supply",
        "intro": "A diesel train runs on any line, electrified or not. An electric train needs the contact line's "
        "system, and a bi-mode train switches to diesel where there is none.",
        "set_by": "the locomotive",
        "trains": [
            ("Diesel", "diesel", [CLS["40"]]),
            (f"Electric, {label(ESS.AC10)}", "electric", [ESS.AC10]),
            (f"Electric, {label(ESS.DC30)}", "electric", [ESS.DC30]),
            (f"Electric, {label(ESS.AC10)} and {label(ESS.DC30)}", "electric", [ESS.AC10, ESS.DC30]),
            (f"Bi-mode, {label(ESS.AC10)} and diesel", "bimode", [ESS.AC10, CLS["40"]]),
        ],
        "tracks": [
            (label(CLS["40"]), dict(not_electrified=True)),
            *((label(e), dict(energy=e)) for e in (ESS.AC10, ESS.DC30, ESS.AC20)),
        ],
    },
    {
        "key": "wheelSetGauge",
        "title": "Track gauge",
        "intro": "The wheelsets must match the distance between the rails. There is no way around it on the same "
        "train: change the bogies, or move the load to another train. 1520 mm and 1524 mm are the exception: wagons built for "
        "one run on the other.",
        "set_by": "every vehicle",
        "trains": [(f"{label(GAUGE[c])} mm wagons", "wagon", [GAUGE[c]]) for c in ("30", "40", "50", "70")],
        "tracks": [
            *((f"{label(GAUGE[c])} mm", dict(gauge=GAUGE[c])) for c in ("30", "40", "50", "70")),
            ("RINF has no gauge", dict()),
        ],
    },
    {
        "key": "gaugingProfile",
        "title": "Gauging profile",
        "intro": "The gauging profile is the outline a loaded vehicle may take. A vehicle built to a small profile "
        "also fits the larger ones (G1 inside GA inside GB inside GC). A train that is too large can still run as "
        "exceptional transport.",
        "set_by": "the wagons",
        "trains": [(f"{label(GAUGING[c])} wagons", "wagon", [GAUGING[c]]) for c in ("40", "10", "20", "30")],
        "tracks": [
            *((f"{label(GAUGING[c])} line", dict(gauging=[GAUGING[c]])) for c in ("10", "20", "30")),
            ("RINF has no profile", dict()),
        ],
    },
    {
        "key": "trainLength",
        "title": "Train length",
        "intro": "Freight trains longer than the line's limit need a special permission from the infrastructure "
        "manager. That is an operational rule: the train fits the track, it is planned differently.",
        "set_by": "the train",
        "trains": [
            ("Freight, 450 m", "freight", [450], [RR.FreightService]),
            ("Freight, 740 m", "freight", [740], [RR.FreightService]),
            ("Passenger, 400 m", "passenger", [400], [RR.PassengerService]),
        ],
        "tracks": [
            ("Limit 750 m", dict(length=750)),
            ("Limit 600 m", dict(length=600)),
            ("No limit published", dict()),
        ],
    },
]


def matrices() -> list[dict]:
    out = []
    for m in MATRICES:
        tracks = {}
        cols = []
        for i, (name, props) in enumerate(m["tracks"]):
            iri, ttl = track(f"{m['key']}-{i + 1}", name, **props)
            tracks[iri] = ttl
            cols.append({"id": iri, "name": name, "turtle": ttl})
        rows = []
        for t in m["trains"]:
            name, icon, values = t[0], t[1], t[2]
            train = {m["key"]: values}
            if len(t) > 3:
                train["service"] = t[3]
            res = check(train, tracks, [m["key"]], {m["key"]: m["set_by"]})
            rows.append({"name": name, "icon": icon, **res})
        out.append({k: m[k] for k in ("key", "title", "intro")} | {"turtle": snippets()[m["key"]]} | {"tracks": cols, "trains": rows})
    return out


# --- expectations: the build fails when a result is not what the page says ------------------

EXPECT = {
    # power supply: diesel everywhere, electric only on its own system
    ("energySupplySystem", "Diesel"): "AAAA",
    ("energySupplySystem", "Electric, AC 25kV-50Hz"): "EAEE",
    ("energySupplySystem", "Electric, DC 3kV"): "EEAE",
    ("energySupplySystem", "Electric, AC 25kV-50Hz and DC 3kV"): "EAAE",
    ("energySupplySystem", "Bi-mode, AC 25kV-50Hz and diesel"): "AAAA",
    # 1520 and 1524 mm fit each other (rr:alsoFits), nothing else crosses over
    ("wheelSetGauge", "1435 mm wagons"): "AEEEB",
    ("wheelSetGauge", "1520 mm wagons"): "EAAEB",
    ("wheelSetGauge", "1524 mm wagons"): "EAAEB",
    ("wheelSetGauge", "1668 mm wagons"): "EEEAB",
    ("gaugingProfile", "G1 wagons"): "AAAB",
    ("gaugingProfile", "GA wagons"): "AAAB",
    ("gaugingProfile", "GB wagons"): "DAAB",
    ("gaugingProfile", "GC wagons"): "DDAB",
    ("trainLength", "Freight, 450 m"): "AAA",
    ("trainLength", "Freight, 740 m"): "ACA",
    ("trainLength", "Passenger, 400 m"): "AAA",
}


def verify(mats: list[dict], demo: dict) -> None:
    for m in mats:
        for row in m["trains"]:
            want = EXPECT.get((m["key"], row["name"]))
            got = "".join(row["tracks"][c["id"]]["level"] for c in m["tracks"])
            if want is None:
                raise SystemExit(f"{m['key']} / {row['name']}: no expected result in EXPECT")
            if want != got:
                raise SystemExit(f"{m['key']} / {row['name']}: expected {want}, SHACL gave {got}")
    worst = {k: max(c["tracks"][t]["level"] for t in c["tracks"]) for k, c in demo["combos"].items()}
    assert worst["diesel|GA|740|freight"] == "C", worst["diesel|GA|740|freight"]  # mountain line too short
    assert worst["ac25|GA|450|freight"] == "E"  # the terminal branch is not electrified
    assert worst["bimode|GC|450|passenger"] == "D"  # GC on the GB mountain line


# --- the pages --------------------------------------------------------------------------------

PAGES = ("index", "one-rule", "all-rules", "gauges", "how-it-works")  # in the order of the menu
SITE = "https://rules.viaferra.eu/"


def write_pages(out: Path, values: dict[str, str]) -> None:
    """explorer/pages/*.html in explorer/layout.html. A page starts with its title, its name in the
    menu, its description and its scripts, one per line, as `<!-- key: value -->`."""
    layout = (ROOT / "explorer" / "layout.html").read_text()
    pages = {}
    for name in PAGES:
        source = (ROOT / "explorer" / "pages" / f"{name}.html").read_text()
        meta = dict(re.findall(r"^<!-- (\w+): (.*) -->$", source, re.M))
        pages[name] = (meta, re.sub(r"^<!-- \w+: .* -->\n", "", source, flags=re.M))
    for name, (meta, body) in pages.items():
        path = "" if name == "index" else name
        nav = "\n".join(
            f'      <a href="/{"" if n == "index" else n}"{" aria-current=\"page\"" if n == name else ""}>{m["menu"]}</a>'
            for n, (m, _) in pages.items()
        )
        scripts = "\n".join(f'<script src="/{x}"></script>' for x in meta["scripts"].split())
        html = layout.replace("{{body}}", body.rstrip())
        for k, v in {**meta, **values, "url": SITE + path, "nav": nav, "scripts": scripts}.items():
            html = html.replace("{{" + k + "}}", v)
        if "{{" in html:
            raise SystemExit(f"{name}.html: no value for {html[html.index('{{') :][:40]}")
        (out / f"{name}.html").write_text(html)
    urls = "\n".join(f"  <url><loc>{SITE}{'' if n == 'index' else n}</loc></url>" for n in PAGES)
    (out / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{urls}\n</urlset>\n'
    )


def main(out: Path, accept: bool = False) -> None:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT / "explorer", out, ignore=shutil.ignore_patterns("pages", "layout.html"))
    mats = matrices()
    demo = route_demo()
    verify(mats, demo)
    rules = catalogue()
    verify_tables(rules, accept)
    common = {"levels": {k: {"short": v[0], "help": v[1]} for k, v in LEVELS.items()}}
    data = {
        "try": {**common, "demo": demo, "compileQuery": COMPILE.replace("KEY", "energySupplySystem")},
        "one-rule": {**common, "matrices": mats},
        "all-rules": {**common, "rules": rules},
        "gauges": {**common, **gauges.page(RULES, ERA_LABELS, label), "turtle": snippets()["gaugingProfile"]},
    }
    (out / "data").mkdir()
    for name, content in data.items():
        text_ = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        (out / "data" / f"{name}.js").write_text(f"window.RULES_DATA = {text_};\n")
    version = text(VOCAB, URIRef("http://w3id.org/rinf-routing/ns"), URIRef("http://www.w3.org/2002/07/owl#versionInfo"))
    write_pages(out, {"rules": str(len(rules)), "version": f"v{version}" if version else ""})
    term_pages.write(out)  # the Turtle and the term pages: the w3id.org targets
    print(f"explorer: {len(rules)} rules, {len(demo['combos'])} trains in the demo -> {out}")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--accept"]
    main(Path(args[0] if args else "dist"), accept="--accept" in sys.argv)
