# Honyomi

Film yourself flipping through a Japanese book, and listen to a summary of it.

> **Status:** in design. Nothing to install yet. See the
> [design document](docs/superpowers/specs/2026-12-28-honyomi-design.md).

Honyomi (本読み, "book reading") will be a [Claude Code](https://claude.com/claude-code) skill for
Apple Silicon Macs:

1. Pick the sharpest frame of each spread from your video
2. Read the pages with [NDLOCR-Lite](https://github.com/ndl-lab/ndlocr-lite), and let Claude fix what
   OCR gets wrong
3. Have Claude write a summary meant for listening
4. Narrate it with [Irodori-TTS](https://github.com/Aratako/Irodori-TTS)

It will run on a Claude subscription, without a separate API key.

## Privacy and copyright

OCR and speech synthesis run on your Mac. Book text and some page images are sent to Claude to write
the summary. Honyomi is meant for private use with books you own.

## Related names

Not related to [ongaeshi/honyomi](https://github.com/ongaeshi/honyomi), a PDF search engine written in
Ruby.

## License

[MIT](LICENSE)
