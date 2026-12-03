"""HTTP API for the Word Explorer frontend."""

import hmac
import os
import random
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import closing, contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException
from google import genai
from pydantic import BaseModel, Field

from vocab import badges, lessons, progress, reports, weekly
from vocab.grading import GeminiGrader, Grader, GradingUnavailableError
from vocab.store import Session, Store, StoredQuestion, migrate
from vocab.words import Word, load_word_bank


class WordCard(BaseModel):
    word: str
    part_of_speech: str
    meaning: str
    example: str

    @classmethod
    def from_word(cls, word: Word) -> "WordCard":
        return cls(
            word=word.word,
            part_of_speech=word.part_of_speech,
            meaning=word.meaning,
            example=word.example,
        )


class QuestionView(BaseModel):
    id: int
    kind: Literal["choice", "spelling", "written"]
    # Spelling questions need the word so the browser can read it aloud.
    word: str
    level: str
    prompt: str
    options: list[str]
    chosen: int | None
    response: str | None
    feedback: str | None
    score: int | None
    correct: bool | None
    retry_chosen: int | None
    retry_response: str | None
    retry_feedback: str | None
    retry_score: int | None
    retry_correct: bool | None
    example_answer: str | None
    can_retry: bool
    finished: bool
    # Revealed only once finished, so the right choice isn't in the page beforehand.
    answer: int | None


class LessonResponse(BaseModel):
    day: str
    words: list[WordCard]
    questions: list[QuestionView]
    completed: bool


class AnswerRequest(BaseModel):
    choice: int


class SpellRequest(BaseModel):
    spelling: str = Field(min_length=1, max_length=40)


class RespondRequest(BaseModel):
    # The cap bounds what one answer can cost in AI tokens.
    response: str = Field(min_length=1, max_length=600)


class ProgressResponse(BaseModel):
    xp: int
    streak: int
    words_learned: int
    grade: int


class WeeklyTestView(BaseModel):
    id: int
    questions: list[QuestionView]
    completed: bool
    score_percent: float | None
    grade: int
    current_grade: int


class WeekResponse(BaseModel):
    week: str
    weekend_challenge: bool
    words: list[WordCard]
    test: WeeklyTestView | None
    blitz_best: int | None
    catch_up_days: list[str]


class BlitzCard(BaseModel):
    meaning: str
    options: list[str]
    answer: int


class BlitzDeck(BaseModel):
    cards: list[BlitzCard]


class BlitzScore(BaseModel):
    score: int = Field(ge=0, le=500)


class BlitzResult(BaseModel):
    best: int


class CollectionWord(WordCard):
    grade: int


class BadgeView(BaseModel):
    id: str
    icon: str
    title: str
    description: str
    earned: bool


class CollectionResponse(BaseModel):
    words: list[CollectionWord]
    badges: list[BadgeView]


class TestResultView(BaseModel):
    week: str
    grade: int
    score_percent: float


class WordAccuracyView(BaseModel):
    word: str
    attempts: int
    correct: int


class WrittenAnswerView(BaseModel):
    day: str
    kind: str
    level: str
    prompt: str
    response: str
    feedback: str
    score: int


class SpellingAccuracyView(BaseModel):
    attempts: int
    correct: int


class ParentSummary(BaseModel):
    grade: int
    spelling: SpellingAccuracyView
    available_grades: list[int]
    progress: ProgressResponse
    tests: list[TestResultView]
    struggling_words: list[WordAccuracyView]
    written_answers: list[WrittenAnswerView]


class GradeRequest(BaseModel):
    grade: int


