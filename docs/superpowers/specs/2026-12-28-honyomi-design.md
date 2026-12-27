# Honyomi design

Status: approved

## Purpose

For people who want to read a book but lack the time: film yourself flipping through the pages, then
listen to a summary while doing something else. It runs on a Claude subscription, with no
pay-as-you-go API usage.

## Goals

- Give Claude Code a video path, get a summary script and an audio file
- Never skip a spread silently; always report pages that could not be read
- Never add anything to the summary that is not in the book

## Non-goals (first version)

- Reading the full text aloud
- An iPhone app, a Mac app, or a web service
- Platforms other than Apple Silicon Macs
- Guaranteed accuracy for horizontally typeset books (they are not blocked)

## Anti-goals

- Committing photographed pages, book text, scripts, or audio. Test material is original writing
- Encouraging people to clone a real person's voice. The Irodori-TTS model card also forbids it
  without explicit consent

## Approaches

| Approach | Pros | Cons |
|---|---|---|
| **Claude Code skill + Python scripts (chosen)** | Runs on the subscription; Claude reads images and summarizes | Requires Claude Code |
| CLI on the Claude API | Standalone | Billed separately from the subscription |
| Mac app | Easiest to use | Heavy to build; needs another way to summarize |

## Usage

```
/honyomi ~/Downloads/book.mov
```

This creates `book_honyomi/` next to the video:

- `summary.m4a`: the narrated summary
- `summary.txt`: the narration script
- `work/`: selected frames and OCR results, for checking; safe to delete

The default voice is a calm, low-pitched middle-aged male narrator. Describe another voice in words
to change it.

## Pipeline

Scripts do the mechanical work. Claude does the work that needs judgment.

1. **Select frames (script)**
   - Treat bursts of motion as page turns, and each interval between them as one spread
   - Derive the threshold from the motion distribution of the whole video. A fixed threshold failed
     on handheld footage
   - Pick the sharpest frame of each spread and split it into left and right pages
   - Build a contact sheet, which Claude checks for missing and duplicate spreads
2. **Transcribe (script + Claude)**
   - Run NDLOCR-Lite on every page
   - Claude reads the result and looks at the image only where the text does not make sense
   - Check the order using page numbers and sentence continuity
3. **Write the script (Claude)**
   - Write for the ear: short sentences, no reliance on symbols or parentheses
   - Keep the author's opinions distinct from statements of fact
   - Report any pages that could not be read
4. **Narrate (script + Claude)**
   - Synthesize with Irodori-TTS v5 Small
   - Transcribe the audio back and set it beside the script. Claude looks for likely misreadings
   - Ignore homophones. Rewrite suspicious words in hiragana and regenerate at most once

## Measurements (2026-12-28, M2 Max, a 10-page video)

- NDLOCR-Lite: 13 seconds for 12 images
- Irodori-TTS: 1 min 51 s for 5 minutes of audio, including model loading
- A fixed threshold found only 3 of 5 spreads
- Page curvature garbled the first few OCR lines on right-hand pages; Claude could read them from the
  images
- For two historical terms, the transcript of the audio differed from the script. Whether they were
  really misread is unconfirmed

## Dependencies and licenses

Honyomi itself is MIT licensed. Tools and models are not bundled; they are fetched on first use.

| Dependency | Use | License |
|---|---|---|
| ffmpeg | Video and audio conversion | Installed by the user with Homebrew |
| NDLOCR-Lite 2.0.0 | OCR | CC BY 4.0; the layout model is also subject to the DINOv3 license |
| Irodori-TTS v5 Small | Speech synthesis (about 4.4 GB) | MIT, plus ethical restrictions |
| mlx-whisper with a quantized large-v3-turbo | Checking readings | Not stated on the model page; confirm before release |

Irodori-TTS is installed from its repository, so pin it to a commit. Its audio carries an inaudible
watermark when the watermark model is available. The README states this and credits the dependencies.

The first download is large: show the size and ask before starting.

## Privacy and copyright

- OCR, speech synthesis, and speech recognition run entirely on the Mac
- Book text and some page images are sent to Claude for summarizing. The README says so
- Honyomi is for private use with books you own. Sharing the resulting audio or scripts is not a
  supported use

## Verification

- Frame selection: test with synthetic videos and a short video of printed original text. The number
  of spreads must match
- Synthetic videos cover handheld shake, different flipping speeds, and hands in the frame
- End to end: a private video, kept out of the repository, must yield all 5 spreads and an audio file

## Left to the builder

- How exactly to derive the threshold, and how to find the gutter between pages
- Script boundaries and file layout
- Packaging as a Claude Code plugin
