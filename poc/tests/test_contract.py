"""隔離コンテナ内の共通受入試験。候補ごとの失敗を xfail にしない。"""
import json
import os
from pathlib import Path
import subprocess
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
VCS = {"vcstool": "/opt/vcstool/bin/vcs", "vcs2l": "/opt/vcs2l/bin/vcs"}
ANSIBLE = "/opt/ansible/bin/ansible-playbook"


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    # 誤ってホストから実行しない。Docker専用ユーザーと固定配置を要求。
    if os.geteuid() == 0 or os.environ.get("HOME") != "/home/poc" or ROOT != Path("/opt/poc"):
        pytest.fail("PoC は専用の非rootコンテナ内でのみ実行可能")
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    for k, folder in {"XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data",
                      "XDG_STATE_HOME": "state", "XDG_CACHE_HOME": "cache",
                      "MISE_CONFIG_DIR": "mise-config", "MISE_DATA_DIR": "mise-data",
                      "MISE_STATE_DIR": "mise-state", "MISE_CACHE_DIR": "mise-cache"}.items():
        monkeypatch.setenv(k, str(tmp_path / folder))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_AUTHOR_NAME", "PoC")
    monkeypatch.setenv("GIT_AUTHOR_EMAIL", "poc@example.invalid")
    monkeypatch.setenv("GIT_COMMITTER_NAME", "PoC")
    monkeypatch.setenv("GIT_COMMITTER_EMAIL", "poc@example.invalid")
    monkeypatch.setenv("ANSIBLE_NOCOLOR", "1")
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0")
    return tmp_path


