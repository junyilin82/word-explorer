import random
from datetime import date, datetime

import pytest

from vocab import debates
from vocab.debate_bank import Side, Stage, load_debate_bank
from vocab.debate_coach import CoachReply, CoachRequest
from vocab.debate_store import DebateStore
from vocab.store import Store

BANK = load_debate_bank()
TUE = date(2026, 12, 1)
WED = date(2026, 12, 2)
NOW = datetime(2026, 12, 1, 17)


class EchoCoach:
    def __init__(self) -> None:
        self.requests: list[CoachRequest] = []

    def coach(self, request: CoachRequest) -> CoachReply:
        self.requests.append(request)
        return CoachReply(
            score=1, did_well="ok", improve="more", tip="tip", opponent_reply="reply"
        )


def _ready(store: Store, debate_store: DebateStore, day: date = TUE) -> int:
    debate = debates.todays_debate(store, debate_store, BANK, day, random.Random(1))
    debates.answer_warmup(debate_store, BANK, debate.id, 0)
    debates.choose_side(debate_store, debate.id, Side.FOR)
    return debate.id


def _argue(debate_store: DebateStore, debate_id: int, stage: Stage) -> None:
    debates.argue(
        debate_store, BANK, EchoCoach(), [], debate_id, stage, "My point.", NOW
    )


def test_todays_debate_is_created_once(store: Store, debate_store: DebateStore) -> None:
    first = debates.todays_debate(store, debate_store, BANK, TUE, random.Random(1))
    second = debates.todays_debate(store, debate_store, BANK, TUE, random.Random(2))
    assert first.id == second.id
    assert debates.stage(first) == Stage.WARMUP
    assert first.grade == 4


def test_new_days_bring_new_topics_and_skills(
    store: Store, debate_store: DebateStore
) -> None:
    first = debates.todays_debate(store, debate_store, BANK, TUE, random.Random(1))
    second = debates.todays_debate(store, debate_store, BANK, WED, random.Random(1))
    assert first.topic != second.topic
    assert first.skill != second.skill


def test_warmup_records_correctness(store: Store, debate_store: DebateStore) -> None:
    debate = debates.todays_debate(store, debate_store, BANK, TUE, random.Random(1))
    answer = BANK.skill(debate.skill).check_answer
    done = debates.answer_warmup(debate_store, BANK, debate.id, answer)
    assert done.warmup_correct is True
    assert debates.stage(done) == Stage.SIDE


def test_warmup_rejects_out_of_range_choice(
    store: Store, debate_store: DebateStore
) -> None:
    debate = debates.todays_debate(store, debate_store, BANK, TUE, random.Random(1))
    with pytest.raises(debates.InvalidChoiceError):
        debates.answer_warmup(debate_store, BANK, debate.id, 9)


def test_side_is_what_the_kid_believes(store: Store, debate_store: DebateStore) -> None:
    debate = debate_store.get(_ready(store, debate_store, TUE))
    assert debate is not None
    assert (debate.believed_side, debate.side) == (Side.FOR, Side.FOR)


def test_challenge_day_flips_the_side(store: Store, debate_store: DebateStore) -> None:
    debate = debate_store.get(_ready(store, debate_store, WED))
    assert debate is not None
    assert (debate.believed_side, debate.side) == (Side.FOR, Side.AGAINST)


def test_turns_follow_the_stages_in_order(
    store: Store, debate_store: DebateStore
) -> None:
    debate_id = _ready(store, debate_store)
    with pytest.raises(debates.WrongStageError):
        _argue(debate_store, debate_id, Stage.REBUTTAL)
    for stage in debates.TURN_STAGES:
        _argue(debate_store, debate_id, stage)
    debate = debate_store.get(debate_id)
    assert debate is not None
    assert debates.stage(debate) == Stage.DONE
    assert debate.completed
    assert debate_store.completed_days() == {TUE}


def test_only_opening_and_rebuttal_get_an_opponent_reply(
    store: Store, debate_store: DebateStore
) -> None:
    debate_id = _ready(store, debate_store)
    for stage in debates.TURN_STAGES:
        _argue(debate_store, debate_id, stage)
    debate = debate_store.get(debate_id)
    assert debate is not None
    assert [t.opponent_reply for t in debate.turns] == ["reply", "reply", None, None]


def test_coach_gets_the_opponents_points_and_transcript(
    store: Store, debate_store: DebateStore
) -> None:
    debate_id = _ready(store, debate_store)
    coach = EchoCoach()
    for stage in (Stage.OPENING, Stage.REBUTTAL):
        debates.argue(debate_store, BANK, coach, [], debate_id, stage, "Point.", NOW)
    debate = debate_store.get(debate_id)
    assert debate is not None
    request = coach.requests[1]
    assert request.opponent_points == BANK.topic(debate.topic).background_against
    assert request.wants_reply
    assert request.transcript == (
        ("Student (opening)", "Point."),
        ("Opponent", "reply"),
    )


def test_points_and_vocab_bonus(store: Store, debate_store: DebateStore) -> None:
    debate_id = _ready(store, debate_store)
    for word_list in (["brave", "calm"], ["brave"]):
        stage = debates.stage(debate_store.get(debate_id))  # type: ignore[arg-type]
        debates.argue(
            debate_store,
            BANK,
            EchoCoach(),
            word_list,
            debate_id,
            stage,
            "I was brave and calm.",
            NOW,
        )
    warmup = int(bool(debate_store.get(debate_id).warmup_correct))  # type: ignore[union-attr]
    assert debate_store.points() == warmup + 2
    # "brave" counts once per debate.
    assert debate_store.vocab_word_count() == 2


def test_vocab_used_matches_word_endings() -> None:
    words = ["gather", "brave", "observe"]
    text = "We gathered bravely, and I OBSERVED it."
    assert debates.vocab_used(text, words) == ("gather", "brave", "observe")
    assert debates.vocab_used("the leather bag", ["eat"]) == ()
