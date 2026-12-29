"""Three tests for the project itself. Put your own beside them."""

import importlib
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_packages_import():
    for name in ("llm", "sourcebook", "groundtruth"):
        importlib.import_module(name)


def test_env_example_has_placeholders_only():
    lines = (ROOT / ".env.example").read_text().splitlines()
    values = dict(line.split("=", 1) for line in lines if line.strip() and not line.startswith("#"))
    empty = values["ANTHROPIC_API_KEY"].strip() == ""  # so that pytest never prints what stands there
    assert empty, "never put a real key in .env.example"
    assert values["LLM_MODEL"].strip(), "the model ID comes from configuration"


def test_env_is_gitignored(tmp_path):
    """An empty folder, our .gitignore: is .env hidden?"""
    shutil.copy(ROOT / ".gitignore", tmp_path)
    git(tmp_path, "init", "-q")
    hidden = git(tmp_path, "check-ignore", ".env") == 0
    assert hidden, "Git would take your .env along"


def git(folder, *words):
    """Git without your personal settings. 0 means yes."""
    plain = ["git", "-c", f"core.excludesFile={os.devnull}"]
    return subprocess.run([*plain, *words], cwd=folder).returncode
