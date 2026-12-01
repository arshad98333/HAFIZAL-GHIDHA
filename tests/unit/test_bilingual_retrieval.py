import json
from pathlib import Path

import pytest

from cold_chain.domain.compliance_qa import retrieve


@pytest.mark.parametrize(
    "case", json.loads(Path("evals/golden/retrieval.json").read_text(encoding="utf-8")), ids=lambda c: c["id"]
)
def test_published_retrieval_goldens(case):
    context = retrieve(case["question"], jurisdiction=case["jurisdiction"], product=case["product"])
    assert set(case["required_ids"]) <= {rule["rule_id"] for rule in context.rules}


@pytest.mark.parametrize(
    "question",
    [
        "حدث ذوبان جزئي للشحنة المجمدة ثم إعادة التجميد",
        "ذَابَتِ الأَغْذِيَةُ المُجَمَّدَةُ ثم أُعيد تجميدها",
        "Frozen cargo ذابت جزئياً ثم أعيد تجميدها",
    ],
)
def test_arabic_thaw_variants_and_stale_product(question):
    context = retrieve(question, jurisdiction="AE", product="table_eggs")
    assert context.product == "frozen_goods"
    assert context.product_mismatch
    assert "GCC-EDGE-013" in {r["rule_id"] for r in context.rules}


@pytest.mark.parametrize(
    "question,rule_id",
    [
        ("بعض قراءات المسجل مفقودة ويعرض -٩٩٫٩", "GCC-EDGE-001"),
        ("القيمة -99.9 في ملف القياس", "GCC-EDGE-001"),
        ("عطل الحساس وبيانات مفقودة", "GCC-EDGE-007"),
    ],
)
def test_missing_logger_evidence_variants(question, rule_id):
    assert rule_id in {r["rule_id"] for r in retrieve(question, "SA").rules}


def test_unrelated_arabic_does_not_invent_thaw_evidence():
    context = retrieve("ما الوثائق المطلوبة لاستيراد البيض؟", "AE", "table_eggs")
    assert context.product == "table_eggs"
    assert "GCC-EDGE-013" not in {r["rule_id"] for r in context.rules}
