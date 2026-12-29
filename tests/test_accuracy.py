"""Does my program count right? Claude isn't asked here, the table is already there."""

import csv
import json

import pytest

from reader import accuracy

FIELDS = ["name", "company", "email", "phone"]
COLUMNS = ["file", *FIELDS, "please check", "prompt", "cents"]
DANA = ["Dana Reyes", "Hillside Dental", "dana@hillside.example", "512-555-0142"]
OMAR = ["Omar Haddad", None, "omar@haddad.example", "512.555.0133"]


@pytest.fixture
def desk(monkeypatch, tmp_path, capsys):
    """My table and my labels. measure() writes both and gives back what's on the screen."""
    monkeypatch.chdir(tmp_path)
    (tmp_path / "samples").mkdir()

    def measure(table, labels, prompts=("5d1ad626",)):
        with open("contacts.csv", "w", newline="") as file:
            rows = csv.writer(file)
            rows.writerow(COLUMNS)
            for n, (name, values) in enumerate(table.items()):
                rows.writerow([name, *values, "", prompts[n % len(prompts)], 0.05])
        labeled = {name: dict(zip(FIELDS, values, strict=True)) for name, values in labels.items()}
        (tmp_path / "samples/labels.json").write_text(json.dumps(labeled))
        accuracy.main()
        return capsys.readouterr().out

    return measure


def saved():
    with open("samples/accuracy.json") as file:
        return json.load(file)


def test_each_field_has_its_own_number(desk):
    wrong_company = ["Dana Reyes", "Hillside", *DANA[2:]]
    screen = desk({"1.txt": DANA, "2.txt": wrong_company}, {"1.txt": DANA, "2.txt": DANA})
    assert "name     2 of 2" in screen and "company  1 of 2" in screen
    result = saved()
    assert [result[field] for field in FIELDS] == [2, 1, 2, 2]
    assert result["prompt"] == "5d1ad626" and result["emails"] == 2


def test_every_mistake_shows_both_sides(desk):
    screen = desk({"9.txt": DANA}, {"9.txt": ["Dana Reyes", "Hillside Clinic", *DANA[2:]]})
    assert "9.txt" in screen and "Hillside Dental" in screen and "Hillside Clinic" in screen
    one = {"file": "9.txt", "field": "company"}
    assert saved()["wrong"] == [one | {"table": "Hillside Dental", "label": "Hillside Clinic"}]


def test_an_empty_cell_is_none(desk):
    desk({"1.txt": OMAR}, {"1.txt": OMAR})
    assert saved()["wrong"] == []


def test_an_email_that_is_missing_in_the_table_is_wrong(desk):
    screen = desk({"1.txt": DANA}, {"1.txt": DANA, "2.txt": DANA})
    assert "2.txt" in screen
    assert [saved()[field] for field in FIELDS] == [1, 1, 1, 1], "1 of 2, and not 1 of 1"


def test_an_email_without_a_label_is_named_and_not_counted(desk):
    screen = desk({"1.txt": DANA, "6.txt": DANA}, {"1.txt": DANA})
    assert "6.txt" in screen and saved()["emails"] == 1


def test_rows_from_two_prompts_are_not_one_result(desk):
    both = {"1.txt": DANA, "2.txt": DANA}
    with pytest.raises(SystemExit, match="prompt"):
        desk(both, both, prompts=("5d1ad626", "99c0ffee"))


def test_nearly_right_is_wrong(desk):
    nearly = {
        "name": "Dana Reyes, assistant",
        "company": "Hillside Dental (formerly Hillside Clinic)",
        "email": "dana@another.example",
        "phone": None,
    }
    for field, value in nearly.items():
        row = dict(zip(FIELDS, DANA, strict=True)) | {field: value}
        desk({"1.txt": list(row.values())}, {"1.txt": DANA})
        assert saved()[field] == 0, f"the table says {value}, and the label says something else"


def test_a_phone_number_can_be_written_in_many_ways(desk):
    def right(table, label):
        desk({"9.txt": [*OMAR[:3], table]}, {"9.txt": [*OMAR[:3], label]})
        return saved()["phone"] == 1

    assert right("512.555.0133", "(512) 555-0133"), "dots and dashes don't matter"
    assert not right("512.555.0133", "512-555-0313"), "the order of the digits matters"
    assert not right("512.555.0133", "737-555-0133"), "the last digits alone aren't enough"
    assert not right("512.555.0133", None)
    assert not right("unknown", None), "unknown isn't None"
