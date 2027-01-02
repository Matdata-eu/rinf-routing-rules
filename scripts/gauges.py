"""The explorer's "Compare gauges" page: the outlines in gauge_outlines.yaml, next to what
rule:gaugingProfile says.

An outline compares from 400 mm above the rail, as the rule does: the lower parts have profiles of
their own. In a curve a gauge lets a vehicle stick out further, by a formula that differs per gauge
(`widening`), so an outline that is inside another on straight track can come out of it in a curve.
Between its breakpoints everything is a straight line over the height, so comparing at the breakpoints is exact.
"""

from __future__ import annotations

from pathlib import Path

import yaml
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import SKOS

RR = Namespace("http://w3id.org/rinf-routing/ns#")
GAUGINGS = "http://data.europa.eu/949/concepts/gaugings/"
RULE = URIRef("http://w3id.org/rinf-routing/rules#gaugingProfile")
DATA = Path(__file__).with_name("gauge_outlines.yaml")

STRAIGHT = 0  # the "radius" of straight track
# The formulas are linear in 1/R between these radii, so the worst curve is one of them.
RADII = (STRAIGHT, 2500, 1000, 500, 250, 200, 150)
SIDES = ("inside", "outside")


def widening(gauge: dict, h: float, radius: int) -> tuple[float, float]:
    """How much further, in mm, a vehicle may stick out at height h: (inside, outside) of the curve.
    Without the part for a wider track, which every gauge has alike."""
    formula = gauge["curves"][0] if "curves" in gauge else None
    if radius == STRAIGHT or formula is None:
        return 0, 0
    r = radius
    g1 = (3750 / r, 3750 / r) if r >= 250 else (50000 / r - 185, 60000 / r - 225)
    if formula == "g1":
        if "k" not in gauge:
            return g1
        low, high = gauge["k"]
        k = min(max((h - low) / (high - low), 0), 1)
        extra = (16250 / r, 16250 / r) if r >= 250 else (65, 105 - 10000 / r)
        return g1[0] + k * extra[0], g1[1] + k * extra[1]
    if formula == "fr33":
        # 37.5/R includes the 15 mm for a wider track; a straight line between 3250 and 3500 mm
        top = max(37500 / r - 15, 0)
        k = min(max((h - 3250) / 250, 0), 1)
        return g1[0] + k * (top - g1[0]), g1[1] + k * (top - g1[1])
    if formula == "metre":
        return (1500 / r, 1500 / r) if r >= 100 else (20000 / r - 185, 24000 / r - 225)
    if formula == "se":
        return 40500 / r, 31500 / r
    if formula == "fin1":
        return 36000 / r, 36000 / r
    raise ValueError(f"no formula {formula}")


def has_radius(gauge: dict, radius: int) -> bool:
    return radius == STRAIGHT or ("curves" in gauge and radius >= gauge.get("min_radius", 0))


def half_width(gauge: dict, h: float) -> tuple[float, float]:
    """The half width on straight track just below and just above height h (they differ at a step)."""
    points = gauge["points"]
    below = above = None
    for (h0, w0), (h1, w1) in zip(points, points[1:]):
        if h0 == h1:
            continue
        w = w0 + (w1 - w0) * (h - h0) / (h1 - h0)
        if h0 < h <= h1:
            below = w
        if h0 <= h < h1:
            above = w
    return (above if below is None else below), (below if above is None else above)


def breakpoints(*gauges: dict) -> list[float]:
    heights = {p[0] for g in gauges for p in g["points"]}
    heights |= {h for g in gauges for h in g.get("k", ())}
    heights |= {3500 for g in gauges if g.get("curves", [None])[0] == "fr33"}
    return sorted(heights)


def compare(vehicle: dict, track: dict, radius: int) -> dict:
    """The least room in mm between the vehicle's outline and the track's (negative: it sticks out),
    at which height and on which side, and the room above its roof."""
    top = min(vehicle["points"][-1][0], track["points"][-1][0])
    best = None
    for h in (x for x in breakpoints(vehicle, track) if x <= top):
        v, t = half_width(vehicle, h), half_width(track, h)
        dv, dt = widening(vehicle, h, radius), widening(track, h, radius)
        for part in (0, 1):
            for side in (0, 1):
                room = t[part] + dt[side] - v[part] - dv[side]
                if best is None or room < best[0] - 1e-6:
                    best = (room, h, side)
    return {
        "room": round(best[0], 1),
        "at": best[1],
        "side": SIDES[best[2]] if radius else "",
        "roof": track["points"][-1][0] - vehicle["points"][-1][0],
    }


