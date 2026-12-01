# Retrieval comparison (F1)

20 questions with gold source labels; hit@5 = gold source (and page, if given) in the top 5 chunks. Index: 341 chunks from course PDFs, embeddings `gemini-embedding-2`. Latency is the search time only (embedding the question is cached, so excluded); cost: TF-IDF/BM25 free, embedding/hybrid one embedding call per question ($0.2 per 1M tokens).

| Method | Hits | hit@5 | Mean search time (ms) |
|---|---|---|---|
| tfidf | 20/20 | 100% | 26.3 |
| bm25 | 20/20 | 100% | 34.9 |
| embed | 19/20 | 95% | 8.2 |
| hybrid | 20/20 | 100% | 32.6 |

## Misses (top 3 shown)

| Method | Case | Question | Retrieved |
|---|---|---|---|
| embed | ret_003 | What is a couple moment? | meam2100_slides_2026-11-03.p p47; meam2100_slides_2026-11-03.p p42; meam2100_slides_2026-11-03.p p33 |
