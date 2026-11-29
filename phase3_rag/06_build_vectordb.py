import gc
import json
import sys
import time
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COLLECTION_NAME = "indian_gov_schemes"
EMBED_BATCH_SIZE = 32
UPSERT_CHUNK_SIZE = 500
MAX_SEQ_LENGTH = 256


def truncate_text(text: str, max_chars: int) -> str:
    text = (text or "").strip()
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0] + "..."


def build_scheme_chunks(schemes: list[dict]) -> tuple[list[str], list[str], list[dict]]:
    """
    Create 2 concise, high-signal chunks per scheme so CPU indexing stays fast
    and retrieval stays focused on either benefits/overview or eligibility/documents.
    """
    ids, docs, metas = [], [], []

    for idx, sc in enumerate(schemes):
        slug = sc.get("slug") or f"scheme-{idx}"
        name = sc.get("name") or "Unnamed Scheme"
        state = sc.get("state") or "Central"
        categories = ", ".join(sc.get("category") or [])
        official_url = sc.get("official_url") or "https://www.myscheme.gov.in"
        apply_url = sc.get("apply_url") or ""

        base_meta = {
            "slug": str(slug),
            "name": str(name)[:200],
            "state": str(state),
            "category": str(categories)[:200],
            "official_url": str(official_url),
            "apply_url": str(apply_url),
        }

        # Chunk 1: Overview & Benefits
        desc = truncate_text(sc.get("description", ""), 500)
        benefits = truncate_text(sc.get("benefits", ""), 600)
        overview_parts = [f"Scheme: {name}", f"State: {state}"]
        if categories:
            overview_parts.append(f"Category: {categories}")
        if desc:
            overview_parts.append(f"Description: {desc}")
        if benefits:
            overview_parts.append(f"Benefits: {benefits}")

        overview_text = " | ".join(overview_parts)
        ids.append(f"{slug}__overview")
        docs.append(overview_text)
        metas.append({**base_meta, "section": "overview_benefits"})

        # Chunk 2: Eligibility, Documents & Application Process
        elig = truncate_text(sc.get("eligibility_text", ""), 500)
        docs_req = truncate_text(sc.get("documents_required", ""), 400)
        process = truncate_text(sc.get("application_process", ""), 350)

        if elig or docs_req or process:
            elig_parts = [f"Scheme: {name}", f"State: {state}"]
            if elig:
                elig_parts.append(f"Eligibility: {elig}")
            if docs_req:
                elig_parts.append(f"Documents Required: {docs_req}")
            if process:
                elig_parts.append(f"Application Process: {process}")

            ids.append(f"{slug}__eligibility")
            docs.append(" | ".join(elig_parts))
            metas.append({**base_meta, "section": "eligibility_documents"})

    return ids, docs, metas


def create_cosine_collection(client: chromadb.PersistentClient, name: str):
    existing = [c.name for c in client.list_collections()]
    if name in existing:
        print(f"Removing existing collection '{name}' for a clean rebuild...")
        client.delete_collection(name=name)

    try:
        return client.create_collection(
            name=name,
            configuration={"hnsw": {"space": "cosine"}},
        )
    except TypeError:
        return client.create_collection(
            name=name,
            metadata={"hnsw:space": "cosine"},
        )


def build_vectordb():
    if not config.CLEAN_SCHEMES_PATH.exists():
        print(f"[ERROR] Missing {config.CLEAN_SCHEMES_PATH}. Run Phase 1B first.")
        sys.exit(1)

    t0 = time.time()
    with open(config.CLEAN_SCHEMES_PATH, "r", encoding="utf-8") as f:
        schemes = json.load(f)

    print(f"Loaded {len(schemes)} cleaned schemes from {config.CLEAN_SCHEMES_PATH}")
    ids, docs, metas = build_scheme_chunks(schemes)
    total_chunks = len(ids)
    print(f"Prepared {total_chunks} semantic chunks (~{total_chunks / len(schemes):.2f} per scheme)")

    print(f"\nLoading embedding model: {config.EMBEDDING_MODEL} (first run downloads ~470 MB)...")
    model = SentenceTransformer(config.EMBEDDING_MODEL, device="cpu")
    model.max_seq_length = MAX_SEQ_LENGTH

    config.CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
    collection = create_cosine_collection(client, COLLECTION_NAME)

    print(f"\nEmbedding and indexing {total_chunks} chunks into {config.CHROMA_DB_DIR} ...")
    print(f"Batch size: {EMBED_BATCH_SIZE} | DB write block: {UPSERT_CHUNK_SIZE}\n")

    for start in range(0, total_chunks, UPSERT_CHUNK_SIZE):
        end = min(start + UPSERT_CHUNK_SIZE, total_chunks)
        batch_ids = ids[start:end]
        batch_docs = docs[start:end]
        batch_metas = metas[start:end]

        # E5 models strictly require the "passage: " prefix for indexed texts
        e5_inputs = [f"passage: {text}" for text in batch_docs]
        embeddings = model.encode(
            e5_inputs,
            batch_size=EMBED_BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        collection.add(
            ids=batch_ids,
            embeddings=embeddings.tolist(),
            documents=batch_docs,
            metadatas=batch_metas,
        )

        elapsed = time.time() - t0
        pct = (end / total_chunks) * 100
        rate = end / max(elapsed, 0.1)
        eta_sec = (total_chunks - end) / max(rate, 0.1)
        print(
            f"  Indexed {end:5d}/{total_chunks} ({pct:5.1f}%) | "
            f"{rate:5.1f} chunks/s | Elapsed: {elapsed/60:4.1f}m | ETA: {eta_sec/60:4.1f}m"
        )

        del embeddings, e5_inputs
        gc.collect()

    total_time = time.time() - t0
    db_size_mb = sum(
        p.stat().st_size for p in config.CHROMA_DB_DIR.rglob("*") if p.is_file()
    ) / (1024 * 1024)

    print("\n" + "=" * 60)
    print("[SUCCESS] Phase 3A ChromaDB Vector Index Built")
    print("=" * 60)
    print(f"Collection Name : {COLLECTION_NAME}")
    print(f"Stored Chunks   : {collection.count()}")
    print(f"Persist Path    : {config.CHROMA_DB_DIR}")
    print(f"Disk Size       : {db_size_mb:.1f} MB")
    print(f"Total Time      : {total_time / 60:.2f} minutes")


if __name__ == "__main__":
    build_vectordb()