"""Random sentences for the property tests."""

import random

WORDS = ("cohort", "patients", "we", "followed", "for", "two", "years", "E.", "coli", "p<0.05", "*risk*", "**major**",
         "`code`", "[@smith2020]", "(n=12)", "and", "the", "$x_1$", "\\*", "3.5", "well-known", "10%")


def sentence(rng: random.Random, tag: str) -> str:
    """Words with one that no other sentence of the paper has."""
    words = rng.choices(WORDS, k=rng.randint(2, 9))
    words.insert(rng.randint(0, len(words)), tag)
    return " ".join(words)
