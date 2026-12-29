"""Does your model count right, and leave the rest to chance?"""

from pytest import approx

from warmups.tiny import TinyModel

TEXT = """The sky is blue. The sky is grey.
The sky is blue. The sea is blue."""


def test_it_counts_what_came_next():
    odds = TinyModel(TEXT).odds("The sky is")
    assert odds == approx({"blue.": 2 / 3, "grey.": 1 / 3})


def test_it_can_look_back_only_one_word():
    odds = TinyModel(TEXT, back=1).odds("The sky is")
    assert odds == approx({"blue.": 3 / 4, "grey.": 1 / 4})


def test_it_knows_nothing_else():
    assert TinyModel(TEXT).odds("A banana is") == {}


def test_same_start_different_sentences():
    model = TinyModel(TEXT)
    said = {model.write("The sky is", seed=n) for n in range(20)}
    assert said == {"The sky is blue.", "The sky is grey."}


def test_same_seed_same_sentence():
    model = TinyModel(TEXT)
    once = [model.write("The sky is", seed=n) for n in range(20)]
    again = [model.write("The sky is", seed=n) for n in range(20)]
    assert again == once


def test_it_stops_after_100_words():
    """300 different words, and no sentence ever ends."""
    text = " ".join(f"word{n}" for n in range(300))
    said = TinyModel(text, back=1).write("word0")
    assert 90 < len(said.split()) < 110
