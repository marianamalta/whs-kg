# Changes

## Data releases

Each merge of an update pull request publishes a release tagged
`v2.0.YYYYMMDD`. Its changelog and SPARQL Update delta are kept in
`changes/`.

### v2.0.20261205 — World Heritage List after the 48th Committee session (2026)

* Rebuilt from the UNESCO export of December 2026: 1,273 properties
  (+25 new, none removed; 991 cultural, 240 natural, 42 mixed),
  100 danger-listing events (+6), 1,177 Wikidata links, 33,763 triples.
* Danger types assigned for the six new danger listings (sites 299, 940,
  1411, 1808, 1809, 1810) in `pipeline/authority/danger_types.csv`.
* Sites 155 and 205 now carry `schema:version 2` ("bis"): UNESCO corrected
  their malformed `rev_bis` values ("-552", "-257") in its own export, so
  the manual overrides in `clean.py` were removed.
* 40 properties have no coordinates in this export (one in July 2026), so
  they have no point in the graph.
* SHACL: only the expected violation (site 148, no State Party in the source).
* Pipeline: reconciliation keeps hand-curated TGN identifiers and hand-chosen
  Wikidata items for ambiguous sites; the changelog separates real changes
  from invisible-character changes; the update workflow can force a rebuild
  after a pipeline fix.
* Changelogs: `changes/changelog-2026-12-04.txt` (List update) and
  `changes/changelog-2026-12-05.txt` (sites 155 and 205).

### v2.0.20261204

* First release of MAP 2.0 (see below), built from the July 2026 export:
  1,248 properties, 94 danger-listing events.

## 2.0.0 (MAP 2.0) — resubmission to ACM JOCCH

Data model (requires regenerating the graph with `pipeline/build_graph.py`):

* DCMI Metadata Terms declared as the **primary target vocabulary** of the profile.
* New element set `https://w3id.org/whs/terms/` (`vocab/whs-terms.ttl`) with
  three refinements of DCMI terms and one class:
  `whs:stateParty` ⊑ `dcterms:spatial`, `whs:region` ⊑ `dcterms:spatial`,
  `whs:justification` ⊑ `dcterms:description`, `whs:criterionJustification`
  ⊑ `dcterms:relation`, class `whs:CriterionJustification`.
* `edm:country` → `whs:stateParty` (EDM is no longer used).
* `dcterms:spatial` (region) → `whs:region`, with values from a new SKOS
  scheme of the five World Heritage regions (`vocab/whs-regions.ttl`,
  `https://w3id.org/whs/region/…`) mapped to dereferenceable UNESCO Thesaurus
  concepts; the MAP 1.0 microthesaurus URIs (`mt7.x`) did not dereference.
* `schema:description` (justification) → `whs:justification`; justifications
  segmented by criterion markers ("Criterion (ii): …") are also published as
  structured `whs:CriterionJustification` nodes.
* `dbo:areaTotal` is now `xsd:decimal` in square metres (was `xsd:double` in
  hectares), matching the DBpedia definition and avoiding exponential notation.
* **Bug fix:** criterion (i) used `wd:Q15911738` (a hydroelectric power
  station) instead of `wd:Q23038972`; affected the 264 properties meeting
  criterion (i) in release 1.x.
* New `dcterms:source` link from each site to its official page
  `https://whc.unesco.org/en/list/{id_no}`.

New resources:

* `pipeline/whs-shapes.ttl` — the SHACL shapes (missing from the 1.x repository).
* `alignment/whs-alignment.ttl` — RDFS/OWL alignment axioms.
* `alignment/whs-mappings.sssom.tsv` — SSSOM mapping set (vocabulary alignment worksheet).
* `alignment/crm-view.rq` — CONSTRUCT producing a CIDOC CRM-conformant view.
* `pipeline/build_views.py` — builds the entailed and CRM views and a TriG file for the endpoint.
* `queries/` — SPARQL queries for the competency questions.
* `endpoint/` — Fuseki deployment and proposed w3id rules for per-entity dereferencing.
* `docs/PROFILE.md` — user documentation of the profile.
* `docs/whs-shapes.ttl`, `docs/vocab/` — copies of the shapes and vocabulary in the
  folder served by GitHub Pages, so that `https://w3id.org/whs/shapes`, `/terms/` and
  `/region/` resolve; `build_views.py` refreshes them on every build.

Maintenance:

* `pipeline/check_update.py` + `.github/workflows/check-unesco-update.yml`:
  weekly content-based check of the UNESCO export (only a content hash is
  stored in the repository); on change, full rebuild, a changelog and a SPARQL
  Update delta computed from the published graph (`diff.py`, kept in `changes/`),
  and a pull request for review.
* `.github/workflows/release.yml`: a release (and Zenodo version DOI) when a
  reviewed update is merged; the maintainer reloads the endpoint (`endpoint/README.md`).
* Properties removed from the List keep resolvable URIs (named graph
  `.../graph/removed`, `dcterms:valid` interval).
* `pipeline/run_queries.py`: runs the competency questions of the paper.

## 1.0.1 — initial submission
