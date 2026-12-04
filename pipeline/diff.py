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
import unicodedata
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


# Characters that change the bytes of a text but not what a reader sees:
# zero-width spaces/joiners, bidirectional marks and embeddings, BOM, soft hyphen.
INVISIBLE = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u200e\u200f"
                                   "\u202a\u202b\u202c\u202d\u202e"
                                   "\u2066\u2067\u2068\u2069\ufeff"))


def norm(o):
    """Literal as a reader sees it: NFC, invisible characters dropped,
    no-break spaces as spaces, whitespace collapsed."""
    if not isinstance(o, Literal) or o.datatype is not None:
        return o
    t = unicodedata.normalize("NFC", str(o)).translate(INVISIBLE)
    t = " ".join(t.replace("\u00a0", " ").split())
    return Literal(t, lang=o.language)


def normalised(triples: set[tuple]) -> set[tuple]:
    return {(s, p, norm(o)) for s, p, o in triples}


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


def first_difference(a: str, b: str, width: int = 30) -> tuple[str, str]:
    """The two texts around the first position where they differ."""
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    lo = max(0, i - width)
    cut = lambda t: ("…" if lo else "") + t[lo:i + width] + ("…" if i + width < len(t) else "")
    return cut(a), cut(b)


def describe_change(old: set[tuple], new: set[tuple]) -> list[str]:
    """Changed triples of one property, compared as a reader sees them.
    A text replaced by another text with the same subject, predicate and
    language is shown once, around its first difference."""
    gone, came = normalised(old) - normalised(new), normalised(new) - normalised(old)
    key = lambda t: (t[0], t[1], t[2].language if isinstance(t[2], Literal) else None)
    new_by_key = defaultdict(list)
    for t in came:
        new_by_key[key(t)].append(t)
    lines, paired = [], set()
    for t in sorted(gone, key=lambda t: (str(t[0]), str(t[1]))):
        subj = str(t[0]).rsplit("/whs/", 1)[-1]
        mates = [m for m in new_by_key.get(key(t), []) if m not in paired]
        if (isinstance(t[2], Literal) and t[2].datatype is None and len(mates) == 1
                and len(str(t[2])) > 60):
            m = mates[0]; paired.add(m)
            a, b = first_difference(str(t[2]), str(m[2]))
            lang = f"@{t[2].language}" if t[2].language else ""
            lines.append(f"      ~ {subj}  {short(t[1])}{lang}")
            lines.append(f"          was: {a}")
            lines.append(f"          now: {b}")
        else:
            lines.append(f"      - {subj}  {short(t[1])}  {short(t[2])}")
    for t in sorted(came - paired, key=lambda t: (str(t[0]), str(t[1]))):
        subj = str(t[0]).rsplit("/whs/", 1)[-1]
        lines.append(f"      + {subj}  {short(t[1])}  {short(t[2])}")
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
    common = sorted(set(old) & set(new), key=int)
    differ = [i for i in common if old[i] != new[i]]
    # changed as a reader sees it; the rest differ only in invisible characters
    # or whitespace (they still go into the delta, which must be exact)
    changed = [i for i in differ if normalised(old[i]) != normalised(new[i])]
    cosmetic = [i for i in differ if i not in set(changed)]

    stamp = date.today().isoformat()
    OUT.mkdir(exist_ok=True)
    lines = [f"diff {old_path} -> {new_path} ({stamp})",
             f"added:   {len(added)}", f"removed: {len(removed)}",
             f"changed: {len(changed)}",
             f"cosmetic only (invisible characters or whitespace): {len(cosmetic)}", ""]
    lines += [f"+ {i}  {name(new[i], i)}" for i in added]
    lines += [f"- {i}  {name(old[i], i)}" for i in removed]
    for i in changed:
        lines.append(f"~ {i}  {name(new[i], i)}")
        lines += describe_change(old[i], new[i])
    log = OUT / f"changelog-{stamp}.txt"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:6]))
    print(f"-> {log}")

    if not (added or removed or differ):
        print("No changes - no delta written.")
        return

    parts = [f"# WHS-KG delta {stamp}: {old_path} -> {new_path}",
             "# SPARQL 1.1 Update for the core named graph.", ""]
    dels = set().union(set(), *(old[i] for i in removed + differ))
    ins = set().union(set(), *(new[i] for i in added + differ))
    if dels:
        parts.append(f"DELETE DATA {{ GRAPH <{CORE}> {{\n{nt(dels)}\n}} }} ;\n")
    if ins:
        parts.append(f"INSERT DATA {{ GRAPH <{CORE}> {{\n{nt(ins)}\n}} }}\n")
    delta = OUT / f"delta-{stamp}.ru"
    delta.write_text("\n".join(parts), encoding="utf-8")
    print(f"-> {delta}")


if __name__ == "__main__":
    main()
