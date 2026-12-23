# The rules explorer

A static site that shows what the rules say: first in plain words (a train, a few tracks, a
result), then, in SHACL mode, the Turtle of the rule, the train profile, the SHACL shapes the
rule compiles to for that train, and the SHACL report on the tracks.

| Path | What |
|---|---|
| [`explorer/`](../explorer) | The page: `index.html`, `app.js`, `style.css`, fonts (IBM Plex, SIL Open Font Licence), `_headers` for Cloudflare Pages, `robots.txt` and `sitemap.xml`. Without `404.html`, Pages answers every unknown address with the home page |
| [`scripts/explorer.py`](../scripts/explorer.py) | The build: copies `explorer/` and writes `data.js` from `rules/rules.ttl`, `ontology/rr.ttl` and `rules/tests/` |

```sh
pip install -r requirements.txt
python scripts/explorer.py dist      # then open dist/index.html
```

## Where the texts come from

The site is there to check the rules with, so a wrong name or sentence on it means the source is
wrong:

- results: TripleTrail running `rules/rules.ttl` on the examples;
- a finding's sentence: `sh:message`, `rr:messageWhenMissing`, `rr:noneReason`,
  `rr:notApplicableReason` or `rr:missingReason` of the rule;
- names of power supplies, gauges and gauging profiles: ERA's `skos:prefLabel`, in
  [`ontology/era-labels.ttl`](../ontology/era-labels.ttl). `python scripts/era_labels.py` reads
  them again, `--check` compares. The build stops on a concept without a name;
- the sentence of a pass, and of a train without a value, has no source in the rules. The page
  marks it "Explanation". The introductions are the site's own words too.

## Where the examples come from

- **All rules** lists every `compat:Rule` with its label, comment, class, scope, mitigations,
  messages and the cases in `rules/tests/<key>.yaml`. A new rule shows up without any change here.
- **Try a train** and **One rule at a time** use made-up tracks and trains defined in
  `scripts/explorer.py` (`SEGMENTS`, `CHOICES`, `MATRICES`). For each train the script writes the
  train profile the planner writes (`engine/stopgap/profiles.py`: nothing for a rule whose
  `compat:noneValue` or `rr:notApplicableWhen` the train has; `rr:alsoFits` values added),
  has TripleTrail compile each rule for that train (the `tripletrail` Python package in process,
  `rail:compatibilityShapes`, the shapes its route filter uses), validates the tracks with
  TripleTrail's SHACL validator, and turns the report into results and levels. Each rule is
  compiled on its own (`pgr:shape <urn:shape:key>`) so the report names the rule; a route filter
  compiles them into one shape.
- The build stops when a result differs from `EXPECT` in the script, so a rule change that
  changes an example is noticed in CI rather than on the site.

The train profile (what the planner writes for a train) is written by the script for the rules
the examples use: power supply, track gauge, gauging profile and train length. Other rules are
shown in the catalogue with their cases.

## Hosting: Cloudflare Pages

The site is a Cloudflare Pages project built from this repository (Git integration, no secrets
in GitHub). Set up once in the Cloudflare dashboard:

1. **Workers & Pages → Create → Pages → Connect to Git**, pick `Matdata-eu/rinf-routing-rules`.
2. Project name `rinf-routing-rules`, production branch `main`.
3. Build settings: framework preset **None**, build command
   `pip install -r requirements.txt && python scripts/explorer.py dist`, build output directory
   `dist`.
4. Environment variable `PYTHON_VERSION` = `3.12` (production and preview).
5. Save and deploy. Every other branch and pull request gets a preview URL.
6. **Custom domains**: `rules.viaferra.eu`; Cloudflare adds the DNS
   record when the zone is on the same account.
7. Optional: **Metrics → Web Analytics** on the project (cookieless, as on viaferra.eu).

The same site serves the vocabulary and the rules as pages and as Turtle (`/ns`, `/rules`,
`/ns.ttl`, `/rules.ttl`, `/shapes.ttl`; `scripts/term_pages.py`): the w3id.org identifiers redirect
there (`w3id/.htaccess`). Like the explorer, they show `main`; a tag's files are on GitHub.
