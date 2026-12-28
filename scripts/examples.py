"""The examples of the "All rules" pages: per rule, trains against tracks, and the special cases of
rules/tests in plain words. scripts/checker.py works out every result.

A new rule shows up with its cases at once; `table()` below gives it a table. Names of values
come from ERA through `label`, so only the words around them are written here.
"""

from __future__ import annotations

import json
import re

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, RDFS

from checker import CASE_PREFIXES, ERA, RR, TRACK

C = str(ERA) + "concepts/"
NOTHING = ("RINF says nothing", "")
# who sets the train's value in the example sentences, by the rule's rr:scope
WHO = {
    RR.RaisedPantographs: "the locomotive",
    RR.LeadingCab: "the locomotive",
    RR.TailVehicle: "the last wagon",
    RR.WholeTrain: "the train",
    RR.AllVehicles: "the wagons",
}
SITUATIONS = {"brakingDeceleration", "raisedPantographs"}  # several values at once: no table


# --- tracks, as Turtle ---------------------------------------------------------------------------


def concept(scheme: str, code: str) -> str:
    return f"{C}{scheme}/{code}"


def states(prop: str, *values) -> str:
    """The track states `prop`: concepts, numbers, true or false."""
    return f"<urn:track> era:{prop} " + ", ".join(f"<{v}>" if "://" in str(v) else str(v) for v in values) + " ."


def contact_line(prop: str, value) -> str:
    return "<urn:track> era:contactLineSystem <urn:cls> . " + states(prop, value).replace("urn:track", "urn:cls")


def etcs(prop: str, value) -> str:
    return "<urn:track> era:etcs <urn:etcs> . " + states(prop, value).replace("urn:track", "urn:etcs")


def detection(*codes: str) -> str:
    return " ".join(
        f"<urn:track> era:trainDetectionSystem <urn:tds{c}> . "
        f"<urn:tds{c}> era:trainDetectionSystemType <{concept('train-detection', c)}> ."
        for c in codes
    )


def tunnel(code: str | None) -> str:
    fire = f" ; era:rollingStockFireCategory <{concept('rolling-stock-fire', code)}>" if code else ""
    return f"<urn:tunnel> a era:Tunnel ; era:isPartOf <urn:track>{fire} ."


def detector(compliant: str) -> str:
    return (
        "<urn:track> era:hasHotAxleBoxDetector true ; era:tracksideHabd <urn:D1> . "
        f"<urn:D1> era:hotAxleBoxDetectorTSICompliant {compliant} ."
    )


def load_capability(code: str) -> str:
    return (
        "<urn:track> era:trackLoadCapability <urn:load> . "
        f"<urn:load> era:loadCapabilityLineCategory <{concept('load-capability-line-categories', code)}> ."
    )


# --- the tables ----------------------------------------------------------------------------------


