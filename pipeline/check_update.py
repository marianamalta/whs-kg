"""Step 0 - Has the UNESCO export changed since the last run?

Downloads the current syndication export (via extract.py) and compares a hash
of its CONTENT with the hash stored in authority/export-content.sha256. The XLS
file is regenerated on every download, so byte comparison is useless: the
export is normalised (rows sorted by id_no, columns in a fixed order, values as
text) before hashing.

Only the hash is kept in the repository, never the export itself, so the
check works without republishing UNESCO data (see DATA_LICENSE.md).

* unchanged -> the new download is deleted;            prints "changed=false"
* changed   -> the new hash is stored, the snapshot kept; prints "changed=true"

When run inside GitHub Actions the result is also written to $GITHUB_OUTPUT,
so the workflow can skip the rest of the pipeline when nothing changed.

    python check_update.py          # download and compare
    python check_update.py --init   # store the hash of the newest local
                                    # snapshot in data/raw/ (no download)
    python check_update.py --force  # download and rebuild even if unchanged
                                    # (after a change to the pipeline or to
                                    # the authority files)
"""
import hashlib
import os
import sys
from pathlib import Path

import pandas as pd

RAW = Path("data/raw")
HASH_FILE = Path("authority/export-content.sha256")


def content_hash(csv_path: Path) -> str:
    df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
    df = df.reindex(sorted(df.columns), axis=1)
    df = df.sort_values(by=["id_no"] + [c for c in df.columns if c != "id_no"])
    return hashlib.sha256(df.to_csv(index=False).encode("utf-8")).hexdigest()


def store(h: str, source: Path) -> None:
    HASH_FILE.write_text(f"{h}  {source.name}\n", encoding="utf-8")


def stored_hash() -> str | None:
    if not HASH_FILE.exists():
        return None
    return HASH_FILE.read_text("utf-8").split()[0]


def init() -> None:
    snaps = sorted(RAW.glob("whc-sites-*.csv"))
    if not snaps:
        sys.exit(f"No snapshot in {RAW}: run extract.py first.")
    store(content_hash(snaps[-1]), snaps[-1])
    print(f"stored hash of {snaps[-1].name} in {HASH_FILE}")


def main(force: bool = False) -> bool:
    import extract  # downloads the export into data/raw/

    new_csv = extract.main()
    new_xls = new_csv.with_suffix(".xls")
    if new_xls.exists():
        new_xls.unlink()  # keep only the diffable CSV snapshot
    new_h, old_h = content_hash(new_csv), stored_hash()
    if old_h == new_h and force:
        print(f"unchanged (hash {new_h[:12]}), rebuild forced")
        return True
    if old_h == new_h:
        new_csv.unlink()
        print(f"unchanged (hash {new_h[:12]})")
        return False
    store(new_h, new_csv)
    print("no stored hash: treating as changed" if old_h is None
          else f"CHANGED: export content differs from the last run -> {new_csv.name}")
    return True


if __name__ == "__main__":
    if "--init" in sys.argv:
        init()
        sys.exit(0)
    changed = main(force="--force" in sys.argv)
    print(f"changed={'true' if changed else 'false'}")
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a", encoding="utf-8") as fh:
            fh.write(f"changed={'true' if changed else 'false'}\n")
    sys.exit(0)