def run(args, cwd, data=None):
    t = time.monotonic()
    result = subprocess.run(args, cwd=cwd, input=data, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    print(f"{time.monotonic() - t:.3f}s rc={result.returncode}: {args[0]} {args[1:]}\n{result.stdout}")
    return result


def ok(args, cwd, data=None):
    r = run(args, cwd, data)
    assert r.returncode == 0, r.stdout
    return r.stdout.strip()


def git(cwd, *args):
    return ok(["git", *args], cwd)


def state(path):
    if path.is_symlink():
        return ("link", os.readlink(path), path.lstat().st_ino, path.lstat().st_mtime_ns)
    if path.is_file():
        return ("file", path.read_bytes(), path.stat().st_mode, path.stat().st_mtime_ns)
    if path.is_dir():
        return ("dir", tuple((str(p.relative_to(path)), state(p)) for p in sorted(path.iterdir())))
    return ("absent",)


def trust(root):
    ok(["mise", "trust", str(root / "mise.toml")], root)


def link_command(candidate, root, src, dst, plan=False):
    if candidate == "baseline":
        # 現行 dotfiles-vim の ln -sfn レシピを抽出した最小再現。
        # 全コンポーネントの setup 実測とは区別する。
        (root / "Makefile").write_text(".PHONY: setup\nsetup:\n\tln -sfn \"$(SRC)\" \"$(DST)\"\n")
        return run(["make", *(["-n"] if plan else []), "setup", f"SRC={src}", f"DST={dst}"], root)
    if candidate == "ansible":
        return run([ANSIBLE, "-i", "localhost,", "-c", "local",
                    str(ROOT / "candidates/links.yml"), "-e",
                    json.dumps({"source_path": str(src), "target_path": str(dst)}),
                    *(["--check", "--diff"] if plan else [])], root)
    (root / "mise.toml").write_text("[dotfiles]\n" + json.dumps(str(dst)) +
                                   " = { source = " + json.dumps(str(src)) + ', mode = "symlink" }\n')
    trust(root)
    return run(["mise", "dot", "apply", *(["--dry-run"] if plan else [])], root)


@pytest.mark.parametrize("candidate", ["baseline", "ansible", "mise"])
@pytest.mark.parametrize("kind", ["file", "directory"])
def test_link_apply_repeat_plan_and_drift(sandbox, candidate, kind):
    src = sandbox / "source"
    dst = sandbox / "home" / "target"
    if kind == "file":
        src.write_text("desired")
    else:
        src.mkdir()
        (src / "settings").write_text("desired")
    unrelated = dst.parent / "unmanaged"
    unrelated.write_text("preserve")
    before = state(dst.parent)
    assert link_command(candidate, sandbox, src, dst, plan=True).returncode == 0
    assert state(dst.parent) == before
    assert link_command(candidate, sandbox, src, dst).returncode == 0
    assert dst.is_symlink() and dst.resolve() == src
    after = state(dst)
    assert link_command(candidate, sandbox, src, dst).returncode == 0
    assert state(dst) == after, "再適用でリンクが作り直された"
    dst.unlink()
    assert link_command(candidate, sandbox, src, dst).returncode == 0
    assert dst.is_symlink() and dst.resolve() == src
    assert unrelated.read_text() == "preserve"


@pytest.mark.parametrize("candidate", ["baseline", "ansible", "mise"])
@pytest.mark.parametrize("kind", ["file", "directory", "wrong_link", "dangling_link"])
def test_unmanaged_target_conflict(sandbox, candidate, kind):
    src, dst = sandbox / "source", sandbox / "home" / "target"
    src.write_text("desired")
    other = sandbox / "other"
    if kind == "file":
        dst.write_text("user data")
    elif kind == "directory":
        dst.mkdir()
        (dst / "user").write_text("user data")
    else:
        if kind == "wrong_link":
            other.write_text("user data")
        dst.symlink_to(other)
    before = state(dst)
    other_before = state(other)
    result = link_command(candidate, sandbox, src, dst)
    assert state(dst) == before, "未管理ターゲットが変化した"
    assert state(other) == other_before, "リンク先のデータが変化した"
    assert result.returncode != 0, "競合を成功として報告した"


@pytest.mark.parametrize("candidate", ["baseline", "ansible", "mise"])
def test_missing_source(sandbox, candidate):
    src, dst = sandbox / "absent", sandbox / "home" / "target"
    result = link_command(candidate, sandbox, src, dst)
    assert state(dst) == ("absent",)
    assert result.returncode != 0


def origin(root):
    remote = root / "origin"
    remote.mkdir()
    git(remote, "init", "-b", "main")
    (remote / "tracked").write_text("one")
    git(remote, "add", "tracked")
    git(remote, "commit", "-m", "one")
    first = git(remote, "rev-parse", "HEAD")
    (remote / "tracked").write_text("two")
    git(remote, "commit", "-am", "two")
    second = git(remote, "rev-parse", "HEAD")
    return remote, first, second


def import_repo(candidate, root, remote, sha):
    dest = root / "components"
    dest.mkdir(exist_ok=True)
    if candidate in VCS:
        # JSON は YAML のサブセット。vcs import に標準入力で渡す。
        data = json.dumps({"repositories": {"sample": {"type": "git", "url": str(remote), "version": sha}}})
        return run([VCS[candidate], "import", str(dest)], root, data)
    (root / "mise.toml").write_text("[bootstrap.repos]\n" +
        json.dumps(str(dest / "sample")) + " = { url = " + json.dumps(str(remote)) +
        ", ref = " + json.dumps(sha) + " }\n")
    trust(root)
    return run(["mise", "bootstrap", "repos", "apply", "--yes"], root)


@pytest.mark.parametrize("candidate", ["vcstool", "vcs2l", "mise"])
def test_exact_git_checkout_and_replay(sandbox, candidate):
    remote, first, second = origin(sandbox)
    assert import_repo(candidate, sandbox, remote, first).returncode == 0
    checkout = sandbox / "components/sample"
    assert git(checkout, "rev-parse", "HEAD") == first
    assert import_repo(candidate, sandbox, remote, first).returncode == 0
    assert git(checkout, "rev-parse", "HEAD") == first
    assert import_repo(candidate, sandbox, remote, second).returncode == 0
    assert git(checkout, "rev-parse", "HEAD") == second


@pytest.mark.parametrize("candidate", ["vcstool", "vcs2l", "mise"])
@pytest.mark.parametrize("condition", ["dirty", "untracked", "branch", "wrong_origin"])
def test_git_local_work_protection(sandbox, candidate, condition):
    remote, first, second = origin(sandbox)
    assert import_repo(candidate, sandbox, remote, first).returncode == 0
    checkout = sandbox / "components/sample"
    if condition == "dirty":
        (checkout / "tracked").write_text("local edit")
    elif condition == "untracked":
        (checkout / "local").write_text("local data")
    elif condition == "branch":
        git(checkout, "switch", "-c", "user-work")
        (checkout / "tracked").write_text("local commit")
        git(checkout, "commit", "-am", "local")
    else:
        git(checkout, "remote", "set-url", "origin", str(sandbox / "different"))
    def identity():
        return (git(checkout, "rev-parse", "HEAD"), git(checkout, "rev-parse", "--abbrev-ref", "HEAD"),
                git(checkout, "status", "--porcelain"), git(checkout, "remote", "get-url", "origin"),
                state(checkout / "tracked"), state(checkout / "local"))
    before = identity()
    result = import_repo(candidate, sandbox, remote, second)
    assert identity() == before, "ローカル作業またはリモート設定が変化した"
    assert result.returncode != 0, "競合を成功として報告した"