def create_app(
    db_path: Path,
    grader: Grader,
    parent_pin: str | None = None,
    clock: Callable[[], datetime] = datetime.now,
) -> FastAPI:
    app = FastAPI(title="Word Explorer")
    bank = load_word_bank()
    with closing(sqlite3.connect(db_path)) as conn:
        migrate(conn)

    def get_store() -> Iterator[Store]:
        # Sync dependencies and endpoints may run on different threadpool threads.
        conn = sqlite3.connect(db_path, check_same_thread=False)
        try:
            yield Store(conn)
        finally:
            conn.close()

    StoreDep = Annotated[Store, Depends(get_store)]

    def require_parent(x_parent_pin: Annotated[str | None, Header()] = None) -> None:
        if parent_pin is None:
            raise HTTPException(503, "Set PARENT_PIN in .env to use the parent view")
        if x_parent_pin is None or not hmac.compare_digest(x_parent_pin, parent_pin):
            raise HTTPException(401, "Wrong PIN")

    ParentDep = Depends(require_parent)

    @app.get("/api/today")
    def today(store: StoreDep) -> LessonResponse:
        session = lessons.todays_session(store, bank, clock().date(), random.Random())
        return _lesson_response(session)

    @app.get("/api/lessons/{day}")
    def catch_up(day: date, store: StoreDep) -> LessonResponse:
        try:
            session = lessons.catch_up_session(
                store, bank, day, clock().date(), random.Random()
            )
        except lessons.NotACatchUpDayError as e:
            raise HTTPException(409, "Nothing to catch up on that day") from e
        return _lesson_response(session)

    def _lesson_response(session: Session) -> LessonResponse:
        return LessonResponse(
            day=session.day.isoformat(),
            words=[WordCard.from_word(bank.get(w)) for w in session.words],
            questions=[_question_view(q) for q in session.questions],
            completed=session.completed,
        )

    @app.post("/api/questions/{question_id}/answer")
    def answer(question_id: int, body: AnswerRequest, store: StoreDep) -> QuestionView:
        with _http_errors():
            answered = lessons.answer_question(
                store, bank, question_id, body.choice, clock()
            )
        return _question_view(answered)

    @app.post("/api/questions/{question_id}/respond")
    def respond(
        question_id: int, body: RespondRequest, store: StoreDep
    ) -> QuestionView:
        with _http_errors():
            answered = lessons.respond_to_question(
                store, bank, grader, question_id, body.response.strip(), clock()
            )
        return _question_view(answered)

    @app.post("/api/questions/{question_id}/spell")
    def spell(question_id: int, body: SpellRequest, store: StoreDep) -> QuestionView:
        with _http_errors():
            answered = lessons.spell_question(
                store, bank, question_id, body.spelling, clock()
            )
        return _question_view(answered)

    def progress_of(store: Store) -> ProgressResponse:
        return ProgressResponse(
            xp=progress.xp(
                store.app_graded_correct_count(),
                store.written_score_total(),
                store.blitz_best_total(),
            ),
            streak=progress.streak(store.completed_lesson_days(), clock().date()),
            words_learned=len(store.learned_words()),
            grade=weekly.current_grade(store),
        )

    @app.get("/api/progress")
    def get_progress(store: StoreDep) -> ProgressResponse:
        return progress_of(store)

    @app.get("/api/collection")
    def collection(store: StoreDep) -> CollectionResponse:
        words = [bank.get(w) for w in store.learned_words()]
        return CollectionResponse(
            words=[
                CollectionWord(**WordCard.from_word(w).model_dump(), grade=w.grade)
                for w in words
            ],
            badges=[
                BadgeView(**vars(b)) for b in badges.badges(reports.badge_stats(store))
            ],
        )

    @app.get("/api/parent/summary", dependencies=[ParentDep])
    def parent_summary(store: StoreDep) -> ParentSummary:
        attempts, correct = store.spelling_accuracy()
        return ParentSummary(
            grade=weekly.current_grade(store),
            spelling=SpellingAccuracyView(attempts=attempts, correct=correct),
            available_grades=bank.grades,
            progress=progress_of(store),
            tests=[
                TestResultView(
                    week=t.week.isoformat(),
                    grade=t.grade,
                    score_percent=t.score_percent,
                )
                for t in store.test_history()
            ],
            struggling_words=[
                WordAccuracyView(**vars(a))
                for a in reports.struggling_words(store.word_accuracy(), limit=10)
            ],
            written_answers=[
                WrittenAnswerView(**{**vars(a), "day": a.day.isoformat()})
                for a in store.written_answers(limit=30)
            ],
        )

    @app.put("/api/parent/grade", dependencies=[ParentDep])
    def set_grade(body: GradeRequest, store: StoreDep) -> ProgressResponse:
        if body.grade not in bank.grades:
            raise HTTPException(422, f"Grade must be one of {bank.grades}")
        store.set_grade(body.grade)
        return progress_of(store)

    @app.get("/api/week")
    def week(store: StoreDep) -> WeekResponse:
        status = weekly.week_status(store, clock().date())
        return WeekResponse(
            week=status.week.isoformat(),
            weekend_challenge=status.weekend_challenge,
            words=[WordCard.from_word(bank.get(w)) for w in status.words],
            test=status.test and _test_view(store, status.test),
            blitz_best=status.blitz_best,
            catch_up_days=[d.isoformat() for d in status.catch_up_days],
        )

    @app.post("/api/week/test")
    def start_test(store: StoreDep) -> WeeklyTestView:
        try:
            session = weekly.weekly_test(store, bank, clock().date(), random.Random())
        except weekly.NoWordsThisWeekError as e:
            raise HTTPException(409, "No words learned this week yet") from e
        return _test_view(store, session)

    @app.get("/api/week/blitz")
    def blitz_deck(store: StoreDep) -> BlitzDeck:
        cards = weekly.blitz_deck(store, bank, clock().date(), random.Random())
        return BlitzDeck(
            cards=[
                BlitzCard(meaning=c.prompt, options=list(c.options), answer=c.answer)
                for c in cards
                if c.answer is not None
            ]
        )

    @app.post("/api/week/blitz")
    def blitz_score(body: BlitzScore, store: StoreDep) -> BlitzResult:
        now = clock()
        return BlitzResult(best=weekly.record_blitz(store, now.date(), body.score, now))

    return app


