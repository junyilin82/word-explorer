import pytest

from vocab.words import Word, WordBank, load_word_bank

BANK = load_word_bank()


def _word(name: str, grade: int) -> Word:
    return Word(name, grade, "noun", "m", "e", "p", ("x", "y"), "a ___", ("s",), "o")


def test_bank_has_grades_four_to_six() -> None:
    assert BANK.grades == [4, 5, 6]


def test_words_are_unique_across_grades() -> None:
    names = [w.word for w in BANK.words]
    assert len(names) == len(set(names))


@pytest.mark.parametrize("word", BANK.words, ids=lambda w: w.word)
def test_word_entry_supports_every_question_type(word: Word) -> None:
    name = word.word.lower()
    assert word.cloze.count("___") == 1
    assert len(word.misuses) == 2
    assert len(word.synonyms) == 2
    assert word.odd_one_out not in (word.word, *word.synonyms)
    assert word.practice != word.example
    for sentence in (word.example, word.practice, *word.misuses):
        assert name in sentence.lower()


@pytest.mark.parametrize("word", BANK.words, ids=lambda w: w.word)
def test_word_entry_does_not_give_the_answer_away(word: Word) -> None:
    name = word.word.lower()
    for clue in (word.meaning, word.cloze, *word.synonyms, word.odd_one_out):
        assert name not in clue.lower()


def test_next_words_skips_learned_words() -> None:
    bank = WordBank({4: [_word("a", 4), _word("b", 4), _word("c", 4)]})
    assert [w.word for w in bank.next_words(4, {"a"}, 2)] == ["b", "c"]


def test_next_words_moves_up_a_grade_when_grade_runs_out() -> None:
    bank = WordBank({5: [_word("c", 5)], 4: [_word("a", 4), _word("b", 4)]})
    assert [w.word for w in bank.next_words(4, {"a"}, 3)] == ["b", "c"]


def test_next_words_ignores_lower_grades() -> None:
    bank = WordBank({4: [_word("a", 4)], 5: [_word("b", 5)]})
    assert [w.word for w in bank.next_words(5, set(), 3)] == ["b"]