def tables(name) -> dict[str, tuple[list, list]]:
    """Per rule key its trains (name, values) and its tracks (name, Turtle). `name` gives ERA's
    name of a concept."""
    out: dict[str, tuple[list, list]] = {}
    no_wires = (name(concept("contact-line-systems", "40")), contact_line("contactLineSystemType", concept("contact-line-systems", "40")))

    def cap(text: str) -> str:
        return text[0].upper() + text[1:]

    def table(key, trains, tracks):
        out[key] = (trains, tracks)

    def values(key, scheme, codes, train="{}", track="{}", write=None, extra=()):
        """One concept per train against one per track."""
        iris = [concept(scheme, c) for c in codes]
        write = write or (lambda iri: states(key, iri))
        table(
            key,
            [(train.format(name(i)), {key: [i]}) for i in iris],
            [(track.format(name(i)), write(i)) for i in iris] + [*extra, NOTHING],
        )

    def limits(key, train, train_values, track, track_values, write, base=None, extra=()):
        """A number per train against a limit per track."""
        table(
            key,
            [(train.format(v), {key: v, **(base or {})}) for v in train_values],
            [(track.format(v), write(v)) for v in track_values] + [*extra, NOTHING],
        )

    def yes_no(key, has, lacks, asks, does_not, write, extra=(), base=None):
        """Equipment the track may ask for."""
        table(
            key,
            [(has, {key: True, **(base or {})}), (lacks, {key: False, **(base or {})})],
            [(asks, write("true")), (does_not, write("false")), *extra, NOTHING],
        )

    ac25, ac15, dc3 = (concept("energy-supply-systems", c) for c in ("AC10", "AC20", "DC30"))
    diesel = concept("contact-line-systems", "40")
    electric = {"energySupplySystem": [ac25]}

    # gauge and dimensions
    values("wheelSetGauge", "nominal-track-gauges", ("30", "40", "50", "70"), "{} mm wheelsets", "{} mm")
    values("gaugingProfile", "gaugings", ("40", "10", "20", "30"), "{} wagons", "{} line")
    out["gaugingProfile"][0].append(("Load outside every profile", {"gaugingProfile": [str(RR.OutOfGauge)]}))
    limits("minWheelDiameter", "{} mm wheels", (300, 330, 760, 840), "Needs at least {} mm", (330, 760),
           lambda v: states("minimumWheelDiameter", v))
    limits("minimumHorizontalRadius", "Takes curves from {} m", (80, 150, 250), "Curves down to {} m", (150, 250),
           lambda v: states("minimumHorizontalRadius", v))
    freight, passenger = ({"service": [str(s)]} for s in (RR.FreightService, RR.PassengerService))
    table(
        "trainLength",
        [(f"Freight, {v} m", {"trainLength": v, **freight}) for v in (450, 600, 740)]
        + [("Passenger, 740 m", {"trainLength": 740, **passenger})],
        [(f"Limit {v} m", states("maxPermittedTrainLength", v)) for v in (600, 740)] + [NOTHING],
    )

    traffic = {c: concept("line-category", c) for c in ("10", "20", "90")}
    table(
        "trafficCode",
        [("Freight train", freight), ("Passenger train", passenger), ("Service not entered", {})],
        [(f"Codes {', '.join(name(traffic[c]) for c in codes)}", states("lineCategory", *(traffic[c] for c in codes)))
         for codes in (("10",), ("10", "90"), ("20",))]
        + [(f"Code {name(traffic['10'])}, core freight network", states("lineCategory", traffic["10"])
            + " " + states("tenClassification", concept("ten-classifications", "20")))]
        + [("No code, 300 km/h", states("maximumPermittedSpeed", 300)), ("No code, 160 km/h", states("maximumPermittedSpeed", 160)), NOTHING],
    )

    # climate
    values("temperatureRange", "temperature-ranges", ("10", "20", "30", "40"), "{} vehicles", "{} line")
    table(
        "snowIceHail",
        [(f"{name(concept('ice-conditions', c))} vehicles", {"snowIceHail": [concept("ice-conditions", c)]})
         for c in ("Nominal", "S1", "S2", "S3", "Severe")],
        [("Severe conditions", states("hasSevereWeatherConditions", "true")),
         ("No severe conditions", states("hasSevereWeatherConditions", "false")), NOTHING],
    )

    # energy
    table(
        "energySupplySystem",
        [("Diesel", {"energySupplySystem": [diesel]})]
        + [(f"Electric, {name(e)}", {"energySupplySystem": [e]}) for e in (ac25, ac15, dc3)]
        + [(f"Electric, {name(ac25)} and {name(dc3)}", {"energySupplySystem": [ac25, dc3]}),
           (f"Bi-mode, {name(ac25)} and diesel", {"energySupplySystem": [ac25, diesel]})],
        [no_wires] + [(name(e), contact_line("energySupplySystem", e)) for e in (ac25, ac15, dc3)] + [NOTHING],
    )
    line = {c: concept("contact-line-systems", c) for c in ("10", "20", "30", "40")}
    table(
        "contactLineSystemType",
        [("Pantograph", {"contactLineSystemType": [line["10"]]}),
         ("Third rail shoes", {"contactLineSystemType": [line["20"]]}),
         ("Pantograph and third rail shoes", {"contactLineSystemType": [line["10"], line["20"]]}),
         ("Pantograph and diesel", {"contactLineSystemType": [line["10"], line["40"]]})],
        [(name(line[c]), contact_line("contactLineSystemType", line[c])) for c in ("10", "20", "30")] + [no_wires, NOTHING],
    )
    head = {w: concept("pantograph-heads/rinf", w) for w in ("1450", "1600", "1950")}
    table(
        "pantographHead",
        [(f"{name(h)} head", {"pantographHead": [h], **electric}) for h in head.values()]
        + [(f"{name(head['1600'])} and {name(head['1950'])} heads", {"pantographHead": [head["1600"], head["1950"]], **electric})],
        [(f"Accepts {name(head[w])}", states("tsiPantographHead", head[w])) for w in ("1600", "1950")]
        + [(f"Accepts {name(head['1600'])} and {name(head['1950'])}", states("tsiPantographHead", head["1600"], head["1950"])),
           no_wires, NOTHING],
    )
    strip = {c: concept("contact-strip-materials", c) for c in ("10", "20", "60", "70")}
    table(
        "contactStripMaterial",
        [(cap(name(strip[c])), {"contactStripMaterial": [strip[c]], **electric}) for c in ("20", "60", "70", "10")],
        [(f"Permits {name(strip['20'])}", states("contactStripMaterial", strip["20"])),
         (f"Permits {name(strip['20'])} and {name(strip['60'])}", states("contactStripMaterial", strip["20"], strip["60"])),
         (f"Permits only {name(strip['60'])}", states("contactStripMaterial", strip["60"])),
         no_wires, NOTHING],
    )
    for key, prop, train, mine, track, theirs in (
        ("maximumContactWireHeight", "maximumContactWireHeight", "Reaches up to {} m", (5.6, 6.0, 6.5), "Wire up to {} m", (6.0, 6.5)),
        ("minimumContactWireHeight", "minimumContactWireHeight", "Works down to {} m", (4.8, 5.0, 5.2), "Wire down to {} m", (4.8, 5.0)),
        ("maxTrainCurrent", "maxTrainCurrent", "Draws {} A", (400, 600, 900), "Limit {} A", (600, 800)),
        ("standstillCurrent", "maxCurrentStandstillPantograph", "Draws {} A", (60, 80, 200), "Limit {} A", (80, 200)),
    ):
        limits(key, train, mine, track, theirs, lambda v, p=prop: contact_line(p, v), electric, [no_wires])
    table(
        "contactForce",
        [(f"Presses with {v} N", {"contactForce": v, **electric}) for v in (90, 120)],
        [("Gives a formula", '<urn:track> era:permittedContactForce "60 N < Fm < 0.00047*v^2 + 90 N" .'),
         ('Gives "N/A"', '<urn:track> era:permittedContactForce "N/A" .'), no_wires, NOTHING],
    )
    yes_no("automaticDroppingDevice", "Dropping device on every pantograph", "A pantograph without one",
           "Requires it", "Does not require it", lambda v: states("automaticDroppingDeviceRequired", v))

    # signalling: ETCS and class B are alternatives, so the ETCS table has both
    level = {c: concept("etcs-levels", c) for c in ("10", "20", "30")}
    pzb = concept("train-protection-legacy-systems", "11")
    no_class_b = states("protectionLegacySystem", concept("train-protection-legacy-systems", "00"))
    l1, l2 = (f"ETCS {name(level[c])}" for c in ("20", "30"))
    table(
        "etcsLevel",
        [(f"No ETCS, {name(pzb)}", {"etcsLevel": [level["10"]], "protectionLegacySystem": [pzb]}),
         (f"{l1} only", {"etcsLevel": [level["20"]]}),
         (f"{l2} only", {"etcsLevel": [level["30"]]}),
         (f"{l1} and {name(level['30'])}", {"etcsLevel": [level["20"], level["30"]]}),
         (f"{l2} and {name(pzb)}", {"etcsLevel": [level["30"]], "protectionLegacySystem": [pzb]})],
        [(f"{l1} only", etcs("etcsLevelType", level["20"]) + " " + no_class_b),
         (f"{l2} only", etcs("etcsLevelType", level["30"]) + " " + no_class_b),
         (f"{l2} and {name(pzb)}", etcs("etcsLevelType", level["30"]) + " " + states("protectionLegacySystem", pzb)),
         (f"{name(pzb)}, no ETCS", "<urn:track> era:notApplicable era:etcs . " + states("protectionLegacySystem", pzb)),
         NOTHING],
    )
    for key, scheme, codes, write in (
        ("etcsSystemCompatibility", "etcs-system-compatibilities", ("20", "101", "271"), lambda i: etcs("etcsSystemCompatibility", i)),
        ("voiceRadioCompatible", "radio-system-compatibilities-voice", ("20", "140", "80"), None),
        ("dataRadioCompatible", "radio-system-compatibilities-data", ("20", "80", "160"), None),
    ):
        undefined = concept(scheme, "10")
        write = write or (lambda i, k=key: states(k, i))
        values(key, scheme, codes, "Passed {}", "Needs {}", write, [(name(undefined), write(undefined))])
    values("protectionLegacySystem", "train-protection-legacy-systems", ("56", "45", "12", "58"), "{} on board", "{} line")
    values("legacyRadioSystem", "legacy-radio-systems", ("30", "10", "20"), "{} on board", "{} line")
    kind = {c: concept("train-detection", c) for c in ("10", "20", "30")}
    table(
        "trainDetectionSystemType",
        [(f"Works with {' and '.join(name(kind[c]) for c in codes)}", {"trainDetectionSystemType": [kind[c] for c in codes]})
         for codes in (("10",), ("20",), ("10", "20"))]
        + [("Works with all three", {"trainDetectionSystemType": list(kind.values())})],
        [(cap(" and ".join(name(kind[c]) for c in codes)), detection(*codes)) for codes in (("10",), ("20",), ("10", "20"), ("30",))]
        + [NOTHING],
    )

    # load
    category = {c: concept("load-capability-line-categories", c) for c in ("40", "60", "70", "90", "110")}
    lines = [(f"{name(category[c])} line", load_capability(c)) for c in ("40", "70", "90", "110")] + [NOTHING]
    table("lineCategory", [(f"{name(i)} train", {"lineCategory": [i]}) for i in category.values()], lines)
    table("axleLoad", [(f"{v} t per axle", {"axleLoad": v}) for v in (18, 20, 22.5, 25)], lines)
    table("massPerMetre", [(f"{v} t/m", {"massPerMetre": v}) for v in (5.0, 6.4, 7.2, 8.0)], lines)

    # braking
    limits("maxDeceleration", "Brakes at up to {} m/s²", (1.0, 2.5, 3.0), "Limit {} m/s²", (2.5, 3.0),
           lambda v: states("maximumTrainDeceleration", v))
    fitted = [("Not fitted", RR.BrakeNotFitted), ("Emergency brake only", RR.BrakeEmergencyOnly),
              ("Service and emergency brake", RR.BrakeService), ("Fitted, use not stated", RR.BrakeFitted)]
    for key, scheme, prop, codes in (
        ("magneticBrake", "magnetic-braking", "magneticBraking", ("10", "40", "20", "50")),
        ("eddyCurrentBrake", "eddy-current-braking", "eddyCurrentBraking", ("10", "30", "20", "50")),
    ):
        table(key, [(n, {key: [str(b)]}) for n, b in fitted],
              [(cap(name(concept(scheme, c))), states(prop, concept(scheme, c))) for c in codes] + [NOTHING])
    table(
        "regenerativeBrake",
        [(n, {"regenerativeBrake": [str(b)], **electric}) for n, b in (("Not used", RR.BrakeNotFitted), ("Used", RR.BrakeService))],
        [(cap(name(concept("regenerative-braking", c))), contact_line("conditionalRegenerativeBrake", concept("regenerative-braking", c)))
         for c in ("10", "20", "50")] + [no_wires, NOTHING],
    )

    # equipment
    yes_no("trainIntegrity", "Confirmed on board", "Not confirmed on board", "Requires it", "Does not require it",
           lambda v: etcs("trainIntegrityOnBoardRequired", v),
           [(f"{l}, requirement not stated", etcs("etcsLevelType", i)) for l, i in ((l1, level["20"]), (l2, level["30"]))])
    yes_no("currentLimitation", "Limits its current", "No limitation on board", "Requires it", "Does not require it",
           lambda v: contact_line("currentLimitationRequired", v), [no_wires], electric)
    yes_no("redTailLights", "Steady red tail lights", "No steady red tail lights", "Requires them", "Does not require them",
           lambda v: states("redLightsRequired", v))
    yes_no("quiet", "Every vehicle is quiet", "A vehicle is not quiet", "Quieter route", "Not a quieter route",
           lambda v: states("isQuietRoute", v))
    consist = {c: concept("safe-consist-length", c) for c in ("00", "02", "04")}
    table(
        "safeConsistLength",
        [("Not available", {"safeConsistLength": [consist["00"]]})]
        + [(f"Gives it at {name(consist[c])}", {"safeConsistLength": [consist[c]]}) for c in ("02", "04")],
        [("Not needed", states("safeConsistLengthInformationNecessary", consist["00"]))]
        + [(f"Needs {name(consist[c])}", states("safeConsistLengthInformationNecessary", consist[c])) for c in ("02", "04")]
        + [NOTHING],
    )
    table(
        "hotAxleBox",
        [(n, {"hotAxleBox": [concept("axle-monitoring/eratv", c)]})
         for n, c in (("On-board monitoring", "Onboard"), ("Detectable by trackside detectors", "Trackside"), ("Specific case", "SpecificCase"))],
        [("Detector, TSI compliant", detector("true")), ("Detector, not TSI compliant", detector("false")),
         ("No detector", states("hasHotAxleBoxDetector", "false")), NOTHING],
    )
    fire = "rolling-stock-fire/eratv"
    table(
        "fireCategory",
        [(n, {"fireCategory": [concept(fire, c)]})
         for n, c in (("Category B train", "20"), ("Category A train", "10"),
                      ("Train without a category", "no-category-acceptable-in-unnels-shorter-then-1km"))],
        [("Tunnel requires category B", tunnel("20")), ("Tunnel requires category A", tunnel("10")),
         ("Tunnel, no category required", tunnel("30")), ("No tunnel", "<urn:track> a era:RunningTrack ."),
         ("Tunnel, RINF has no category", tunnel(None))],
    )
    return out


