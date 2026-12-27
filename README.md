# Honyomi

Film yourself flipping through a Japanese book, and listen to a summary of it.

Honyomi (本読み, "book reading") is a [Claude Code](https://claude.com/claude-code) skill for Macs. It
runs on your Claude subscription, without a separate API key.

```
/honyomi:honyomi ~/Downloads/book.mov
```

You get `summary.m4a` and its script, `summary.txt`, in `book_honyomi/` next to the video.

## How it works

1. Finds each spread in the video and picks its sharpest frame
2. Splits the pages, straightens curved columns, and reads them with NDLOCR-Lite
3. Claude repairs what the OCR got wrong and writes a summary meant for listening
4. Irodori-TTS narrates it, and speech recognition helps catch misread words

## Requirements

- A Mac with Apple Silicon
- [Claude Code](https://claude.com/claude-code)
- `brew install ffmpeg uv git`
- About 7 GB of free space for the tools and models, downloaded on first use after you agree
- About 4 MB of working space per spread, which you can delete afterwards

## Install

In Claude Code:

```
/plugin marketplace add shoot16625/honyomi
/plugin install honyomi@honyomi
```

Then ask for a summary of your video, or run `/honyomi:honyomi` with its path. To change the voice,
describe it: "in a soft, calm woman's voice".

## Filming tips

- Film in 4K, in good light, from straight above. A stand helps.
- Fill the frame with the book, and keep all four edges visible.
- Hold the right page flat, with your fingers on the margin.
- Pause about 4 seconds on each spread, and turn pages briskly.
- Check that the video is not sideways. iPhones can get this wrong when they point straight down.

## Limitations

- Made for vertically typeset Japanese books. Horizontal text is not well tested.
- Figures and maps are not described unless Claude looks at the page.
- Tested on a short video so far, not on a whole book. Long books use more of your Claude usage.
- It is a summary, and it can contain mistakes. Check the book before relying on a detail.

## Privacy and copyright

OCR, speech synthesis, and speech recognition run on your Mac. The book's text and some page images
are sent to Claude to write the summary.

Honyomi is for private use with books you own. Do not share the audio, scripts, or page images of
copyrighted books. Do not use it to imitate a real person's voice.

Irodori-TTS adds an inaudible watermark that marks the narration as AI-generated, when its watermark
model is available.

## Development

```bash
uv run pytest
uv run ruff check
claude --plugin-dir .
```

Tests need ffmpeg but no models.

## Credits

Honyomi downloads these when you set it up. They are not included in this repository.

- [NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite) by the National Diet Library, Japan:
  CC BY 4.0. Its layout model is also subject to the
  [DINOv3 license](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md).
- [Irodori-TTS](https://github.com/Aratako/Irodori-TTS) and its
  [model](https://huggingface.co/Aratako/Irodori-TTS-v5-Small) by Aratako: MIT, with
  [ethical restrictions](https://huggingface.co/Aratako/Irodori-TTS-v5-Small#ethical-restrictions).
- [Whisper large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) by OpenAI: MIT. Honyomi
  uses a [version converted for MLX](https://huggingface.co/mlx-community/whisper-large-v3-turbo-q4),
  whose page names no license.

Not related to [ongaeshi/honyomi](https://github.com/ongaeshi/honyomi), a PDF search engine.

## License

[MIT](LICENSE)
