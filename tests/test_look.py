"""Does your model find the answer in the text that you give it?"""

from pytest import approx

from warmups.look import LookingModel

MODEL = LookingModel("The red car and the blue car and the old car are in the garage.")
NODES = "Our nodes in Austin run 40 pods. Our nodes in Berlin run 60 pods."
BUTTONS = """To delete a pod, press the red button.
To create a pod, press the green button."""


def test_it_finds_the_same_words():
    odds = MODEL.odds(f"{NODES} Our nodes in berlin, run")  # capitals and commas don't matter
    assert odds["60"] > 0.75 > odds["40"] > 0


def test_it_finds_words_that_mean_the_same():
    odds = MODEL.odds(f"{BUTTONS} To erase a pod, press the")
    assert odds["red"] > 0.75


def test_every_word_gets_its_share():
    text = f"{NODES} Our nodes in Austin run 40 pods. Our nodes in Austin run"
    shares = MODEL.attention(text)
    assert len(shares) == 21  # all words before the unfinished sentence
    assert sum(shares) == approx(1)
    assert shares[5] == approx(shares[19]) and shares[5] > 0.25  # "40", two times
    assert MODEL.odds(text)["40"] > 0.75  # both shares together


def test_it_goes_on_writing():
    said = MODEL.write(f"{NODES} Our nodes in Austin run", seed=1)
    assert said.endswith("Austin run 40 pods.")


def test_when_nothing_fits_it_works_like_yesterday():
    odds = MODEL.odds("The red car and the blue car and the")
    assert odds == {"blue": 0.5, "old": 0.5}