def app_from_env() -> FastAPI:
    grader = GeminiGrader(
        genai.Client(api_key=os.environ["GEMINI_API_KEY"]),
        model=os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    )
    return create_app(
        Path(os.environ.get("VOCAB_DB_PATH", "vocab.db")),
        grader,
        parent_pin=os.environ.get("PARENT_PIN") or None,
    )


@contextmanager
def _http_errors() -> Iterator[None]:
    try:
        yield
    except lessons.QuestionNotFoundError as e:
        raise HTTPException(404, "Question not found") from e
    except lessons.AlreadyAnsweredError as e:
        raise HTTPException(409, "Question already answered") from e
    except lessons.InvalidChoiceError as e:
        raise HTTPException(422, "Choice out of range") from e
    except lessons.WrongQuestionKindError as e:
        raise HTTPException(422, "Wrong answer type for this question") from e
    except GradingUnavailableError as e:
        raise HTTPException(503, "AI feedback is unavailable, try again") from e


def _test_view(store: Store, session: Session) -> WeeklyTestView:
    assert session.grade is not None
    return WeeklyTestView(
        id=session.id,
        questions=[_question_view(q) for q in session.questions],
        completed=session.completed,
        score_percent=session.score_percent,
        grade=session.grade,
        current_grade=weekly.current_grade(store),
    )


def _question_view(stored: StoredQuestion) -> QuestionView:
    q = stored.question
    return QuestionView(
        id=stored.id,
        kind=q.kind,
        word=q.word,
        level=q.level,
        prompt=q.prompt,
        options=list(q.options),
        chosen=stored.chosen,
        response=stored.response,
        feedback=stored.feedback,
        score=stored.score,
        correct=stored.correct,
        retry_chosen=stored.retry_chosen,
        retry_response=stored.retry_response,
        retry_feedback=stored.retry_feedback,
        retry_score=stored.retry_score,
        retry_correct=stored.retry_correct,
        example_answer=stored.example_answer,
        can_retry=stored.can_retry,
        finished=stored.finished,
        answer=q.answer if stored.finished else None,
    )
