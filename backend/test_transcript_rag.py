"""Unit tests for Cloud Embeddings + Supabase pgvector Transcript RAG."""

import sys
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from data_providers import cloud_embeddings, transcript_provider


def test_l2_normalization_and_pgvector_literal():
    vec = cloud_embeddings._l2_normalize([3.0, 4.0])
    assert pytest.approx(vec[0], abs=1e-6) == 0.6
    assert pytest.approx(vec[1], abs=1e-6) == 0.8
    lit = cloud_embeddings.format_pgvector_literal(vec)
    assert lit.startswith("[") and lit.endswith("]")
    assert "," in lit


def test_huggingface_token_matrix_mean_pooling():
    # Two 2D token embeddings: [1, 0] and [1, 2] -> mean [1, 1] -> normalized [0.7071, 0.7071]
    raw = [[1.0, 0.0], [1.0, 2.0]]
    vec = cloud_embeddings._parse_response("huggingface", raw)
    assert len(vec) == 2
    assert pytest.approx(vec[0], abs=1e-5) == 0.70710678
    assert pytest.approx(vec[1], abs=1e-5) == 0.70710678


def test_gemini_and_openai_response_parsing():
    gem = cloud_embeddings._parse_response("gemini", {"embedding": {"values": [0.0, 5.0]}})
    assert pytest.approx(gem[1], abs=1e-6) == 1.0

    oai = cloud_embeddings._parse_response("openai", {"data": [{"embedding": [6.0, 8.0]}]})
    assert pytest.approx(oai[0], abs=1e-6) == 0.6
    assert pytest.approx(oai[1], abs=1e-6) == 0.8


@pytest.mark.asyncio
async def test_transcript_provider_works_on_render_with_pgvector(monkeypatch):
    """Ensure RENDER=true no longer disables transcript RAG when cloud config is active."""
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("DISABLE_TRANSCRIPT_RAG", raising=False)
    monkeypatch.setenv("HF_API_TOKEN", "hf_dummy_test_token")
    cloud_embeddings._QUERY_EMBEDDING_CACHE.clear()

    fake_vec = [0.01] * 384

    class FakeRawCursor:
        def __init__(self):
            self.queries = []

        def execute(self, sql, params):
            self.queries.append((sql, params))

        def fetchall(self):
            return [("Management expects 15% EBITDA margin expansion in FY27.",)]

    class FakeConn:
        def __init__(self):
            self._cur = FakeRawCursor()
            self.closed = False

        def cursor(self):
            return self

        def close(self):
            self.closed = True

    fake_conn = FakeConn()

    with patch("data_providers.transcript_provider.database.is_postgres", return_value=True), \
         patch("data_providers.transcript_provider.database.get_db_connection", return_value=fake_conn), \
         patch("data_providers.transcript_provider.get_embedding_async", new=AsyncMock(return_value=fake_vec)):

        result = await transcript_provider.fetch_transcript_insights("RELIANCE-EQ")

    assert result["has_transcripts"] is True
    assert len(result["guidance_snippets"]) == 1
    assert len(result["risk_qa_snippets"]) == 1
    assert len(result["capex_debt_snippets"]) == 1
    assert fake_conn.closed is True
    # Confirm symbol was normalized ("RELIANCE-EQ" -> "RELIANCE")
    assert all(q[1][0] == "RELIANCE" for q in fake_conn._cur.queries)


@pytest.mark.asyncio
async def test_transcript_provider_graceful_when_unconfigured(monkeypatch):
    monkeypatch.delenv("HF_API_TOKEN", raising=False)
    monkeypatch.delenv("HUGGINGFACE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_PROVIDER", raising=False)

    with patch("data_providers.transcript_provider.database.is_postgres", return_value=False):
        result = await transcript_provider.fetch_transcript_insights("TCS")

    assert result == {
        "has_transcripts": False,
        "guidance_snippets": [],
        "risk_qa_snippets": [],
        "capex_debt_snippets": [],
    }
