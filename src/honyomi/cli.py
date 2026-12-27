"""Command-line entry point."""

import argparse
import sys
from pathlib import Path

from honyomi.constants import ANALYSIS_FPS, DEFAULT_VOICE, DOWNLOAD_NOTICE
from honyomi.environment import Problem, check, install
from honyomi.errors import HonyomiError
from honyomi.ocr import run_ocr
from honyomi.pages import extract_pages
from honyomi.speech import speak
from honyomi.spreads import Spread, describe_doubts, find_spreads, measure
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
    frames.add_argument(
        "--at",
        type=float,
        action="append",
        default=[],
        metavar="SECONDS",
        help="also use the frame at this time; can be repeated",
    )
    frames.set_defaults(run=_frames)
    ocr = commands.add_parser("ocr", help="transcribe the page images")
    ocr.add_argument("video", type=Path)
    ocr.set_defaults(run=_ocr)
    speech = commands.add_parser("speak", help="narrate summary.txt")
    speech.add_argument("video", type=Path)
    speech.add_argument("--voice", default=DEFAULT_VOICE, help="describe the voice, in Japanese")
    speech.add_argument("--force", action="store_true", help="replace existing audio")
    speech.set_defaults(run=_speak)
    doctor = commands.add_parser("doctor", help="check the required tools and models")
    doctor.set_defaults(run=_doctor)
    setup = commands.add_parser("setup", help="install the required tools and models")
    setup.add_argument("--yes", action="store_true", help="start the download")
    setup.set_defaults(run=_setup)
    return parser


def _workspace(args: argparse.Namespace) -> Workspace:
    video = args.video.expanduser().resolve()
    if not video.is_file():
        raise HonyomiError(f"Video not found: {video}")
    return Workspace(video)


def _frames(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    motion, sharpness = measure(ws.video)
    found = find_spreads(motion, sharpness, fps=ANALYSIS_FPS)
    added = [Spread(second, second, second) for second in args.at]
    spreads = sorted(found + added, key=lambda spread: spread.best)
    if not spreads:
        raise HonyomiError("No spread was held still long enough. Pause longer on each spread.")
    pages = extract_pages(ws.video, spreads, ws)
    print(f"{len(spreads)} spreads, {len(pages)} page images in {ws.pages}")
    for number, spread in enumerate(spreads, 1):
        print(f"  {number:03d}  {spread.start:.1f}-{spread.end:.1f}s, using {spread.best:.1f}s")
    for doubt in describe_doubts(motion, found, fps=ANALYSIS_FPS):
        print(f"  Check {doubt}")
    print(f"Check {ws.work}/contact_sheet_*.jpg for missing or repeated spreads")
    return 0


def _ocr(args: argparse.Namespace) -> int:
    output = run_ocr(_workspace(args))
    text = output.read_text(encoding="utf-8")
    print(f"{text.count('## ')} pages, {text.count('[?] ')} doubtful lines in {output}")
    return 0


def _speak(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    transcribed = speak(ws, args.voice, args.force)
    print(f"Audio: {ws.summary_audio}")
    if transcribed:
        print(f"Compare {ws.work / 'heard.txt'} with {ws.summary_text}")
    else:
        print(f"Readings were not checked. See {ws.work / 'transcription.log'}")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    return _report(check())


def _setup(args: argparse.Namespace) -> int:
    if not args.yes:
        print(DOWNLOAD_NOTICE)
        return 1
    return _report(install())


def _report(problems: list[Problem]) -> int:
    for problem in problems:
        print(f"Missing: {problem.name}. Fix: {problem.fix}")
    if not problems:
        print("Ready")
    return 1 if problems else 0
