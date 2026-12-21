"""Offline checks for the extractor runner: the ruler must be right before its numbers count."""

from warmups.extract_runner import PROMPT, TRIALS, load, matches, parse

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
    assert {
        "version",
        "model",
        "effort",
        "max_tokens",
        "system",
        "user",
        "tool_description",
    } <= load(PROMPT).keys()
    trials = load(TRIALS)
    assert len(trials) == 7
    for trial in trials:
        assert set(trial["expected"]) == FIELDS


def test_user_template_puts_the_email_between_tags():
    message = load(PROMPT)["user"].format(email="Hi,\nBest, Jo")
    assert message == "<email>\nHi,\nBest, Jo\n</email>"


def test_contact_needs_all_five_keys_and_no_others():
    import pytest
    from pydantic import ValidationError

    from warmups.extract import Contact

    ok = '{"name": "A", "title": null, "company": null, "email": null, "phone": null}'
    assert Contact.model_validate_json(ok).name == "A"
    with pytest.raises(ValidationError):  # phone key missing
        Contact.model_validate_json('{"name": "A", "title": null, "company": null, "email": null}')
    with pytest.raises(ValidationError):  # a sixth key
        Contact.model_validate_json(ok[:-1] + ', "notes": "x"}')


def record(email=None, phone=None):
    from warmups.extract import Contact

    return Contact(name="A", title=None, company=None, email=email, phone=phone)


def test_check_passes_a_plain_record_and_nulls():
    from warmups.extract import check

    assert check(record("a@b.example", "+44 7700 900614")) == []
    assert check(record()) == []  # null is an honest "not there", not a problem


def test_check_flags_a_comma_domain_and_two_ats():
    from warmups.extract import check

    assert len(check(record("kenji@cedarloop,example"))) == 1
    assert len(check(record("a@b@c.example"))) == 1


def test_check_flags_an_extension_but_not_a_short_formatted_number():
    from warmups.extract import check

    assert len(check(record(phone="ext. 2093"))) == 1
    assert check(record(phone="(555) 010-4417")) == []


def test_save_flags_appends_one_row(monkeypatch, tmp_path):
    from warmups import extract

    monkeypatch.setattr(extract, "FLAGS", tmp_path / "flags.jsonl")
    extract.save_flags("typo", record("x@y,z"), ["email bad"])
    extract.save_flags("typo", record("x@y,z"), ["email bad"])
    assert len((tmp_path / "flags.jsonl").read_text().splitlines()) == 2
