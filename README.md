# RINF Routing rules

The vehicle compatibility rules that [ViaFerra](https://viaferra.eu) (formerly RINF Routing) and
[RINF Atlas](https://github.com/Matdata-eu/rinf-atlas) use to check a train against the EU
Register of Infrastructure (RINF), and the vocabulary they are written in.

**See them at work: [rules.viaferra.eu](https://rules.viaferra.eu)**, the rules explorer. Build a
train and see which made-up tracks it can use and why, compare diesel and electric trains on
electrified and non-electrified lines, and browse every rule with its examples. Switch to SHACL
mode to see the shapes [TripleTrail](https://tripletrail.eu) compiles each rule to for a train,
and its validation report.

To plan real journeys with these rules on the whole EU network, with alternatives, handovers,
drivers and exceptional transport, use **[ViaFerra](https://viaferra.eu)**
([try it free](https://app.viaferra.eu)).

| Path | What |
|---|---|
| [`rules/rules.ttl`](rules/rules.ttl) | The rules: one `compat:Rule` per characteristic, in TripleTrail's `compat:` vocabulary, with the `rr:` classification (category, derogable, scope, mitigations, messages). Namespace `http://w3id.org/rinf-routing/rules#`. |
| [`rules/tests/`](rules/tests) | Per rule, a track and a train for each result: pass, fail, unknown, not checked. |
| [`ontology/rr.ttl`](ontology/rr.ttl) | The RINF Routing vocabulary. Namespace `http://w3id.org/rinf-routing/ns#`. |
| [`ontology/rr-shapes.ttl`](ontology/rr-shapes.ttl) | SHACL shapes: what every rule must carry. |
| [`ontology/era-labels.ttl`](ontology/era-labels.ttl) | ERA's names of the concepts the explorer shows, written by `scripts/era_labels.py`. [`explorer-names.ttl`](ontology/explorer-names.ttl) has the few ERA lacks or gives only as a code. |
| [`docs/rules.md`](docs/rules.md) | The authoring guide: outcome levels, every rule construct, the checklist for a change. |
| [`explorer/`](explorer), [`docs/explorer.md`](docs/explorer.md) | The rules explorer at [rules.viaferra.eu](https://rules.viaferra.eu) (Cloudflare Pages): the rules in plain words, with examples checked by TripleTrail. |

The terms resolve: `https://w3id.org/rinf-routing/ns#key` and `https://w3id.org/rinf-routing/rules#axleLoad`
open their entry on [rules.viaferra.eu](https://rules.viaferra.eu), or the Turtle with `Accept: text/turtle`.

## Using the rules

Vendor a tag, never `main`. RINF Routing (`scripts/sync-rules.sh`) and RINF Atlas
(`scripts/sync-rules.sh`) each copy a tagged version and check in CI that their copy matches the
pin. The rules use only public sources: RINF, ERATV, the ERA vocabulary and published
regulations. Nothing from paid standards, with one exception: some `gaugingProfile` fit
relations (which profile fits inside which) were derived from EN 15273-1. They record only the
relation, no dimensions or text from the standard.

## Changing a rule

Follow the checklist in [docs/rules.md](docs/rules.md#checklist-for-a-new-or-changed-rule), then
run the checks:

```sh
pip install -r requirements.txt
pytest -q                 # the rules conform to the shapes; every rule has its cases, and TripleTrail gives their results
python scripts/explorer.py # rules.viaferra.eu: the explorer and the w3id targets, in dist/
```

Note the change in [CHANGELOG.md](CHANGELOG.md) and tag a release (`vX.Y.Z`: a new rule or a
changed result is a minor version, a renamed key or a removed term a major one). The tag
publishes the Pages site.

## Licence

The rules, the vocabulary, the shapes, the cases and the documentation are licensed under the
[Creative Commons Attribution 4.0 International licence](LICENSE) (CC BY 4.0). Attribute as
"RINF Routing rules, Matdata (https://github.com/Matdata-eu/rinf-routing-rules)". The scripts and
tests may also be used under the same licence.
