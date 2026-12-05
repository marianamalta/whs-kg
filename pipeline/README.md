# WHS Knowledge Graph Pipeline

Reproducible pipeline that turns the official UNESCO World Heritage syndication
export into the five-star RDF knowledge graph described in the paper
(*WHS-KG: A FAIR Linked Data Resource for the UNESCO World Heritage List, Built with a Data-Driven Metadata Application Profile*).

## Design

Scripts compute what is deterministic; humans curate small **authority files**
for what is editorial; the pipeline **flags gaps instead of guessing**.

| Step | Script | Output |
|------|--------|--------|
| 0. Check (automatic, weekly) | `check_update.py` | `authority/export-content.sha256` updated, and a new `data/raw/` snapshot kept, only if the export's content changed (`--init` stores the hash of the newest local snapshot; `--force` rebuilds even if unchanged) |
| 1. Extract | `extract.py` | `data/raw/whc-sites-<date>.csv` (dated snapshot) |
| 2. Clean (paper 4.1) | `clean.py` | `data/clean/sites.json` |
| 3. Reconcile | `reconcile.py` | `authority/*.csv` + `authority/review_needed.txt` |
| 3b. Curate (optional) | `curate.py` | `authority/curation_todo.txt`, `authority/danger_types_todo.csv` |
| 4. Build & validate | `build_graph.py` | `out/whs.ttl`, `out/whs.nt`, `out/stats.txt`, SHACL report |
| 4 · incremental (optional) | `build_graph.py --incremental` | same outputs, but patches the existing graph — only added/changed sites are rebuilt |
| 4b. Ablation (optional) | `ablate_cleaning.py` | prints SHACL violations with cleaning on vs. off (paper Table 6) |
| 5. Diff | `diff.py` | `out/changelog-<date>.txt`, `out/delta-<date>.ru` (SPARQL UPDATE patch); run before copying the new dumps to `docs/` |
| 7. Competency questions | `run_queries.py` | `out/cq-results.txt`, `out/cq11-criteria-differences.csv` |
| 6. Views | `build_views.py` | `out/whs-entailed.nt` (RDFS entailments), `out/whs-crm.nt` (CIDOC CRM view), `out/whs-all.trig` (named graphs for the SPARQL endpoint) |

`curate.py` is a helper for the editorial work, not a build step: it reads the
cleaned data plus the authority files and lists everything that still blocks a
fully conformant graph — danger-listed sites without a type, ISO codes without a
Getty TGN id, and region strings missing from `regions.csv`. It also writes
`danger_types_todo.csv`, a fill-in sheet pre-populated with every danger-listed
site (complete the `label` column, then replace `danger_types.csv` with it).
The graph builds without it; run it after each `reconcile.py` to see what needs
hand-curation before the next `build_graph.py`.

`ablate_cleaning.py` is the reproducibility script for the paper's ablation
study (Table 6). It rebuilds the graph directly from the raw export with the
cleaning operations disabled — but reconciliation and the MAP mapping held fixed
— and validates both that and the cleaned `out/whs.ttl`, printing a before/after
count of SHACL violations broken down by constraint. It reuses `build_graph.py`,
so run it from this folder after `build_graph.py` has produced `out/whs.ttl`.

## Automatic updates

`.github/workflows/check-unesco-update.yml` runs `check_update.py` every
Monday. If the content of the UNESCO export changed, it runs the whole
pipeline and opens a pull request (`unesco-update`) with the rebuilt dumps,
the SHACL report, the changelog and the curation list. Review it, complete
the curation if needed (e.g. `authority/danger_types.csv`), and merge:
`.github/workflows/release.yml` then publishes a release (Zenodo archiving, with a new version DOI per
release, will resume once the data licence is settled) and the maintainer reloads the endpoint from it (`endpoint/README.md`).

After a change to the pipeline or to the authority files (with no change in
the export), run the workflow by hand with **Rebuild even if the UNESCO export
has not changed** ticked (`check_update.py --force`): it rebuilds the graph
from the current export and opens the same kind of pull request.

The workflow does not need the UNESCO export in the repository (it is not
published until UNESCO authorizes it, see `DATA_LICENSE.md`): the change check
uses only the stored content hash (`authority/export-content.sha256`), and the
changelog compares the published `docs/whs.ttl` with the new build. The
changelog and the delta of each update are kept in `../changes/`.

Properties that disappear from the export (removed from the List) are never
deleted: `build_graph.py` keeps their last description in
`out/whs-removed.ttl` (named graph `.../graph/removed`) with
`dcterms:valid "<inscribed>/<removed>"`, so their URIs keep resolving.
Optional `authority/removed.csv` (`id_no,year_removed,note`) sets the official
removal year.

