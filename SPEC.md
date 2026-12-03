# Vocabulary App — Spec (draft)

A web app for a 4th grader to learn 3 new words a day. Practice climbs Bloom's pyramid
(remember → understand → apply → analyze → evaluate → create), not just memorization.

## Users

- **Kid**: uses it on an iPad or laptop, alone or with a parent. No login.
- **Parent**: views progress and can override the level. Opens a PIN-protected parent view.

## Daily session (~10–15 min, Mon–Fri)

1. **Meet the words**: 3 word cards, each with the word, a kid-friendly meaning, an example
   sentence and a 🔊 read-aloud button (the browser's built-in speech, no extra cost).
2. **Practice**: each word gets one activity per Bloom level, easiest level first:

   | Level      | Activity                                                       | Graded by |
   |------------|----------------------------------------------------------------|-----------|
   | Remember   | Match each word to its meaning                                 | App       |
   | Spell      | Hear the word (meaning shown as a hint) and type it            | App       |
   | Understand | Pick the sentence that uses the word correctly                 | App       |
   | Apply      | Fill in the blank in a new situation                           | App       |
   | Analyze    | Odd one out / rank synonyms by strength                        | App       |
   | Evaluate   | "Did this character use the word right? Explain why."          | AI        |
   | Create     | Write a sentence or mini-story using all 3 words               | AI        |

3. **Feedback**: correct answers earn XP. For AI-graded answers, Gemini returns short,
   encouraging feedback, a score (0–2) and an example of a great answer. The prompt keeps
   it kid-safe, positive and specific.
4. **Confirming**: tapping a choice only highlights it; it counts once he presses "Check
   my answer", so a slip of the finger isn't graded. The timed Blitz stays one-tap.
5. **Retries**: a missed choice gets one more pick before the answer is revealed; a
   misspelled word must be retyped correctly; a written answer can be revised once, or
   he can ask to see the example. Only the first try counts for XP, test scores and
   leveling.

## Weekly unit (weekend)

Shown on Saturday and Sunday, in place of a new lesson, once the week has words.

- **Word Blitz**: 60 seconds of "which word means this?" over the week's words plus up
  to 5 older ones. Only each week's best score earns XP (5 per word).
- **Weekly test**: one question per word at a random level, plus 3 spelling, 2 evaluate
  and 1 create questions. Written answers earn partial credit. The score drives leveling;
  spelling is left out of it so hard spelling can't hold back the vocabulary level.
- **Spaced review**: each weekday lesson starts with a warm-up question on a word taught
  7 days ago and one taught 21 days ago.
- **Catch up**: earlier weekdays this week with no finished lesson (from the first
  lesson ever on) can be done later, with the next words in the bank. Finishing one
  counts for its own day, so it repairs the streak. Closed once the weekly test starts.

## Leveling

- Words are tagged by grade (4, 5, 6, …).
- Two weekly tests in a row at ≥ 85% → next week draws from the next grade.
  Two in a row below 60% → step back down. Only tests taken at the current grade count,
  so each move needs fresh results.
- The parent can override the level at any time.

## Daily debate (~10 min, Mon–Fri)

A separate activity from the lesson, with its own 🎤 button. One topic a day, argued
against an AI opponent; after each turn an AI coach shows what he did well (👍), one thing
to improve (🔧) and a debate tip (💡) tied to the turn or general.

| Step       | Bloom level            | What he does                                              |
|------------|------------------------|-----------------------------------------------------------|
| Warm-up    | Remember / Understand  | Learn one debate skill (claim, rebuttal, …) + a quick check |
| Pick a side| —                      | Agree or disagree with the motion                         |
| Opening    | Apply                  | Claim + reason + example; the AI replies                  |
| Rebuttal   | Analyze                | Name the weak spot in the AI's argument and answer it; the AI replies |
| Closing    | Create                 | Sum up his best points and why his side wins              |
| Judge      | Evaluate               | Pick the strongest argument in the debate, his or the AI's, and say why |

- **Challenge day**: on Wednesdays he argues the side he doesn't believe.
- **Topics**: 100 curated, kid-safe motions (40 / 30 / 30 for grades 4 / 5 / 6), each with
  background points for both sides so the AI argues fairly. Topics follow his vocabulary
  level; a missed day just moves on (no catch-up).
- **Opponent**: fair and friendly, 3 short sentences at grade 4, a little longer and
  tougher at higher grades. One Gemini call per turn returns both the coach feedback and
  the opponent's reply.
- **XP**: 10 per warm-up point and per coach star; 5 per this week's vocabulary word
  used (each word once per debate).

## Game elements

- XP for every correct answer, plus a daily streak counter.
- Badges for milestones (first lesson, first weekly test, 50 words learned, first perfect
  test, 7-day streak, first debate, a debate on the side he doesn't believe). Once earned,
  a badge stays earned. Badges are original pixel art in a blocky survival-game style
  (sapling, chest, torch, bookshelf, gem, sword, shield); locked ones show a gray
  silhouette.
- A "word collection" page lists every word he has learned.

## Parent view (PIN)

The PIN is `PARENT_PIN` in `.env`; without it the parent view is off.

- Weekly test scores over time and the current level.
- Words he struggles with (lowest accuracy).
- His written answers (evaluate/create) side by side with the AI feedback.
- Spelling accuracy.
- Recent debates: topic, his side, each turn with the coach feedback.
- Level override.

## Content

- Word bank: one curated JSON file per grade. Each word has its meaning, an example sentence,
  synonyms, an antonym and distractor sentences. The distractors let questions be built
  without calling AI. The files are reviewable and editable by hand.
- 120 words each for grades 4, 5 and 6 (24 weeks of lessons in total).
- Debate topics: one curated JSON file per grade, plus `debate_skills.json` for the
  warm-ups.
- Gemini is called at runtime **only** to grade evaluate/create answers and to run debate
  turns.

## Tech

- **Frontend**: React + TypeScript (Vite), touch-friendly for iPad.
- **Backend**: Python, FastAPI, SQLite (single family, no accounts).
- **AI**: Gemini API via the `google-genai` SDK. The API key and model come from env vars.
- **Tooling**: uv, ruff, pytest (unit tests in `tests/unit`), Makefile (`make dev`, `make test`).
- **Running**: on the laptop. The iPad connects over home Wi-Fi at `http://<laptop-ip>:<port>`.
  Cloud hosting can come later.

## Milestones

1. ✅ Word bank + daily session (learn + app-graded practice) + XP/streak.
2. ✅ AI-graded evaluate/create via Gemini.
3. ✅ Weekly review game, weekly test, spaced review, leveling.
4. ✅ Parent view + badges.
5. ✅ Daily debate with an AI opponent and coach.
