from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from vocab.app import create_app
from vocab.debate_coach import CoachReply, CoachRequest
from vocab.grading import Grade, GradingUnavailableError
from vocab.words import load_word_bank


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 2, 16, 0)

    def __call__(self) -> datetime:
        return self.now


class FakeGrader:
    def __init__(self) -> None:
        self.grade_to_return = Grade(
            score=2, feedback="Great job!", example_answer="Example."
        )
        self.fail = False
        self.calls: list[tuple[str, str, str]] = []

    def grade(self, prompt: str, rubric: str, response: str) -> Grade:
        self.calls.append((prompt, rubric, response))
        if self.fail:
            raise GradingUnavailableError
        return self.grade_to_return


class FakeCoach:
    def __init__(self) -> None:
        self.requests: list[CoachRequest] = []

    def coach(self, request: CoachRequest) -> CoachReply:
        self.requests.append(request)
        return CoachReply(
            score=2,
            did_well="Clear claim!",
            improve="Add an example.",
            tip="Use signposts.",
            opponent_reply="But think about this...",
        )


PIN = "2468"


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def grader() -> FakeGrader:
    return FakeGrader()


@pytest.fixture
def coach() -> FakeCoach:
    return FakeCoach()


@pytest.fixture
def client(
    tmp_path: Path, grader: FakeGrader, coach: FakeCoach, clock: Clock
) -> TestClient:
    app = create_app(
        tmp_path / "test.db", grader=grader, coach=coach, parent_pin=PIN, clock=clock
    )
    return TestClient(app)


def _questions(client: TestClient, kind: str) -> list[dict[str, Any]]:
    questions = client.get("/api/today").json()["questions"]
    return [q for q in questions if q["kind"] == kind]


def _respond(client: TestClient, qid: int, text: str = "Yes, because...") -> Any:
    return client.post(f"/api/questions/{qid}/respond", json={"response": text})


def _spell(client: TestClient, qid: int, text: str) -> Any:
    return client.post(f"/api/questions/{qid}/spell", json={"spelling": text})


def _answer(client: TestClient, q: dict[str, Any]) -> None:
    if q["kind"] == "written":
        _respond(client, q["id"])
    elif q["kind"] == "spelling":
        _spell(client, q["id"], q["word"])
    else:
        client.post(f"/api/questions/{q['id']}/answer", json={"choice": 0})


def test_today_has_three_words_and_hides_answers(client: TestClient) -> None:
    body = client.get("/api/today").json()
    assert body["day"] == "2026-12-02"
    assert len(body["words"]) == 3
    assert len(body["questions"]) == 19
    assert all(q["answer"] is None for q in body["questions"])
    assert body["completed"] is False


def test_today_has_evaluate_and_create_written_questions(client: TestClient) -> None:
    levels = [q["level"] for q in _questions(client, "written")]
    assert levels == ["evaluate"] * 3 + ["create"]


def test_rubric_is_not_sent_to_the_browser(client: TestClient) -> None:
    assert "rubric" not in _questions(client, "written")[0]


def test_today_is_stable_within_a_day(client: TestClient) -> None:
    assert client.get("/api/today").json() == client.get("/api/today").json()


def test_next_day_brings_new_words(client: TestClient, clock: Clock) -> None:
    first = {w["word"] for w in client.get("/api/today").json()["words"]}
    clock.now = datetime(2026, 12, 3, 16, 0)
    second = {w["word"] for w in client.get("/api/today").json()["words"]}
    assert first.isdisjoint(second)


def test_answer_reports_correctness_and_reveals_answer(client: TestClient) -> None:
    question = _questions(client, "choice")[0]
    body = client.post(
        f"/api/questions/{question['id']}/answer", json={"choice": 1}
    ).json()
    assert body["chosen"] == 1
    assert body["correct"] == (body["answer"] == 1)


def _choose(client: TestClient, qid: int, choice: int) -> Any:
    return client.post(f"/api/questions/{qid}/answer", json={"choice": choice})


def _first_miss(client: TestClient) -> dict[str, Any]:
    """Answers choice questions with option 0 until one is wrong; returns it."""
    for q in _questions(client, "choice"):
        body = _choose(client, q["id"], 0).json()
        if not body["correct"]:
            return body
    raise AssertionError("every first option was right")


