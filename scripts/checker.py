"""Check one rule for one train on one track, for every construct docs/rules.md describes.

TripleTrail does every comparison: it compiles the rule for the train (rail:compatibilityShapes,
as its route filter does) and validates the track against the shape. The rr: constructs it does
not read are resolved here first, the way docs/rules.md says: which values the track really
states (rr:impliedValue, rr:unknownValue, rr:linked), which ones the train stands for
(rr:option, rr:alsoFits, rr:valueAlias, rr:mayMatch, rr:withoutMatches, rr:requires), which
records say nothing about the train or its speed (rr:noLimitFor, rr:unknownValue), and when the
rule does not apply or RINF says nothing. A braking distance is arithmetic (rr:brakingDistance), which
compat: cannot express, so that one rule is computed here.

rules/tests/*.yaml hold the expected results; tests/test_checker.py runs them all.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from decimal import Decimal
from functools import lru_cache

import tripletrail as tt
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.collection import Collection
from rdflib.namespace import RDF, RDFS, SH

RR = Namespace("http://w3id.org/rinf-routing/ns#")
COMPAT = Namespace("http://w3id.org/tripletrail/compat#")
ERA = Namespace("http://data.europa.eu/949/")
TRACK = URIRef("urn:track")
TRAIN = URIRef("urn:train")
CASE_PREFIXES = """PREFIX era: <http://data.europa.eu/949/>
PREFIX lclc: <http://data.europa.eu/949/concepts/load-capability-line-categories/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
"""
COMPILE = """PREFIX pgr: <http://w3id.org/tripletrail/pgr#>
PREFIX rail: <http://w3id.org/tripletrail/rail#>
INSERT { GRAPH <urn:shapes> { ?s ?p ?o } } WHERE {
  SERVICE <http://w3id.org/tripletrail/pgr> {
    [] pgr:function rail:compatibilityShapes ;
       pgr:vehicle <urn:train> ;
       pgr:rules <urn:rules> ;
       pgr:shape <urn:shape> ;
       pgr:subject ?s ; pgr:predicate ?p ; pgr:object ?o .
  }
}"""
PASS, FAIL, UNKNOWN, NOT_APPLICABLE, NOT_CHECKED = "pass", "fail", "unknown", "not_applicable", "not_checked"
RANK = {PASS: 0, UNKNOWN: 1, FAIL: 2}  # the best of alternatives (rr:anyOf), the worst of rr:allOf
GRAVITY = 9.81
TRUE = Literal(True)


@dataclass(frozen=True)
class Finding:
    """A rule's result; `text` is a sentence of rules.ttl, or the site's own when `site` is set.
    `note` is an explanation the site adds to it. `shape` is the SHACL TripleTrail checked."""

    result: str
    level: str = ""
    text: str = ""
    site: bool = False
    note: str = ""
    check: bool = False  # unknown because someone has to look, not because data is missing
    shape: str = field(default="", repr=False)
    edge: tuple = ()
    up_to: float | None = None
    outside: bool = False  # rr:outsideValue: the train fits no track
    by_design: bool = False  # rr:designLimit: below the stated maximum, not below the design's
    waived: bool = False  # rr:noCheckValue: the track declares that no check is needed
    parts: dict = field(default_factory=dict)  # the message's {edgeParts} and {vehicleParts}


def number(v) -> float | None:
    if isinstance(v, Literal) and not isinstance(v.value, bool):
        try:
            return float(v)
        except ValueError:
            return None
    return None


def term(v):
    """A train value of a case file as RDF."""
    if isinstance(v, (URIRef, Literal)):
        return v
    if isinstance(v, float):
        return Literal(Decimal(str(v)))
    return URIRef(v) if isinstance(v, str) and "://" in v else Literal(v)


class Checker:
    """`label` names a term for a sentence."""

    def __init__(self, rules: Graph, label):
        self.g = rules
        self.label = label
        self.set_by = "the train"
        self.by_key = {str(rules.value(r, RR.key)): r for r in rules.subjects(RDF.type, COMPAT.Rule)}
        self.compare = lru_cache(maxsize=None)(self._compare)

    # --- reading the rules ---------------------------------------------------------------

    def say(self, node, prop) -> str:
        texts = [o for o in self.g.objects(node, prop) if isinstance(o, Literal)]
        return str(next((t for t in texts if t.language == "en"), texts[0] if texts else ""))

    def paths(self, node) -> list[list[tuple[URIRef, bool]]]:
        """A SHACL path as its alternatives, each a list of (property, inverse)."""
        g = self.g
        if isinstance(node, URIRef):
            return [[(node, False)]]
        if (inner := g.value(node, SH.inversePath)) is not None:
            return [[(inner, True)]]
        if (alts := g.value(node, SH.alternativePath)) is not None:
            return [p for item in Collection(g, alts) for p in self.paths(item)]
        out = [[]]
        for item in Collection(g, node):
            out = [head + tail for head in out for tail in self.paths(item)]
        return out

    @staticmethod
    def walk(data: Graph, start, steps) -> list:
        nodes = [start]
        for prop, inverse in steps:
            nodes = [o for n in nodes for o in (data.subjects(prop, n) if inverse else data.objects(n, prop))]
        return list(dict.fromkeys(nodes))

    def read(self, data: Graph, start, path) -> list:
        return list(dict.fromkeys(v for steps in self.paths(path) for v in self.walk(data, start, steps)))

    # --- the track's side ----------------------------------------------------------------

    def stated(self, r, data: Graph):
        """era:notApplicable or era:notYetAvailable, stated about the rule's parameter on the node
        the rule reads it from (the contact line, or the track itself)."""
        for said in (ERA.notApplicable, ERA.notYetAvailable):
            for steps in self.paths(self.g.value(r, COMPAT.edgePath)):
                prop, inverse = steps[-1]
                if not inverse and any((n, said, prop) in data for n in self.walk(data, TRACK, steps[:-1])):
                    return said
        words = set(map(str, self.g.objects(r, RR.notApplicableValue)))  # said as a value
        there = map(str, self.read(data, TRACK, self.g.value(r, COMPAT.edgePath))) if words else ()
        return ERA.notApplicable if words & set(there) else None

    def implied(self, r, data: Graph, start, stated=None) -> list:
        """rr:impliedValue, where RINF does not state something about the parameter itself."""
        g, out = self.g, []
        last = {steps[-1][0] for steps in self.paths(g.value(r, COMPAT.edgePath))}
        for node in g.objects(r, RR.impliedValue):
            path, when = g.value(node, RR.path), g.value(node, RR.when)
            if stated is not None and (node, RR.over, stated) not in g:
                if not (when in last and any(steps[-1][0] == stated for steps in self.paths(path))):
                    continue
            if when in self.read(data, start, path):
                out.append(g.value(node, RR.value))
        return out

    def features(self, r, data: Graph) -> list | None:
        """rr:linked: the track's tunnels, or None for a rule about the track itself."""
        link = self.g.value(r, RR.linked)
        if link is None:
            return None
        wanted = self.g.value(link, RR.featureClass)
        return [f for f in self.read(data, TRACK, self.g.value(link, RR.path)) if (f, RDF.type, wanted) in data]

    def track_values(self, r, data: Graph) -> list:
        void = set(self.g.objects(r, RR.unknownValue))
        said = set(map(str, self.g.objects(r, RR.notApplicableValue)))

        def useful(values):
            return [v for v in values if v not in void and str(v) not in said and not any(number(v) == number(x) is not None for x in void)]

        features = self.features(r, data)
        if features is None:
            found = useful(self.read(data, TRACK, self.g.value(r, COMPAT.edgePath)))
            return found or self.implied(r, data, TRACK, self.stated(r, data))
        value_path = self.g.value(self.g.value(r, RR.linked), RR.valuePath)
        out = [v for f in features for v in useful(self.read(data, f, value_path)) or self.implied(r, data, f)]
        return list(dict.fromkeys(out))

    def silent(self, r, data: Graph) -> Finding:
        """The track has no value for the rule."""
        g = self.g
        if g.value(r, RR.whenMissing) == RR.NotApplicable:
            return Finding(NOT_APPLICABLE, text=self.say(r, RR.missingReason) + ".")
        stated = self.stated(r, data)
        if stated == ERA.notApplicable:
            if g.value(r, RR.whenNotApplicable) == RR.Unknown:
                return Finding(UNKNOWN, note="RINF says that this does not apply to the track. That does not settle it, so it counts as missing data.")
            return Finding(NOT_APPLICABLE, text="RINF says that this does not apply here.", site=True)
        if stated is None:
            for other in g.objects(r, RR.noneFrom):
                there = set(self.track_values(other, data))
                if there and there <= set(g.objects(other, COMPAT.noneValue)):
                    return Finding(NOT_APPLICABLE, text=self.say(r, RR.missingReason) + ".")
        return Finding(UNKNOWN)

    # --- the train's side ----------------------------------------------------------------

    def stands_for(self, r, own: list) -> list:
        """The train's values with what they also fit, their RINF names, and what a train without
        the system runs on."""
        g, steps = self.g, {}
        for prop, to in ((RR.alsoFits, RR.fits), (RR.valueAlias, RR.sameAs)):
            for node in g.objects(r, prop):
                steps.setdefault(g.value(node, RR.value), []).extend(g.objects(node, to))
        without = g.value(r, RR.withoutValue)
        if without is not None:
            steps.setdefault(without, []).extend(g.objects(r, RR.withoutMatches))
        out, todo = [], list(own)
        while todo:
            v = todo.pop(0)
            if v not in out:
                out.append(v)
                todo += sorted(steps.get(v, []))
        return out

    def accepted_here(self, r, values: list, data: Graph) -> list:
        """rr:fitsInCountry: with the track values that the track's country accepts for the train's."""
        g, there = self.g, set(self.read(data, TRACK, ERA.inCountry))
        more = [
            v
            for n in g.objects(r, RR.fitsInCountry)
            if g.value(n, RR.value) in values and there & set(g.objects(n, RR.inCountry))
            for v in g.objects(n, RR.fits)
        ]
        return values + sorted(set(more) - set(values))

    def own(self, r, train: dict) -> list:
        """The train's values for the rule: under its key, or those of its rr:valueFrom input. A term
        that says nothing (rr:unknownValue) is no value."""
        source = self.g.value(r, RR.valueFrom)
        void = {v for v in self.g.objects(r, RR.unknownValue) if isinstance(v, URIRef)} - set(self.g.objects(r, COMPAT.noneValue))
        return [v for v in train.get(str(self.g.value(source if source is not None else r, RR.key)), []) if v not in void]

    def options(self, r, own: list) -> list:
        source = self.g.value(r, RR.valueFrom)
        of = r if source is None else source
        by_choice = {self.g.value(o, RR.choice): o for o in self.g.objects(of, RR.option)}
        return [by_choice[v] for v in own] if by_choice else []

    def shown(self, r, own: list) -> str:
        names = [self.say(o, RDFS.label) for o in self.options(r, own)]
        if not names:
            without = self.g.value(r, RR.withoutValue)
            said = {without: RR.withoutLabel, self.g.value(r, RR.outsideValue): RR.outsideLabel}
            names = [self.say(r, said[v]) if v in said else self.label(v) for v in own]
        return ", ".join(names)

    # --- TripleTrail ---------------------------------------------------------------------

    def chain(self, start: URIRef, path, values, prefix: str) -> str:
        """`values` written at a path from `start`, as N-Triples."""
        steps, lines, node = self.paths(path)[0], [], start
        for i, (prop, inverse) in enumerate(steps[:-1]):
            step = URIRef(f"urn:{prefix}{i}")
            s, o = (step, node) if inverse else (node, step)
            lines.append(f"{s.n3()} {prop.n3()} {o.n3()} .")
            node = step
        return "\n".join(lines + [f"{node.n3()} {steps[-1][0].n3()} {v.n3()} ." for v in values])

    def _compare(self, r, track_nt: str, train_nt: str) -> tuple[bool, str]:
        """Whether the track conforms to the rule compiled for the train, and the shape."""
        rule = self.g.cbd(r).serialize(format="nt")
        ranks = "".join(
            f"{s.n3()} {rank.n3()} {o.n3()} .\n"
            for node in self.g.objects(r, COMPAT.field)
            for rank in self.g.objects(node, COMPAT["rank"])
            for s, o in self.g.subject_objects(rank)
        )
        e = tt.Engine()
        nt = "application/n-triples"
        e.load(f"{TRAIN.n3()} {RDF.type.n3()} {ERA.VehicleType.n3()} .\n{train_nt}", nt)
        e.load(track_nt, nt, to_graph=tt.NamedNode("urn:tracks"))
        e.load(rule + ranks, nt, to_graph=tt.NamedNode("urn:rules"))
        e.update(COMPILE)
        shape = e.dump(format=tt.RdfFormat.N_TRIPLES, from_graph=tt.NamedNode("urn:shapes")).decode()
        if not shape.strip():
            raise ValueError(f"TripleTrail compiled no shape for {r}")
        e.update(f"INSERT DATA {{ GRAPH <urn:shapes> {{ <urn:shape> {SH.targetNode.n3()} {TRACK.n3()} }} }}")
        report = e.validate(tt.NamedNode("urn:shapes"), data_graph=tt.NamedNode("urn:tracks"))
        return report.conforms, shape

    def fits(self, r, edge: list, train: list) -> tuple[bool, str]:
        g = self.g
        track_nt = self.chain(TRACK, g.value(r, COMPAT.edgePath), edge, "track")
        return self.compare(r, track_nt, self.chain(TRAIN, g.value(r, COMPAT.vehiclePath), train, "train"))

    # --- one rule ------------------------------------------------------------------------

    def options_check(self, r, edge: list, own: list) -> Finding:
        """rr:option: every choice of the train's vehicles must suit the track."""
        g, picked = self.g, self.options(r, own)
        every = {v for o in g.objects(r, RR.option) for p in (RR.matches, RR.maybe) for v in g.objects(o, p)}

        def allowed(*props) -> list:
            sets = [every if g.value(o, RR.anyTrack) == TRUE else {v for p in props for v in g.objects(o, p)} for o in picked]
            return sorted(set.intersection(*sets))

        sure, maybe = allowed(RR.matches), allowed(RR.matches, RR.maybe)
        ok, shape = self.fits(r, edge, sure) if sure else (False, "")
        if ok:
            return Finding(PASS, shape=shape)
        if maybe != sure:
            ok, shape = self.fits(r, edge, maybe)
            if ok:
                return Finding(UNKNOWN, check=True, shape=shape)
        return Finding(FAIL, shape=shape)

    def record_values(self, r, data: Graph, records: list) -> list:
        fields = [n for n in self.g.objects(r, COMPAT.field) if self.g.value(n, RR.key) is None]
        return list(dict.fromkeys(v for x in records for n in fields for v in self.read(data, x, self.g.value(n, COMPAT.edgePath))))

    def parts(self, r, data: Graph, records: list, train: dict, own: list) -> dict[str, str]:
        """{edgeParts} and {vehicleParts} of a message: what each record allows, and what the train has."""
        g = self.g
        nodes = sorted([*g.objects(r, COMPAT.field), *g.objects(r, COMPAT.selectBy)], key=lambda n: number(g.value(n, SH.order)) or 0)

        def one(x) -> str:
            out = []
            for n in nodes:
                void = set(map(number, g.objects(n, RR.unknownValue)))
                vals = [v for v in self.read(data, x, g.value(n, COMPAT.edgePath)) if number(v) not in void]
                if vals and (n, RR.edgePart, None) in g:
                    out.append(self.say(n, RR.edgePart).format(edge=self.values(vals)))
            return ", ".join(out)

        said = []
        for n in nodes:
            key = g.value(n, RR.key)
            vals = own if key is None else train.get(str(key), [])
            if vals and (n, RR.vehiclePart, None) in g:
                said.append(self.say(n, RR.vehiclePart).format(vehicle=self.values(vals)))
        return {"edgeParts": "; or ".join(sorted({one(x) for x in records} - {""})), "vehicleParts": ", ".join(said)}

    def records_check(self, r, data: Graph, train: dict, own: list) -> Finding:
        """compat:field: one of the track's records (load capabilities, raised pantographs) at the
        train's speed allows the train. The speed is capped at the track's (rr:capPath)."""
        g = self.g
        records = self.read(data, TRACK, g.value(r, COMPAT.edgePath))
        records = [x for x in records if self.record_values(r, data, [x])]
        if not records:
            return self.silent(r, data)
        for node in g.objects(r, COMPAT.field):  # limits for more than the train has say nothing about it
            alone = number(g.value(node, RR.noLimitFor))
            if alone is not None and {number(v) for v in own} == {alone}:
                counts = {x: [n for n in map(number, self.read(data, x, g.value(node, COMPAT.edgePath))) if n is not None] for x in records}
                left = [x for x in records if not counts[x] or min(counts[x]) <= alone]
                if not left:
                    return Finding(PASS, edge=tuple(self.record_values(r, data, records)))
                data = without(data, set(records) - set(left))
                records = left
        lines, select = [], next(g.objects(r, COMPAT.selectBy), None)
        for i, node in enumerate(g.objects(r, COMPAT.field)):
            key = g.value(node, RR.key)
            values = own if key is None else train.get(str(key), [])
            if (factor := g.value(node, COMPAT.factor)) is not None:
                values = [Literal(Decimal(str(v)) / Decimal(str(factor))) for v in values]
            if values:
                lines.append(self.chain(TRAIN, g.value(node, COMPAT.vehiclePath), values, f"field{i}x"))
        speed = min(filter(None, map(number, train.get(str(g.value(select, RR.key)), []))), default=None)
        speed_path = g.value(select, COMPAT.edgePath)
        cap = g.value(select, RR.capPath)
        if speed is not None and cap is not None:
            speed = min([speed, *filter(None, map(number, self.read(data, TRACK, cap)))])

        void = set(map(number, g.objects(select, RR.unknownValue)))  # a speed of 0: none given

        def judge(which: list, at_speed: bool) -> tuple[bool, str]:
            track = Graph()
            for s, p, o in data:
                if not (o in records and o not in which) and not (p == speed_path and number(o) in void):
                    track.add((s, p, o))
            at = [self.chain(TRAIN, g.value(select, COMPAT.vehiclePath), [Literal(int(speed))], "speed")] if at_speed else []
            return self.compare(r, track.serialize(format="nt"), "\n".join(lines + at))

        def speeds(x) -> list:
            return [n for n in map(number, self.read(data, x, speed_path)) if n is not None and n not in void]

        silent = [x for x in records if not speeds(x) and self.read(data, x, speed_path)] if speed is not None else []
        unstated = self.say(select, RR.messageWhenMissing) if silent else ""
        doubtful = silent if len(silent) < len(records) else []
        records_known = [x for x in records if x not in doubtful]
        ok, shape = judge(records_known, speed is not None)
        here = [x for x in records_known if speed is None or not speeds(x) or max(speeds(x)) >= speed]
        edge = tuple(self.record_values(r, data, here or records))
        if ok:
            return Finding(PASS, shape=shape, edge=edge, note="" if doubtful else unstated)
        if doubtful and (found := judge(doubtful, False))[0]:
            return Finding(UNKNOWN, shape=found[1], edge=tuple(self.record_values(r, data, doubtful)), text=unstated)
        slower = [max(speeds(x)) for x in records if x not in here and judge([x], False)[0]]
        said = self.parts(r, data, here or records, train, own)
        if not here and slower:  # RINF allows the train up to a lower speed: run slower
            for node in g.objects(select, RR.whenSlower):  # or unknown, for the trains of one service
                if g.value(node, RR.forService) in train.get("service", []):
                    text = self.say(node, RR.messageWhenSlower)
                    best = [x for x in records if x not in here and max(speeds(x)) == max(slower) and judge([x], False)[0]]
                    named = tuple(self.record_values(r, data, best))
                    text = text.format(edge=self.values(named), upTo=f"{max(slower):g}", speed=f"{speed:g}")
                    return Finding(UNKNOWN, shape=shape, edge=named, text=text, up_to=max(slower))
            return Finding(FAIL, shape=shape, edge=edge, up_to=max(slower), parts=said)
        return Finding(FAIL, shape=shape, edge=edge, note="" if doubtful else unstated, parts=said)

    def braking(self, r, data: Graph, train: dict, own: list) -> Finding:
        """rr:brakingDistance (docs/rules.md, "Braking distance"): arithmetic, so no shape."""
        g, node = self.g, self.g.value(r, RR.brakingDistance)

        def entered(prop) -> list:
            return [n for n in map(number, train.get(str(g.value(g.value(node, prop), RR.key)), [])) if n]

        limits = [n for n in map(number, self.read(data, TRACK, g.value(r, COMPAT.edgePath))) if n is not None]
        given, given_from = entered(RR.stoppingDistanceFrom), entered(RR.stoppingSpeedFrom)
        what = "The operator's own stopping distance"
        if not given:
            given, given_from, what = entered(RR.declaredFrom), entered(RR.speedFrom), "The declared stopping distance"
        declared = (max(given), min(given_from)) if given and given_from else None
        decelerations = [n for n in map(number, own) if n]
        if declared is None and not decelerations:
            return Finding(NOT_CHECKED)
        line = [n for n in map(number, self.read(data, TRACK, g.value(node, RR.speedPath))) if n]
        candidates = ([max(line)] if line else []) + entered(RR.speedFrom)
        if not limits or not candidates:
            return Finding(UNKNOWN, edge=tuple(self.track_values(r, data)))
        limit, speed = min(limits), min(candidates)
        edge = (Literal(int(limit)),)
        response = max(entered(RR.responseFrom), default=float(g.value(node, RR.responseDefault)))
        slope = max(map(steepest, self.read(data, TRACK, g.value(node, RR.gradientPath))), default=0.0)
        v = speed / 3.6

        def distance(deceleration: float) -> float:
            left = deceleration - GRAVITY * slope / 1000
            return v * response + v * v / (2 * left) if left > 0 else math.inf

        on_slope = f" on a {slope:g} mm/m gradient" if slope else ""
        if declared is None:
            need = distance(min(decelerations))
            says = f"{need:.0f} m" if need < math.inf else "more than any distance"
            note = f"From {speed:g} km/h{on_slope} the train needs an estimated {says}, {response:g} s of brake response included."
            return Finding(PASS if need <= limit else FAIL, edge=edge, note=note)
        length, top = declared
        said = f"{what} is {length:g} m from {top:g} km/h."
        if speed > top:
            return Finding(UNKNOWN, check=True, edge=edge, note=f"{said} The train runs up to {speed:g} km/h here, so it proves nothing.")
        if slope:
            fast = top / 3.6
            need = distance(fast * fast / (2 * (length - fast * response)))
            note = f"{said} From {speed:g} km/h{on_slope} that makes an estimated {need:.0f} m."
            return Finding(PASS if need <= limit else UNKNOWN, check=need > limit, edge=edge, note=note)
        if length <= limit or speed == top:
            return Finding(PASS if length <= limit else FAIL, edge=edge, note=said)
        return Finding(UNKNOWN, check=True, edge=edge, note=f"{said} The train runs at most {speed:g} km/h here, so it may still stop in time.")

    def traffic(self, r, data: Graph, own: list) -> Finding:
        """rr:trafficCodes (docs/rules.md, "Freight on high-speed lines"): no shape, since SHACL as
        compat: writes it cannot say "this code and none of those"."""
        g, node = self.g, self.g.value(r, RR.trafficCodes)
        if set(own) != {g.value(node, RR.closedTo)}:
            return Finding(NOT_APPLICABLE, text=self.say(r, RR.notApplicableReason) + ".")
        codes = self.track_values(r, data)
        if not codes:
            speeds = [n for n in map(number, self.read(data, TRACK, g.value(node, RR.speedPath))) if n is not None]
            if max(speeds, default=0) >= number(g.value(node, RR.unknownFrom)):
                return Finding(UNKNOWN)
            return Finding(NOT_APPLICABLE, text=self.say(r, RR.missingReason) + ".")
        closed = set(codes) & set(g.objects(node, RR.closedBy)) and not set(codes) & set(g.objects(node, RR.openedBy))
        edge = tuple(sorted(codes))
        for doubt in g.objects(node, RR.doubtedBy):
            if closed and set(self.read(data, TRACK, g.value(doubt, RR.path))) & set(g.objects(doubt, RR.value)):
                text = self.say(r, RR.messageWhenMaybe).format(edge=self.values(edge), vehicle="", setBy="", element="this track")
                return Finding(UNKNOWN, text=text, check=True, edge=edge)
        return Finding(FAIL if closed else PASS, edge=edge)

    def above(self, node, own: list, train: dict) -> bool:
        """rr:upTo: the train's value is above the limit of its own value for the other rule."""
        g, prop = self.g, self.g.value(node, RR.upTo)
        others = train.get(str(g.value(g.value(node, RR.rule), RR.key)), [])
        limits = [float(x) for v in others for x in g.objects(v, prop)] if prop is not None else []
        return bool(limits and own) and max(map(float, own)) > max(limits)

    def judged(self, f: Finding) -> bool:
        """The rule compared the train with the track; a passenger train above the speed RINF gives
        is unknown and still compared (rr:whenSlower)."""
        return f.result in (PASS, FAIL) or f.up_to is not None

    def judge(self, key: str, data: Graph, train: dict) -> Finding:
        """The rule on its own, before the alternatives of its group."""
        g, r = self.g, self.by_key[key]
        own = self.own(r, train)
        if (r, RR.trafficCodes, None) in g:
            return self.traffic(r, data, own)
        for node in g.objects(r, RR.notApplicableWhen):
            other = g.value(node, RR.rule)
            if other is not None:  # the line category is checked instead of the axle load
                excluded = not self.above(node, own, train) and self.judged(self.judge(str(g.value(other, RR.key)), data, train))
            else:
                excluded = g.value(node, RR.value) in train.get(str(g.value(node, RR.key)), [])
            if excluded:
                return Finding(NOT_APPLICABLE, text=self.say(r, RR.notApplicableReason) + ".")
        if g.value(r, RR.brakingDistance) is not None:
            return self.braking(r, data, train, own)
        if not own:
            return Finding(NOT_CHECKED)
        if (r, COMPAT.field, None) in g:
            return self.records_check(r, data, train, own)
        if set(own) & set(g.objects(r, COMPAT.noneValue)):
            return Finding(NOT_APPLICABLE, text=(self.say(r, RR.noneReason) or "The train does without this system") + ".")
        edge = self.track_values(r, data)
        if g.value(r, RR.outsideValue) in own:  # it fits no track, also without a value
            return Finding(FAIL, edge=tuple(edge), outside=True)
        if self.features(r, data) == []:
            return Finding(PASS, text="The track has no tunnel, so nothing is asked of the train.", site=True)
        if g.value(r, RR.requires) == TRUE:
            if own == [TRUE]:
                return Finding(PASS, edge=tuple(edge), text="The train has it, so it fits whether the track asks for it or not.", site=True)
            own = [Literal(False)]
        picked = self.options(r, own)
        if picked and all(g.value(o, RR.anyTrack) == TRUE for o in picked):
            return Finding(PASS, edge=tuple(edge), text=f"{self.shown(r, own)}: this suits every track.", site=True)
        if not edge:
            return self.silent(r, data)
        free = set(g.objects(r, RR.noCheckValue))
        if set(edge) <= free:  # RSC-EU-0 only
            return Finding(NOT_APPLICABLE, edge=tuple(edge), text=self.say(r, RR.noCheckReason) + ".", waived=True)
        edge = [v for v in edge if v not in free]
        if self.asks_nothing(r, edge):
            return Finding(NOT_APPLICABLE, edge=tuple(edge), text=self.say(r, RR.trackNoneReason) + ".")
        if picked:
            return replace(self.options_check(r, edge, own), edge=tuple(edge))
        if (r, RR.checkOnly, TRUE) in g:  # RINF gives free text: only whether there is any
            return Finding(PASS, edge=tuple(edge))
        ok, shape = self.fits(r, edge, self.accepted_here(r, self.stands_for(r, own), data))
        if not ok:
            family = [v for n in g.objects(r, RR.mayMatch) if g.value(n, RR.value) in own for v in g.objects(n, RR.maybe)]
            if family and (found := self.fits(r, edge, sorted(set(family))))[0]:
                text = self.say(r, RR.messageWhenMaybe)
                text = text.format(edge=self.values(edge), vehicle=self.shown(r, own), setBy=self.set_by, element="this track")
                return Finding(UNKNOWN, text=text, check=True, shape=found[1], edge=tuple(edge))
            unnamed = set(g.objects(r, RR.unnamedValue))
            if unnamed & set(self.read(data, TRACK, g.value(r, COMPAT.edgePath))):  # it may be the train's
                text = self.say(r, RR.messageWhenUnnamed)
                text = text.format(edge=self.values(edge), vehicle=self.shown(r, own), setBy=self.set_by, element="this track")
                return Finding(UNKNOWN, text=text, check=True, shape=shape, edge=tuple(edge))
        by_design = not ok and self.reaches_design(r, own, data)
        return Finding(PASS if ok else FAIL, shape=shape, edge=tuple(edge), by_design=by_design)

    def reaches_design(self, r, own: list, data: Graph) -> bool:
        """rr:designLimit: the train's value is at least what the line is designed for."""
        g = self.g
        for node in sorted(g.objects(r, RR.designLimit), key=lambda n: number(g.value(n, SH.order))):
            path, least = g.value(node, RR.path), number(g.value(node, RR["from"]))
            there = [] if path is None else self.read(data, TRACK, path)
            if path is None or set(there) & set(g.objects(node, RR.when)) or (
                least is not None and any(n >= least for n in map(number, there) if n is not None)
            ):
                return min(map(number, own)) >= number(g.value(node, RR.value))
        return False

    def asks_nothing(self, r, edge: list) -> bool:
        """rr:trackNoneReason: the track states only that the system is absent."""
        g = self.g
        return g.value(r, RR.trackNoneReason) is not None and bool(edge) and set(edge) <= set(g.objects(r, COMPAT.noneValue))

    def group_asks_nothing(self, group, data: Graph) -> bool:
        """The track says it has no class B system, and its ETCS levels are ones a train without
        ETCS runs on: it asks for no train protection at all. In a group without such a rule
        (radio), the track states nothing for the other rules that needs a check."""
        g, rules = self.g, sorted(self.g.subjects(RR.anyOf, group))
        if not any(self.asks_nothing(r, self.track_values(r, data)) for r in rules):
            return False
        without = [r for r in rules if g.value(r, RR.withoutValue) is not None]
        for r in without:
            there = set(self.track_values(r, data))
            if not there or not there <= {g.value(r, RR.withoutValue), *g.objects(r, RR.withoutMatches)}:
                return False
        return bool(without) or all(
            self.asks_nothing(r, there) or set(there) <= set(g.objects(r, RR.noCheckValue))
            for r in rules
            for there in [self.track_values(r, data)]
        )

    def asks_check(self, r, data: Graph, own: list) -> list:
        """rr:checkPath: what the infrastructure manager wants looked at, even when the train fits."""
        g = self.g
        picked = self.options(r, own)
        if picked and all(g.value(o, RR.noCheck) == TRUE for o in picked):
            return []
        ignore = set(g.objects(r, RR.checkIgnore))
        found = [v for p in g.objects(r, RR.checkPath) for v in self.read(data, TRACK, p) if v not in ignore]
        for node in g.objects(r, RR.checkWhere):
            found = [v for v in found if g.value(node, RR.value) in self.read(data, v, g.value(node, RR.path))]
        return found

    def left_to_group(self, r, data: Graph) -> list:
        """rr:leavesToGroup: the track's values on which the rule leaves the check to the group's other
        rules (ETCS level NTC and 0)."""
        leaves = {v for n in self.g.objects(r, RR.leavesToGroup) for v in self.g.objects(n, RR.value)}
        return [v for v in self.track_values(r, data) if v in leaves] if leaves else []

    def rests_on_group(self, r, data: Graph, train: dict) -> bool:
        """The train matches the track on those values only."""
        g, own = self.g, set(self.own(r, train))
        if g.value(r, RR.withoutValue) in own:
            own |= set(g.objects(r, RR.withoutMatches))
        match = own & set(self.track_values(r, data))
        return bool(match) and match <= set(self.left_to_group(r, data))

    def names_a_system(self, r, data: Graph) -> bool:
        """The track has a value for the rule that is not its "None"."""
        return bool(set(self.track_values(r, data)) - set(self.g.objects(r, COMPAT.noneValue)))

    def asked_when_empty(self, r, data: Graph, train: dict) -> bool:
        """rr:messageWhenEmpty: the train says what it has for the group's other rules and nothing for
        this one, on a track that has only this system."""
        g = self.g
        if g.value(r, RR.messageWhenEmpty) is None or self.own(r, train):
            return False
        alternative = g.value(r, RR.allOf) or r
        others = [o for o in g.subjects(RR.anyOf, g.value(r, RR.anyOf)) if (g.value(o, RR.allOf) or o) != alternative]
        needs = set(self.track_values(r, data)) - {g.value(r, RR.withoutValue), *g.objects(r, RR.withoutMatches)}
        return bool(needs) and any(self.own(o, train) for o in others) and not any(self.names_a_system(o, data) for o in others)

    def alternatives(self, key: str, data: Graph, train: dict) -> Finding:
        """rr:anyOf: the best of the systems the train carries counts; rules with the same rr:allOf
        make one system, which counts as the worst of them. "No ETCS installed" carries nothing: it
        holds only where another system does."""
        g, r = self.g, self.by_key[key]
        own = self.checked(key, data, train)
        group = g.value(r, RR.anyOf)
        if group is not None and own.result == NOT_CHECKED and self.asked_when_empty(r, data, train):
            edge = tuple(self.track_values(r, data))
            return replace(own, result=UNKNOWN, edge=edge, text=self.say(r, RR.messageWhenEmpty), site=False)
        if group is None or own.result not in RANK:
            return own
        if own.result != PASS and self.group_asks_nothing(group, data):
            why = next(self.say(o, RR.groupNoneReason) for o in sorted(g.subjects(RR.anyOf, group)) if (o, RR.groupNoneReason, None) in g)
            return replace(own, result=PASS, note=f"That is fine, because {why}.")
        systems, without, resting = {}, set(), set()
        for other in sorted(g.subjects(RR.anyOf, group)):
            k = str(g.value(other, RR.key))
            name = str(g.value(other, RR.allOf) or k)
            if self.rests_on_group(other, data, train):
                resting.add(name)  # level NTC or 0: the class B rule decides
            if g.value(other, RR.withoutValue) in train.get(k, []):
                without.add(name)
            found = self.checked(k, data, train)
            if found.waived:  # RSC-EU-0: the train has GSM-R and the track asks for no check of it
                found = replace(found, result=PASS)
            if found.result in RANK:
                systems.setdefault(name, []).append((found.result, other))
        worst = {n: max(m, key=lambda x: RANK[x[0]]) for n, m in systems.items() if n not in without | resting}
        if own.result == UNKNOWN and not own.edge:
            for other in sorted(g.subjects(RR.leavesToGroup, None)):
                if other != r and g.value(other, RR.anyOf) == group and g.value(other, RR.allOf) != g.value(r, RR.allOf) and (
                    left := self.left_to_group(other, data)
                ):
                    text = self.say(g.value(other, RR.leavesToGroup), RR.messageWhenMissing)
                    own = replace(own, text=text.format(edge=self.values(left)))
        if not worst:
            return own
        result, other = min(worst.values(), key=lambda x: RANK[x[0]])
        carries_none = str(g.value(r, RR.allOf) or key) in without
        if RANK[result] >= RANK[own.result] or (carries_none and result != PASS):
            return own
        name = self.say(other, RDFS.label)
        note = f"That is fine, because the train fits on another system it has. See the rule {name}." if result == PASS else (
            f"The train may still fit on another system it has, but RINF says nothing about that here. See the rule {name}.")
        return replace(own, result=result, note=note)

    # --- sentences and levels ------------------------------------------------------------

    def values(self, terms) -> str:
        return ", ".join({"true": "yes", "false": "no"}.get(str(v), "") or self.label(v) for v in terms)

    def checked(self, key: str, data: Graph, train: dict) -> Finding:
        g, r = self.g, self.by_key[key]
        own = self.own(r, train)
        f = self.judge(key, data, train)
        absent = g.value(r, RR.withoutValue)
        named = [v for v in f.edge if absent is None or v != absent]
        edge, vehicle = self.values(named), self.shown(r, own)
        if len(named) < len(f.edge):  # ETCS level N, which ERA's list gives no name
            edge = ", ".join(filter(None, [self.say(r, RR.withoutTrackLabel), edge]))
        unit = " " + self.say(r, RR.unit) if (r, RR.unit, None) in g else ""
        if f.result == PASS and (looks := self.asks_check(r, data, own)):
            f = replace(f, result=UNKNOWN, check=True, site=False, text=self.say(r, RR.checkMessage).replace("{check}", self.values(looks)))
        elif f.text:
            pass
        elif f.result == NOT_CHECKED:
            f = replace(f, text="The train has no value for this rule, so it is not checked.", site=True)
        elif f.result == UNKNOWN and f.check:
            text = "The train's stopping distance does not settle it." if f.note else (
                f"The track says: {edge}. That may or may not suit the train ({vehicle}): ask the infrastructure manager.")
            f = replace(f, text=text, site=True)
        elif f.result == UNKNOWN:
            f = replace(f, text=self.say(r, RR.messageWhenMissing))
        elif f.result == PASS and g.value(r, RR.withoutValue) in own:
            f = replace(f, text=f"{vehicle}, and the track does not ask for it.", site=True)
        elif f.result == PASS and g.value(r, RR.requires) == TRUE:
            f = replace(f, text="The track does not ask for it.", site=True)
        elif f.result == PASS and g.value(r, RR.brakingDistance) is not None:
            f = replace(f, text=f"The track allows a braking distance of {edge} m and the train stops within it.", site=True)
        elif f.result == PASS:
            if all(isinstance(v.value, bool) for v in f.edge if isinstance(v, Literal)) and isinstance(f.edge[0], Literal):
                text = f"{vehicle}: this suits the track."
            else:
                on_track = unit if all(number(v) is not None for v in f.edge) else ""
                text = f"On the track: {edge}{on_track}. On the train: {vehicle}{unit}. That fits."
            f = replace(f, text=text, site=True)
        elif f.result == FAIL:
            say = RR.messageWhenOutside if f.outside else RR.messageWhenDesignLimit if f.by_design else SH.message
            edge = edge or "no value"
            text = self.say(r, say).format(edge=edge, vehicle=vehicle, setBy=self.set_by, element="this track", **f.parts)
            f = replace(f, text=text)
        if f.up_to is not None:
            f = replace(f, note=f"It fits at up to {f.up_to:g} km/h.")
        estimate = g.value(r, RR.estimateWithout)
        if estimate is not None and f.result in (PASS, FAIL) and not train.get(str(g.value(estimate, RR.key))):
            f = replace(f, note=f"{f.note} {self.say(r, RR.estimateNote)}".strip())
        return f

    def level(self, r, f: Finding, train: dict) -> str:
        """The outcome level of a finding: A to E (docs/rules.md)."""
        g = self.g
        if f.result != FAIL:
            return "B" if f.result in (UNKNOWN, NOT_CHECKED) else "A"
        switch = g.value(r, RR.technicalUnless)
        if switch is not None and train.get(str(g.value(switch, RR.key))) == [Literal(False)]:
            return "E"
        if f.up_to is not None or f.by_design or g.value(r, RR.category) == RR.Operational:
            return "C"
        return "D" if g.value(r, RR.derogable) == TRUE else "E"

    def check(self, key: str, track: str, train: dict, set_by: str = "the train", incomplete: bool = False) -> Finding:
        """`track`: Turtle about <urn:track>; `train`: values by rule or input key, as in the case files.
        `incomplete`: another vehicle of the train has no value for the rule, so it can only fail."""
        data = Graph().parse(data=CASE_PREFIXES + track, format="turtle")
        values = {k: [term(x) for x in (v if isinstance(v, list) else [v])] for k, v in train.items() if v is not None}
        self.set_by = set_by
        f = self.alternatives(key, data, values)
        if incomplete and f.result != FAIL:
            f = Finding(NOT_CHECKED, text="A vehicle of the train has no value for this rule, so it is not checked.")
        return replace(f, level=self.level(self.by_key[key], f, values))


def without(data: Graph, nodes: set) -> Graph:
    """The data without the links to these nodes."""
    left = Graph()
    for s, p, o in data:
        if o not in nodes:
            left.add((s, p, o))
    return left


def steepest(profile) -> float:
    """The steepest gradient of a RINF gradient profile, "+3.0(+10.2) -20.0(+12.3)", in mm/m."""
    slopes = str(profile).replace("(", " (").split()
    return max((abs(float(s)) for s in slopes if not s.startswith("(")), default=0.0)