# --- the special cases, in words -----------------------------------------------------------------

# a track's properties and a train's values, in a few words: "before|after"
TRACK_WORDS = {
    "wheelSetGauge": "gauge|mm", "energySupplySystem": "power supply:", "contactLineSystemType": "contact line:",
    "etcsLevelType": "ETCS", "etcsSystemCompatibility": "", "protectionLegacySystem": "class B:",
    "voiceRadioCompatible": "voice radio:", "dataRadioCompatible": "data radio:", "legacyRadioSystem": "class B radio:",
    "trainDetectionSystemType": "train detection:", "maximumBrakingDistance": "braking distance up to|m",
    "maximumPermittedSpeed": "line speed|km/h", "lineCategory": "traffic code", "tenClassification": "", "gradientProfile": "gradients:",
    "hasAdditionalBrakingInformation": "more braking requirements:", "rollingStockFireCategory": "tunnel:",
    "temperatureRange": "temperature range", "hasSevereWeatherConditions": "severe weather:",
    "minimumHorizontalRadius": "curves down to|m", "contactStripMaterial": "contact strips:",
    "magneticBraking": "magnetic brake", "eddyCurrentBraking": "eddy current brake",
    "conditionalRegenerativeBrake": "feeding energy back:", "safeConsistLengthInformationNecessary": "safe consist length:",
    "trainIntegrityOnBoardRequired": "train integrity required:", "maxTrainCurrent": "limit|A",
    "maxCurrentStandstillPantograph": "limit at standstill|A", "hasHotAxleBoxDetector": "hot axle box detector:",
}  # fmt: skip
TRAIN_WORDS = {
    "wheelSetGauge": "wheelsets|mm", "contactLineSystemType": "collects from:", "pantographHead": "pantograph head",
    "contactStripMaterial": "contact strips:", "trainDetectionSystemType": "works with",
    "temperatureRange": "vehicles:", "snowIceHail": "vehicles:", "fireCategory": "", "safeConsistLength": "",
    "hotAxleBox": "", "magneticBrake": "brakes:", "eddyCurrentBrake": "brakes:", "regenerativeBrake": "regenerative brake:",
    "trainIntegrity": "integrity confirmed on board:", "currentLimitation": "limits its current:", "maxSpeed": "maximum speed|km/h",
    "brakingDeceleration": "brakes at|m/s²", "brakeResponseTime": "brake response|s",
    "emergencyStoppingDistance": "declared stopping distance|m", "stoppingDistance": "own stopping distance|m",
    "stoppingDistanceSpeed": "measured from|km/h", "raisedPantographs": "raised pantographs:", "pantographSpacing": "at least|m apart",
    "axleLoad": "axle load|t", "massPerMetre": "mass|t/m", "trainLength": "length|m", "maxTrainCurrent": "draws|A",
    "standstillCurrent": "draws at standstill|A", "service": "service:", "maximumContactWireHeight": "reaches|m",
    "minimumContactWireHeight": "works down to|m", "minimumHorizontalRadius": "takes curves from|m",
    "etcsLevel": "ETCS", "etcsSystemCompatibility": "", "protectionLegacySystem": "class B:", "voiceRadioCompatible": "voice radio:",
    "dataRadioCompatible": "data radio:", "legacyRadioSystem": "class B radio:", "energySupplySystem": "runs on:",
    "lineCategory": "line category",
}  # fmt: skip
# what RINF says does not apply, or is not available yet
PARAMETERS = {"etcs": "ETCS", "contactLineSystem": "contact line", "energySupplySystem": "power supply", "wheelSetGauge": "gauge",
              "contactLineSystemType": "contact line type", "maximumPermittedSpeed": "line speed",
              "rollingStockFireCategory": "tunnel fire category", "maxCurrentStandstillPantograph": "limit at standstill"}  # fmt: skip