def test_a_miss_hides_the_answer_and_allows_one_retry(client: TestClient) -> None:
    missed = _first_miss(client)
    assert missed["answer"] is None
    assert missed["can_retry"] is True
    assert missed["finished"] is False

    retry = _choose(client, missed["id"], 1).json()
    assert retry["retry_chosen"] == 1
    assert retry["finished"] is True
    assert retry["answer"] is not None
    assert retry["chosen"] == 0
    assert retry["correct"] is False
    assert _choose(client, missed["id"], 2).status_code == 409


def test_a_right_answer_is_final(client: TestClient) -> None:
    for q in _questions(client, "choice"):
        body = _choose(client, q["id"], 0).json()
        if body["correct"]:
            assert body["finished"] is True
            assert body["can_retry"] is False
            assert _choose(client, q["id"], 1).status_code == 409
            return
    raise AssertionError("no first option was right")


def test_retries_do_not_earn_xp(client: TestClient) -> None:
    missed = _first_miss(client)
    xp_before = client.get("/api/progress").json()["xp"]
    for choice in range(4):
        if _choose(client, missed["id"], choice).status_code == 200:
            break
    assert client.get("/api/progress").json()["xp"] == xp_before


def test_unknown_question_is_404(client: TestClient) -> None:
    response = client.post("/api/questions/999/answer", json={"choice": 0})
    assert response.status_code == 404


def test_out_of_range_choice_is_422(client: TestClient) -> None:
    qid = _questions(client, "choice")[0]["id"]
    response = client.post(f"/api/questions/{qid}/answer", json={"choice": 9})
    assert response.status_code == 422


def test_respond_stores_ai_feedback(client: TestClient, grader: FakeGrader) -> None:
    question = _questions(client, "written")[0]
    body = _respond(
        client, question["id"], "  No, cakes can't feel unwilling.  "
    ).json()
    assert body["response"] == "No, cakes can't feel unwilling."
    assert body["feedback"] == "Great job!"
    assert body["score"] == 2
    assert body["correct"] is True
    prompt, rubric, response = grader.calls[0]
    assert prompt == question["prompt"]
    assert rubric
    assert response == "No, cakes can't feel unwilling."


def test_score_zero_is_not_correct(client: TestClient, grader: FakeGrader) -> None:
    grader.grade_to_return = Grade(
        score=0, feedback="Try again!", example_answer="Example."
    )
    body = _respond(client, _questions(client, "written")[0]["id"]).json()
    assert body["correct"] is False


def test_full_marks_written_answer_is_final(client: TestClient) -> None:
    qid = _questions(client, "written")[0]["id"]
    body = _respond(client, qid).json()
    assert body["example_answer"] == "Example."
    assert body["can_retry"] is False
    assert _respond(client, qid).status_code == 409


def test_written_answer_can_be_revised_once(
    client: TestClient, grader: FakeGrader
) -> None:
    qid = _questions(client, "written")[0]["id"]
    grader.grade_to_return = Grade(
        score=1, feedback="Add a reason.", example_answer="E"
    )
    first = _respond(client, qid, "No.").json()
    assert first["can_retry"] is True
    assert first["finished"] is True

    grader.grade_to_return = Grade(score=2, feedback="Much better!", example_answer="E")
    revised = _respond(client, qid, "No, because cakes can't feel.").json()
    assert revised["score"] == 1
    assert revised["retry_score"] == 2
    assert revised["retry_feedback"] == "Much better!"
    assert revised["can_retry"] is False
    assert _respond(client, qid, "again").status_code == 409
    assert client.get("/api/progress").json()["xp"] == 10


def test_respond_rejects_blank_and_too_long_answers(client: TestClient) -> None:
    qid = _questions(client, "written")[0]["id"]
    assert _respond(client, qid, "").status_code == 422
    assert _respond(client, qid, "x" * 601).status_code == 422


def test_answer_types_must_match_question_kind(client: TestClient) -> None:
    choice_id = _questions(client, "choice")[0]["id"]
    written_id = _questions(client, "written")[0]["id"]
    assert _respond(client, choice_id).status_code == 422
    response = client.post(f"/api/questions/{written_id}/answer", json={"choice": 0})
    assert response.status_code == 422


def test_grader_outage_is_503_and_allows_retry(
    client: TestClient, grader: FakeGrader
) -> None:
    qid = _questions(client, "written")[0]["id"]
    grader.fail = True
    assert _respond(client, qid).status_code == 503
    grader.fail = False
    assert _respond(client, qid).status_code == 200


