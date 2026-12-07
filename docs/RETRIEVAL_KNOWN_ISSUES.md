# Retrieval known issues (living log)

This file records retrieval/chat behaviors we are actively investigating. **Update this document** when symptoms change, root cause is confirmed, or fixes land.

---

## ISSUE-001: Short keyword queries miss; longer phrasing works

**Status:** Fixed (confirmed in chat UI, 2025-12-07)  
**Last updated:** 2025-12-07  
**Affected:** Document RAG + Ollama chat (`LLM_PROVIDER=ollama`)  
**Embeddings in use:** `EMBEDDING_PROVIDER=deterministic` (dev)

### Reported symptom

Same underlying question, different user phrasing:

| User query | Observed chat outcome |
|------------|------------------------|
| `what is the hemoglobin range for male` | Grounded LLM answer citing `diagnostic_reference.pdf` (e.g. normal hemoglobin for males **13–17 g/dL**) |
| `hemoglobin range male` | **“No relevant content was found…”** (no LLM answer from sources) |

User expectation: short keyword-style queries should retrieve the same passages as longer natural-language questions.

### Expected behavior

- Hybrid retrieval (dense + keyword) should return the same relevant chunks for both phrasings when content exists in authorized, indexed documents.
- Chat should then draft an answer from those chunks when `LLM_PROVIDER=ollama`.

### What we know is true (environment)

- Ingested document includes hemoglobin reference content (`diagnostic_reference.pdf` reported by user).
- Longer query path succeeds end-to-end (retrieval → chunks → Ollama).
- Shorter query path fails at **retrieval** (`NO_MATCHES`), before the LLM step.

### Root cause (confirmed)

Two separate gaps had to fail at once for the short query to return `NO_MATCHES`:

1. **Sparse leg silent:** PostgreSQL `plainto_tsquery('english', …)` indexed chunk text as **Haemoglobin** but the user typed **hemoglobin**. FTS returned **no hits**, so hybrid fusion never pulled the diagnostic table chunk into the candidate set.
2. **Dense leg unhelpful:** With `EMBEDDING_PROVIDER=deterministic`, the haemoglobin chunk was only ~**rank 5** for the long query and **outside top 50** for `hemoglobin range male`, so dense search alone could not rescue the short phrasing.

The long query succeeded because deterministic dense search eventually ranked the right chunk highly enough; post-rerank **lexical overlap** then passed (`male` appears in the chunk). The short query never reached overlap—the right chunk was not in the fused top‑`k`.

**Fix:** UK/US spelling aliases in `app/services/keyword_search.py` so FTS and overlap treat `hemoglobin` and `haemoglobin` (and a small set of related clinical spellings) as equivalent query variants.

### Investigation journey (for study)

This is the order of reasoning and what each step proved—useful when debugging similar “long works, short doesn’t” RAG reports.

| Step | What we tried or measured | What we learned |
|------|---------------------------|-----------------|
| 1 | User report: long NL query → LLM cites 13–17 g/dL; short keywords → “No relevant content” | Failure is **before** the LLM (`NO_MATCHES` at retrieval). |
| 2 | Hypothesis: **lexical overlap** filter too strict after rerank | Plausible for irrelevant dense hits, but does not explain missing chunk if FTS finds it. |
| 3 | Fix: exempt **sparse-sourced** IDs from overlap; expand `male` → `males`/`men`/`man` | Good hardening for wording in PDFs; **user still saw failure** on short query. |
| 4 | Instrumentation: `search_keyword_chunks`, Qdrant dense top‑10, `retrieve_chunks_for_user` for both queries | **Sparse count = 0** for *both* phrasings on `hemoglobin` spelling; long query still `SUCCESS` via dense. |
| 5 | SQL spot-check: `ILIKE` / `@@ plainto_tsquery` on ingested chunks | Chunk text is **Haemoglobin (male)**; `hemoglobin range male` → 0 FTS rows; `haemoglobin male` → 2 rows. |
| 6 | Dense rank scan (top 50) | Long query: haemoglobin chunk at **rank 5**; short query: **not in top 50**. |
| 7 | Fix: spelling aliases for FTS (`_fts_query_strings`) + overlap (`_token_variants`) | Both queries → `SUCCESS` in harness; user **confirmed** in chat after reload. |

**Misleading clue:** Exempting sparse hits from overlap sounded like the full fix, but sparse never fired until spelling was aligned—always validate **each pipeline stage** (sparse → fuse → rerank → overlap) with counts, not only the last filter.

### Possible causes (hypotheses — pre/post mortem)

1. **Deterministic embeddings are not semantic**  
   Hash-based vectors do not treat `hemoglobin range male` and the longer question as similar. Dense (Qdrant) top‑`k` for the short query may be wrong or empty-looking after fusion/rerank.

2. **Lexical overlap filter (post-rerank)**  
   We drop candidates unless query tokens appear in chunk text (with small `male` / `males` / `men` hints). If dense retrieval only returns irrelevant chunks for the short query, **all** candidates can fail overlap even when FTS would have found the right chunk.

