# Changelog

All notable changes to the rules and the vocabulary, newest first. Format:
[Keep a Changelog](https://keepachangelog.com). A version is a `v*` tag; RINF Routing and RINF
Atlas vendor a tag.

## Unreleased

### Added
- The rules explorer (`explorer/`, `scripts/explorer.py`, docs/explorer.md): a static site for
  Cloudflare Pages that shows the rules in plain words, with a train builder, one-rule tables and
  every rule's cases, and in SHACL mode the compiled shapes and the pySHACL report for each example.

### Changed
- `wheelSetGauge`: 1520 mm and 1524 mm wheelsets fit each other's track (`rr:alsoFits`), with
  test cases for both directions (Matdata-eu/viaferra#697).

## [1.0.0] - 2026-12-06

### Added
- The rule set (`rules/rules.ttl`), its test cases (`rules/tests/`), the RINF Routing vocabulary
  (`ontology/rr.ttl`) and its SHACL shapes (`ontology/rr-shapes.ttl`), moved from RINF Routing
  at Matdata-eu/rinf-routing@1010f5c, unchanged. Licensed CC BY 4.0.
