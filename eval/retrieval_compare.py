"""F1: compare TF-IDF, BM25, embedding and hybrid search by hit@5 on questions with gold sources.

    python eval/retrieval_compare.py
Reads eval/cases/retrieval/*.json (each has "request" and "gold": {"source": "<pdf>", "pages": [..]}).
A hit = at least one of the top 5 chunks comes from the gold source (and, if pages are given, one of those pages).
No LLM calls; the embedding and hybrid modes embed each question once (cached in eval/retrieval_query_vecs.json).
Writes eval/retrieval_report.md.
"""
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from agent import config, kb, llm   # noqa: E402

CASES = ROOT / "eval" / "cases" / "retrieval"
CACHE = ROOT / "eval" / "retrieval_query_vecs.json"
K = 5


def tfidf_scores(query: str, docs: list[str]) -> np.ndarray:
    """Cosine similarity of log-scaled TF-IDF vectors (plain word matching, no BM25 length tricks)."""
    toks = [Counter(kb.tokenize(d)) for d in docs]
    df = Counter(w for t in toks for w in t)
    idf = {w: math.log(len(docs) / df[w]) + 1 for w in df}
    def vec(counts):
        return {w: (1 + math.log(c)) * idf.get(w, 0.0) for w, c in counts.items()}
    q = vec(Counter(kb.tokenize(query)))
    qn = math.sqrt(sum(v * v for v in q.values())) or 1
    scores = []
    for t in toks:
        d = vec(t)
        dn = math.sqrt(sum(v * v for v in d.values())) or 1
        scores.append(sum(q[w] * d.get(w, 0.0) for w in q) / (qn * dn))
    return np.array(scores)


def is_hit(chunk: dict, gold: dict) -> bool:
    return chunk["source"] == gold["source"] and (not gold.get("pages") or chunk["page"] in gold["pages"])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cases = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(CASES.glob("*.json"))
             if not p.name.startswith("_")]
    cases = [c for c in cases if c.get("gold")]
    if not cases:
        print(f"No labelled questions in {CASES.relative_to(ROOT)}")
        return 1
    chunks, _ = kb.load()
    docs = [c["text"] for c in chunks]

    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    missing = [c["request"] for c in cases if c["request"] not in cache]
    if missing:
        for q, v in zip(missing, llm.embed(missing, task_type="RETRIEVAL_QUERY")):
            cache[q] = v
        CACHE.write_text(json.dumps(cache))

    methods = ["tfidf", "bm25", "embed", "hybrid"]
    hits = {m: [] for m in methods}
    times = {m: [] for m in methods}
    misses = []
    for c in cases:
        for m in methods:
            t0 = time.perf_counter()
            if m == "tfidf":
                top = [chunks[i] for i in np.argsort(-tfidf_scores(c["request"], docs))[:K]]
            else:
                top = kb.search(cache[c["request"]], k=K, query_text=c["request"], mode=m)
            times[m].append(time.perf_counter() - t0)
            hit = any(is_hit(t, c["gold"]) for t in top)
            hits[m].append(hit)
            if not hit:
                misses.append((m, c["id"], c["request"], [f"{t['source'][:28]} p{t['page']}" for t in top[:3]]))

    lines = ["# Retrieval comparison (F1)", "",
             f"{len(cases)} questions with gold source labels; hit@{K} = gold source (and page, if given) "
             f"in the top {K} chunks. Index: {len(chunks)} chunks from course PDFs, embeddings `{config.EMBED_MODEL}`. "
             "Latency is the search time only (embedding the question is cached, so excluded); "
             "cost: TF-IDF/BM25 free, embedding/hybrid one embedding call per question "
             f"(${json.loads((ROOT / 'eval' / 'prices.json').read_text())['models']['gemini-embedding-2']['input']}"
             " per 1M tokens).", "",
             "| Method | Hits | hit@5 | Mean search time (ms) |", "|---|---|---|---|"]
    for m in methods:
        lines.append(f"| {m} | {sum(hits[m])}/{len(cases)} | {100 * np.mean(hits[m]):.0f}% | {1000 * np.mean(times[m]):.1f} |")
    lines += ["", "## Misses (top 3 shown)", "", "| Method | Case | Question | Retrieved |", "|---|---|---|---|"]
    lines += [f"| {m} | {cid} | {q[:60]} | {'; '.join(top)} |" for m, cid, q, top in misses]
    (ROOT / "eval" / "retrieval_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