# cases a table already shows, by how their `why` starts: the four every rule has, and those with other numbers
IN_TABLE = (
    "both have a value", "the track has no value", "the train has no value", "the track requires it and",
    "the track does not require it", "the track's value is one", "the leading cab has not passed", "a Not Defined",
    "a train with it runs where", "the track's ETCS L2 has no", "ETCS L1 cannot", "a track that says nothing about ETCS",
    "the tunnel requires", "the tunnel has no fire", "an electric-only train on a track stated as not",
    "a track stated as not electrified (No", "the track's curves are", "the track has tighter", "the track has no radius",
    "the track has no temp", "the contact line has no value", "a passenger train is not", "a freight train longer",
    "the track gives", "the contact line permits plain",
)  # fmt: skip


def words(pattern: str, values: list[str]) -> str:
    before, _, after = pattern.partition("|")
    return " ".join(x for x in (before, ", ".join(values), after) if x)


def train_words(checker, key: str, train: dict, name) -> list[str]:
    g = checker.g
    labels = {
        str(g.value(o, RR.choice)): checker.say(o, RDFS.label)
        for r in [checker.by_key[key], *g.subjects(RDF.type, RR.Input)]
        for o in g.objects(r, RR.option)
    }
    out = []
    for k, v in train.items():
        if k == "etcsLevel" and v == [concept("etcs-levels", "10")]:
            out.append("no ETCS")
            continue
        values = [
            {"True": "yes", "False": "no"}.get(str(x)) or labels.get(str(x))
            or ("own supply (diesel)" if str(x) == concept("contact-line-systems", "40") else name(x) if "://" in str(x) else str(x))
            for x in (v if isinstance(v, list) else [v])
        ]  # fmt: skip
        out.append(words(TRAIN_WORDS.get(k, ""), values))
    return out


