# Changelog

All notable changes to this project are documented in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.6.0] - 2026-12-16

### Added
- PDF export: `scripts/gn_pdf.py IN.goodnotes OUT.pdf` and `gn_spec.py --export-pdf` (strokes, shapes, highlighter, arrows, text boxes, images, typed page text on the paper PDF).
- Handwriting: own fonts from `.ttf`/`.otf` (`font` / `hand_font`, centre-line extraction), natural variation (`natural`, `slant`), handwriting per element (`handwritten: true` on title/heading/text/callout/table).
- Example `handschrift_gemischt`; dependency `pypdf`.

## [0.5.3] - 2026-12-16

### Changed
- Example `hefteintrag` (Geographie) replaced by `lernplan` (study plan with callouts, table and fill-in day template); preview images and `Lernplan.goodnotes` updated.

## [0.5.2] - 2026-12-16

### Added
- Logo (`assets/logo.png`) in README and plugin icon (`plugins/goodnotes-builder/assets/icon.png`); plugin and marketplace metadata (homepage, repository, keywords).
- `text_up` (root or per `pagebreak`): lifts typed page text by page units, to align the baseline with the paper ruling.

### Fixed
- Windows: `pages.json`/`images.json` are written as UTF-8 (umlauts crashed the build); missing `pdftoppm` (poppler) no longer aborts the build or the preview.
- `.gitignore`: example `.goodnotes` files are un-ignored with a path-independent pattern.
- README: stale version, wrong `requirements.txt` path, `python3` -> `python`.

## [0.5.1] - 2026-12-12

### Fixed
- Paper objects use the exact GoodNotes scale (11/6 units per pt): page size 1091.347 x 1543.465, ruling 29.3333 and writing area now match native A4 papers (previously 0.1 unit smaller).

## [0.5.0] - 2026-12-12

### Added
- Typed page text is now the default for titles, headings, text and callouts (`text_layout: "flow"`); text boxes are only used for tables, images, rows and pinned elements (`mode: "box"` or `text_layout: "boxes"` restores the old behaviour).
- Versioning: `VERSION`, this changelog, `scripts/bump_version.py` and `gn_spec.py --version`.

## [0.4.0] - 2026-12-12

### Added
- The repository is a Claude marketplace (`.claude-plugin/marketplace.json`) with the plugin `goodnotes-builder`.

### Changed
- Skill files moved to `plugins/goodnotes-builder/skills/goodnotes-builder/`.

## [0.3.0] - 2026-12-12

### Added
- Page sizes (A3, A4, A5, Letter, landscape) per paper.
- Highlighter (`marker`) in three sizes.
- Native shapes and arrows (opt-in via `native`).

### Fixed
- Shape geometry layout of lines (points must be inside one message).

## [0.2.0] - 2026-12-12

### Added
- Handwriting from text (`hand`, Hershey stroke fonts, `smooth`, `wobble`) and the `handwritten` mode.
- Pen-drawn table grids and decor (`decor`, `lines`).
- Different paper per page, pen strokes (`line`, `pen`, `dot`, `rect`, `ellipse`, `arrow`, `underline`).

### Fixed
- Page order of multi-page files.
- Straight lines are written as paths so GoodNotes draws them.

## [0.1.0] - 2026-12-12

### Added
- Initial release: `.goodnotes` generator from a JSON spec (text boxes, tables, images, multiple pages, paper patterns) and format documentation.

[Unreleased]: https://github.com/klappstuhlpy/goodnotes-builder/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/klappstuhlpy/goodnotes-builder/compare/v0.5.3...v0.6.0
[0.5.3]: https://github.com/klappstuhlpy/goodnotes-builder/compare/v0.5.2...v0.5.3
[0.5.2]: https://github.com/klappstuhlpy/goodnotes-builder/compare/v0.5.1...v0.5.2
[0.5.1]: https://github.com/klappstuhlpy/goodnotes-builder/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/klappstuhlpy/goodnotes-builder/releases/tag/v0.5.0
[0.4.0]: https://github.com/klappstuhlpy/goodnotes-builder/releases/tag/v0.4.0
[0.3.0]: https://github.com/klappstuhlpy/goodnotes-builder/releases/tag/v0.3.0
[0.2.0]: https://github.com/klappstuhlpy/goodnotes-builder/releases/tag/v0.2.0
[0.1.0]: https://github.com/klappstuhlpy/goodnotes-builder/releases/tag/v0.1.0
