"""Build the history file of one data release (no dependencies).

    python release_graph.py DATE TAG WHS_NT OUT_NQ [--previous DATE] [--export FILE]

    python release_graph.py 2026-12-05 v2.0.20261205 ../docs/whs.nt \
        out/release-2026-12-05.nq --previous 2026-12-04 \
        --export authority/export-content.sha256

Writes an N-Quads file with
  * the core graph of the release (docs/whs.nt) in the named graph
      <https://w3id.org/whs/release/DATE>
  * the description of the release in the default graph (the catalogue of
    releases): version of <https://w3id.org/whs/dataset>, date, tag, size,
    profile it conforms to, previous release (prov:wasRevisionOf), and the
    UNESCO export it was built from (pav:retrievedFrom / pav:retrievedOn; the
    retrieval date is read from the snapshot name in export-content.sha256).

Each release adds one such file to the history dataset (/whs-history on the
endpoint; see endpoint/README.md). Only the core graph is kept: the entailed
and CRM views can be rebuilt from it with build_views.py.
"""
import argparse
import re
import sys
from pathlib import Path

BASE = "https://w3id.org/whs/"
DCT = "http://purl.org/dc/terms/"
DCAT = "http://www.w3.org/ns/dcat#"
VOID = "http://rdfs.org/ns/void#"
OWL = "http://www.w3.org/2002/07/owl#"
PROV = "http://www.w3.org/ns/prov#"
PAV = "http://purl.org/pav/"
RDF_TYPE = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
XSD = "http://www.w3.org/2001/XMLSchema#"
DATE_RE = r"\d{4}-\d{2}-\d{2}"


def release(date: str) -> str:
    return f"<{BASE}release/{date}>"


def export_date(path: Path | None) -> str | None:
    """Retrieval date of the UNESCO export, from 'HASH  whc-sites-YYYY-MM-DD.csv'."""
    if path is None or not path.exists():
        return None
    m = re.search(rf"whc-sites-({DATE_RE})", path.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("date"), ap.add_argument("tag")
    ap.add_argument("nt", type=Path), ap.add_argument("out", type=Path)
    ap.add_argument("--previous", help="date of the previous release (YYYY-MM-DD)")
    ap.add_argument("--export", type=Path, help="authority/export-content.sha256")
    a = ap.parse_args()
    for d in (a.date, a.previous):
        if d is not None and not re.fullmatch(DATE_RE, d):
            sys.exit(f"dates must be YYYY-MM-DD, got {d!r}")

    g = release(a.date)
    n = 0
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.nt.open(encoding="utf-8") as src, a.out.open("w", encoding="utf-8", newline="\n") as dst:
        for line in src:
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if not line.endswith(" ."):
                sys.exit(f"not an N-Triples line: {line[:80]}")
            dst.write(f"{line[:-2]} {g} .\n")
            n += 1

        desc = [
            (RDF_TYPE, f"<{VOID}Dataset>"),
            (RDF_TYPE, f"<{DCAT}Dataset>"),
            (f"{DCT}isVersionOf", f"<{BASE}dataset>"),
            (f"{DCT}issued", f'"{a.date}"^^<{XSD}date>'),
            (f"{OWL}versionInfo", f'"{a.tag}"'),
            (f"{VOID}triples", f'"{n}"^^<{XSD}integer>'),
            (f"{DCT}conformsTo", f"<{BASE}profile>"),
            (f"{DCAT}landingPage", f"<https://github.com/marianamalta/whs-kg/releases/tag/{a.tag}>"),
            (f"{PAV}retrievedFrom", "<https://whc.unesco.org/en/syndication>"),
            (f"{DCT}rights", '"Copyright \u00a9 1992\u20132026 UNESCO/World Heritage Centre. All rights reserved. Licence pending."@en'),
        ]
        if a.previous:
            desc.append((f"{PROV}wasRevisionOf", release(a.previous)))
        ed = export_date(a.export)
        if ed:
            # PAV gives xsd:dateTime as range; only the day is known, so midnight UTC.
            desc.append((f"{PAV}retrievedOn", f'"{ed}T00:00:00Z"^^<{XSD}dateTime>'))
        for p, o in desc:
            dst.write(f"{g} <{p}> {o} .\n")
    print(f"{a.out}: {n} triples in {g}"
          + (f", revision of {a.previous}" if a.previous else "")
          + (f", export retrieved {ed}" if ed else ", export date unknown"))


if __name__ == "__main__":
    main()
