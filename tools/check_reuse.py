"""Check that files copied verbatim from other projects still match upstream.

    python tools/check_reuse.py [REF ...]

Reads the git tree of each REF (default HEAD). Offline. Two sources:

* docs/reuse_index.json: a copy may be absent only while none of the files in
  its ``needed_by`` exist, because copies live on several branches.
* poc/visual/vendor-manifest.json, when REF has it: every file must be present
  with the recorded blob.

Exit code 1 if a copy was modified, or is missing where it is needed.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
INDEX = "docs/reuse_index.json"
MANIFEST = "poc/visual/vendor-manifest.json"


def tree(root: Path, ref: str) -> dict[str, str]:
    """Path -> blob for every file in ``ref``."""
    out = subprocess.run(["git", "ls-tree", "-r", "-z", "--full-tree", ref], cwd=root, check=True,
                         capture_output=True, text=True, encoding="utf-8").stdout
    return {path: meta.split()[2] for meta, path in (line.split("\t", 1) for line in out.split("\0") if line)}


def state(expected: str, found: str | None, needed: bool) -> str:
    if found is None:
        return "MISSING" if needed else "absent"
    return "ok" if found == expected else "MODIFIED"


def check(root: Path, ref: str, copies: list[dict]) -> list[tuple[str, str]]:
    files = tree(root, ref)
    rows = [(state(c["blob"], files.get(c["path"]), any(p in files for p in c["needed_by"])), c["path"])
            for c in copies]
    if MANIFEST in files:
        text = subprocess.run(["git", "show", f"{ref}:{MANIFEST}"], cwd=root, check=True,
                              capture_output=True, text=True, encoding="utf-8").stdout
        base = MANIFEST.rsplit("/", 1)[0]
        for source in json.loads(text)["sources"]:
            for name, entry in source["files"].items():
                path = f"{base}/{name}"
                rows.append((state(entry["blob"], files.get(path), True), path))
    return rows


def main(refs: list[str]) -> int:
    copies = json.loads((ROOT / INDEX).read_text(encoding="utf-8"))["copies"]
    failed = False
    for ref in refs:
        rows = check(ROOT, ref, copies)
        for status, path in rows:
            if status != "ok":
                print(f"{ref}  {status:<8}  {path}")
        print(f"{ref}  {sum(s == 'ok' for s, _ in rows)} of {len(rows)} copies present and unmodified")
        failed |= any(s in ("MODIFIED", "MISSING") for s, _ in rows)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["HEAD"]))