def test_progress_starts_empty(client: TestClient) -> None:
    body = client.get("/api/progress").json()
    assert body == {"xp": 0, "streak": 0, "words_learned": 0, "grade": 4}


def test_finishing_all_questions_completes_the_day(
    client: TestClient, grader: FakeGrader
) -> None:
    grader.grade_to_return = Grade(
        score=1, feedback="Nice try!", example_answer="Example."
    )
    correct = 0
    for q in _questions(client, "choice"):
        result = client.post(f"/api/questions/{q['id']}/answer", json={"choice": 0})
        correct += result.json()["correct"]
    for i, q in enumerate(_questions(client, "spelling")):
        attempt = q["word"] if i == 0 else "wrong"
        result = client.post(
            f"/api/questions/{q['id']}/spell", json={"spelling": attempt}
        )
        correct += result.json()["correct"]
    assert client.get("/api/today").json()["completed"] is False

    written = _questions(client, "written")
    for q in written:
        _respond(client, q["id"])

    assert client.get("/api/today").json()["completed"] is True
    assert client.get("/api/progress").json() == {
        "xp": (correct + len(written)) * 10,
        "streak": 1,
        "words_learned": 3,
        "grade": 4,
    }


def test_lesson_a_week_later_starts_with_a_warmup(
    client: TestClient, clock: Clock
) -> None:
    first = {w["word"] for w in client.get("/api/today").json()["words"]}
    clock.now = datetime(2026, 12, 9, 16, 0)
    questions = client.get("/api/today").json()["questions"]
    assert "Warm-up" in questions[0]["prompt"]
    assert questions[0]["word"] in first
    assert len(questions) == 20


SATURDAY = datetime(2026, 12, 5, 10, 0)


def test_week_offers_challenge_on_weekend_after_lessons(
    client: TestClient, clock: Clock
) -> None:
    assert client.get("/api/week").json()["weekend_challenge"] is False
    words = [w["word"] for w in client.get("/api/today").json()["words"]]
    clock.now = SATURDAY
    body = client.get("/api/week").json()
    assert body["weekend_challenge"] is True
    assert body["week"] == "2026-11-30"
    assert [w["word"] for w in body["words"]] == words
    assert body["test"] is None
    assert body["blitz_best"] is None


def test_weekly_test_without_words_is_409(client: TestClient, clock: Clock) -> None:
    clock.now = SATURDAY
    assert client.post("/api/week/test").status_code == 409


def test_finishing_weekly_test_reports_score(
    client: TestClient, clock: Clock, grader: FakeGrader
) -> None:
    client.get("/api/today")
    clock.now = SATURDAY
    test = client.post("/api/week/test").json()
    assert test["grade"] == 4
    assert client.post("/api/week/test").json()["id"] == test["id"]

    for q in test["questions"]:
        _answer(client, q)

    finished = client.get("/api/week").json()["test"]
    assert finished["completed"] is True
    assert 0 <= finished["score_percent"] <= 100
    assert finished["current_grade"] == 4


def test_blitz_deck_and_best_score(client: TestClient, clock: Clock) -> None:
    client.get("/api/today")
    clock.now = SATURDAY
    cards = client.get("/api/week/blitz").json()["cards"]
    assert len(cards) == 3
    assert all(0 <= c["answer"] < len(c["options"]) for c in cards)

    assert client.post("/api/week/blitz", json={"score": 6}).json() == {"best": 6}
    assert client.post("/api/week/blitz", json={"score": 2}).json() == {"best": 6}
    assert client.get("/api/week").json()["blitz_best"] == 6
    assert client.get("/api/progress").json()["xp"] == 30


def test_blitz_score_must_be_sane(client: TestClient) -> None:
    assert client.post("/api/week/blitz", json={"score": -1}).status_code == 422


def _finish_lesson(client: TestClient) -> None:
    for q in client.get("/api/today").json()["questions"]:
        _answer(client, q)


def test_week_lists_missed_days(client: TestClient, clock: Clock) -> None:
    client.get("/api/today")
    clock.now = datetime(2026, 12, 4, 16, 0)
    assert client.get("/api/week").json()["catch_up_days"] == [
        "2026-12-02",
        "2026-12-03",
    ]


