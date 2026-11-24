"""Nutrition RAG: FAISS index over a per-100g food composition table (IFCT 2017)."""
import json
import re
import time
from pathlib import Path

import pandas as pd
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from pydantic import BaseModel

from core.models import NutritionTotals, RecipeIngredient

NUTRIENTS = ["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]


class FoodRecord(BaseModel):
    name: str
    category: str
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: float
    sodium_mg: float
    aliases: str = ""        # curated grocery names, ';'-separated (exact match)
    other_names: str = ""    # regional names, used only for embedding text


def _norm(s: str) -> str:
    s = re.sub(r"\s+", " ", s.strip().lower())
    return s[:-1] if s.endswith("s") and not s.endswith("ss") else s


def _prefix_keys(name: str) -> set[str]:
    """Weaker exact keys: part before '(' / ',' and the bracketed part."""
    keys = {_norm(name.split(" (")[0]), _norm(name.split(",")[0])}
    m = re.search(r"\(([^)]+)\)", name)
    if m:
        keys.add(_norm(m.group(1)))
    return {k for k in keys if k}


class NutritionIndex:
    def __init__(self, store: FAISS, records: list[FoodRecord]):
        self.store = store
        self.records = records
        # Priority: full name, then curated alias, then name prefixes.
        self._exact: dict[str, FoodRecord] = {}
        for r in records:
            self._exact.setdefault(_norm(r.name), r)
        for r in records:
            for a in filter(None, r.aliases.split(";")):
                self._exact.setdefault(_norm(a), r)
        for r in records:
            for k in _prefix_keys(r.name):
                self._exact.setdefault(k, r)

    @classmethod
    def from_csv(cls, path, embeddings, batch_size: int | None = None, pause_s: float = 0) -> "NutritionIndex":
        """Embed every food. batch_size/pause_s keep under per-minute quotas (e.g. Gemini free tier)."""
        df = pd.read_csv(path)
        for col in ("aliases", "other_names"):
            df[col] = df[col].fillna("") if col in df else ""
        records = [FoodRecord(**{c: row[c] for c in ["name", "category", "aliases", "other_names", *NUTRIENTS]})
                   for _, row in df.iterrows()]
        docs = [Document(page_content=f"{r.name}; {r.aliases}; {r.other_names} ({r.category})".replace(";;", ";"),
                         metadata=r.model_dump()) for r in records]
        size = batch_size or len(docs)
        store = None
        for start in range(0, len(docs), size):
            batch = docs[start:start + size]
            if store is None:
                store = FAISS.from_documents(batch, embeddings)
            else:
                time.sleep(pause_s)
                store.add_documents(batch)
        return cls(store, records)

    def save(self, directory) -> None:
        directory = Path(directory)
        self.store.save_local(str(directory))
        (directory / "records.json").write_text(json.dumps([r.model_dump() for r in self.records]))

    @classmethod
    def load(cls, directory, embeddings) -> "NutritionIndex":
        directory = Path(directory)
        store = FAISS.load_local(str(directory), embeddings, allow_dangerous_deserialization=True)
        records = [FoodRecord(**r) for r in json.loads((directory / "records.json").read_text())]
        return cls(store, records)

    def lookup(self, name: str, min_score: float = 0.5) -> FoodRecord | None:
        for cand in (name, name.split(" (")[0]):
            n = _norm(cand)
            hit = self._exact.get(n) or (self._exact.get(n[:-1]) if n.endswith("oe") else None)
            if hit:
                return hit
        results = self.store.similarity_search_with_relevance_scores(name, k=1)
        if results and results[0][1] >= min_score:
            return FoodRecord(**results[0][0].metadata)
        return None

    def search(self, query: str, k: int = 40) -> list[FoodRecord]:
        return [FoodRecord(**d.metadata) for d in self.store.similarity_search(query, k=k)]


def compute_nutrition(ingredients: list[RecipeIngredient], index: NutritionIndex,
                      min_score: float = 0.5) -> NutritionTotals:
    totals = NutritionTotals()
    for ing in ingredients:
        rec = index.lookup(ing.name, min_score=min_score)
        if rec is None:
            totals.estimated_items.append(ing.name)
            continue
        for n in NUTRIENTS:
            setattr(totals, n, getattr(totals, n) + getattr(rec, n) * ing.grams / 100)
    for n in NUTRIENTS:
        setattr(totals, n, round(getattr(totals, n), 1))
    return totals
