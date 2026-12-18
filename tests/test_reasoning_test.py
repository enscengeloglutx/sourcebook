"""Offline checks for the reasoning test's two graders."""

from warmups.reasoning_test import ANSWER, final_number, number_only


def test_answer_worked_out_by_hand():
    assert (200_000 - 766 - 1_024 - 2_000) // 340 == ANSWER


def test_final_number_takes_the_last_number():
    assert final_number("196,210 / 340 = 577.09, so 577 emails fit.") == 577


def test_final_number_reads_commas():
    assert final_number("About 1,234") == 1234


def test_final_number_none_without_digits():
    assert final_number("I can't tell.") is None


def test_number_only():
    assert number_only("577")
    assert number_only(" 577\n")
    assert not number_only("577 emails")
    assert not number_only("Step 1: ... 577")