def track_words(track: str, name) -> list[str]:
    """What a case's track says, the track itself first, then what it points to."""
    g = Graph().parse(data=CASE_PREFIXES + track, format="turtle")
    out, records = [], []

    def one(v) -> str:
        return {"true": "yes", "false": "no"}.get(str(v)) or (str(v) if isinstance(v, Literal) else name(v))

    for s in [TRACK, *sorted(set(g.subjects()) - {TRACK}, key=str)]:
        said = {}
        for p, o in g.predicate_objects(s):
            said.setdefault(str(p).rsplit("/", 1)[-1], []).append(o)
        if (category := said.get("loadCapabilityLineCategory")) is not None:
            speed = said.get("loadCapabilitySpeed")
            records.append((int(speed[0]) if speed else 0, one(category[0]) + (f" up to {speed[0]} km/h" if speed else "")))
            continue
        if (count := said.get("raisedPantographsNumber")) is not None:
            speed, apart = said["raisedPantographsSpeed"][0], said.get("raisedPantographsDistance")
            space = f", at least {apart[0]} m apart" if apart else ""
            records.append((int(speed), f"up to {speed} km/h: {count[0]} raised{space}"))
            continue
        for prop, pattern in TRACK_WORDS.items():
            if prop in said:
                out.append(words(pattern, sorted(map(one, said[prop]))))
        for prop, text in (("notApplicable", "does not apply:"), ("notYetAvailable", "not yet available:")):
            if prop in said:
                out.append(words(text, sorted(PARAMETERS[str(o).rsplit("/", 1)[-1]] for o in said[prop])))
        kind = next((str(o).rsplit("/", 1)[-1] for o in g.objects(s, RDF.type)), "")
        if s != TRACK and kind and not set(said) & {*TRACK_WORDS, "notApplicable"}:
            out.append({"Tunnel": "a tunnel without a category", "PlatformEdge": "a platform"}.get(kind, kind.lower()))
    return list(dict.fromkeys(out + [text for _, text in sorted(records)])) or [NOTHING[0]]


