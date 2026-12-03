"""Daily debate flow: a skill warm-up, picking a side, then four turns with AI
feedback after each."""

import random
import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime

from vocab import weekly
from vocab.debate_bank import DebateBank, Side, Stage
from vocab.debate_coach import Coach, CoachRequest
from vocab.debate_store import Debate, DebateStore, Turn
from vocab.questions import Level
from vocab.store import Store

# Once a week the kid argues the side they don't believe, to see both sides.
FLIP_WEEKDAY = 2  # Wednesday


@dataclass(frozen=True)
class TurnGuide:
    level: Level
    prompt: str
    # What the coach scores the turn on.
    goal: str
    opponent_replies: bool


GUIDES = {
    Stage.OPENING: TurnGuide(
        Level.APPLY,
        "Your opening: say what you think (your claim), give a reason, and back it up"
        " with an example.",
        "a clear claim, a reason, and an example or evidence that supports it.",
        opponent_replies=True,
    ),
    Stage.REBUTTAL: TurnGuide(
        Level.ANALYZE,
        "Find the weak spot in your opponent's argument. Say why it's weak, then"
        " answer it.",
        "names a specific weak spot in the opponent's last argument, explains why it"
        " is weak, and answers it.",
        opponent_replies=True,
    ),
    Stage.CLOSING: TurnGuide(
        Level.CREATE,
        "Your closing: sum up your best points and say why your side wins.",
        "sums up the student's strongest points and says why their side wins,"
        " without brand-new arguments.",
        opponent_replies=False,
    ),
    Stage.JUDGE: TurnGuide(
        Level.EVALUATE,
        "Be the judge: which argument in this debate was the strongest, yours or"
        " your opponent's? Explain why.",
        "picks one specific argument from the debate and gives a fair reason;"
        " honestly praising a strong opponent point counts as fair.",
        opponent_replies=False,
    ),
}
TURN_STAGES = tuple(GUIDES)


class DebateNotFoundError(Exception):
    pass


class WrongStageError(Exception):
    pass


class InvalidChoiceError(Exception):
    pass


def stage(debate: Debate) -> Stage:
    if debate.warmup_choice is None:
        return Stage.WARMUP
    if debate.side is None:
        return Stage.SIDE
    done = {t.stage for t in debate.turns}
    return next((s for s in TURN_STAGES if s not in done), Stage.DONE)


def todays_debate(
    store: Store,
    debates: DebateStore,
    bank: DebateBank,
    today: date,
    rng: random.Random,
) -> Debate:
    debate = debates.get_on(today)
    if debate is not None:
        return debate
    grade = weekly.current_grade(store)
    topic = bank.next_topic(grade, debates.used_topics(), rng)
    skill = bank.skill_for(debates.count())
    try:
        return debates.create(today, topic.id, skill.id, grade)
    except sqlite3.IntegrityError:
        # A concurrent request created today's debate first.
        debate = debates.get_on(today)
        assert debate is not None
        return debate


def answer_warmup(
    debates: DebateStore, bank: DebateBank, debate_id: int, choice: int
) -> Debate:
    debate = _at_stage(debates, debate_id, Stage.WARMUP)
    skill = bank.skill(debate.skill)
    if not 0 <= choice < len(skill.check_options):
        raise InvalidChoiceError(choice)
    debates.record_warmup(debate_id, choice, choice == skill.check_answer)
    return _reload(debates, debate_id)


def choose_side(debates: DebateStore, debate_id: int, believed: Side) -> Debate:
    debate = _at_stage(debates, debate_id, Stage.SIDE)
    side = believed.other if debate.day.weekday() == FLIP_WEEKDAY else believed
    debates.record_side(debate_id, believed, side)
    return _reload(debates, debate_id)


def argue(
    debates: DebateStore,
    bank: DebateBank,
    coach: Coach,
    week_words: list[str],
    debate_id: int,
    turn_stage: Stage,
    argument: str,
    now: datetime,
) -> Debate:
    debate = _at_stage(debates, debate_id, turn_stage)
    assert debate.side is not None
    guide = GUIDES[turn_stage]
    topic = bank.topic(debate.topic)
    reply = coach.coach(
        CoachRequest(
            grade=debate.grade,
            motion=topic.motion,
            student_side=debate.side,
            opponent_points=topic.background(debate.side.other),
            skill=bank.skill(debate.skill).name,
            stage=turn_stage,
            goal=guide.goal,
            wants_reply=guide.opponent_replies,
            transcript=transcript(debate),
            turn=argument,
        )
    )
    turn = Turn(
        stage=turn_stage,
        argument=argument,
        score=reply.score,
        did_well=reply.did_well,
        improve=reply.improve,
        tip=reply.tip,
        opponent_reply=(reply.opponent_reply or None)
        if guide.opponent_replies
        else None,
        vocab_words=vocab_used(argument, week_words),
    )
    is_last = turn_stage == TURN_STAGES[-1]
    try:
        debates.add_turn(debate_id, turn, completed_at=now if is_last else None)
    except sqlite3.IntegrityError as e:
        # A concurrent request answered this stage first.
        raise WrongStageError(turn_stage) from e
    return _reload(debates, debate_id)


def transcript(debate: Debate) -> tuple[tuple[str, str], ...]:
    lines: list[tuple[str, str]] = []
    for turn in debate.turns:
        lines.append((f"Student ({turn.stage})", turn.argument))
        if turn.opponent_reply:
            lines.append(("Opponent", turn.opponent_reply))
    return tuple(lines)


def vocab_used(text: str, words: list[str]) -> tuple[str, ...]:
    """Words that appear in the text, including endings like -s, -ed and -ing."""
    return tuple(
        w for w in words if re.search(rf"\b{re.escape(w)}\w*", text, re.IGNORECASE)
    )


def _at_stage(debates: DebateStore, debate_id: int, expected: Stage) -> Debate:
    debate = debates.get(debate_id)
    if debate is None:
        raise DebateNotFoundError(debate_id)
    if stage(debate) != expected:
        raise WrongStageError(expected)
    return debate


def _reload(debates: DebateStore, debate_id: int) -> Debate:
    debate = debates.get(debate_id)
    assert debate is not None
    return debate
