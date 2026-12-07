"""One-time migration script to copy existing ChromaDB transcript chunks & 384-dim embeddings to Supabase pgvector.

Run once locally (where backend/chroma_db and chromadb exist) to avoid re-downloading all 100 PDFs.
"""

import os
import sys
from dotenv import load_dotenv

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

load_dotenv(os.path.join(BACKEND_DIR, ".env"), override=True)

import database
from data_providers.cloud_embeddings import format_pgvector_literal


def migrate():
    if not database.is_postgres():
        print("ERROR: DATABASE_URL is not set to a Supabase PostgreSQL URL in backend/.env.")
        return

    chroma_path = os.path.join(BACKEND_DIR, "chroma_db")
    if not os.path.exists(chroma_path):
        print(f"ERROR: Local ChromaDB folder not found at {chroma_path}.")
        print("Run `python ingest_transcripts.py` instead to ingest PDFs using cloud embeddings.")
        return

    try:
        import chromadb
    except ImportError:
        print("ERROR: chromadb is only needed locally to read the old backend/chroma_db folder.")
        print("Install temporarily with `pip install chromadb` OR run `python ingest_transcripts.py` directly.")
        return

    print("[1/3] Initializing transcript_chunks table & pgvector extension on Supabase...")
    database.init_db()

    print("[2/3] Reading existing chunks and 384-dim embeddings from local ChromaDB...")
    client = chromadb.PersistentClient(path=chroma_path)
    collection = client.get_or_create_collection(name="equity_transcripts")
    data = collection.get(include=["documents", "metadatas", "embeddings"])

    ids = data.get("ids") or []
    docs = data.get("documents") or []
    metas = data.get("metadatas") or []
    embs = data.get("embeddings") or []

    if not ids:
        print("No chunks found in local ChromaDB.")
        return

    print(f"      Found {len(ids)} chunks across earnings call transcripts.")
    print("[3/3] Batch upserting into Supabase PostgreSQL (pgvector)...")

    pg_conn = database.get_db_connection()
    cur = pg_conn.cursor()
    raw_cur = getattr(cur, "_cur", cur)

    upsert_sql = """
    INSERT INTO transcript_chunks (id, symbol, chunk_id, source, source_url, content, embedding)
    VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
    ON CONFLICT (id) DO UPDATE SET
        content = EXCLUDED.content,
        embedding = EXCLUDED.embedding,
        source_url = EXCLUDED.source_url
    """

    rows = []
    for doc_id, doc, meta, emb in zip(ids, docs, metas, embs):
        meta = meta or {}
        symbol = str(meta.get("symbol") or "").upper().strip()
        if not symbol or not doc or emb is None:
            continue
        vec_list = [float(x) for x in emb]
        rows.append((
            str(doc_id),
            symbol,
            int(meta.get("chunk_id") or 0),
            str(meta.get("source") or "official_earnings_call_transcript_pdf"),
            str(meta.get("source_url") or ""),
            str(doc),
            format_pgvector_literal(vec_list),
        ))

    batch_size = 250
    try:
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i + batch_size]
            raw_cur.executemany(upsert_sql, batch)
            pg_conn.commit()
            print(f"      Migrated {min(i + batch_size, len(rows))}/{len(rows)}...")
    finally:
        pg_conn.close()

    print(f"Done! Successfully migrated {len(rows)} transcript chunks to Supabase pgvector.")


if __name__ == "__main__":
    migrate()