def same_track(a: str, b: str) -> bool:
    """Whether two tracks say the same, whatever the nodes they point to are called."""

    def shape(ttl: str) -> Graph:
        g, out = Graph().parse(data=CASE_PREFIXES + ttl, format="turtle"), Graph()

        def node(t):
            return BNode(str(t)[4:]) if str(t).startswith("urn:") and t != TRACK else t

        for x, p, o in g:
            if (p, o) != (RDF.type, ERA.RunningTrack):
                out.add((node(x), p, node(o)))
        return out

    return isomorphic(shape(a), shape(b))


def reason(why: str) -> str:
    """A case's `why` without the references for rule authors."""
    why = re.sub(r"\s*\([^)]*$", "", why)
    why = re.sub(r"\s*\((?=[^)]*(?:#|rr:|rr |noneValue|architect|/00))[^)]*\)", "", why)
    return why[0].upper() + why[1:]


# --- one rule's page -----------------------------------------------------------------------------


def shown(f, shapes: list, pretty) -> dict:
    out = {"r": f.result, "l": f.level, "m": f.text}
    if f.site:
        out["s"] = 1
    if f.note:
        out["n"] = f.note
    if f.check:
        out["c"] = 1
    if f.shape:
        text = pretty(f.shape)
        if text not in shapes:
            shapes.append(text)
        out["h"] = shapes.index(text)
    return out


