import pytest

from course_kit.studio.checks import doubts, wrong_sums


@pytest.mark.parametrize(
    "text",
    [
        "The estimate is 10 + 0.25*(14 - 10) = 11 metres.",
        "K = 25 / (25 + 10) = 0.714, so 50 + 0.714 * (60 - 50) = 57.14.",
        "4 / sqrt(4) = 4 / 2 = 2 metres",
        "0.25(14 − 10) = 1 and 2 × 3 = 6.",
        "1,000 * 2 = 2,000 and 2^3 = 8 and 10 / 3 = 3.33",
        # Not claims about the numbers alone.
        "x + 4 = 10, P1 + 2 = 5, n-1 = 3, 25% * 40 = 10, 2 m * 3 = 6 m, 3 + 4 = 2x",
        "2 + 2 = 2 * 2, 9**9**9 = 1, f(2) = 5, on 12-28 = Monday",
    ],
)
def test_correct_or_symbolic_text_is_accepted(text):
    assert wrong_sums(text) == []


def test_wrong_sums_are_reported_with_their_value():
    text = "The corrected estimate is 12 + 0.2857 * (16 - 12) = 12.75. Then 6 / 3 = 2."
    assert wrong_sums(text) == ["12 + 0.2857 * (16 - 12) = 12.75 should be 13.14"]


def test_answer_that_differs_from_its_explanation_is_reported():
    lesson = dict(scenes=["Text."], question="Estimate?", answer="55 metres", feedback="50 + 0.714 * 10 = 57.14.")
    assert doubts(lesson) == ["The explanation never arrives at the answer “55 metres”."]
    assert doubts({**lesson, "answer": "57.1 metres"}) == []
    assert doubts({**lesson, "answer": "The sensor"}) == []


def test_check_answer_calculations_without_checking_distractors():
    lesson = dict(scenes=[], question="Add?", answer="1000 + 1 = 1002", alternative="2 + 2 = 5", feedback="")
    assert doubts(lesson) == ["Calculation: 1000 + 1 = 1002 should be 1001."]
    assert not doubts({**lesson, "answer": "1000 + 1 = 1001"})
