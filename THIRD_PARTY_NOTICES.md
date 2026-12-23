# Third-party material

The [LICENSE](LICENSE) covers only the project's own work. The items below belong to other people, and the project claims no rights in them.

## Included in this repository

| Item | Where | Owner or source | Terms |
|---|---|---|---|
| Past examination questions and options, 2008 to 2024 | `data/corpus.json`, and quoted in `data/frozen_predictions.json` and `data/backtest.json` (which also quotes a few questions from the 2025 and 2026 papers) | The examination authorities (NTA, and CBSE for earlier papers) | Rights stay with them. Included for study and research; no permission to reuse is given here |
| Part of the question text and answer keys | `data/corpus.json` | Dataset [dipikakhullar/neet](https://huggingface.co/datasets/dipikakhullar/neet) | Listed as MIT by its publisher |
| Part of the question text, answer keys and chapter labels | `data/corpus.json` | [yutuknown/neet-bio-scrapper](https://github.com/yutuknown/neet-bio-scrapper) | No licence stated. The answer explanations from this source are **not** included |
| KaTeX 0.19.1, with its fonts | built into `web/assets` | Khan Academy and contributors | MIT, see `web/licenses/KaTeX-MIT.txt` |
| PDF.js 6.5.438, with its picture decoders and the Foxit and Liberation fonts | `web/pdf`, and built into `web/assets` | Mozilla and contributors, and the authors named in the licence files | Apache-2.0, see `web/licenses/PDFJS-Apache-2.0.txt`; the decoders and fonts have their own files in `web/pdf` |
| Atkinson Hyperlegible Next | `frontend/src/fonts`, `web/assets` | The Atkinson Hyperlegible Next Project Authors | SIL Open Font License 1.1, see `web/licenses/OFL-atkinsonhyperlegiblenext.txt` |
| Bricolage Grotesque | `frontend/src/fonts`, `web/assets` | The Bricolage Grotesque Project Authors | SIL Open Font License 1.1, see `web/licenses/OFL-bricolagegrotesque.txt` |

## Not included

- **NCERT textbooks.** Copyright NCERT. The page pictures in `public/ncert`, and the words in each `text.json` there (used to read pages aloud), were made from the chapter files NCERT publishes on [DIKSHA](https://diksha.gov.in) under [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/); Physics Class 12, chapter 12 (Atoms) is under [CC BY-ND 4.0](https://creativecommons.org/licenses/by-nd/4.0/). Only the file format and size were changed. `data/ncert_pages.json` lists the source address and licence of every chapter. These pictures are not covered by this project's licence: they keep their own, which does not allow commercial use or changed versions. The files on [ncert.nic.in](https://ncert.nic.in) are marked "not to be republished"; `python -m neet.ncert fetch` downloads them for your own study only, so do not commit, share or host those. `data/ncert_map.json` holds only page numbers, section titles and highlight positions.
- **Past-paper PDFs and raw datasets** used to build `data/corpus.json`.
- **Python packages** in `requirements.txt` and `requirements-local.txt`. They are installed separately under their own licences. PyMuPDF is offered under AGPL-3.0 or a commercial licence, so check its terms before running a public service that uses it. The website does not install it.

## Names

NEET, NTA, CBSE and NCERT are named only to describe what the project is about. This project is not connected with, approved by or sponsored by any of them.

## Asking for something to be removed

If you own something here and want it credited differently or removed, open an issue with the file name and proof of ownership.
