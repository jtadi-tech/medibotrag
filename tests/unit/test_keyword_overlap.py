"""Keyword overlap helper for short queries."""

from app.services.keyword_search import _fts_query_strings, has_lexical_overlap


def test_male_matches_males_in_reference_text() -> None:
    text = "Normal hemoglobin for males is 13-17 g/dL."
    assert has_lexical_overlap("hemoglobin range male", text)


def test_sparse_style_short_query_needs_hemoglobin_token() -> None:
    text = "Unrelated billing deductible FAQ."
    assert not has_lexical_overlap("hemoglobin range male", text)


def test_hemoglobin_matches_haemoglobin_in_reference_text() -> None:
    text = "Haemoglobin (male) | 13-17 g/dL"
    assert has_lexical_overlap("hemoglobin range male", text)


def test_fts_query_strings_includes_uk_spelling_variant() -> None:
    variants = _fts_query_strings("hemoglobin range male")
    assert "haemoglobin range male" in variants