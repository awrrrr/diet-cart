"""Sanity checks on the real nutrition table the app ships with."""
from pathlib import Path

import pandas as pd

FOODS = pd.read_csv(Path(__file__).resolve().parent.parent / "data" / "nutrition" / "foods.csv")


def test_oils_have_calories():
    oils = FOODS[FOODS.category == "Edible Oils and Fats"]
    assert len(oils) > 10 and oils.kcal.between(880, 905).all()


def test_no_food_with_macros_has_zero_calories():
    from_macros = 4 * FOODS.protein_g + 4 * FOODS.carbs_g + 9 * FOODS.fat_g
    assert FOODS[(FOODS.kcal == 0) & (from_macros > 5)].name.tolist() == []
