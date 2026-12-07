"""Earnings Call Transcripts Provider for EquiAgentic (Cloud RAG).

Queries indexed earnings call transcript chunks stored in Supabase PostgreSQL (pgvector)
using lightweight cloud embeddings (no local PyTorch, sentence-transformers, or ChromaDB).
"""

import asyncio
import logging
import os
from typing import Any, Dict, List, Optional

import database
from data_providers.cloud_embeddings import (
    format_pgvector_literal,
    get_embedding_async,
    resolve_embedding_provider,
)

logger = logging.getLogger("equiagentic.data.transcripts")

_SEMANTIC_QUERIES: Dict[str, str] = {
    "guidance_snippets": (
        "management commentary growth outlook forward guidance capacity expansion revenue margin target"
    ),
    "risk_qa_snippets": (
        "analyst question raw material inflation competition margin pressure demand slowdown litigation"
    ),
    "capex_debt_snippets": (
        "debt repayment schedule capital expenditure capex borrowing liquidity working capital"
    ),
}


def _empty_transcript_payload() -> Dict[str, Any]:
    return {
        "has_transcripts": False,
        "guidance_snippets": [],
        "risk_qa_snippets": [],
        "capex_debt_snippets": [],
    }


def _query_pgvector_sections(
    symbol: str,
    query_vectors: Dict[str, List[float]],
    n_results: int = 2,
) -> Dict[str, List[str]]:
    """Query Supabase pgvector transcript_chunks table across all 3 semantic categories."""
    clean_sym = str(symbol).split("-")[0].strip().upper()
    sections: Dict[str, List[str]] = {k: [] for k in _SEMANTIC_QUERIES}

    conn = database.get_db_connection()
    try:
        cur = conn.cursor()
        raw_cur = getattr(cur, "_cur", cur)
        for section_key, vec in query_vectors.items():
            vec_literal = format_pgvector_literal(vec)
            raw_cur.execute(
                """
                SELECT content
                FROM transcript_chunks
                WHERE symbol = %s
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (clean_sym, vec_literal, n_results),
            )
            rows = raw_cur.fetchall()
            snippets = []
            for r in rows:
                content = r["content"] if isinstance(r, dict) else r[0]
                if content:
                    snippets.append(content)
            sections[section_key] = snippets
        return sections
    finally:
        conn.close()


async def fetch_transcript_insights(symbol: str) -> Dict[str, Any]:
    """Asynchronously fetch categorized earnings call snippets from Supabase pgvector."""
    if os.environ.get("DISABLE_TRANSCRIPT_RAG") == "1":
        return _empty_transcript_payload()

    if not symbol or not database.is_postgres():
        return _empty_transcript_payload()

    if not resolve_embedding_provider():
        logger.debug("No cloud embedding provider configured; skipping transcript RAG lookup.")
        return _empty_transcript_payload()

    try:
        # Embed the 3 semantic queries concurrently (cached in RAM after first call)
        keys = list(_SEMANTIC_QUERIES.keys())
        vecs = await asyncio.gather(
            *(get_embedding_async(_SEMANTIC_QUERIES[k], use_cache=True) for k in keys)
        )
        query_vectors: Dict[str, List[float]] = {
            k: v for k, v in zip(keys, vecs) if v is not None
        }
        if not query_vectors:
            return _empty_transcript_payload()

        sections = await asyncio.to_thread(_query_pgvector_sections, symbol, query_vectors, 2)
        has_data = any(bool(v) for v in sections.values())
        return {
            "has_transcripts": has_data,
            "guidance_snippets": sections.get("guidance_snippets", []),
            "risk_qa_snippets": sections.get("risk_qa_snippets", []),
            "capex_debt_snippets": sections.get("capex_debt_snippets", []),
        }
    except Exception as e:
        logger.warning(f"Error querying cloud transcript store for {symbol}: {e}")
        return _empty_transcript_payload()