def fits(result: dict) -> bool:
    return result["room"] > -0.5 and result["roof"] >= 0


def outline(gauge: dict, radius: int) -> list[list[float]]:
    """[height, half width inside, half width outside] per breakpoint, from the bottom up."""
    rows = []
    bottom, top = gauge["points"][0][0], gauge["points"][-1][0]
    for h in (x for x in breakpoints(gauge) if bottom <= x <= top):
        add = widening(gauge, h, radius)
        for w in dict.fromkeys(half_width(gauge, h)):
            rows.append([h, round(w + add[0], 1), round(w + add[1], 1)])
    return rows


def rule_fits(rules: Graph) -> dict[str, set[str]]:
    """Per gauge, every other gauge that rule:gaugingProfile lets it run on, over all steps."""
    steps: dict[str, set[str]] = {}
    for node in rules.objects(RULE, RR.alsoFits):
        value = str(rules.value(node, RR.value)).removeprefix(GAUGINGS)
        steps.setdefault(value, set()).update(str(x).removeprefix(GAUGINGS) for x in rules.objects(node, RR.fits))
    closed = {}
    for start in steps:
        seen, todo = set(), [start]
        while todo:
            for x in steps.get(todo.pop(), ()):
                if x not in seen:
                    seen.add(x)
                    todo.append(x)
        closed[start] = seen - {start}
    return closed


def load() -> dict:
    return yaml.safe_load(DATA.read_text())


def missing(data: dict, rules: Graph, labels: Graph, label) -> list[dict]:
    """Every gauge of ERA's list without an outline, by reason."""
    drawn = {g["id"] for g in data["outlines"]}
    scheme = {str(s).removeprefix(GAUGINGS) for s in labels.subjects(SKOS.prefLabel) if str(s).startswith(GAUGINGS)}
    left = scheme - drawn - {"GaugingProfiles"}
    lower = {str(x).removeprefix(GAUGINGS) for x in rules.objects(RULE, RR.unknownValue)}
    combined = {x for x in rule_fits(rules) if x.startswith("eratv/")} - {"eratv/n01"}
    groups = [
        ("Profiles of the lower parts only, which the rule does not compare", lower),
        ("ERATV's names for a gauge and its lower part: see the gauge itself", combined),
    ]
    groups += [(m["reason"], m["ids"]) for m in data["missing"]]
    out = []
    for reason, ids in groups:
        ids = left if ids == "rest" else set(ids)
        if ids - scheme:
            raise SystemExit(f"gauge_outlines.yaml: not in ERA's list: {sorted(ids - scheme)}")
        names = sorted((label(URIRef(GAUGINGS + x)) for x in ids & left), key=str.casefold)
        left = left - ids
        if names:
            out.append({"reason": reason, "gauges": names})
    return out


def page(rules: Graph, labels: Graph, label) -> dict:
    """The data of the page."""
    data = load()
    closed = rule_fits(rules)
    gauges = data["outlines"]
    known = {d["pair"]: d["reason"] for d in data["differences"]}
    source = lambda ref: {**data["sources"][ref[0]], "where": ref[1]}  # noqa: E731
    return {
        "radii": list(RADII),
        "methods": data["methods"],
        "gauges": [
            {
                "id": g["id"],
                "label": label(URIRef(GAUGINGS + g["id"])),
                "method": g["method"],
                "track": g["track"],
                "source": source(g["source"]),
                "curves": source(g["curves"][1:]) if "curves" in g else None,
                "note": g.get("note", ""),
                "outline": {r: outline(g, r) for r in RADII if has_radius(g, r)},
            }
            for g in gauges
        ],
        "pairs": {
            v["id"]: {
                t["id"]: {
                    "rule": t["id"] in closed.get(v["id"], ()),
                    "reason": known.get(f"{v['id']}>{t['id']}", ""),
                    "by": {
                        r: {**(c := compare(v, t, r)), "fits": fits(c)}
                        for r in RADII
                        if has_radius(v, r) and has_radius(t, r)
                    },
                }
                for t in gauges
                if t is not v
            }
            for v in gauges
        },
        "missing": missing(data, rules, labels, label),
    }
