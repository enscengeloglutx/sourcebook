"""With one look your model can only guess. What changes when it takes notes?"""

from warmups.look import LookingModel
from warmups.think import often, think

MODEL = LookingModel("The sky is blue. The sky is blue.")
FACTS = """Ada works for Acme. Bob works for Globex.
Globex is based in Austin. Acme is based in Berlin."""
CARS = """Lena drives the Volvo. Jan drives the Fiat.
The Fiat belongs to Rosa. The Volvo belongs to Karin.
Karin lives in Oslo. Rosa lives in Rome."""


def test_with_one_look_it_only_guesses():
    answers = often(MODEL, FACTS, ["Ada is based in"], times=200)
    assert sum(answers.values()) == 200
    assert 60 < answers["Berlin"] < 140
    assert 60 < answers["Austin"] < 140


def test_with_a_note_it_knows():
    steps = ["Lena drives the", "The {} belongs to"]
    assert often(MODEL, CARS, steps) == {"Karin": 100}


def test_you_can_read_its_notes():
    notes = think(MODEL, CARS, ["Jan drives the", "The {} belongs to"])
    assert notes == ["Jan drives the Fiat.", "The Fiat belongs to Rosa."]


def test_three_steps():
    steps = ["Lena drives the", "The {} belongs to", "{} lives in"]
    assert think(MODEL, CARS, steps)[-1] == "Karin lives in Oslo."


class Parrot:
    """Knows nothing, always says Zork, and remembers what it read."""

    def __init__(self):
        self.read = []

    def write(self, start, seed=None):
        self.read.append(start)
        return f"{start} Zork."


def test_the_next_step_can_see_the_note():
    parrot = Parrot()
    notes = think(parrot, CARS, ["Jan drives the", "The {} belongs to"])
    assert notes == ["Jan drives the Zork.", "The Zork belongs to Zork."]
    assert "Jan drives the Zork." in parrot.read[1]
