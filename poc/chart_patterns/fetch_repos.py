"""Clone the audited repositories at their pinned SHA into an external folder.

    python poc/chart_patterns/fetch_repos.py /path/outside/quant [--all]
"""
import json
from pathlib import Path
import subprocess
import sys


def main():
    target = Path(sys.argv[1]).resolve()
    config = json.loads((Path(__file__).parent / "repos.json").read_text())
    names = config["repos"] if "--all" in sys.argv else config["needed_by_poc"]
    for name in names:
        repo, sha = config["repos"][name]
        folder = target / name
        if not folder.exists():
            subprocess.run(["git", "clone", "-q", f"https://github.com/{repo}", str(folder)], check=True)
        subprocess.run(["git", "-C", str(folder), "checkout", "-q", sha], check=True)
        print(name, sha)


if __name__ == "__main__":
    main()
