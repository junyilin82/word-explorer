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

from vocab import badges, debates, lessons, progress, reports, weekly
from vocab.debate_bank import Side, Stage, load_debate_bank
from vocab.debate_coach import Coach, GeminiCoach
from vocab.debate_store import Debate, DebateStore, Turn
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


class SkillView(BaseModel):
    name: str
    explanation: str
    example: str
    check_prompt: str
    check_options: list[str]
    # Revealed only after the warm-up is answered.
    check_answer: int | None


class TurnView(BaseModel):
    stage: str
    level: str
    argument: str
    score: int
    did_well: str
    improve: str
    tip: str
    opponent_reply: str | None
    vocab_words: list[str]


class DebateView(BaseModel):
    id: int
    day: str
    motion: str
    skill: SkillView
    warmup_choice: int | None
    warmup_correct: bool | None
    believed_side: Side | None
    side: Side | None
    stage: Stage
    # What to write for the current turn, when it's a writing turn.
    prompt: str | None
    level: str | None
    turns: list[TurnView]
    completed: bool
    streak: int
    # Words that earn bonus XP when used in an argument.
    week_words: list[str]


class DebateSummaryView(BaseModel):
    day: str
    motion: str
    believed_side: Side | None
    side: Side | None
    turns: list[TurnView]


class WarmupRequest(BaseModel):
    choice: int


class SideRequest(BaseModel):
    believed: Side


class ArgueRequest(BaseModel):
    stage: Stage
    # The cap bounds what one turn can cost in AI tokens.
    argument: str = Field(min_length=1, max_length=800)


class ParentSummary(BaseModel):
    grade: int
    spelling: SpellingAccuracyView
    available_grades: list[int]
    progress: ProgressResponse
    tests: list[TestResultView]
    struggling_words: list[WordAccuracyView]
    written_answers: list[WrittenAnswerView]
    debates: list[DebateSummaryView]


class GradeRequest(BaseModel):
    grade: int


