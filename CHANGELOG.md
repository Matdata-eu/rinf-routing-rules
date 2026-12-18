# Changelog

All notable changes to the rules and the vocabulary, newest first. Format:
[Keep a Changelog](https://keepachangelog.com). A version is a `v*` tag; RINF Routing and RINF
Atlas vendor a tag.

## Unreleased

### Changed
- `gaugingProfile`: national gauging profiles now take the UIC profiles that fit them
  (`rr:alsoFits`): BE1-3, FR-3.3, DE1-3, NL1-2, SEa/SEc, Z-GČD/GČD, the Swiss EBV1-4,
  GB1/GB2 and GEC14, and G2 ⊂ GC. The Portuguese (PTb, PTb+, PTc) and Spanish (GHE16, GEA16,
  GEB16, GEC16) profiles fit the larger ones of their family. A G1, GA, GB, GC or G2 train now
  passes tracks that list only a national profile (Matdata-eu/viaferra#696).

## [1.0.0] - 2026-12-06

### Added
- The rule set (`rules/rules.ttl`), its test cases (`rules/tests/`), the RINF Routing vocabulary
  (`ontology/rr.ttl`) and its SHACL shapes (`ontology/rr-shapes.ttl`), moved from RINF Routing
  at Matdata-eu/rinf-routing@1010f5c, unchanged. Licensed CC BY 4.0.
