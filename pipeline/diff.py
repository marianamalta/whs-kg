"""Step 5 - What changed between the published graph and the new build?

Compares the previously published core graph (../docs/whs.ttl, which is in the
repository) with the graph just built (out/whs.ttl). Working on the graphs
rather than on the cleaned UNESCO snapshots means the step also runs where the
snapshots are not available (e.g., in GitHub Actions; see DATA_LICENSE.md).

Writes:

  out/changelog-<date>.txt   human-readable: properties added / removed /
                             changed, with the properties (predicates) that
                             changed, including their danger events and
                             criterion justifications
  out/delta-<date>.ru        SPARQL UPDATE patch for the core named graph:
                             DELETE DATA the old triples of removed/changed
                             properties, INSERT DATA the new ones. Kept as
                             provenance of what each update changed; the
                             endpoint itself is reloaded from the full dump.

    python diff.py                     # ../docs/whs.ttl -> out/whs.ttl
    python diff.py OLD.ttl NEW.ttl     # any two builds
"""
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from rdflib import Graph, Literal, URIRef

OLD = Path("..") / "docs" / "whs.ttl"
NEW = Path("out") / "whs.ttl"
OUT = Path("out")
CORE = "https://w3id.org/whs/graph/core"
TITLE = URIRef("http://purl.org/dc/terms/title")
# site/755, danger/755-1, justification/755-4  ->  755
OWNER = re.compile(r"^https://w3id\.org/whs/(?:site/(\d+)$|(?:danger|justification)/(\d+)-)")


def by_property(g: Graph) -> dict[str, set[tuple]]:
    """Group every triple under the World Heritage property it describes."""
    groups: dict[str, set[tuple]] = defaultdict(set)
    for s, p, o in g:
        m = OWNER.match(str(s))
        if m:
            groups[m.group(1) or m.group(2)].add((s, p, o))
    return groups


def name(triples: set[tuple], id_no: str) -> str:
    for s, p, o in triples:
        if (p == TITLE and str(s).endswith(f"/site/{id_no}")
                and isinstance(o, Literal) and o.language == "en"):
            return str(o)
    return "?"


def short(term) -> str:
    t = term.n3()
    return t if len(t) <= 70 else t[:69] + "…"


def describe_change(old: set[tuple], new: set[tuple]) -> list[str]:
    lines = []
    for label, sign, triples in (("removed", "-", old - new), ("added", "+", new - old)):
        for s, p, o in sorted(triples, key=lambda t: (str(t[0]), str(t[1]))):
            subj = str(s).rsplit("/whs/", 1)[-1]
            lines.append(f"      {sign} {subj}  {short(p)}  {short(o)}")
    return lines


def nt(triples: set[tuple]) -> str:
    return "\n".join(f"    {s.n3()} {p.n3()} {o.n3()} ." for s, p, o in sorted(triples))


def main() -> None:
    old_path, new_path = (Path(a) for a in sys.argv[1:3]) if len(sys.argv) > 2 else (OLD, NEW)
    for p in (old_path, new_path):
        if not p.exists():
            sys.exit(f"Missing {p}: build the graph first (build_graph.py).")
    old = by_property(Graph().parse(old_path))
    new = by_property(Graph().parse(new_path))

    added = sorted(set(new) - set(old), key=int)
    removed = sorted(set(old) - set(new), key=int)
    changed = [i for i in sorted(set(old) & set(new), key=int) if old[i] != new[i]]

    stamp = date.today().isoformat()
    OUT.mkdir(exist_ok=True)
    lines = [f"diff {old_path} -> {new_path} ({stamp})",
             f"added:   {len(added)}", f"removed: {len(removed)}",
             f"changed: {len(changed)}", ""]
    lines += [f"+ {i}  {name(new[i], i)}" for i in added]
    lines += [f"- {i}  {name(old[i], i)}" for i in removed]
    for i in changed:
        lines.append(f"~ {i}  {name(new[i], i)}")
        lines += describe_change(old[i], new[i])
    log = OUT / f"changelog-{stamp}.txt"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:5]))
    print(f"-> {log}")

    if not (added or removed or changed):
        print("No changes - no delta written.")
        return

    parts = [f"# WHS-KG delta {stamp}: {old_path} -> {new_path}",
             "# SPARQL 1.1 Update for the core named graph.", ""]
    dels = set().union(*(old[i] for i in removed + changed)) if (removed or changed) else set()
    ins = set().union(*(new[i] for i in added + changed)) if (added or changed) else set()
    if dels:
        parts.append(f"DELETE DATA {{ GRAPH <{CORE}> {{\n{nt(dels)}\n}} }} ;\n")
    if ins:
        parts.append(f"INSERT DATA {{ GRAPH <{CORE}> {{\n{nt(ins)}\n}} }}\n")
    delta = OUT / f"delta-{stamp}.ru"
    delta.write_text("\n".join(parts), encoding="utf-8")
    print(f"-> {delta}")


if __name__ == "__main__":
    main()
