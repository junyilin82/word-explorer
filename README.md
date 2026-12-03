# Word Explorer

A vocabulary app for a 4th grader: 3 new words a day, with practice that climbs Bloom's
taxonomy (remember → understand → apply → analyze → evaluate → create), plus spelling.
See
[SPEC.md](SPEC.md) for the full plan and milestones.

- **Weekdays**: 3 new words, a warm-up on words from 1 and 3 weeks ago, then practice.
  A new lesson unlocks at midnight (the laptop's clock).
- **Catch up**: a missed or unfinished weekday shows a "Catch up" button until the
  weekly test starts, so the streak and the week's words stay complete.
- **Daily debate** (🎤): one topic a day against an AI opponent: a debate-skill warm-up,
  then opening, rebuttal, closing and judging, with coach feedback (👍 🔧 💡) after each
  turn. Wednesdays are challenge days: argue the side you don't believe.
- **Weekends**: the Weekend Challenge: a 60-second Word Blitz game and a weekly test.
- **Leveling**: two weekly tests in a row at ≥ 85% move to the next grade's words; two
  below 60% move back a grade.
- **My Words** (🏅): badges and every word learned so far.
- **Parent view** (👪): PIN-protected (`PARENT_PIN` in `.env`). Shows test scores,
  words to practice, written answers and debates with the AI feedback, and lets you set
  the level.

Evaluate and create answers are written, and Gemini grades them (0–2 stars plus short
feedback); Gemini also plays the debate opponent and coach. The API key needs billing or prepaid credit in AI Studio; if Gemini fails, the
kid sees "try again" and nothing is lost. Answers are sent with `store=False` so Google
doesn't keep them as stored conversations.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Node.js 22+.

```sh
make install
cp .env.example .env   # then fill in GEMINI_API_KEY and PARENT_PIN
```

## Run

```sh
make dev
```

Open the `Network` URL that Vite prints (e.g. `http://192.168.1.157:5173`) on the iPad or
laptop. Both must be on the same Wi-Fi. Progress is stored in `backend/vocab.db`
(override with `VOCAB_DB_PATH`). `.env` is loaded at startup, so restart `make dev` after
editing it.

## Develop

| Command       | What it does                              |
|---------------|-------------------------------------------|
| `make test`   | Backend (pytest) and frontend (Vitest) tests |
| `make lint`   | ruff, oxlint and TypeScript checks         |
| `make format` | Auto-fix and format backend code           |

## Layout

- `backend/src/vocab/data/grade*.json`: the curated word bank, one file per grade, in
  teaching order. Edit freely; `tests/unit/test_words.py` checks every entry has what the
  question types need.
- `backend/src/vocab/data/debate_grade*.json` and `debate_skills.json`: debate topics and
  warm-up skills, checked by `tests/unit/test_debate_bank.py`.
- `backend/src/vocab/`: FastAPI app (`app.py`), daily lesson flow (`lessons.py`), question
  builder (`questions.py`), Gemini grader and its kid-safe instructions (`grading.py`),
  weekend challenge (`weekly.py`), leveling rules (`leveling.py`), XP/streak rules
  (`progress.py`), badges (`badges.py`), parent/collection summaries (`reports.py`),
  SQLite store and schema migrations (`store.py`). Debate: flow (`debates.py`), topics and
  skills (`debate_bank.py`), Gemini opponent + coach and its kid-safe instructions
  (`debate_coach.py`), storage (`debate_store.py`).
- `frontend/src/`: React app. `lesson.ts` and `debate.ts` hold the screen logic;
  `components/` the screens.
