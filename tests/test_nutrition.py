import pytest
from langchain_core.embeddings import DeterministicFakeEmbedding

from core.models import RecipeIngredient
from core.nutrition import NutritionIndex, compute_nutrition

CSV = """name,category,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg
Paneer,dairy,258,18.9,6.1,14.8,0,2.6,22
"Rice, raw, milled",cereal,356,7.9,78.2,0.5,2.8,0.1,2
Toor dal,pulse,100,22.3,54.7,1.7,9.1,2.0,10
"""


@pytest.fixture
def index(tmp_path):
    f = tmp_path / "foods.csv"
    f.write_text(CSV)
    return NutritionIndex.from_csv(f, DeterministicFakeEmbedding(size=64))


def test_lookup_exact_name_case_insensitive(index):
    assert index.lookup("paneer").name == "Paneer"


def test_lookup_matches_name_before_comma(index):
    assert index.lookup("Rice").name == "Rice, raw, milled"


def test_lookup_returns_none_below_threshold(index):
    assert index.lookup("zzzz", min_score=1.01) is None


def test_compute_nutrition_scales_per_100g(index):
    t = compute_nutrition([RecipeIngredient(name="Toor dal", grams=200, display_qty="1 cup")], index)
    assert t.kcal == pytest.approx(200)
    assert t.protein_g == pytest.approx(44.6)
    assert t.estimated_items == []


def test_compute_nutrition_marks_unmatched(index):
    t = compute_nutrition([RecipeIngredient(name="unobtainium", grams=50, display_qty="x")], index, min_score=1.01)
    assert t.estimated_items == ["unobtainium"]
    assert t.kcal == 0


def test_search_returns_records(index):
    assert len(index.search("dal", k=2)) == 2


def test_save_load_roundtrip(index, tmp_path):
    index.save(tmp_path / "faiss")
    loaded = NutritionIndex.load(tmp_path / "faiss", DeterministicFakeEmbedding(size=64))
    assert loaded.lookup("paneer").kcal == 258


ALIAS_CSV = """name,category,aliases,other_names,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg
"Rice, parboiled, milled",cereal,,Rice,346,6.4,77,0.4,3.7,0.1,3
"Red gram, dal",pulse,toor dal;arhar dal,Pigeon pea,331,21.7,55.2,1.6,9.1,2.1,18
"Rice, raw, milled",cereal,rice;white rice,Rice,356,7.9,78.2,0.5,2.8,0.1,2
"""


@pytest.fixture
def alias_index(tmp_path):
    f = tmp_path / "foods.csv"
    f.write_text(ALIAS_CSV)
    return NutritionIndex.from_csv(f, DeterministicFakeEmbedding(size=64))


def test_lookup_by_curated_alias(alias_index):
    assert alias_index.lookup("Toor Dal").name == "Red gram, dal"


def test_curated_alias_beats_name_prefix(alias_index):
    # "rice" is a prefix of two names; the curated alias decides.
    assert alias_index.lookup("rice").name == "Rice, raw, milled"


def test_lookup_plural_es(tmp_path):
    f = tmp_path / "foods.csv"
    f.write_text('name,category,aliases,kcal,protein_g,carbs_g,fat_g,fibre_g,sugar_g,sodium_mg\n'
                 '"Tomato, ripe, local",veg,tomato,20,0.9,3.6,0.2,1.2,2.6,5\n')
    idx = NutritionIndex.from_csv(f, DeterministicFakeEmbedding(size=16))
    assert idx.lookup("Tomatoes").name == "Tomato, ripe, local"


def test_from_csv_in_batches_embeds_everything(tmp_path):
    f = tmp_path / "foods.csv"
    f.write_text(CSV)
    calls = []

    class CountingEmbedding(DeterministicFakeEmbedding):
        def embed_documents(self, texts):
            calls.append(len(texts))
            return super().embed_documents(texts)

    idx = NutritionIndex.from_csv(f, CountingEmbedding(size=16), batch_size=2, pause_s=0)
    assert calls == [2, 1]
    assert idx.store.index.ntotal == 3
    assert idx.lookup("paneer").name == "Paneer"
