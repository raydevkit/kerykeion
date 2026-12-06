import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or not shutil.which("git") or not shutil.which("bash"),
    reason="the hook needs git and bash",
)


def clean_env():
    # A real pre-push hook exports GIT_DIR and the like: inherited, they would point the fixture's git at the developer's repo.
    if not shutil.which("git"):
        return dict(os.environ)
    names = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"], check=True, capture_output=True, text=True, cwd=tempfile.gettempdir()
    ).stdout.split()
    return {name: value for name, value in os.environ.items() if name not in names}


ENV = clean_env()


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True, env=ENV).stdout.strip()


def commit(repo, message):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / ".githooks").mkdir(parents=True)
    (repo / "kerykeion").mkdir()
    shutil.copy(Path(__file__).parent.parent / ".githooks" / "pre-push", repo / ".githooks" / "pre-push")
    (repo / "pyproject.toml").write_text('[tool.mypy]\nfiles = "kerykeion"\n', encoding="utf-8")
    (repo / ".gitignore").write_text("__pycache__/\n.mypy_cache/\n", encoding="utf-8")
    (repo / "kerykeion" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "README.md").write_text("# Tiny\n", encoding="utf-8")
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "pre-push test")
    git(repo, "config", "user.email", "pre-push@test")
    git(repo, "config", "commit.gpgsign", "false")
    commit(repo, "first")
    return repo


def push(repo):
    """Runs the hook with the line git gives it when HEAD is pushed over the commit before it."""
    head = git(repo, "rev-parse", "HEAD")
    before = git(repo, "rev-parse", "HEAD~1")
    return subprocess.run(
        ["bash", ".githooks/pre-push", "origin", "repo"],
        check=False,
        cwd=repo,
        env=dict(ENV, PYTHON=sys.executable, KERYKEION_HOOK_SKIP_TESTS="1"),
        input=f"refs/heads/topic {head} refs/heads/topic {before}\n",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def test_docs_only_push_skips_the_checks(repo):
    (repo / "README.md").write_text("# More\n", encoding="utf-8")
    commit(repo, "docs")

    result = push(repo)

    assert result.returncode == 0
    assert "no code changed (docs only), checks skipped" in result.stdout


def test_deleted_python_file_runs_the_checks(repo):
    (repo / "kerykeion" / "gone.py").write_text("X = 1\n", encoding="utf-8")
    commit(repo, "add")
    (repo / "kerykeion" / "gone.py").unlink()
    commit(repo, "delete")

    result = push(repo)

    assert result.returncode == 0
    assert "checks skipped" not in result.stdout
    assert "KERYKEION_HOOK_SKIP_TESTS=1, the tests did not run" in result.stdout


def test_file_replaced_by_a_dangling_symlink_is_code(repo):
    (repo / "kerykeion" / "legacy.py").write_text("X = 1\n", encoding="utf-8")
    commit(repo, "file")
    (repo / "kerykeion" / "legacy.py").unlink()
    (repo / "kerykeion" / "legacy.py").symlink_to("gone.py")
    commit(repo, "symlink")

    result = push(repo)

    assert result.returncode == 1
    assert "checks skipped" not in result.stdout
    assert "pre-push: py_compile FAILED" in result.stdout


@pytest.fixture
def hook_git_dir(tmp_path, monkeypatch):
    # GIT_DIR as a real pre-push hook exports it.
    path = tmp_path / "hook-git-dir"
    monkeypatch.setenv("GIT_DIR", str(path))
    # ENV was computed at the import, without GIT_DIR: computed again with it set, or the test passes without the filtering.
    monkeypatch.setattr(sys.modules[__name__], "ENV", clean_env())
    return path


# hook_git_dir is asked for first, so GIT_DIR is in os.environ while the repo fixture builds its repo.
def test_git_vars_of_a_running_hook_are_not_inherited(hook_git_dir, repo):
    (repo / "kerykeion" / "new.py").write_text("X = 1\n", encoding="utf-8")
    commit(repo, "code")

    assert push(repo).returncode == 0
    assert not hook_git_dir.exists()
