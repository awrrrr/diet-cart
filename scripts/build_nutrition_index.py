"""Embed data/nutrition/foods.csv into a FAISS index at data/nutrition/faiss/ (needs an embeddings API key)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # project root, so `core` imports work

from core.llm import get_embeddings  # noqa: E402
from core.nutrition import NutritionIndex  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent / "data" / "nutrition"

if __name__ == "__main__":
    # 90 foods per batch, one batch a minute: stays under the Gemini free tier's 100 embeddings/minute.
    print("Embedding 554 foods in batches (about 7 minutes on the free tier)…", flush=True)
    index = NutritionIndex.from_csv(ROOT / "foods.csv", get_embeddings(), batch_size=90, pause_s=62)
    index.save(ROOT / "faiss")
    for q in ["moong dal", "toor dal", "poha", "paneer", "low fat curd", "methi"]:
        r = index.lookup(q)
        print(f"{q:14} -> {r.name if r else None}")
