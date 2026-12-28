"""Command-line entry point."""

import argparse
import sys
from pathlib import Path

from honyomi.constants import ANALYSIS_FPS, DOUBT_MARK, DOWNLOAD_NOTICE, NARRATION_LANGUAGES
from honyomi.environment import Problem, check, install
from honyomi.errors import HonyomiError
from honyomi.ocr import run_ocr
from honyomi.pages import extract_pages
from honyomi.reading import write_draft
from honyomi.scan import write_scan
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
    frames.add_argument(
        "--horizontal",
        action="store_true",
        help="read left pages first, for left-to-right text",
    )
    frames.set_defaults(run=_frames)
    ocr = commands.add_parser("ocr", help="transcribe the page images")
    ocr.add_argument("video", type=Path)
    ocr.add_argument("--language", default="ja", help="language of the book, such as en or fr-FR")
    ocr.set_defaults(run=_ocr)
    draft = commands.add_parser("draft", help="turn the transcript into a script for a reading")
    draft.add_argument("video", type=Path)
    draft.add_argument("--force", action="store_true", help="replace an existing reading.txt")
    draft.set_defaults(run=_draft)
    pdf = commands.add_parser("pdf", help="make a PDF from the page images")
    pdf.add_argument("video", type=Path)
    pdf.add_argument("--force", action="store_true", help="replace an existing PDF")
    pdf.set_defaults(run=_pdf)
    speech = commands.add_parser("speak", help="narrate summary.txt or reading.txt")
    speech.add_argument("video", type=Path)
    speech.add_argument("--reading", action="store_true", help="narrate reading.txt instead")
    speech.add_argument("--voice", help="a description for Japanese, or a Kokoro voice name")
    _add_narration_language(speech)
    speech.add_argument("--force", action="store_true", help="replace existing audio")
    speech.set_defaults(run=_speak)
    doctor = commands.add_parser("doctor", help="check the required tools and models")
    _add_narration_language(doctor)
    doctor.set_defaults(run=_doctor)
    setup = commands.add_parser("setup", help="install the tools for Japanese narration")
    setup.add_argument("--yes", action="store_true", help="start the download")
    setup.set_defaults(run=_setup)
    return parser


def _add_narration_language(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--language", choices=NARRATION_LANGUAGES, default="ja", help="language of the narration"
    )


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
    pages = extract_pages(ws.video, spreads, ws, args.horizontal)
    print(f"{len(spreads)} spreads, {len(pages)} page images in {ws.pages}")
    for number, spread in enumerate(spreads, 1):
        print(f"  {number:03d}  {spread.start:.1f}-{spread.end:.1f}s, using {spread.best:.1f}s")
    for doubt in describe_doubts(motion, found, fps=ANALYSIS_FPS):
        print(f"  Check {doubt}")
    print(f"Check {ws.work}/contact_sheet_*.jpg for missing or repeated spreads")
    return 0


def _ocr(args: argparse.Namespace) -> int:
    output = run_ocr(_workspace(args), args.language)
    text = output.read_text(encoding="utf-8")
    print(f"{text.count('## ')} pages, {text.count('[?] ')} doubtful lines in {output}")
    return 0


def _draft(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    text = write_draft(ws, args.force)
    print(f"{len(text)} characters, {text.count(DOUBT_MARK)} doubtful lines in {ws.reading.text}")
    return 0


def _pdf(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    count, searchable = write_scan(ws, args.force)
    note = "" if searchable else ", not searchable because honyomi ocr has not been run"
    print(f"{count} pages in {ws.scan}{note}")
    return 0


def _speak(args: argparse.Namespace) -> int:
    ws = _workspace(args)
    narration = ws.reading if args.reading else ws.summary
    transcribed = speak(ws, narration, args.language, args.voice, args.force)
    print(f"Audio: {narration.audio}")
    if transcribed:
        print(f"Compare {narration.heard} with {narration.text}")
    else:
        print(f"Readings were not checked. See {ws.work / 'transcription.log'}")
    return 0


def _doctor(args: argparse.Namespace) -> int:
    return _report(check(args.language))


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
