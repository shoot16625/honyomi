import json
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
MANIFESTS = [
    ".antigravity-plugin/plugin.json",
    ".claude-plugin/plugin.json",
    ".codex-plugin/plugin.json",
    ".cursor-plugin/plugin.json",
    ".devin-plugin/plugin.json",
    ".kimi-plugin/plugin.json",
    "gemini-extension.json",
]


@pytest.mark.parametrize("path", MANIFESTS)
def test_every_agent_gets_the_released_version(path):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    manifest = json.loads((ROOT / path).read_text())
    assert (manifest["name"], manifest["version"]) == (project["name"], project["version"])