def test_catching_up_a_missed_day_teaches_new_words(
    client: TestClient, clock: Clock
) -> None:
    first = {w["word"] for w in client.get("/api/today").json()["words"]}
    _finish_lesson(client)
    clock.now = datetime(2026, 12, 4, 16, 0)
    body = client.get("/api/lessons/2026-12-03").json()
    assert body["day"] == "2026-12-03"
    assert first.isdisjoint(w["word"] for w in body["words"])
    for q in body["questions"]:
        _answer(client, q)
    assert client.get("/api/week").json()["catch_up_days"] == []
    assert client.get("/api/progress").json()["streak"] == 2


def test_catch_up_rejects_days_with_nothing_to_catch_up(client: TestClient) -> None:
    client.get("/api/today")
    assert client.get("/api/lessons/2026-12-02").status_code == 409
    assert client.get("/api/lessons/2026-12-01").status_code == 409


def test_collection_starts_empty_with_locked_badges(client: TestClient) -> None:
    body = client.get("/api/collection").json()
    assert body["words"] == []
    assert len(body["badges"]) == 7
    assert not any(b["earned"] for b in body["badges"])


def test_collection_after_first_lesson(client: TestClient) -> None:
    _finish_lesson(client)
    body = client.get("/api/collection").json()
    assert [w["grade"] for w in body["words"]] == [4, 4, 4]
    earned = {b["id"] for b in body["badges"] if b["earned"]}
    assert earned == {"first-lesson"}


def test_parent_view_needs_the_pin(client: TestClient) -> None:
    assert client.get("/api/parent/summary").status_code == 401
    wrong = client.get("/api/parent/summary", headers={"X-Parent-Pin": "0000"})
    assert wrong.status_code == 401


def test_parent_view_is_off_without_a_configured_pin(
    tmp_path: Path, grader: FakeGrader, coach: FakeCoach
) -> None:
    client = TestClient(create_app(tmp_path / "nopin.db", grader=grader, coach=coach))
    response = client.get("/api/parent/summary", headers={"X-Parent-Pin": ""})
    assert response.status_code == 503


def test_parent_summary_shows_progress_and_writing(client: TestClient) -> None:
    _finish_lesson(client)
    body = client.get("/api/parent/summary", headers={"X-Parent-Pin": PIN}).json()
    assert body["grade"] == 4
    assert body["available_grades"] == [4, 5, 6]
    assert body["progress"]["words_learned"] == 3
    assert body["tests"] == []
    assert len(body["written_answers"]) == 4
    assert body["written_answers"][0]["feedback"] == "Great job!"
    for word in body["struggling_words"]:
        assert word["correct"] < word["attempts"]


def test_parent_can_change_the_grade(client: TestClient) -> None:
    headers = {"X-Parent-Pin": PIN}
    response = client.put("/api/parent/grade", json={"grade": 6}, headers=headers)
    assert response.json()["grade"] == 6
    bank = load_word_bank()
    words = client.get("/api/today").json()["words"]
    assert {bank.get(w["word"]).grade for w in words} == {6}
    assert client.get("/api/progress").json()["grade"] == 6


def test_parent_grade_must_exist(client: TestClient) -> None:
    headers = {"X-Parent-Pin": PIN}
    response = client.put("/api/parent/grade", json={"grade": 9}, headers=headers)
    assert response.status_code == 422
    assert client.put("/api/parent/grade", json={"grade": 5}).status_code == 401


def test_spelling_is_graded_by_the_app(client: TestClient, grader: FakeGrader) -> None:
    q = _questions(client, "spelling")[0]
    body = _spell(client, q["id"], f"  {q['word'].upper()} ").json()
    assert body["correct"] is True
    assert body["response"] == f"  {q['word'].upper()} "
    assert grader.calls == []
    wrong = _spell(client, _questions(client, "spelling")[1]["id"], "xyz").json()
    assert wrong["correct"] is False


def test_misspelling_must_be_fixed_before_moving_on(client: TestClient) -> None:
    q = _questions(client, "spelling")[0]
    first = _spell(client, q["id"], "zzz").json()
    assert first["finished"] is False
    still_wrong = _spell(client, q["id"], "zzzz").json()
    assert still_wrong["can_retry"] is True
    fixed = _spell(client, q["id"], q["word"]).json()
    assert fixed["retry_correct"] is True
    assert fixed["finished"] is True
    assert fixed["correct"] is False
    assert _spell(client, q["id"], q["word"]).status_code == 409


def test_spelling_needs_the_spell_endpoint(client: TestClient) -> None:
    q = _questions(client, "spelling")[0]
    assert _respond(client, q["id"]).status_code == 422
    assert _spell(client, _questions(client, "choice")[0]["id"], "x").status_code == 422
    assert _spell(client, q["id"], "").status_code == 422


