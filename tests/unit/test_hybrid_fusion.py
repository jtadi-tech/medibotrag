"""RRF fusion tests."""

from app.services.hybrid_fusion import reciprocal_rank_fusion
from app.services.keyword_search import KeywordHit


def test_rrf_merges_dense_and_sparse_lists() -> None:
    sparse = [
        KeywordHit(
            chunk_id="c1",
            qdrant_point_id="point-b",
            score=4.2,
            document_title="Doc B",
            chunk_index=0,
            access_classification="billing_faqs",
            department="Billing",
            page_no=1,
            text="ICD billing FAQ",
        ),
    ]
    fused = reciprocal_rank_fusion(
        dense_point_ids=["point-a", "point-b"],
        dense_scores=[0.9, 0.7],
        sparse_hits=sparse,
        rrf_k=60,
    )
    assert fused
    assert fused[0].key in {"point-a", "point-b"}
    boosted = next(item for item in fused if item.key == "point-b")
    assert boosted.dense_rank is not None
    assert boosted.sparse_rank == 1