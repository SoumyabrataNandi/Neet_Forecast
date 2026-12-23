# Contributing

Corrections and improvements are welcome. The most useful are:

- wrong answers, damaged question text or wrong topic labels
- mistakes in the short notes (`neet/notes_*.txt`), especially from subject teachers
- wrong NCERT sections (`neet/ncert_topics.txt`)
- forecast changes that score better on past years
- bugs, accessibility problems and translations

## Before you start

- For anything larger than a small fix, open an issue first so we can agree on it.
- You may fork and change the code **only** to prepare a contribution. Running or publishing your own version is not allowed. See the [LICENSE](LICENSE).
- By opening a pull request you accept section 5 of the licence: you keep your copyright, and you let the project owner use your work under any terms, including commercially.

## Steps

1. Fork the repository and create a branch.
2. Install: `pip install -r requirements-local.txt`
3. Make one focused change. For the pages, edit `frontend/` and run `npm run build` there; never edit `web/` by hand.
4. Run `python -m pytest -q tests`. NCERT tests are skipped if you have not downloaded the books, and account tests are skipped without a database. If you use one, use your own.
5. Open a pull request that says what changed, why, and how you checked it. For a fact or an answer, name the source.

## Rules

- **Never add** NCERT files from ncert.nic.in or their text (the pages in `public/ncert` are openly licensed copies from DIKSHA), past-paper PDFs, coaching material, or anything else you do not have the right to share.
- **Never use the 2025 or 2026 papers to tune the forecast.** They are kept for verification. Forecast changes must be tuned on 2015 to 2024.
- **Never run** `python -m neet.freeze --force`. It would replace the sealed predictions.
- Do not claim or suggest that any paper is real, leaked or guaranteed.
- Do not include personal data, passwords or keys.
