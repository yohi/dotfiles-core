"""固定済み公開8リポジトリの取得と HEAD 検証。構築は実行しない。"""
import json
import os
from pathlib import Path
import subprocess
import tempfile

import yaml

ROOT = Path(__file__).resolve().parent
if os.geteuid() == 0 or os.environ.get("HOME") != "/home/poc" or ROOT != Path("/opt/poc"):
    raise SystemExit("専用コンテナ内でのみ実行可能")
lock = ROOT / "repos.lock.yaml"
expected = yaml.safe_load(lock.read_text())["repositories"]
with tempfile.TemporaryDirectory(prefix="dotfiles-snapshot-") as d:
    dest = Path(d)
    with lock.open() as stream:
        subprocess.run(["/opt/vcs2l/bin/vcs", "import", str(dest)], stdin=stream, check=True, timeout=600)
    actual = {name: subprocess.check_output(["git", "-C", str(dest / name), "rev-parse", "HEAD"],
                                           text=True, timeout=30).strip() for name in expected}
    print(json.dumps({"expected": {n: v["version"] for n, v in expected.items()}, "actual": actual}, indent=2))
    if any(actual[n] != v["version"] for n, v in expected.items()):
        raise SystemExit("固定SHA不一致")
