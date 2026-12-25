"""ERA's own names for the concepts the rules explorer shows (ontology/era-labels.ttl).

    python scripts/era_labels.py            read them from ERA's SPARQL endpoint and write the file
    python scripts/era_labels.py --check    fail when the file differs from what ERA publishes

The explorer takes every concept name from that file, so a name on the site is ERA's, not one
typed in a script. The file is committed so that a build does not depend on the endpoint.
"""

from __future__ import annotations

import csv
import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "ontology" / "era-labels.ttl"
ENDPOINT = "https://graph.data.era.europa.eu/repositories/rinf-plus"
CONCEPTS = "http://data.europa.eu/949/concepts/"
SCHEMES = (
    "axle-monitoring",
    "contact-line-systems",
    "contact-strip-materials",
    "eddy-current-braking",
    "energy-supply-systems",
    "etcs-levels",
    "etcs-system-compatibilities",
    "gaugings",
    "ice-conditions",
    "legacy-radio-systems",
    "line-category",
    "load-capability-line-categories",
    "magnetic-braking",
    "nominal-track-gauges",
    "compliant-pantograph-heads",
    "other-pantograph-heads",
    "radio-system-compatibilities-data",
    "radio-system-compatibilities-voice",
    "regenerative-braking",
    "rolling-stock-fire",
    "safe-consist-length",
    "temperature-ranges",
    "ten-classifications",
    "train-detection",
    "other-protection-control-warning",
    "train-protection-legacy-systems",
)
QUERY = f"""PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT DISTINCT ?concept (STR(?name) AS ?label) WHERE {{
  ?concept skos:prefLabel ?name .
  FILTER(LANG(?name) IN ("en", ""))
  FILTER(REGEX(STR(?concept), "^{CONCEPTS}({"|".join(SCHEMES)})/.+$"))
}}"""


def fetch() -> str:
    request = urllib.request.Request(
        ENDPOINT, data=urllib.parse.urlencode({"query": QUERY}).encode(), headers={"Accept": "text/csv"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        rows = csv.DictReader(io.StringIO(response.read().decode("utf-8-sig")))
        names = sorted({(row["concept"], " ".join(row["label"].split())) for row in rows})
    if len(names) < 500:
        raise SystemExit(f"ERA's endpoint gave only {len(names)} labels")
    head = f"# Written by scripts/era_labels.py from {ENDPOINT}; do not edit.\n"
    head += "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n\n"
    return head + "".join(f"<{c}> skos:prefLabel {json.dumps(n, ensure_ascii=False)}@en .\n" for c, n in names)


if __name__ == "__main__":
    ttl = fetch()
    if "--check" not in sys.argv[1:]:
        OUT.write_text(ttl)
    elif OUT.read_text() != ttl:
        raise SystemExit(f"{OUT.name} differs from what ERA publishes: run scripts/era_labels.py and review the diff")
