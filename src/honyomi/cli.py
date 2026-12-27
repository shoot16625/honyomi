"""Command-line entry point."""

import argparse
import sys
from pathlib import Path

from honyomi.constants import ANALYSIS_FPS
from honyomi.errors import HonyomiError
from honyomi.ocr import run_ocr
from honyomi.pages import extract_pages
from honyomi.spreads import find_spreads, measure
from honyomi.workspace import Workspace


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.run(args)
    except HonyomiError as error:
        print(f"honyomi: {error}", file=sys.stderr)
        return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="honyomi")
    commands = parser.add_subparsers(required=True)
    frames = commands.add_parser("frames", help="extract page images from a video")
    frames.add_argument("video", type=Path)
    frames.set_defaults(run=_frames)
    ocr = commands.add_parser("ocr", help="transcribe the page images")
    ocr.add_argument("video", type=Path)
    ocr.set_defaults(run=_ocr)
    return parser


def _workspace(args: argparse.Namespace) -> Workspace:
    video = args.video.expanduser().resolve()
    if not video.is_file():
        raise HonyomiError(f"Video not found: {video}")
    return Workspace(video)


def _frames(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    spreads = find_spreads(*measure(ws.video), fps=ANALYSIS_FPS)
    if not spreads:
        raise HonyomiError("No spread was held still long enough. Pause longer on each spread.")
    pages = extract_pages(ws.video, spreads, ws)
    print(f"{len(spreads)} spreads, {len(pages)} page images in {ws.pages}")
    for number, spread in enumerate(spreads, 1):
        print(f"  {number:03d}  {spread.start:.1f}-{spread.end:.1f}s, using {spread.best:.1f}s")
    print(f"Check {ws.work}/contact_sheet_*.jpg for missing or repeated spreads")
    return 0


def _ocr(args: argparse.Namespace) -> int:
    output = run_ocr(_workspace(args))
    text = output.read_text(encoding="utf-8")
    print(f"{text.count('## ')} pages, {text.count('[?] ')} doubtful lines in {output}")
    return 0
