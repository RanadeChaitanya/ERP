"""The right context chunks are picked for each labelled request."""

import json
from pathlib import Path

from app.context import orchestration, select
from tests.context.labels import LABELED


def test_every_chunk_has_a_file_and_a_question():
    for i, v in select.INDEX.items():
        assert (select.DIR / f"{i}.md").is_file() and v["question"].endswith("?")
        assert all(x in select.INDEX for x in v["links"])


def test_keyword_picker_finds_nearly_all_needed_chunks():
    need = found = 0
    for text, want in LABELED:
        need += len(want); found += len(want & set(select.by_keywords(text).ids))
    assert found / need >= 0.9  # measured 95%; the labels were written by hand


def test_orchestration_orders_validate_after_note():
    t = orchestration.build(["quotes", "customers"], {"quote": "PR2612-0022"})
    assert "BEFORE it is validated" in t and "quote PR2612-0022" in t


def test_selection_sections_follow_ids_in_fixed_order():
    s = select.by_keywords("Take me to the unpaid invoices")
    assert s.ids == [i for i in select.ORDER if i in s.ids]


def test_tiny_classifier_finds_most_needed_chunks():
    import pytest

    pytest.importorskip("model2vec")
    if not (select.DIR.parent / "model" / "chunks.npz").exists():
        pytest.skip("not trained")
    need = found = 0
    for text, want in LABELED:
        need += len(want); found += len(want & set(select.by_tiny(text, 0.15).ids))
    assert found / need >= 0.9  # measured 94%
