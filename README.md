<h1>
  <img src="assets/logo.svg" alt="Honyomi" width="360">
</h1>

Film yourself flipping through a book, and listen to it. You can also turn it into a searchable PDF.

![A book being flipped through](assets/demo.gif)

Honyomi (本読み, "book reading") is a plugin for AI coding agents such as
[Claude Code](https://claude.com/claude-code) and Codex. It works on the subscription you already have,
without a separate API key.

```
Summarize the book in ~/Downloads/book.mov as audio.
```

Honyomi makes what you ask for, in `book_honyomi/` next to the video:

| Ask for | You get |
|---|---|
| A summary | `summary.m4a`, and its script `summary.txt` |
| A reading of every word | `reading.m4a`, and its script `reading.txt` |
| A PDF | `scan.pdf`, with whitened paper, darker print, and text you can search |

### Listen to a sample

**[▶ Play the samples in your browser](https://shoot16625.github.io/honyomi/)**

They were made from [a 30-second video](https://shoot16625.github.io/honyomi/#video) of
*The Restaurant of Many Orders* by Kenji Miyazawa, in Japanese:

- [Summary](https://shoot16625.github.io/honyomi/#summary) (2:25)
- [Full reading](https://shoot16625.github.io/honyomi/#reading) (18:04)
- [PDF](https://shoot16625.github.io/honyomi/scan.pdf)

The video is computer-generated. The text is in the public domain, from
[Aozora Bunko](https://www.aozora.gr.jp/cards/000081/card43754.html).

If you like Honyomi, please [give it a star on GitHub](https://github.com/shoot16625/honyomi) ⭐. It helps
other readers find it.

## Languages

The book and the narration can be in different languages, so you can listen to an English book in
Japanese.

| | Languages |
|---|---|
| Books | Japanese, plus about 30 languages that macOS can read, including English, French, German, Spanish, Italian, Portuguese, Chinese, and Korean |
| Narration | Japanese, English, Spanish, French, Italian, Portuguese |

A reading is always in the book's own language.

Japanese has been tested on a real book. English has been tested on generated pages, and the other
languages only lightly.

## How it works

1. Finds each spread in the video and merges the frames around its sharpest moment, which brings back
   hairlines that one frame loses
2. Splits the pages, straightens curved columns or levels curved lines, and reads them with NDLOCR-Lite (Japanese) or the OCR
   built into macOS (other languages)
3. Your agent repairs what the OCR got wrong, and writes a summary meant for listening or corrects the full
   text for a reading
4. Irodori-TTS (Japanese) or Kokoro (other languages) narrates it, and speech recognition helps catch
   misread words

## Requirements

- A Mac with Apple Silicon
- An agent that can run commands and look at images
- `brew install ffmpeg uv git`
- Free space for the tools and models, downloaded on first use: about 7 GB for Japanese narration, or
  about 1 GB for the other languages
- About 4 MB of working space per spread, which you can delete afterwards

## Install

| Agent | Install |
|---|---|
| Claude Code | `/plugin marketplace add shoot16625/honyomi`, then `/plugin install honyomi@honyomi` |
| Codex | `codex plugin marketplace add shoot16625/honyomi`, then install **Honyomi** from `/plugins` |
| Cursor | `/add-plugin https://github.com/shoot16625/honyomi` |
| Gemini CLI | `gemini extensions install https://github.com/shoot16625/honyomi` |
| GitHub Copilot CLI | `copilot plugin marketplace add shoot16625/honyomi`, then `copilot plugin install honyomi@honyomi` |
| Factory Droid | `droid plugin marketplace add https://github.com/shoot16625/honyomi`, then `droid plugin install honyomi@honyomi` |
| Qwen Code | `qwen extensions install shoot16625/honyomi` |
| Devin CLI | `devin plugins install shoot16625/honyomi` |
| Kimi Code | `/plugins install https://github.com/shoot16625/honyomi` |
| Antigravity | `agy plugin install https://github.com/shoot16625/honyomi` |
| Pi | `pi install git:github.com/shoot16625/honyomi` |
| OpenCode | `npx skills add shoot16625/honyomi -a opencode` |
| Grok Build | `npx skills add shoot16625/honyomi -a grok` |
| Hermes Agent | `npx skills add shoot16625/honyomi -a hermes-agent` |
| Others (Amp, Cline, Goose, Kiro, Windsurf and more) | `npx skills add shoot16625/honyomi` |

Only Claude Code has been tested so far. Reports about the others are welcome.

Honyomi uses the network, the GPU, and `~/Library/Caches`. An agent that runs commands in a sandbox may
ask you to approve them.

### Updating in Claude Code

```bash
claude plugin marketplace update honyomi
claude plugin update honyomi@honyomi
```

## Usage

Say what you want in your own words. In Claude Code you can also run
`/honyomi:honyomi ~/Downloads/book.mov`. You can ask for:

- **A reading:** "Read this book aloud, word for word."
- **A PDF:** "Scan this book into a PDF."
- **Another language:** "Summarize this English book in Japanese."
- **Another length:** "Keep it under three minutes."
- **Another voice:** "Use a soft, calm woman's voice."

### Filming tips

- Film in 4K, in good light, from straight above. A stand helps.
- Fill the frame with the book, and keep all four edges visible.
- Hold curved pages flat, with your fingers on the margin.
- Pause about 4 seconds on each spread, and turn pages briskly.
- Check that the video is not sideways. iPhones can get this wrong when they point straight down.

## Limitations

- Tested on a short video so far, not on a whole book. Long books use more of your subscription.
- Vertically typeset Chinese may not be read well.
- Figures and maps are not described unless the agent looks at the page.
- Summaries and readings can contain mistakes. Check the book before relying on a detail.
- A reading takes about a minute of audio per page, so film a long book one chapter at a time.
- Fingers and some of the desk can stay visible in the PDF, since Honyomi would rather keep too much than
  cut off a picture. Page colors can shift slightly, and its searchable text can contain OCR mistakes.

## Privacy and copyright

OCR, speech synthesis, speech recognition, and PDF creation run on your Mac. The book's text and some page images
are sent to your agent's provider to write or correct the script.

Honyomi is for private use with books you own. Do not share the audio, scripts, PDFs, or page images of
copyrighted books. Do not use it to imitate a real person's voice.

Irodori-TTS adds an inaudible watermark that marks Japanese narration as AI-generated, when its
watermark model is available. Kokoro narration has no watermark.

## Development

```bash
uv run pytest
uv run ruff check
claude --plugin-dir .
```

Tests need ffmpeg but no models. When you change the version, change it in `pyproject.toml` and every
plugin manifest; a test checks that they match.

## Credits

Honyomi downloads these when they are needed. They are not included in this repository.

- [NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite) by the National Diet Library, Japan:
  CC BY 4.0. Its layout model is also subject to the
  [DINOv3 license](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md).
- [Irodori-TTS](https://github.com/Aratako/Irodori-TTS) and its
  [model](https://huggingface.co/Aratako/Irodori-TTS-v5-Small) by Aratako: MIT, with
  [ethical restrictions](https://huggingface.co/Aratako/Irodori-TTS-v5-Small#ethical-restrictions).
- [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) by hexgrad: Apache 2.0, run with
  [kokoro-mlx](https://github.com/gabrimatic/kokoro-mlx): MIT.
- [spaCy's English model](https://github.com/explosion/spacy-models): MIT.
- [Outfit](https://github.com/Outfitio/Outfit-Fonts), the typeface in the logo: OFL 1.1. Only its outlines
  are included.
- [Whisper large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) by OpenAI: MIT. Honyomi
  uses a [version converted for MLX](https://huggingface.co/mlx-community/whisper-large-v3-turbo-q4),
  whose page names no license.

Not related to [ongaeshi/honyomi](https://github.com/ongaeshi/honyomi), a PDF search engine.

## License

[MIT](LICENSE)
