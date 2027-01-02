# The rules explorer

A static site that shows what the rules say: first in plain words (a train, a few tracks, a
result), then, in SHACL mode, the Turtle of the rule, the train profile, the SHACL shapes the
rule compiles to for that train, and the SHACL report on the tracks.

| Page | What |
|---|---|
| `/` | Try a train: a route on five made-up tracks |
| `/one-rule` | One rule at a time: a small table for four rules |
| `/all-rules` | Every rule with one example that fits and one that does not. `/all-rules#<key>` has the rule's table, its special cases and, in SHACL mode, the shape TripleTrail checked |
| `/gauges` | Compare gauges: one loading gauge drawn over another, on straight track and in curves, next to what the gauging rule says. `/gauges?vehicle=GB&track=EBV2&curve=250` opens one comparison |
| `/how-it-works` | From a rule to a level |
| `/ns`, `/rules` | The terms, for the w3id.org identifiers |

| Path | What |
|---|---|
| [`explorer/`](../explorer) | `layout.html` (header and footer), `pages/` (one file per page, its title, menu name, description and scripts on top), `site.js` (shared), a script per page, `style.css`, fonts (IBM Plex, SIL Open Font Licence), `_headers` for Cloudflare Pages, `robots.txt`. Without `404.html`, Pages answers every unknown address with the home page |
| [`scripts/explorer.py`](../scripts/explorer.py) | The build: writes the pages, `sitemap.xml` and `data/*.js` from `rules/rules.ttl`, `ontology/` and `rules/tests/` |
| [`scripts/examples.py`](../scripts/examples.py) | The trains and tracks of the All rules tables, and the test cases in words |
| [`scripts/checker.py`](../scripts/checker.py) | The result of one rule for one train on one track |
| [`scripts/gauges.py`](../scripts/gauges.py), [`scripts/gauge_outlines.yaml`](../scripts/gauge_outlines.yaml) | The outlines of the gauges, and how one compares with another |

```sh
pip install -r requirements.txt
python scripts/explorer.py dist
npx wrangler pages dev dist          # serves /all-rules from all-rules.html, as Cloudflare does
```

## Where the texts come from

The site is there to check the rules with, so a wrong name or sentence on it means the source is
wrong:

- results: TripleTrail running `rules/rules.ttl` on the examples;
- a finding's sentence: `sh:message`, `rr:messageWhenMissing`, `rr:noneReason`,
  `rr:notApplicableReason` or `rr:missingReason` of the rule;
- names of values: ERA's `skos:prefLabel`, in
  [`ontology/era-labels.ttl`](../ontology/era-labels.ttl). `python scripts/era_labels.py` reads
  them again, `--check` compares. Where ERA has no name, or only a code ("1" for ETCS L1, "Y+2"
  for SIL 2), [`ontology/explorer-names.ttl`](../ontology/explorer-names.ttl) has one, with an
  explanation where the term needs it. The build stops on a concept without a name;
- the sentence of a pass, and of a train without a value, has no source in the rules. The page
  marks it "Explanation". The introductions are the site's own words too.

## Where the examples come from

- **All rules**: `scripts/checker.py` resolves what TripleTrail does not read (implied and unknown
  values, options, linked tunnels, a train without the system, not applicable), and has TripleTrail
  compile the rule for the train and validate the track, for every comparison. The braking distance
  is computed, since SHACL cannot. `tests/test_checker.py` runs every case of `rules/tests`
  through it. A new rule shows up with its cases; give it a table in `scripts/examples.py`.
  `scripts/examples_expected.yaml` holds the levels of the tables: the build stops when one
  changes, and `python scripts/explorer.py dist --accept` takes the new ones. Review that diff.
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

## The outlines of the gauges

`scripts/gauge_outlines.yaml` holds the outlines, each with its source. Only take one from a source that is
published free of charge, such as a law or an infrastructure manager's rules. **Never from EN 15273 or a UIC leaflet**:
those are paid documents and this repository is public. A gauge without an outline is listed on the page with the
reason. `tests/test_gauges.py` fails when the rule says that a gauge fits and its outline does not, unless
`differences` gives the reason.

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
