from pathlib import Path

import pytest

from core.extraction import chunk_text, extract_constraints, merge_constraints, report_to_text, verify_quotes
from core.models import Constraints, HardRule
from tests.fakes import FakeStructuredLLM

DEMO_PDF = Path(__file__).resolve().parent.parent / "data" / "reports" / "demo_prescription.pdf"


def limit(value, op="<=", nutrient="carbs_g", scope="meal", quote="q"):
    return HardRule(kind="nutrient_limit", nutrient=nutrient, op=op, value=value, scope=scope, source_quote=quote)


def excl(items, quote="q"):
    return HardRule(kind="exclude", items=items, source_quote=quote)


def test_report_to_text_pdf():
    assert "45 g per meal" in report_to_text(DEMO_PDF.read_bytes(), "demo_prescription.pdf")


def test_report_to_text_rejects_unknown_type():
    with pytest.raises(ValueError):
        report_to_text(b"x", "notes.docx")


def test_chunk_text_overlap():
    chunks = chunk_text("word " * 1000)
    assert len(chunks) == 3
    assert all(len(c) <= 2000 for c in chunks)


def test_merge_keeps_stricter_limit():
    merged = merge_constraints([Constraints(hard=[limit(60)]), Constraints(hard=[limit(45)])])
    assert [(r.nutrient, r.value) for r in merged.hard] == [("carbs_g", 45)]


def test_merge_keeps_larger_min_limit():
    merged = merge_constraints([Constraints(hard=[limit(20, op=">=", nutrient="fibre_g", scope="day")]),
                                Constraints(hard=[limit(30, op=">=", nutrient="fibre_g", scope="day")])])
    assert [r.value for r in merged.hard] == [30]


def test_merge_unions_exclusions():
    merged = merge_constraints([Constraints(hard=[excl(["dairy"], "a")]),
                                Constraints(hard=[excl(["added_sugar", "dairy"], "b")])])
    items = {i for r in merged.hard if r.kind == "exclude" for i in r.items}
    assert items == {"dairy", "added_sugar"}
    assert sum(r.kind == "exclude" for r in merged.hard) == 2


def test_merge_dedupes_identical_exclusions():
    merged = merge_constraints([Constraints(hard=[excl(["dairy"], "a")]), Constraints(hard=[excl(["dairy"], "a")])])
    assert len(merged.hard) == 1


def test_merge_kcal_target_takes_lowest_and_unions_notes():
    merged = merge_constraints([Constraints(kcal_target_from_report=1600, notes=["n1"]),
                                Constraints(kcal_target_from_report=1400, notes=["n1", "n2"])])
    assert merged.kcal_target_from_report == 1400
    assert merged.notes == ["n1", "n2"]


def test_verify_quotes_flags_missing():
    text = "Limit carbohydrates to   45 g\nper meal."
    c = verify_quotes(Constraints(hard=[excl(["rice"], "no rice ever"),
                                        limit(45, quote="limit CARBOHYDRATES to 45 g per meal")]), text)
    assert [r.verified for r in c.hard] == [False, True]
    assert len(c.hard) == 2


def test_extract_constraints_chunks_merges_and_verifies():
    text = "Avoid added sugar. " + "filler " * 300 + "Limit carbohydrates to 45 g per meal."
    llm = FakeStructuredLLM([
        Constraints(hard=[excl(["added_sugar"], "Avoid added sugar.")]),
        Constraints(hard=[limit(45, quote="Limit carbohydrates to 45 g per meal."), excl(["rice"], "invented")]),
    ])
    c = extract_constraints(text, llm=llm, chunk_size=1500)
    assert len(llm.calls) == 2
    assert {(r.kind, r.verified) for r in c.hard} == {("exclude", True), ("nutrient_limit", True), ("exclude", False)}


@pytest.mark.llm
def test_extract_demo_prescription():
    c = extract_constraints(report_to_text(DEMO_PDF.read_bytes(), "demo_prescription.pdf"))
    assert any(r.kind == "exclude" and "added_sugar" in r.items for r in c.hard)
    assert any(r.kind == "nutrient_limit" and r.nutrient == "carbs_g" and r.value == 45 and r.scope == "meal"
               for r in c.hard)
    assert c.kcal_target_from_report == 1400


def test_report_to_text_image_handles_list_content(monkeypatch):
    from langchain_core.messages import AIMessage
    import core.extraction as ex

    class FakeVision:
        def invoke(self, msgs, config=None):
            return AIMessage(content=[{"type": "text", "text": "Avoid sugar."}])
    monkeypatch.setattr(ex, "get_llm", lambda **kw: FakeVision())
    assert report_to_text(b"\x89PNG", "rx.png") == "Avoid sugar."
