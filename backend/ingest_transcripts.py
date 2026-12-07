"""Ingest earnings call transcripts from CSV into Supabase PostgreSQL (pgvector) using Cloud Embeddings."""

import hashlib
import io
import os
import sys
from typing import List

import httpx
import pandas as pd
from dotenv import load_dotenv
from pypdf import PdfReader

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

load_dotenv(os.path.join(BACKEND_DIR, ".env"), override=True)

import database
from data_providers.cloud_embeddings import (
    format_pgvector_literal,
    get_embedding_sync,
    resolve_embedding_provider,
)


def chunk_text(text: str, chunk_size: int = 400, overlap: int = 50) -> List[str]:
    """Split transcript text into overlapping chunks."""
    if not isinstance(text, str) or not text.strip():
        return []
    words = text.split()
    chunks = []
    for i in range(0, len(words), chunk_size - overlap):
        chunk = " ".join(words[i:i + chunk_size])
        chunks.append(chunk)
    return chunks


def extract_text_from_pdf_url(url: str) -> str:
    """Download PDF in-memory and extract text."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
    }
    try:
        with httpx.Client(timeout=25.0, follow_redirects=True) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            pdf_file = io.BytesIO(resp.content)
        reader = PdfReader(pdf_file)
        pages_text = [page.extract_text() for page in reader.pages if page.extract_text()]
        return "\n".join(pages_text)
    except Exception as e:
        print(f"  Warning: Could not fetch {url}: {e}")
        return ""


def ingest_transcripts_from_csv(csv_path: str = None):
    """Read CSV, extract PDF text, generate cloud embeddings, and upsert into Supabase pgvector."""
    if not database.is_postgres():
        print("ERROR: DATABASE_URL must point to Supabase PostgreSQL in backend/.env.")
        return
    if not resolve_embedding_provider():
        print("ERROR: Configure HF_API_TOKEN (or GEMINI_API_KEY / OPENAI_API_KEY) in backend/.env.")
        return

    if csv_path is None:
        csv_path = os.path.join(BACKEND_DIR, "data", "nifty100_transcripts.csv")

    if not os.path.exists(csv_path):
        print(f"CSV not found at {csv_path}")
        return

    database.init_db()

    print(f"Reading transcripts from: {csv_path}")
    df = pd.read_csv(csv_path)

    total_chunks = 0
    sym_col = "Symbol" if "Symbol" in df.columns else "symbol"
    link_col = "Transcript_Link" if "Transcript_Link" in df.columns else "transcript_link"

    conn = database.get_db_connection()
    cur = conn.cursor()
    raw_cur = getattr(cur, "_cur", cur)
    upsert_sql = """
    INSERT INTO transcript_chunks (id, symbol, chunk_id, source, source_url, content, embedding)
    VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
    ON CONFLICT (id) DO UPDATE SET
        content = EXCLUDED.content,
        embedding = EXCLUDED.embedding,
        source_url = EXCLUDED.source_url
    """

    try:
        for idx, row in df.iterrows():
            symbol = str(row.get(sym_col, "")).upper().strip()
            link = str(row.get(link_col, "")).strip()
            if not link or not link.startswith("http"):
                continue

            print(f"[{idx + 1}/{len(df)}] Fetching PDF for {symbol}...")
            raw_text = extract_text_from_pdf_url(link)
            if len(raw_text.strip()) < 100:
                print(f"  Skipped {symbol} (insufficient readable text)")
                continue

            chunks = chunk_text(raw_text)
            rows_batch = []
            for i, chk in enumerate(chunks):
                emb = get_embedding_sync(chk, use_cache=False)
                if not emb:
                    print(f"  Warning: Failed cloud embedding for {symbol} chunk {i}; skipping chunk.")
                    continue
                chk_hash = hashlib.md5(chk.encode("utf-8")).hexdigest()[:12]
                doc_id = f"{symbol}_{i}_{chk_hash}"
                rows_batch.append((
                    doc_id,
                    symbol,
                    i,
                    "official_earnings_call_transcript_pdf",
                    link,
                    chk,
                    format_pgvector_literal(emb),
                ))

            if rows_batch:
                raw_cur.executemany(upsert_sql, rows_batch)
                conn.commit()
                total_chunks += len(rows_batch)
                print(f"  Successfully indexed {len(rows_batch)} chunks for {symbol}.")
    finally:
        conn.close()

    print(f"\nIngestion complete! Total chunks indexed into Supabase pgvector: {total_chunks}")


if __name__ == "__main__":
    ingest_transcripts_from_csv()
