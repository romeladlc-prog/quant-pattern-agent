"""Check that files copied verbatim from other projects still match upstream.

    python tools/check_reuse.py [REF ...]

Compares the git blob of every copy listed in docs/reuse_index.json with the
upstream blob recorded there, in each REF (default HEAD). Offline. A copy that
is absent from a REF is reported, not failed: copies live on several branches.
Exit code 1 if any copy was modified without updating the index.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def blob_at(ref: str, path: str) -> str | None:
    subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    line = subprocess.run(["git", "ls-tree", ref, "--", path], cwd=ROOT, check=True,
                          capture_output=True, text=True).stdout
    return line.split()[2] if line else None


def main(refs: list[str]) -> int:
    copies = json.loads((ROOT / "docs/reuse_index.json").read_text(encoding="utf-8"))["copies"]
    modified = 0
    for ref in refs:
        for copy in copies:
            found = blob_at(ref, copy["path"])
            state = "absent" if found is None else "identical" if found == copy["blob"] else "MODIFIED"
            modified += state == "MODIFIED"
            print(f"{ref}  {state:<9}  {copy['path']}")
    return 1 if modified else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["HEAD"]))
