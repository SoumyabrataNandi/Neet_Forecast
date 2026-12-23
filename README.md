# NEET Forecast

Enter a year and get a full 180-question NEET (UG) practice paper, built from a forecast of the topics that year's exam is most likely to test. Each question links to its page in the NCERT textbook, and short notes cover every topic.

**Website: [neet-forecast.vercel.app](https://neet-forecast.vercel.app/)**

> **These are practice papers, not real or leaked ones.** The project forecasts topics, not exact questions, and nobody can predict the exact paper. It is not connected with NTA or NCERT.

> **Free for personal study only.** Companies, coaching centres, schools and other organisations may not use it, and nobody may host, sell or publish their own version. See [Licence and allowed use](#licence-and-allowed-use).

## Contents

- [Licence and allowed use](#licence-and-allowed-use)
- [What it does](#what-it-does)
- [Install and run](#install-and-run)
- [The NCERT pages](#the-ncert-pages)
- [Accounts](#accounts)
- [Deploy the official website](#deploy-the-official-website-owner-only)
- [How the forecast works](#how-the-forecast-works)
- [How accurate it is](#how-accurate-it-is)
- [Known limits](#known-limits)
- [Project layout](#project-layout)
- [Settings](#settings)
- [Contribute](#contribute)
- [Third-party material](#third-party-material)
- [Questions and permission](#questions-and-permission)

## Licence and allowed use

The source is public so that students can use it and people can help improve it. **It is not open source.** This table is a summary; the [LICENSE](LICENSE) is what counts.

| Use | Allowed? |
|---|---|
| Run it unchanged on your own computer for your own study | Yes |
| Print or save papers and notes for yourself | Yes |
| Read the code to learn how it works | Yes |
| Fork and change it to send an improvement to this repository | Yes |
| Use it in or for a company, coaching centre, school or any other organisation | No, ask first |
| Sell it, charge for it or earn from it, including through ads | No |
| Host or deploy it, changed or unchanged, as a website, app or API | No |
| Publish a modified version or build another product from it | No |
| Copy its notes, labels or data in bulk into another product, dataset or AI model | No |
| Present its papers as real, official, leaked or guaranteed | Never |

The project owner runs the official website, [neet-forecast.vercel.app](https://neet-forecast.vercel.app/). Any other hosted copy is not authorised; please report it by opening an issue.

## What it does

| Section | What you get |
|---|---|
| **Paper** | 180 questions (45 Physics, 45 Chemistry, 90 Biology), ten different sets per year, an answer sheet with +4 and −1 marking, search, and print. Answers stay hidden until you ask for them |
| **Weightage** | Expected number of questions for every chapter and topic, with the history behind it |
| **NCERT books** | Which sections and pages to focus on. Pages open inside the app with the lines past papers were set from highlighted; select a highlight to see the questions |
| **Revise** | Short notes for 283 topics, most likely first. Topics you mark as revised return after 1, 3, 7 and 21 days. Topics you answer wrongly are added to the list |
| **Accuracy** | How the forecast did against the real 2025 and 2026 papers, including where it did badly |

It supports 2021 to 2035 and works on phones and in dark mode. On the website, your answers and revision list are saved to your account. In a personal copy they stay in your browser. There are no ads. The website counts visits in daily totals, without names or addresses; the [privacy notice](https://neet-forecast.vercel.app/privacy) lists what it keeps.

## Install and run

You need [Python](https://www.python.org/downloads/) 3.12 or newer.

**Windows:** download the repository and double-click `start.bat`.

**Any system:**

    pip install -r requirements-local.txt
    python -m uvicorn neet.app:app --port 8137

Then open http://127.0.0.1:8137/app. A personal copy needs no account or database.

## The NCERT pages

The textbook pages open inside the app, with the lines past questions came from highlighted. The page pictures are in `public/ncert`. They come from [DIKSHA](https://diksha.gov.in), where NCERT publishes these books under Creative Commons licences: BY-NC-ND 4.0, and BY-ND 4.0 for one chapter (Atoms).

That licence sets conditions, so please keep to them:

- **Not commercial.** No fees, subscriptions or advertising on anything that shows these pages.
- **Unchanged.** The pictures are the full pages, and `text.json` beside them holds the same words for reading aloud. The highlights are drawn over them by the app and are not part of the pictures.
- **Credited.** The credit under the pages has to stay.

The same books on ncert.nic.in are marked "not to be republished" and do not carry this licence. Never commit or host those files.

To make the pictures again, for example after a new edition, get the study copies first, then build. The licence of every chapter is checked again on the way.

    python -m neet.ncert fetch
    python -m neet.ncert
    python -m neet.pages

## Accounts

The website has sign-up and sign-in. Accounts are stored in Postgres and are switched on by the `DATABASE_URL` setting; without it, the portal runs as an open personal copy.

- Passwords are stored as salted scrypt hashes, and sessions as hashes of a random token kept in an HttpOnly cookie.
- Repeated wrong passwords are slowed down, and changes sent from other websites are refused.
- People can change their password or delete the account and all its data at `/account`.
- A password needs 10 characters with a mix of kinds, or a phrase of 16. Names, common words and runs such as 123 do not count.
- An account is created only after the person enters a six-digit code sent to their email. The same kind of code resets a forgotten password. Codes last 15 minutes and allow five tries.
- Addresses whose domain cannot receive mail, and well-known throwaway inboxes, are refused.
- Codes need the SMTP settings below. Without them, sign-up works but only the domain is checked.

### Admin screen

`/admin` shows accounts, daily visitors, sections used, page speed, failed requests, and each person's activity. Only accounts you name can open it. Sign up on the site, then run this on your own computer with the site's `DATABASE_URL` in `.env`:

    python -m neet.db admin you@example.com

Add `off` at the end to take the access away.

## Deploy the official website (owner only)

The licence does not let anyone else host this project. These steps are for the project owner.

1. **Get the settings ready.** You need the Neon database address and SMTP details from an email provider, such as a Gmail app password or Resend. The site creates and updates its own tables.
2. **Import the repository in Vercel.** `vercel.json` and `pyproject.toml` already set the framework, the start file, the region (Singapore, near the database) and the security headers.
3. **Add `DATABASE_URL`** under Project Settings, Environment Variables, marked as sensitive. Use Neon's pooled address. Add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `MAIL_FROM` the same way; [.env.example](.env.example) explains them. Set it for Production only, or give Preview a separate Neon branch, so test deployments cannot touch real accounts.
4. **Deploy**, then create an account on the live site and check that an answer is still there after signing out and in.
5. **Textbook pages** need no setting. Vercel sends out everything in `public/` itself.

If `DATABASE_URL` is missing on Vercel, the study tools stay closed instead of opening to everyone.

**Keep the address secret.** Never put it in code, an issue, a commit or a screenshot. If it has been shared anywhere, reset the password in Neon and update Vercel and `.env`.

## How the forecast works

1. **Collect.** Past papers from 2008 to 2024 are read and duplicates removed. Answer keys from different sources are checked against each other.
2. **Label.** Each question gets a chapter and a topic (96 chapters, 298 topics). Labels made by people are used where they exist, 784 uncertain questions were labelled one by one, and the rest are labelled by a model that learned from the labelled ones.
3. **Forecast.** Each topic gets an expected number of questions. Recent years count more, rare topics are pulled towards the average, and topics removed from the syllabus get zero.
4. **Build the paper.** The 180 slots are filled with past questions on those topics, plus newly generated numerical problems.
5. **Link to NCERT.** Questions are matched to textbook lines by the words they share. The section for each topic was assigned by hand.

## How accurate it is

The 2025 and 2026 papers were kept out of the data. The first version's predictions for both were locked with file hashes before either paper was opened, then scored. That is the **sealed test**.

The portal now runs an **improved version**. It was finished after those papers had been opened, so its scores are a check, not a second sealed test.

"Match" is the share of the 180 real questions whose chapter or topic had been given a slot in the forecast.

| Paper | Method | Chapter match | Topic match |
|---|---|---|---|
| 2025 | **Sealed forecast** | **77%** | **53%** |
| 2025 | Improved version (not sealed) | 76% | 54% |
| 2025 | Plain average of past years | 78% | 53% |
| 2025 | Copy the previous paper | 73% | 43% |
| 2025 | Every chapter equal | 63% | 47% |
| 2026 | **Sealed forecast** | **71%** | **52%** |
| 2026 | Improved version (not sealed) | 71% | 57% |
| 2026 | Plain average of past years | 72% | 57% |
| 2026 | Copy the previous paper | 72% | 42% |
| 2026 | Every chapter equal | 67% | 56% |

What this means:

- About half of a real paper matches the forecast topic for topic.
- The improved version is about level with a plain average of past years. On 2026 the sealed forecast did worse than that average.
- No real question matched a predicted one word for word. All 180 questions from 2026 and 156 from 2025 had text that could be compared.
- The 2026 paper is the 21 June re-exam; the 3 May paper was cancelled.

Use it to decide what to study first, not what to skip.

## Known limits

- **2027 and later look alike.** The forecast uses papers up to 2024, so later years share one topic forecast and only the questions differ.
- **Answers can be wrong.** Those confirmed by only one source are marked "Answer not cross-checked".
- **Many answers have no explanation in the public version.** The original explanations belong to others and are not included.
- **The notes need a teacher's check.** An AI model wrote them. It also labelled the topics of the 2025 and 2026 papers.
- **NCERT links are not perfect.** Those marked "From" were right in about 9 of 10 checked by reading. "Related section" and "Read this topic in" are looser. Page numbers follow the 2025-26 reprint.
- **21 topics are not in the current NCERT books,** for example animal tissues, transistors and the p-block groups. They carry about 12 of the 180 expected questions, and the portal says so.
- **Diagram questions are left out,** because every question has to work as text alone.
- **The question filters were tightened** after 2025 and 2026 were opened. This does not affect the scores above.

## Project layout

| Path | Purpose |
|---|---|
| `neet/app.py` | Web server and API |
| `neet/forecast.py` | Topic forecast and its tuning |
| `neet/paper.py`, `neet/generate.py` | Builds the papers and the new numerical questions |
| `neet/auth.py`, `neet/db.py` | Accounts, saved progress and the database |
| `neet/mail.py`, `neet/weak.json` | Email codes, and the words a password may not lean on |
| `neet/admin.py` | Visit counts and the owner's figures |
| `neet/pages.py`, `public/ncert/` | The textbook page pictures and the program that makes them |
| `neet/speech.py` | Writes the words of each page, in reading order, so Reading mode can say them |
| `neet/ncert.py`, `neet/study.py` | Links to the NCERT books, focus map and revision list |
| `neet/ingest.py`, `neet/classify.py`, `neet/keys.py` | Builds and labels the question data |
| `neet/backtest.py`, `neet/freeze.py` | Accuracy test and sealed predictions |
| `neet/taxonomy.txt`, `neet/ncert_topics.txt`, `neet/notes_*.txt` | Chapters and topics, NCERT sections, short notes |
| `data/` | Question bank, settings and test results |
| `web/` | The built pages that the server sends out. Made from `frontend/`; do not edit by hand |
| `frontend/` | The pages in TypeScript: `index.html` is the landing page, `app.html` the portal, `src/app/` its five sections, `src/field/` the moving answer-sheet bubbles, `src/styles/` the design |
| `vercel.json`, `pyproject.toml`, `requirements.txt` | Website hosting |
| `tests/` | Automated tests |

### Change the pages

You only need [Node.js](https://nodejs.org) 22 or newer if you want to change how the site looks or works. Running it needs Python alone, because the built pages are included.

    cd frontend
    npm install
    npm run dev      # live preview at http://127.0.0.1:5173, with the Python server running on port 8137
    npm run build    # checks the types and writes the finished pages to web/

Commit `web/` and `frontend/built.sha256` together with your change. A test fails if they do not match the sources.

### Tests

Run the tests with `python -m pytest -q tests`. Account tests need `DATABASE_URL` and use a temporary schema that is removed afterwards; without it they are skipped. The API is described at `/api/docs` while the portal is running.

`neet.ingest` and `neet.backtest` need the original papers and datasets, which are not published here. Their results are already in `data/`.

## Settings

To stop showing the textbook pages inside the site, set `NCERT_VIEWER=off`; the buttons then link to ncert.nic.in. Do this before charging money or showing advertisements, because the licence of the pages does not allow either.

The 2025 and 2026 papers are left out of the forecast so they can be used for checking. To include them for 2027 and later, create `data/settings.json` with this content and restart:

    {"use_verification_years": true}

Do not run `python -m neet.freeze --force`. It would replace the sealed predictions.

## Contribute

Corrections to answers, notes, labels and code are welcome. Fork the repository, make the change and open a pull request. Read [CONTRIBUTING.md](CONTRIBUTING.md) first: you keep your copyright, and you allow the project owner to use your change under any terms, including on the official website and commercially.

## Third-party material

Past examination questions, NCERT textbooks, fonts and libraries belong to their owners, and this project's licence does not cover them. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) lists each source and explains how to ask for something to be removed.

## Questions and permission

Open an issue on this repository to report a bug or unauthorised copy, or to ask for permission for any use the licence does not allow. Only a written yes from the owner counts as permission.