def create_app(
    db_path: Path,
    grader: Grader,
    coach: Coach,
    parent_pin: str | None = None,
    clock: Callable[[], datetime] = datetime.now,
) -> FastAPI:
    app = FastAPI(title="Word Explorer")
    bank = load_word_bank()
    debate_bank = load_debate_bank()
    with closing(sqlite3.connect(db_path)) as conn:
        migrate(conn)

    def get_conn() -> Iterator[sqlite3.Connection]:
        # Sync dependencies and endpoints may run on different threadpool threads.
        conn = sqlite3.connect(db_path, check_same_thread=False)
        try:
            yield conn
        finally:
            conn.close()

    ConnDep = Annotated[sqlite3.Connection, Depends(get_conn)]

    def get_store(conn: ConnDep) -> Store:
        return Store(conn)

    def get_debates(conn: ConnDep) -> DebateStore:
        return DebateStore(conn)

    StoreDep = Annotated[Store, Depends(get_store)]
    DebatesDep = Annotated[DebateStore, Depends(get_debates)]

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

    def progress_of(store: Store, debate_store: DebateStore) -> ProgressResponse:
        return ProgressResponse(
            xp=progress.xp(
                store.app_graded_correct_count(),
                store.written_score_total(),
                store.blitz_best_total(),
                debate_store.points(),
                debate_store.vocab_word_count(),
            ),
            streak=progress.streak(store.completed_lesson_days(), clock().date()),
            words_learned=len(store.learned_words()),
            grade=weekly.current_grade(store),
        )

    @app.get("/api/progress")
    def get_progress(store: StoreDep, debate_store: DebatesDep) -> ProgressResponse:
        return progress_of(store, debate_store)

    @app.get("/api/collection")
    def collection(store: StoreDep, debate_store: DebatesDep) -> CollectionResponse:
        words = [bank.get(w) for w in store.learned_words()]
        return CollectionResponse(
            words=[
                CollectionWord(**WordCard.from_word(w).model_dump(), grade=w.grade)
                for w in words
            ],
            badges=[
                BadgeView(**vars(b))
                for b in badges.badges(reports.badge_stats(store, debate_store))
            ],
        )

    @app.get("/api/parent/summary", dependencies=[ParentDep])
    def parent_summary(store: StoreDep, debate_store: DebatesDep) -> ParentSummary:
        attempts, correct = store.spelling_accuracy()
        return ParentSummary(
            grade=weekly.current_grade(store),
            spelling=SpellingAccuracyView(attempts=attempts, correct=correct),
            available_grades=bank.grades,
            progress=progress_of(store, debate_store),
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
            debates=[
                DebateSummaryView(
                    day=d.day.isoformat(),
                    motion=debate_bank.topic(d.topic).motion,
                    believed_side=d.believed_side,
                    side=d.side,
                    turns=[_turn_view(t) for t in d.turns],
                )
                for d in debate_store.recent(limit=10)
                if d.turns
            ],
        )

    @app.put("/api/parent/grade", dependencies=[ParentDep])
    def set_grade(
        body: GradeRequest, store: StoreDep, debate_store: DebatesDep
    ) -> ProgressResponse:
        if body.grade not in bank.grades:
            raise HTTPException(422, f"Grade must be one of {bank.grades}")
        store.set_grade(body.grade)
        return progress_of(store, debate_store)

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

    def debate_view(
        store: Store, debate_store: DebateStore, debate: Debate
    ) -> DebateView:
        skill = debate_bank.skill(debate.skill)
        stage = debates.stage(debate)
        guide = debates.GUIDES.get(stage)
        return DebateView(
            id=debate.id,
            day=debate.day.isoformat(),
            motion=debate_bank.topic(debate.topic).motion,
            skill=SkillView(
                name=skill.name,
                explanation=skill.explanation,
                example=skill.example,
                check_prompt=skill.check_prompt,
                check_options=list(skill.check_options),
                check_answer=(
                    None if debate.warmup_choice is None else skill.check_answer
                ),
            ),
            warmup_choice=debate.warmup_choice,
            warmup_correct=debate.warmup_correct,
            believed_side=debate.believed_side,
            side=debate.side,
            stage=stage,
            prompt=guide and guide.prompt,
            level=guide and guide.level,
            turns=[_turn_view(t) for t in debate.turns],
            completed=debate.completed,
            streak=progress.streak(debate_store.completed_days(), clock().date()),
            week_words=store.week_words(weekly.week_start(debate.day)),
        )

    @app.get("/api/debate/today")
    def todays_debate(store: StoreDep, debate_store: DebatesDep) -> DebateView:
        debate = debates.todays_debate(
            store, debate_store, debate_bank, clock().date(), random.Random()
        )
        return debate_view(store, debate_store, debate)

    @app.post("/api/debate/{debate_id}/warmup")
    def debate_warmup(
        debate_id: int, body: WarmupRequest, store: StoreDep, debate_store: DebatesDep
    ) -> DebateView:
        with _http_errors():
            debate = debates.answer_warmup(
                debate_store, debate_bank, debate_id, body.choice
            )
        return debate_view(store, debate_store, debate)

    @app.post("/api/debate/{debate_id}/side")
    def debate_side(
        debate_id: int, body: SideRequest, store: StoreDep, debate_store: DebatesDep
    ) -> DebateView:
        with _http_errors():
            debate = debates.choose_side(debate_store, debate_id, body.believed)
        return debate_view(store, debate_store, debate)

    @app.post("/api/debate/{debate_id}/argue")
    def debate_argue(
        debate_id: int, body: ArgueRequest, store: StoreDep, debate_store: DebatesDep
    ) -> DebateView:
        with _http_errors():
            current = debate_store.get(debate_id)
            week_words = (
                store.week_words(weekly.week_start(current.day)) if current else []
            )
            debate = debates.argue(
                debate_store,
                debate_bank,
                coach,
                week_words,
                debate_id,
                body.stage,
                body.argument.strip(),
                clock(),
            )
        return debate_view(store, debate_store, debate)

    return app


def app_from_env() -> FastAPI:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    return create_app(
        Path(os.environ.get("VOCAB_DB_PATH", "vocab.db")),
        GeminiGrader(client, model),
        GeminiCoach(client, model),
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
    except debates.DebateNotFoundError as e:
        raise HTTPException(404, "Debate not found") from e
    except debates.WrongStageError as e:
        raise HTTPException(409, "That step of the debate is already done") from e
    except debates.InvalidChoiceError as e:
        raise HTTPException(422, "Choice out of range") from e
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


def _turn_view(turn: Turn) -> TurnView:
    return TurnView(
        stage=turn.stage,
        level=debates.GUIDES[turn.stage].level,
        argument=turn.argument,
        score=turn.score,
        did_well=turn.did_well,
        improve=turn.improve,
        tip=turn.tip,
        opponent_reply=turn.opponent_reply,
        vocab_words=list(turn.vocab_words),
    )
