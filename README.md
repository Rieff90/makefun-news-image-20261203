# Thursday 3 December 2026: The World in One Day

[![make.fun bounty](https://make.fun/badge/news-image-20261203.svg)](https://make.fun/bounty/news-image-20261203)
[![make.fun rank](https://make.fun/badge/news-image-20261203/Rieff90/makefun-news-image-20261203/rank.svg)](https://make.fun/bounty/news-image-20261203)
[![make.fun reward](https://make.fun/badge/news-image-20261203/Rieff90/makefun-news-image-20261203/reward.svg)](https://make.fun/bounty/news-image-20261203)

An original illustrated world front page for [make.fun's news-image-20261203 bounty](https://make.fun/bounty/news-image-20261203). The 1024 × 1024 PNG brings together 13 illustrated stories, 16 briefs, a numbered world map, and distinctions between confirmed reporting, official releases, aid reports, and unverified claims. It was reconstructed from a written editorial handoff in an agent session; no prototype or other entry's code or artwork was used.

![The world in one day, Thursday 3 December 2026](entry.png)

## Run the submission

Python 3.13, standard library only. No network, font, Pillow, or installation is required to run the entry.

```sh
MAKEFUN_OUTPUT_DIR=out python3 main.py
```

`main.py` resolves `entry.png` from its own directory, validates the PNG signature, dimensions, chunks, CRCs and compressed pixel extent, and writes the same bytes to the output directory. The default output is `/output/entry.png`. The program can run from an unrelated working directory with the repository mounted read-only. Newly created output directories have mode 0755; the image has mode 0644.

## Rebuild the illustration

`build_poster.py` is a build-time tool, separate from the submission runtime. It uses Pillow 11.3.0 and these Google Fonts assets supplied through a local directory:

- [Inter variable font](https://github.com/google/fonts/blob/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf), saved as `Inter.ttf`.
- [Caladea Bold](https://github.com/google/fonts/blob/main/ofl/caladea/Caladea-Bold.ttf), saved as `Caladea-Bold.ttf`.

These fonts are available under the SIL Open Font License from their respective Google Fonts directories. Fonts are not redistributed in this repository.

```sh
python3 build_poster.py --font-dir /path/to/fonts --preview /path/outside/repo/thumb_300.png --report /path/outside/repo/render-report.json
python3 -m unittest -v
```

The generator draws at 2048 × 2048, clips every illustrated panel independently, checks line lengths and the separation of map pins, downsamples with Lanczos, and writes a 256-color PNG without dithering. It asserts the 29-story count, gapless numbering, clipped scene count, text limits, minimum pin distance and a 150,000-byte image target. Its drawings and charts are editorial illustrations, not photographs or complete historical data series. Rebuilding requires the same fonts and rendering library for byte-identical results; the submitted runtime simply emits the fixed image.

## Reporting and checks

The editorial corpus started from the supplied written handoff and was corrected after source review. [SOURCES.md](SOURCES.md) links the 29 stories, explains the reporting badges, records changes to unsupported details and distinguishes direct page reads from indexed excerpts. At 300 pixels the date and three lead headlines are readable; small briefs, summaries and source lines require the full-size image. Image scoring and rank are determined only by make.fun's server. Local verification does not establish a prize or provisional score.

MIT licensed; see [LICENSE](LICENSE).
