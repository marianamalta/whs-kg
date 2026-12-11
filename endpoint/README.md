# Public SPARQL endpoint of the WHS knowledge graph

The graph is served read-only by Apache Jena Fuseki on institutional
infrastructure (INESC TEC):

    https://w3id.org/whs/sparql      (persistent address; redirects to the server)

| File | Purpose |
|---|---|
| `config.ttl` | Configuration of the `whs` dataset (TDB2, read-only, union default graph) |
| `config-history.ttl` | Configuration of the `whs-history` dataset (one named graph per release) |
| `w3id-htaccess.txt` | Redirection rules for https://github.com/perma-id/w3id.org/tree/master/whs |

## Named graphs

The default graph is the union of all named graphs.

| Graph | Content |
|---|---|
| `https://w3id.org/whs/graph/core` | the knowledge graph as built by the MAP |
| `https://w3id.org/whs/graph/entailed` | pre-computed RDFS entailments (DCMI / CRM / schema.org views of the local terms) |
| `https://w3id.org/whs/graph/crm` | CIDOC CRM-conformant view |
| `https://w3id.org/whs/graph/schema` | element set, region scheme, alignment axioms, SHACL shapes |
| `https://w3id.org/whs/graph/removed` | properties removed from the List (empty in the current release) |

Because the entailments are pre-computed, no reasoner is needed at query time:
a DCMI-only consumer queries `dcterms:spatial`, a CRM-only consumer queries the
`crm` graph.

## Re-creating the endpoint on another Fuseki server

1. Create the dataset from `config.ttl` (set `tdb2:location` first), either by
   copying it to `<FUSEKI_BASE>/configuration/whs.ttl` and restarting Fuseki,
   or through the admin API:

       curl -u admin:PASSWORD -H 'Content-Type: text/turtle' \
            --data-binary @config.ttl https://<host>/$/datasets

2. Load the release (the file `whs-all.trig` attached to each GitHub release,
   or `docs/whs-all.trig`):

       curl -u admin:PASSWORD -X PUT -H 'Content-Type: application/trig' \
            --data-binary @whs-all.trig https://<host>/whs/data

   The Fuseki web UI ("add data") does the same.

3. Make sure the write endpoint `/whs/data` requires authentication.

4. Point the `sparql`, `graph/` and entity rules of `w3id-htaccess.txt` to the
   new host (pull request to perma-id/w3id.org).

## Checks

    # all data, through the union default graph: 102,957 triples in release v2.0.20261205
    curl -H 'Accept: application/sparql-results+json' \
      --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }' \
      https://w3id.org/whs/sparql -L

    # writes are refused without authentication (expect 401)
    curl -i -X POST -H 'Content-Type: application/sparql-update' \
      --data 'INSERT DATA {}' https://<host>/whs/update

    # an entity as RDF (expect Turtle)
    curl -L -H 'Accept: text/turtle' https://w3id.org/whs/site/755

## Updating after a new release

A new release is published when a reviewed update pull request is merged
(see `pipeline/README.md`). The maintainer then reloads the dataset with
step 2 above (`PUT` replaces the whole dataset), so the endpoint always holds
exactly the latest release.

## History of the List

The `whs-history` dataset keeps every release, so that past states of the
List and the changes between Committee sessions can be queried. The `whs`
dataset keeps serving only the latest release.

    https://w3id.org/whs/history/sparql          SPARQL endpoint of the history
    https://w3id.org/whs/release/2026-12-05      core graph of one release
    https://w3id.org/whs/release                 catalogue of releases

| Graph | Content |
|---|---|
| default graph | catalogue: one `void:Dataset` per release: `dcterms:isVersionOf` the dataset, `dcterms:issued`, `owl:versionInfo` (tag), `void:triples`, `dcterms:conformsTo` the profile, `prov:wasRevisionOf` the previous release, `pav:retrievedFrom` / `pav:retrievedOn` the UNESCO export |
| `https://w3id.org/whs/release/YYYY-MM-DD` | core graph of the release of that day |

Each GitHub release has the file `release-YYYY-MM-DD.nq` attached
(built by `pipeline/release_graph.py`). After a release, add it with `POST`
(adds; earlier releases stay):

    curl -u admin:PASSWORD -X POST -H 'Content-Type: application/n-quads' \
         --data-binary @release-YYYY-MM-DD.nq https://<host>/whs-history/data

Create the dataset once from `config-history.ttl`, as in step 1 above.

Example: properties inscribed in one release but not in an earlier one

    PREFIX dcterms: <http://purl.org/dc/terms/>
    SELECT ?site ?title WHERE {
      GRAPH <https://w3id.org/whs/release/2026-12-05> { ?site dcterms:dateAccepted ?y ; dcterms:title ?title FILTER(lang(?title) = "en") }
      FILTER NOT EXISTS { GRAPH <https://w3id.org/whs/release/2026-12-04> { ?site dcterms:dateAccepted ?y0 } }
    }
