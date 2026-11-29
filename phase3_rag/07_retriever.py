import sys
import time
from pathlib import Path
from typing import Optional

import chromadb
from sentence_transformers import SentenceTransformer

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

COLLECTION_NAME = "indian_gov_schemes"

# Maps native-script & common abbreviations to canonical state names in schemes_clean.json
STATE_ALIASES = {
    "maharashtra": "Maharashtra",
    "महाराष्ट्र": "Maharashtra",
    "ಮಹಾರಾಷ್ಟ್ರ": "Maharashtra",
    "மகாராஷ்டிரா": "Maharashtra",
    "mh": "Maharashtra",
    "karnataka": "Karnataka",
    "कर्नाटक": "Karnataka",
    "ಕರ್ನಾಟಕ": "Karnataka",
    "கர்நாடகா": "Karnataka",
    "ka": "Karnataka",
    "tamil nadu": "Tamil Nadu",
    "tamilnadu": "Tamil Nadu",
    "தமிழ்நாடு": "Tamil Nadu",
    "ತಮಿಳುನಾಡು": "Tamil Nadu",
    "tn": "Tamil Nadu",
    "uttar pradesh": "Uttar Pradesh",
    "उत्तर प्रदेश": "Uttar Pradesh",
    "up": "Uttar Pradesh",
    "gujarat": "Gujarat",
    "गुजरात": "Gujarat",
    "rajasthan": "Rajasthan",
    "राजस्थान": "Rajasthan",
    "bihar": "Bihar",
    "बिहार": "Bihar",
    "madhya pradesh": "Madhya Pradesh",
    "मध्य प्रदेश": "Madhya Pradesh",
    "mp": "Madhya Pradesh",
    "goa": "Goa",
    "गोवा": "Goa",
    "ಗೋವಾ": "Goa",
    "haryana": "Haryana",
    "हरियाणा": "Haryana",
    "kerala": "Kerala",
    "ಕೇರಳ": "Kerala",
    "கேரளா": "Kerala",
    "puducherry": "Puducherry",
    "புதுச்சேரி": "Puducherry",
    "central": "Central",
    "india": "Central",
}


def normalize_state_name(state: Optional[str]) -> Optional[str]:
    if not state:
        return None
    key = state.strip().lower()
    if not key:
        return None
    return STATE_ALIASES.get(key, state.strip().title())


class SchemeRetriever:
    def __init__(self, persist_dir: Optional[Path] = None, model: Optional[SentenceTransformer] = None):
        db_path = Path(persist_dir or config.CHROMA_DB_DIR)
        if not db_path.exists():
            raise FileNotFoundError(
                f"ChromaDB directory not found at {db_path}. Run phase3_rag\\06_build_vectordb.py first."
            )

        self.client = chromadb.PersistentClient(path=str(db_path))
        self.collection = self.client.get_collection(name=COLLECTION_NAME)
        self.model = model or SentenceTransformer(config.EMBEDDING_MODEL, device="cpu")
        self.model.max_seq_length = 256

    def retrieve_schemes(
        self,
        query: str,
        state_filter: Optional[str] = None,
        section_filter: Optional[str] = None,
        top_k: int = 3,
    ) -> list[dict]:
        if not query or not query.strip():
            return []

        # E5 models strictly require the "query: " prefix at search time
        query_vec = self.model.encode(
            [f"query: {query.strip()}"],
            normalize_embeddings=True,
            show_progress_bar=False,
        )[0].tolist()

        conditions = []
        norm_state = normalize_state_name(state_filter)
        if norm_state:
            if norm_state == "Central":
                conditions.append({"state": "Central"})
            else:
                conditions.append({"state": {"$in": [norm_state, "Central"]}})

        if section_filter:
            conditions.append({"section": section_filter})

        where_clause = None
        if len(conditions) == 1:
            where_clause = conditions[0]
        elif len(conditions) > 1:
            where_clause = {"$and": conditions}

        raw = self.collection.query(
            query_embeddings=[query_vec],
            n_results=top_k,
            where=where_clause,
            include=["documents", "metadatas", "distances"],
        )

        ids = raw["ids"][0] if raw.get("ids") else []
        docs = raw["documents"][0] if raw.get("documents") else []
        metas = raw["metadatas"][0] if raw.get("metadatas") else []
        dists = raw["distances"][0] if raw.get("distances") else []

        results = []
        for chunk_id, doc, meta, dist in zip(ids, docs, metas, dists):
            similarity = round(max(0.0, 1.0 - float(dist)), 4)
            results.append({
                "chunk_id": chunk_id,
                "score": similarity,
                "slug": meta.get("slug", ""),
                "name": meta.get("name", ""),
                "state": meta.get("state", ""),
                "section": meta.get("section", ""),
                "category": meta.get("category", ""),
                "official_url": meta.get("official_url", ""),
                "text": doc,
            })

        return results


def run_cli_tests():
    print("Initializing SchemeRetriever...")
    t0 = time.time()
    retriever = SchemeRetriever()
    print(f"Ready in {time.time() - t0:.2f}s | Indexed chunks: {retriever.collection.count()}\n")

    test_queries = [
        ("EN — Farmer cash support", "financial assistance for farmers PM Kisan 6000 per year", "Maharashtra"),
        ("HI — Health insurance", "गरीब परिवारों के लिए 5 लाख का मुफ्त इलाज आयुष्मान भारत योजना", None),
        ("MR — OBC Scholarship", "महाराष्ट्रातील ओबीसी विद्यार्थ्यांसाठी शिष्यवृत्ती आणि आवश्यक कागदपत्रे", "Maharashtra"),
        ("KN — Women monthly grant", "ಕರ್ನಾಟಕದ ಮಹಿಳೆಯರಿಗೆ ಮಾಸಿಕ ಆರ್ಥಿಕ ಸಹಾಯ ಗೃಹ ಲಕ್ಷ್ಮಿ ಯೋಜನೆ", "Karnataka"),
        ("TA — Housing scheme", "வீடு கட்ட அரசு மானியம் பிரதமர் ஆவாஸ் யோஜனா தகுதி", "Tamil Nadu"),
    ]

    for label, q, st in test_queries:
        qt0 = time.time()
        hits = retriever.retrieve_schemes(q, state_filter=st, top_k=3)
        ms = (time.time() - qt0) * 1000
        print("=" * 72)
        print(f"[{label}] Filter={st or 'ALL'} | Latency={ms:.1f} ms")
        print(f"Query: {q}")
        for rank, hit in enumerate(hits, 1):
            print(f"  {rank}. [{hit['score']:.4f}] {hit['name']} ({hit['state']} | {hit['section']})")
            print(f"     URL: {hit['official_url']}")


if __name__ == "__main__":
    run_cli_tests()