"""Run external tools."""

import subprocess
from pathlib import Path

from honyomi.errors import HonyomiError


def run_tool(command: list[str], log: Path) -> None:
    """Run a command, keeping its output in a log file."""
    log.parent.mkdir(parents=True, exist_ok=True)
    try:
        with log.open("w") as output:
            result = subprocess.run(command, stdout=output, stderr=subprocess.STDOUT, check=False)
    except FileNotFoundError:
        raise not_installed(command[0]) from None
    if result.returncode != 0:
        raise HonyomiError(f"{Path(command[0]).name} failed. See {log}")


def not_installed(tool: str) -> HonyomiError:
    return HonyomiError(f"{tool} is not installed. Run: honyomi doctor")