## Authority files (in `authority/`)

- `wikidata_sites.csv` - id_no -> Wikidata QID, fetched deterministically via
  **P757 (World Heritage Site ID)**. Rebuilt by `reconcile.py`; review only the
  rows flagged as missing/duplicated.
- `states_tgn.csv` - ISO 3166-1 alpha-2 -> Wikidata QID -> **P1667 (Getty TGN ID)**.
  Rebuilt by `reconcile.py`; human-check once, then commit.
- `regions.csv` - the five WH regions -> UNESCO Thesaurus microthesauri
  (`mt7.x`). Hand-curated; never overwritten by scripts.
- `danger_types.csv` - id_no -> UNESCO Thesaurus threat concept. Hand-curated
  (editorial judgement, see paper Limitations); unmapped sites are emitted
  without `dcterms:subject` so that **SHACL validation reports them** as
  curation gaps.

## Setup

    # Linux/macOS
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt

    # Windows (PowerShell)
    python -m venv .venv
    .venv\Scripts\Activate.ps1
    pip install -r requirements.txt

## Run

    python extract.py       # downloads the syndication export
    python clean.py         # applies the ten cleaning operations of 4.1
    python reconcile.py     # refreshes authority files, reports gaps
    python curate.py        # optional: checklist of authority gaps to hand-fill
    python build_graph.py   # writes Turtle/N-Triples, validates, prints stats
    python build_graph.py --incremental  # patch existing out/whs.ttl instead of full rebuild
    python ablate_cleaning.py  # optional: SHACL violations, cleaning on vs. off (Table 6)
    python diff.py          # changelog + SPARQL UPDATE delta: ../docs/whs.ttl -> out/whs.ttl
    python build_views.py   # entailed + CIDOC CRM views, TriG for the endpoint

`diff.py` compares the published graph (`../docs/whs.ttl`) with the new build
(`out/whs.ttl`), so run it before copying the new dumps to `docs/`. For each
property it reports whether it was **added** (`+`), **removed** (`-`), or
**changed** (`~`), listing the removed and added triples of the property, its
danger events and its criterion justifications. Texts are compared as a reader
sees them (Unicode NFC, invisible characters such as bidirectional marks and
zero-width spaces ignored, whitespace collapsed): properties whose texts differ
only in such characters are counted separately as *cosmetic*, and an edited
long text is shown once, around its first difference. The delta file still
contains every byte-level change. The
full rebuild remains the canonical dump; the delta file lets a triple store
hosting the graph be updated in place, and the changelog documents exactly what
each World Heritage Committee session changed.

`build_graph.py --incremental` avoids rebuilding the whole graph: it loads the
existing `out/whs.ttl`, then (using the two latest snapshots) removes the
triples of removed/changed sites and re-emits only the added/changed ones. It
assumes `out/whs.ttl` reflects the previous snapshot, and falls back to a full
rebuild if there is no existing graph or fewer than two snapshots. Statistics
and SHACL validation run on the resulting graph either way.

`build_graph.py` prints the statistics block used in the paper's Results
section (triple count, site/danger-event counts, TGN/Wikidata link counts) and
runs pySHACL against `whs-shapes.ttl` (MAP 2.0 shapes, with the element set
`../vocab/whs-terms.ttl` as ontology graph). See `../docs/PROFILE.md` for the
profile documentation and `../CHANGES.md` for the changes from MAP 1.0.

## Notes

- Endpoints used: Wikidata Query Service (`query.wikidata.org/sparql`).
  Getty TGN IDs are obtained *via Wikidata* (P1667), avoiding fuzzy matching
  against Getty's own endpoint.
- Every run is a dated snapshot; re-run after each World Heritage Committee
  session to refresh the graph (paper future-work item i).
- Entry versions (`SUFFIX_VERSION` in `clean.py`): the original (unsuffixed)
  entry is version 0 and is left implicit (no `schema:version` triple); a
  revision is materialised as `rev` = 1, `bis` = 2, `ter` = 3, `quater` = 4,
  `quinquies` = 5.

## Licence

- **Code** (the pipeline scripts and SHACL shapes): MIT — see [`LICENSE`](LICENSE).
- **Vocabulary, region scheme, alignment, documentation:** CC BY 4.0.
- **Data** derived from the UNESCO export: licence pending UNESCO/WHC
  authorization — see [`DATA_LICENSE.md`](DATA_LICENSE.md).

Copyright © 1992 - 2026 UNESCO/World Heritage Centre. All rights reserved.
The records are derived from the official UNESCO World Heritage Centre
syndication export (https://whc.unesco.org) and are not endorsed by UNESCO.

## How to cite

See [`CITATION.cff`](CITATION.cff).