def test_parent_summary_reports_spelling(client: TestClient) -> None:
    q = _questions(client, "spelling")[0]
    _spell(client, q["id"], q["word"])
    body = client.get("/api/parent/summary", headers={"X-Parent-Pin": PIN}).json()
    assert body["spelling"] == {"attempts": 1, "correct": 1}


def _debate_to_turns(client: TestClient, believed: str = "for") -> dict[str, Any]:
    debate = client.get("/api/debate/today").json()
    client.post(f"/api/debate/{debate['id']}/warmup", json={"choice": 0})
    return client.post(
        f"/api/debate/{debate['id']}/side", json={"believed": believed}
    ).json()


def _argue(client: TestClient, debate: dict[str, Any], argument: str) -> Any:
    return client.post(
        f"/api/debate/{debate['id']}/argue",
        json={"stage": debate["stage"], "argument": argument},
    )


def test_debate_starts_with_the_warmup(client: TestClient) -> None:
    body = client.get("/api/debate/today").json()
    assert body["stage"] == "warmup"
    assert body["motion"].endswith(".")
    assert body["skill"]["check_answer"] is None
    assert body["prompt"] is None
    assert client.get("/api/debate/today").json()["id"] == body["id"]


def test_warmup_reveals_answer_then_asks_for_a_side(client: TestClient) -> None:
    debate = client.get("/api/debate/today").json()
    body = client.post(f"/api/debate/{debate['id']}/warmup", json={"choice": 0}).json()
    assert body["stage"] == "side"
    assert body["skill"]["check_answer"] is not None
    again = client.post(f"/api/debate/{debate['id']}/warmup", json={"choice": 0})
    assert again.status_code == 409


def test_full_debate_with_feedback_after_each_turn(
    client: TestClient, coach: FakeCoach
) -> None:
    debate = _debate_to_turns(client, believed="against")
    assert debate["side"] == "for"  # Wednesday is challenge day.
    assert debate["stage"] == "opening"
    for stage in ("opening", "rebuttal", "closing", "judge"):
        assert debate["stage"] == stage
        assert debate["prompt"]
        response = _argue(client, debate, f"My {stage}.")
        assert response.status_code == 200
        debate = response.json()
    assert debate["stage"] == "done"
    assert debate["completed"] is True
    assert debate["streak"] == 1
    assert [t["opponent_reply"] is not None for t in debate["turns"]] == [
        True,
        True,
        False,
        False,
    ]
    assert debate["turns"][0]["did_well"] == "Clear claim!"
    assert [t["level"] for t in debate["turns"]] == [
        "apply",
        "analyze",
        "create",
        "evaluate",
    ]
    assert coach.requests[1].transcript[0] == ("Student (opening)", "My opening.")
    assert coach.requests[0].student_side == "for"


def test_argue_rejects_the_wrong_stage(client: TestClient) -> None:
    debate = _debate_to_turns(client)
    response = client.post(
        f"/api/debate/{debate['id']}/argue",
        json={"stage": "closing", "argument": "Skipping ahead."},
    )
    assert response.status_code == 409


def test_debate_vocab_words_earn_bonus_xp(client: TestClient) -> None:
    words = [w["word"] for w in client.get("/api/today").json()["words"]]
    debate = _debate_to_turns(client)
    before = client.get("/api/progress").json()["xp"]
    turn = _argue(client, debate, f"I think so, and I am {words[0]}.").json()["turns"]
    assert turn[0]["vocab_words"] == [words[0]]
    # 10 XP per coach point (2) plus 5 for the vocabulary word.
    assert client.get("/api/progress").json()["xp"] == before + 25


def test_debate_coach_outage_is_503(client: TestClient, coach: FakeCoach) -> None:
    debate = _debate_to_turns(client)

    def fail(request: CoachRequest) -> CoachReply:
        raise GradingUnavailableError

    coach.coach = fail  # type: ignore[method-assign]
    assert _argue(client, debate, "My opening.").status_code == 503


def test_parent_summary_shows_debates(client: TestClient) -> None:
    debate = _debate_to_turns(client)
    _argue(client, debate, "My opening.")
    body = client.get("/api/parent/summary", headers={"X-Parent-Pin": PIN}).json()
    assert len(body["debates"]) == 1
    assert body["debates"][0]["turns"][0]["argument"] == "My opening."
