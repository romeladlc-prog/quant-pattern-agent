import importlib.util
import json
from pathlib import Path
import subprocess

spec = importlib.util.spec_from_file_location("check_reuse", Path(__file__).parents[1]/"tools/check_reuse.py")
check_reuse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_reuse)


def _commit(root, files):
    def git(*args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c",
                               "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                              cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    if not (root/".git").exists():
        git("init", "-q")
    git("rm", "-rfq", "--ignore-unmatch", ".")
    for name, text in files.items():
        (root/name).parent.mkdir(parents=True, exist_ok=True)
        (root/name).write_text(text, encoding="utf-8", newline="\n")
    git("add", "-A")
    git("commit", "-qm", "x", "--allow-empty")
    return {name: git("rev-parse", f"HEAD:{name}") for name in files}


def _states(root, copies):
    return [status for status, _ in check_reuse.check(root, "HEAD", copies)]


def test_index_copy_is_required_only_with_the_code_that_needs_it(tmp_path):
    blob = _commit(tmp_path, {"LICENSE": "mit\n", "code.py": "x\n"})["LICENSE"]
    copies = [{"path": "LICENSE", "blob": blob, "needed_by": ["code.py"]}]
    assert _states(tmp_path, copies) == ["ok"]
    _commit(tmp_path, {"LICENSE": "changed\n", "code.py": "x\n"})
    assert _states(tmp_path, copies) == ["MODIFIED"]
    _commit(tmp_path, {"code.py": "x\n"})
    assert _states(tmp_path, copies) == ["MISSING"]
    _commit(tmp_path, {"other.py": "x\n"})
    assert _states(tmp_path, copies) == ["absent"]


def test_every_manifest_file_must_be_present_and_unmodified(tmp_path):
    blob = _commit(tmp_path, {"poc/visual/src/a.ts": "a\n"})["poc/visual/src/a.ts"]
    manifest = json.dumps({"sources": [{"files": {"src/a.ts": {"action": "literal", "blob": blob}}}]})
    _commit(tmp_path, {check_reuse.MANIFEST: manifest, "poc/visual/src/a.ts": "a\n"})
    assert _states(tmp_path, []) == ["ok"]
    _commit(tmp_path, {check_reuse.MANIFEST: manifest, "poc/visual/src/a.ts": "b\n"})
    assert _states(tmp_path, []) == ["MODIFIED"]
    _commit(tmp_path, {check_reuse.MANIFEST: manifest})
    assert _states(tmp_path, []) == ["MISSING"]
