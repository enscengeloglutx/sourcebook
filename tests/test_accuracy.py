"""Offline checks for the scorer: the ruler must be right before its numbers count."""

from warmups.accuracy import norm


def test_case_and_spacing_are_not_mistakes():
    assert norm("ANNIKA  BERGSTROM ") == norm("Annika Bergstrom")


def test_null_stays_null_and_differs_from_empty():
    assert norm(None) is None
    assert norm("") != norm(None)


def test_a_different_number_is_still_a_miss():
    assert norm("+1 (312) 555-0118") != norm("+1 (312) 555-0164")