def terms(checker, r, names: Graph) -> list[dict]:
    """The rule's values whose name needs a word of explanation (ontology/explorer-names.ttl)."""
    used = {o for p in (RR.withoutValue, RR.withoutMatches) for o in checker.g.objects(r, p)}
    return [{"n": str(names.value(t, URIRef("http://www.w3.org/2004/02/skos/core#prefLabel"))), "t": str(names.value(t, RDFS.comment))}
            for t in sorted(used) if (t, RDFS.comment, None) in names]  # fmt: skip


def page(checker, key: str, cases: list[dict], table, name, names: Graph, pretty) -> dict:
    g, r, shapes = checker.g, checker.by_key[key], []
    who = WHO[g.value(r, RR.scope)]
    out = {}

    def in_table(case: dict) -> bool:
        if not table:
            return False
        others = {"energySupplySystem"} - {key}  # an electric locomotive, which the tables give every train

        def values(train):
            return {k: v for k, v in train.items() if k not in others}

        return case["why"].startswith(IN_TABLE) or (
            any(values(v) == values(case["train"]) for _, v in table[0]) and any(same_track(case["track"], t) for _, t in table[1])
        )

    if table:
        trains, tracks = table
        out = {
            "trains": [{"n": n, "v": json.dumps(v, ensure_ascii=False)} for n, v in trains],
            "tracks": [{"n": n, "ttl": ttl} for n, ttl in tracks],
            "cells": [[shown(checker.check(key, ttl, v, who), shapes, pretty) for _, ttl in tracks] for _, v in trains],
        }
    out["cases"] = [
        {
            "train": train_words(checker, key, c["train"], name),
            "track": track_words(c["track"], name),
            "why": reason(c["why"]),
            "ttl": c["track"].strip(),
            "v": json.dumps(c["train"], ensure_ascii=False),
            **shown(checker.check(key, c["track"], c["train"], who), shapes, pretty),
        }
        for c in cases
        if c["expect"] != "not_checked" and not in_table(c)
    ]
    group = g.value(r, RR.anyOf)
    if group is not None:
        systems: dict[str, list[str]] = {}
        for other in sorted(g.subjects(RR.anyOf, group), key=lambda o: int(g.value(o, RR.order))):
            systems.setdefault(str(g.value(other, RR.allOf) or other), []).append(str(g.value(other, RR.key)))
        out["oneOf"] = list(systems.values())
    out["shapes"], out["terms"] = shapes, terms(checker, r, names)
    return out
