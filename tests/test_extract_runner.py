"""Offline checks for the extractor runner: the ruler must be right before its numbers count."""

from warmups.extract_runner import PROMPT, TRIALS, load, matches, parse, wrap

FIELDS = {"name", "title", "company", "email", "phone"}


def test_clean_object_parses():
    assert parse('{"name": "A", "phone": null}') == {"name": "A", "phone": None}


def test_code_fence_does_not_parse():
    assert parse('```json\n{"name": "A"}\n```') is None


def test_trailing_sentence_does_not_parse():
    assert parse('{"name": "A"}\nLet me know if you need more.') is None


def test_list_is_not_a_record():
    assert parse('[{"name": "A"}]') is None


def test_one_wrong_field_is_not_a_match():
    expected = {"name": "Nadia", "company": None}
    assert not matches({"name": "Nadia Haddad", "company": None}, expected)


def test_empty_string_is_not_null():
    assert not matches({"phone": ""}, {"phone": None})


def test_files_load_with_the_five_fields():
    assert {"version", "model", "effort", "max_tokens", "system"} <= load(PROMPT).keys()
    trials = load(TRIALS)
    assert len(trials) == 6
    for trial in trials:
        assert set(trial["expected"]) == FIELDS


def test_wrap_puts_the_email_between_tags():
    assert wrap("Hi,\nBest, Jo\n") == "<email>\nHi,\nBest, Jo\n</email>"
