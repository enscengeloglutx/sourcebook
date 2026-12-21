"""Day 14: rules the record keeps by itself. Nothing here calls the model.

uv run python -m pytest tests/test_contact.py
"""

from warmups.extract import Contact

BLANK = dict.fromkeys(["name", "title", "company", "email"])  # the other four fields, empty


def test_an_extension_alone_is_not_a_phone():
    assert Contact(**BLANK, phone="ext. 4417").phone is None


def test_a_full_number_is_kept():
    assert Contact(**BLANK, phone="020 7946 0312").phone == "020 7946 0312"