3. **Hybrid fusion ordering**  
   Reciprocal rank fusion (RRF) may not surface the FTS hit high enough for short queries when dense ranks dominate with misleading scores (deterministic).

4. **PostgreSQL FTS vs UK spelling in source (confirmed)**  
   Chunk text uses **Haemoglobin**; user queries often use **hemoglobin**. `plainto_tsquery('english', 'hemoglobin range male')` matches **zero** rows; `haemoglobin range male` matches the diagnostic table chunk. Short queries relied on hybrid sparse leg, so they never entered the candidate pool.

5. **Deterministic dense miss on short query (confirmed)**  
   The haemoglobin chunk appeared around dense rank **5** for the long query but **not in top 50** for `hemoglobin range male`. Overlap/sparse exemptions could not help until sparse matched.

6. **Typos / wording in source PDF**  
   e.g. `heamoglobin` vs `hemoglobin`, `men` vs `male`, tables split across chunks — hurts overlap and keyword match. Less likely when the **long** query worked on the same doc.

7. **`RETRIEVAL_MIN_SCORE`**  
   Primarily applied when `RERANKER_PROVIDER=cross_encoder`. With `deterministic` reranker, min score is less likely the blocker; not ruled out for dense leg.

8. **RBAC**  
   Unlikely if the long query succeeded for the same user/role.

### Changes attempted (chronological)

| Date | Change | Intent | Result |
|------|--------|--------|--------|
| 2025-12-07 | Exempt **sparse (FTS/BM25) hits** from lexical overlap filter | Let keyword search results through even when dense ranks wrong | Necessary for hybrid; **not sufficient** until sparse matched (see root cause) |
| 2025-12-07 | Expand overlap: `male` → also match `males`, `men`, `man` | Match reference range wording in PDFs | Helps overlap when chunk is in candidate set; **not sufficient** alone |
| 2025-12-07 | Unit tests: `tests/unit/test_keyword_overlap.py` | Lock overlap helper behavior | Passing in CI/local pytest |
| 2025-12-07 | **UK/US spelling aliases** in FTS + overlap (`hemoglobin` ↔ `haemoglobin`, etc.) | Run sparse search with `haemoglobin range male` when user types US spelling | **Resolving fix** — harness + chat UI confirmed |

**Code touchpoints:** `app/services/retrieval.py`, `app/services/keyword_search.py`

### Lessons learned

- **Hybrid RAG is only as strong as its weaker leg.** If FTS/BM25 returns nothing, RRF cannot surface a chunk that dense search did not rank.
- **Orthographic variants are a first-class retrieval problem** in clinical corpora (UK PDFs, US users). Stemmers do not replace explicit `haemoglobin` ↔ `hemoglobin` handling when the indexed token differs from the query token.
- **Deterministic embeddings hide semantic bugs** in dev: one phrasing may “get lucky” in dense top‑`k` while another will not—always keep a keyword/FTS path healthy for regression tests.
- **Debug from the data outward:** compare `plainto_tsquery` on real `document_chunks.search_vector`, then dense ranks, then fusion—before tuning rerank or overlap.

### Follow-ups (optional improvements)

- [x] **User retest** `hemoglobin range male` in chat after reload.
- [ ] Log **retrieval debug** for both queries: dense hit count, sparse hit count, fused IDs, final chunk count (optional dev flag).
- [ ] **Switch to OpenAI (or local HF) embeddings** + full re-ingest for better dense ranking on short queries without relying on sparse aliases.
- [ ] Enable **`RERANKER_PROVIDER=cross_encoder`** for better ordering (separate from embedding provider).
- [ ] Integration test: same chunk indexed, two phrasings must both return `SUCCESS` (postgres + in-memory Qdrant fixture).

### How to reproduce

1. `docker compose up -d db qdrant`
2. Ingest `diagnostic_reference.pdf` (or equivalent) with classification visible to test user (e.g. `diagnostic_guidelines` / `clinical_protocols`).
3. `.env`: `EMBEDDING_PROVIDER=deterministic`, `HYBRID_RAG_ENABLED=true`, `LLM_PROVIDER=ollama` (optional for LLM step).
4. Chat as `doctor@medibot.local`:
   - Query A: `what is the hemoglobin range for male`
   - Query B: `hemoglobin range male`
5. Compare outcomes (A and B should both succeed; was failing for B before spelling aliases).

**Regression guard:** `tests/unit/test_keyword_overlap.py` (overlap + `_fts_query_strings` for `haemoglobin` variant).

### Related configuration (current dev defaults)

See `.env.example`: `RETRIEVAL_MIN_SCORE`, `HYBRID_RAG_ENABLED`, `RETRIEVAL_DENSE_CANDIDATES`, `RETRIEVAL_SPARSE_CANDIDATES`, `EMBEDDING_PROVIDER`, `LLM_PROVIDER`.

---

## Template for next entry

```markdown
## ISSUE-NNN: Title

**Status:** Open | Mitigated | Fixed
**Last updated:** YYYY-MM-DD

### Symptom
### Expected behavior
### Possible causes
### Changes attempted
### Follow-ups
### Reproduce
```