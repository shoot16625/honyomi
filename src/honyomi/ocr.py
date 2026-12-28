"""Transcribe page images with NDLOCR-Lite."""

import json
import shutil
import tempfile
from pathlib import Path

from honyomi import constants as c
from honyomi.errors import HonyomiError
from honyomi.process import run_tool
from honyomi.vision import recognize_page, resolve_language
from honyomi.workspace import Workspace


def run_ocr(ws: Workspace, language: str) -> Path:
    foreign = None if language.split("-")[0].lower() == "ja" else resolve_language(language)
    ws.transcript.unlink(missing_ok=True)
    pages = sorted(ws.pages.glob("*.jpg"))
    if not pages:
        raise HonyomiError("No page images yet. Run: honyomi frames VIDEO")
    log = ws.work / "ocr.log"
    if foreign:
        _recognize_foreign(pages, ws.ocr, foreign)
    else:
        recognize(ws.pages, ws.ocr, log)
    if not any(ws.ocr.glob("*.json")):
        raise HonyomiError(f"The OCR wrote no results. See {log}")
    ws.transcript.write_text(combine(ws.ocr, pages), encoding="utf-8")
    return ws.transcript


def recognize(images: Path, output: Path, log: Path) -> None:
    """Run NDLOCR-Lite through a plainly named folder: it treats [ ] in paths as a pattern."""
    shutil.rmtree(output, ignore_errors=True)
    with tempfile.TemporaryDirectory(prefix="honyomi-") as folder:
        source, results = Path(folder, "images"), Path(folder, "results")
        source.symlink_to(images, target_is_directory=True)
        results.mkdir()
        command = ["uvx", "--python", "3.13", "--from", c.NDLOCR_REQUIREMENT, "ndlocr-lite"]
        command += ["--sourcedir", str(source), "--output", str(results), "--json-only"]
        run_tool(command, log)
        shutil.copytree(results, output)


def _recognize_foreign(pages: list[Path], output: Path, language: str) -> None:
    shutil.rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)
    for page in pages:
        result = json.dumps({"contents": [recognize_page(page, language)]}, ensure_ascii=False)
        (output / f"{page.stem}.json").write_text(result, encoding="utf-8")


def combine(ocr_dir: Path, pages: list[Path]) -> str:
    """Join the results into one document with a section for every page."""
    sections = [f"## {page.stem}\n\n{_page_text(ocr_dir / f'{page.stem}.json')}" for page in pages]
    return "\n\n".join(sections) + "\n"


def _page_text(result: Path) -> str:
    if not result.exists():
        return c.MISSING_RESULT
    contents = json.loads(result.read_text(encoding="utf-8"))["contents"]
    lines = [line for block in contents for line in block if line["text"].strip()]
    return "\n".join(_marked(line) for line in lines) or c.NO_TEXT


def _marked(line: dict) -> str:
    return (
        line["text"] if line["confidence"] >= c.LOW_CONFIDENCE else f"{c.DOUBT_MARK} {line['text']}"
    )
