"""Offline checks for the reasoning test's two graders."""

from warmups.reasoning_test import ANSWER, gives_answer, number_only


def test_answer_worked_out_by_hand():
    assert (200_000 - 766 - 1_024 - 2_000) // 340 == ANSWER


def test_answer_found_even_when_a_check_comes_last():
    # a real reply: the answer, then a check whose last number is 30
    assert gives_answer(
        "**Answer: 577 emails** fit. Check: 577 x 340 = 196,180, leaving 30 unused."
    )


def test_answer_at_end_of_sentence():
    assert gives_answer("So the answer is 577.")


def test_decimal_or_wrong_number_is_not_the_answer():
    assert not gives_answer("196,210 / 340 = 577.09")
    assert not gives_answer("578 emails")
    assert not gives_answer("1577")


def test_number_only():
    assert number_only("577")
    assert number_only(" 577\n")
    assert not number_only("577 emails")
    assert not number_only("Step 1: ... 577")
