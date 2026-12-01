"""Index course PDFs for retrieval.

    python ingest.py data/*.pdf --course "MEAM 2100" --week 3
    python ingest.py data/*.pdf --dry-run        # chunk only, no API calls

Re-running replaces chunks from the same source file and keeps the rest.
"""
import argparse
import glob
import logging
import re
import sys
from pathlib import Path

from pypdf import PdfReader

from agent import config, kb, llm

logging.getLogger("pypdf").setLevel(logging.ERROR)   # silence harmless "wrong pointing object" noise

chunk_text = kb.chunk_text                            # shared with the Wikipedia tool


def chunk_pdf(path: Path, course: str, week: str) -> list[dict]:
    reader = PdfReader(path)
    out = []
    for page_no, page in enumerate(reader.pages, start=1):   # chunks never span pages → exact page cites
        for i, text in enumerate(chunk_text(page.extract_text() or "", config.CHUNK_CHARS, config.CHUNK_OVERLAP)):
            out.append({
                "chunk_id": f"{path.stem}_p{page_no}_c{i}",
                "source": path.name, "page": page_no,
                "course": course, "week": week, "text": text,
            })
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # Windows console defaults to cp1252
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdfs", nargs="+", help="PDF paths (globs ok)")
    ap.add_argument("--course", default="")
    ap.add_argument("--week", default="")
    ap.add_argument("--dry-run", action="store_true", help="chunk and report, don't embed")
    args = ap.parse_args()

    paths = [Path(p) for pat in args.pdfs for p in (glob.glob(pat) or [pat])]
    new_chunks = []
    for p in paths:
        if not p.exists() or p.suffix.lower() != ".pdf":
            print(f"skip: {p} (not a PDF file)")
            continue
        try:
            chunks = chunk_pdf(p, args.course, args.week)
        except Exception as e:                    # corrupt / encrypted PDF shouldn't kill the run
            print(f"skip: {p} ({type(e).__name__}: {e})")
            continue
        if not chunks:
            print(f"warn: {p.name} has no extractable text (scanned? needs OCR)")
        print(f"{p.name}: {len(chunks)} chunks")
        new_chunks += chunks

    if not new_chunks:
        print("Nothing to index.")
        return 1
    if args.dry_run:
        print(f"[dry run] {len(new_chunks)} chunks; first: {new_chunks[0]['chunk_id']}\n  {new_chunks[0]['text'][:200]}...")
        return 0

    try:
        vectors = llm.embed([c["text"] for c in new_chunks])
    except llm.LLMError as e:
        print(f"error: {e}")
        return 1

    # merge with existing index, replacing chunks from re-ingested sources
    old_chunks, old_mat = kb.load()
    sources = {c["source"] for c in new_chunks}
    keep = [i for i, c in enumerate(old_chunks) if c["source"] not in sources]
    chunks = [old_chunks[i] for i in keep] + new_chunks
    vectors = [old_mat[i].tolist() for i in keep] + vectors
    kb.save(chunks, vectors)
    print(f"Indexed {len(new_chunks)} new chunks. Index now holds {len(chunks)} chunks "
          f"from {len({c['source'] for c in chunks})} file(s) → {kb.CHUNKS_PATH.relative_to(config.ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
