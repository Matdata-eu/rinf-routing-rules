# Changelog

All notable changes to the rules and the vocabulary, newest first. Format:
[Keep a Changelog](https://keepachangelog.com). A version is a `v*` tag; RINF Routing and RINF
Atlas vendor a tag.

## Unreleased

### Added
- Rules explorer: **Compare gauges** (`/gauges`) draws one loading gauge over another, on straight track and in curves, and shows
  whether the gauging rule agrees. 24 gauges have an outline, all from sources that are published free of charge.

### Changed
- The gauging rule was checked against EN 15273, the INF TSI and Spain's and Switzerland's gauging regulations for every profile in
  ERA's list. New fits: what fits GB also fits PTb and GEB16, GC fits PTc, GEC16, GE14 and S, G1 fits GHE16, GB2 and DE3 fit
  FIN1, and the national profiles fit each other and the larger international ones where the sources show it. W6a
  fits G1, and ERATV's combined names ("G1/GI2") count as their upper part. Before, trains of a standard profile failed on
  every track in Finland, Portugal, Estonia and Latvia that gives a profile, and on Spain's 1668 mm tracks.
- GB no longer fits the Swiss EBV2: the source admits GB there only with restrictions. A GB vehicle now fails, derogable (level D), on
  tracks that list only EBV2, about 29,800 in RINF. G1 and GA still fit.
- GEE10 is compared again, and GED10 fits it: it is a full profile for metre gauge, not one of the lower parts. 28 tracks in
  Spain list only GEE10; they were unknown.
- GEI3 and ERATV's "Gl1" are left out, like the other profiles of the lower parts.

## [1.7.0] - 2027-01-02

### Changed
- A vehicle built to GB or G2, and so also to G1 or GA, fits tracks with the Czech gauging profile GCZ3. Before, nothing but GCZ3 itself fitted
  there. Source: Správa železnic's network statement 2027 (viaferra#770).

## [1.6.0] - 2026-12-29

### Added
- `rr:outsideValue`, `rr:outsideLabel` and `rr:messageWhenOutside`, and the gauging value `rr:OutOfGauge`: a load that
  exceeds every gauging profile fails the gauging rule on every track, also where RINF gives no profile. It
  stays derogable, level D (viaferra#870).
- Inputs `loadHeight` and `loadWidth` of a load, which no rule reads: for the request for an exceptional
  transport (viaferra#870).
- `rule:platformLength`, the first `rr:StopRule`: a passenger train longer than every platform where it stops is an
  operational failure, level C. The search doesn't read it (viaferra#922). Its message says that the platform
  length is RINF's.
- `rr:byRegion`: an infrastructure manager whose languages differ per region (viaferra#1041).

### Changed
- The gauging rule leaves GI1, GI2, GI3, GEI1, GEI2 and GEE10 out on both sides: they are profiles of the lower parts only. A
  track that lists nothing else is now unknown (556 tracks in France, 28 of metre gauge in Spain); before, a wagon with the same
  GI profile passed there and any other failed (viaferra#1497).
- `rr:uopid` and `rr:transferTo` say where else they are used: ends of curated sections, and facilities.

## [1.5.0] - 2026-12-28

### Changed
- The message of a pantograph that reaches the TSI's maximum design height calls the train's height its
  pantograph's declared range, which is what ERATV states (viaferra#1312).

## [1.4.0] - 2026-12-27

### Added
- Inputs `tareMass`, `loadMass` and `axleCount` of a vehicle, which no rule reads: the planner makes
  the train's gross mass of them (viaferra#1307).
- `rr:edgePart` and `rr:vehiclePart`: a rule over records says what each side has. The raised pantographs
  finding now gives the number, distance and speed the track allows and those of the train
  (viaferra#1306).
- `rr:unnamedValue` and `rr:messageWhenUnnamed`: where a track accepts a TSI pantograph head and one more
  by a code that ERA's list doesn't have, a train with a third head is for the infrastructure manager
  to check (level B) instead of refused (viaferra#1156).
- `rr:notApplicableValue`: "NOT APPLICABLE" written as the current at standstill counts as RINF's own
  statement, not as a missing value (viaferra#1126).
- `rr:designLimit` and `rr:messageWhenDesignLimit`: a pantograph that stays below the track's stated
  maximum contact wire height but reaches the TSI's maximum design height (6.2 m; 5.3 m from
  250 km/h; 6.8 m on 1520 and 1524 mm) gives level C instead of E (viaferra#1312).
- `rr:whenSlower`, `rr:forService` and `rr:messageWhenSlower`: a passenger train above the speed that
  RINF gives with the track's load capability is for the infrastructure manager to check (level B), no
  longer an operational fail (level C). Freight stays level C (viaferra#1083).

### Changed
- A track without wires has no raised pantographs requirement to miss: the rule doesn't apply there
  (viaferra#1126).
- Hungary's energy supply code `N` on lines without wires counts as "not electrified" (viaferra#827).
- A contact strip that ERATV only calls "Carbon", or another word that doesn't say which kind of
  carbon, is for the infrastructure manager to check (level B) instead of refused (viaferra#1248).
- ERATV's "Autonomous", "Not Fitted", "hybrid" and "None (for hauled passenger vehicles and special
  vehicles)" count as "not electrified" for a train: no power supply check (viaferra#1291).
- The three names of the 1950 mm Type 1 pantograph head fit each other (viaferra#1290).
- One of a vehicle's temperature ranges is enough, and every vehicle needs one; before, each range
  had to cover the track's (viaferra#1286).
- `rr:unknownValue` also covers a vehicle's value: supplies that no contact line has, seven ERATV
  names that are no train protection, and "ETCS under construction" (viaferra#1291, viaferra#1293).

## [1.3.0] - 2026-12-26

### Added
- `rr:noCheckValue` and `rr:noCheckReason`: a track that states only RSC-EU-0 or ESC-EU-0 asks for
  no radio or ETCS system compatibility check, so the rule is not applicable there; before, a train
  with another RSC or ESC failed (viaferra#1091).
- `rr:BrakeFitted` ("Fitted, use not stated") for the magnetic track brake and the eddy current
  brake, and `rr:forPathValue`: what ERATV's plain true or false stands for (viaferra#1008).
- `rr:groupNoneReason`: the sentence for a track that asks for none of a group's systems.
- `rr:leavesToGroup`: ETCS level NTC and level 0 say nothing about the national system, so they no
  longer stand in for class B. A cab with NTC and ASFA fails on a track with NTC and TBL1+; where
  the track names no class B system the result is unknown (viaferra#1238).
- `rr:messageWhenEmpty`: a train that states its class B systems and leaves ETCS empty is unknown
  on a line with only ETCS, with a sentence that asks for the ETCS level (viaferra#1233).
- `rr:withoutTrackLabel`: a track with ETCS level N says "no ETCS" in a finding instead of the
  code 10.

### Changed
- A track that says "None" for class B radio asks for no class B radio, so a train with one no
  longer fails there. GSM-R decides on its own, and a track without an RSC asks for no radio
  (viaferra#1047).
- `fireCategory` takes ERATV's answers for freight locomotives, on-track machines and "not
  applicable": a tunnel's category for passenger trains asks nothing of them (viaferra#1008).
- `minimumHorizontalRadius`: a radius under 20 m says nothing, like 0 (viaferra#1017).
- `pantographHead`: ERATV's "1800 mm" head is RINF's "1800 mm (NO,SE)", and "none" in RINF's list
  of heads is no value (viaferra#1039). Nor are the codes 50, 60 and 80, which ERA's list does not
  have: a track that states only those, as most in Switzerland do, is unknown and no longer fails.
- A vehicle without a value no longer hides a fail: where the vehicles that have one already fail a
  rule, the rule fails, and it is not checked everywhere else. Before, one missing value on the
  locomotive meant that an overloaded wagon was not checked at all (viaferra#994).
- `axleLoad` is checked next to the line category when the axle load is above what the train's own
  category allows, such as 25 t with D4 (22.5 t). New term: `rr:upTo` (viaferra#996).

### Fixed
- The text of the service input: without a service the freight train length is checked, and freight
  on high-speed lines is not. It said that every rule applies.

## [1.2.0] - 2026-12-25

### Added
- The rules explorer has examples for every rule: a page per rule with a table of trains against
  tracks, its special cases and the reason of each result (`/all-rules`). "Try a train", "One rule
  at a time" and "How it works" are pages of their own; old links still work.
- `rule:trafficCode`, freight on high-speed lines: a train entered as freight fails, operationally,
  on a track with the TSI traffic code P1 and no freight code. A track for 250 km/h or more
  without any code is unknown for freight, and so is one with P1 only that RINF puts on the core
  freight network. Other trains are not concerned (viaferra#864). New
  terms: `rr:trafficCodes` and `rr:valueFrom`.
- `scripts/checker.py` checks a rule with every construct of docs/rules.md, on TripleTrail, and
  `tests/test_checker.py` runs all cases of `rules/tests` with it. Until now only ViaFerra ran them.
- `rr:mayMatch` and `rr:messageWhenMaybe`: a vehicle value that names the family of the track's
  value but not the version makes the result unknown. On `protectionLegacySystem`: a cab with
  "PZB" or "INDUSI/PZB" is unknown on a PZB 90 track, and one with an STM for the track's system
  is unknown there, no longer a fail (viaferra#861).
- `rr:fitsInCountry`, on `protectionLegacySystem`: a cab with PZB 90 passes on an INDUSI I60 track in
  Croatia, Romania and Slovenia, which accept it according to ERA's list of class B systems
  (viaferra#861). Not the other way round, and not in other countries.
- `rr:trackNoneReason`, on `protectionLegacySystem`: a track that says it has no class B train
  protection asks for none, so the rule is not applicable there and no longer refuses a train.
  Where the track also has ETCS level N, 0 or NTC, it asks for no train protection at all. A track
  without a value stays unknown, and a level 2 track still needs ETCS (viaferra#862).
- `rr:valueAlias` on `protectionLegacySystem` for five ERATV names of systems that RINF lists too,
  such as "Indusi/PZB (PZB 90 I60R)" for PZB 90, each with ERA's list of class B systems as source.
- `protectionLegacySystem` reads two values of ERA's list "Other Protection Control and Warnings",
  which some tracks use: "None" asks for no class B system (Switzerland, Sweden, Spain), and "ASFA" is
  the ASFA of the cab (Spain). The list's other values still match nothing, because on tracks they
  name systems of other countries (viaferra#995, viaferra#1015).
- `contactStripMaterial`: strips of a material that the TSI permits (plain carbon, impregnated
  carbon, carbon with additive material) are unknown, no longer a fail, on a track whose list
  lacks that material, because RINF does not say that the track refuses it. Copper, cladded
  copper and the other materials still fail there. ERATV's "Impregnated carbon with additive material"
  is both of RINF's names for it (viaferra#1121).
- `rr:noLimitFor`: `raisedPantographs` no longer limits a train with one raised pantograph by the
  track's limits for two or more; a limit for one still holds (viaferra#918).
- `rr:noneReason`: why a rule with `compat:noneValue` does not concern a train that has that
  value. On `energySupplySystem` and `contactLineSystemType`: the train has its own energy supply.
  No result changes.

### Changed
- `lineCategory`, `axleLoad`, `massPerMetre` and `raisedPantographs`: a speed of 0 in RINF means
  that no speed is given. The record applies at any speed, where it was "compatible up to 0 km/h";
  on a track that also has a record with a real speed the result can be unknown (viaferra#820).
- Sentences that read badly once the values were filled in are reworded: `energySupplySystem`,
  `raisedPantographs`, `etcsLevel`, `safeConsistLength`, `magneticBrake`, `eddyCurrentBrake`,
  `regenerativeBrake` and `fireCategory`. `raisedPantographs` no longer has `{edge}`, which was a
  bare list of counts and distances. The comment of `etcsLevel` says that a train without ETCS is
  not compatible where ETCS is the only system. No result changes.
- Test cases use codes from ERA's lists where they had made-up ones.
- The vocabulary and rules pages and Turtle files are on https://rules.viaferra.eu only (`/ns`,
  `/rules`), and the w3id.org redirects point there. GitHub Pages is no longer used.
- The rules explorer takes its sentences from `rules.ttl` and the names of power supplies, gauges
  and profiles from ERA (`ontology/era-labels.ttl`, `scripts/era_labels.py`). Its own sentences
  are marked "Explanation".

### Fixed
- The rules explorer used ERA's code for 1524 mm as 1668 mm, so it showed 1520 mm and Iberian
  wagons as fitting each other's track. 1668 mm now has its own code, 1524 mm is a separate
  example, and the build stops when an example has no expected result. The rules were right.

## [1.1.1] - 2026-12-23

### Added
- The rules explorer has a canonical address, `robots.txt`, a sitemap and a real 404 page.

### Fixed
- `energySupplySystem`: a contact line of type "Not electrified" that also says its energy supply
  system does not apply is not electrified again, instead of unknown. v1.1.0 read about 20,000
  running tracks without wires that way (DE 8,422, FR 5,190, CZ 2,466, PL 1,697, SK 1,524), so an
  electric train could be routed over them. The new `rr:over era:notApplicable` on an
  `rr:impliedValue` says which RINF statement it still applies over (Matdata-eu/viaferra#792).

## [1.1.0] - 2026-12-21

### Added
- `rr:whenNotApplicable rr:Unknown`, the counterpart of `rr:whenMissing`: a track that states the
  rule's parameter not applicable is unknown for the rule rather than not applicable
  (Matdata-eu/viaferra#698).
- The rules explorer at https://rules.viaferra.eu (`explorer/`, `scripts/explorer.py`,
  docs/explorer.md): a static site on Cloudflare Pages that shows the rules in plain words, with
  a train builder, one-rule tables and every rule's cases, and in SHACL mode the shapes
  TripleTrail compiles each rule to for the example train and its SHACL report. The examples run
  on TripleTrail (the `tripletrail` Python package) at build time.

### Changed
- An `rr:impliedValue` applies only where RINF states nothing about the parameter the rule reads:
  a value, `era:notApplicable` or `era:notYetAvailable` there beats it (Matdata-eu/viaferra#698).
  A contact line of type "Not electrified" whose energy supply system is not yet available is now
  unknown for `energySupplySystem`, not a failure (1,619 MÁV contact lines in electrified
  stations).
- `energySupplySystem`: a contact line that says its type does not apply no longer means "not
  electrified", and one that says its energy supply system does not apply is unknown
  (`rr:whenNotApplicable rr:Unknown`). On PROD both appear only on placeholder tracks that deny
  every parameter, the gauge too: 435 in NL, 412 IT, 241 FI, 2 LV (viaferra#698).
- `wheelSetGauge`: a track that states its gauge does not apply is unknown, not not applicable
  (`rr:whenNotApplicable rr:Unknown`): the same placeholder tracks and Germany's 19,225 "auf
  Anfrage" tracks (viaferra#698).
- `wheelSetGauge`: 1520 mm and 1524 mm wheelsets fit each other's track (`rr:alsoFits`), with
  test cases for both directions (Matdata-eu/viaferra#697).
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
