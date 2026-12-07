"""Lightweight Cloud Embeddings Client for EquiAgentic.

Replaces local PyTorch / sentence-transformers inference with zero-footprint HTTP API calls
so backend deployments stay well within free-tier RAM limits (e.g. Render 512 MB / Vercel).

Supported providers (configured via EMBEDDING_PROVIDER):
- huggingface (default): sentence-transformers/all-MiniLM-L6-v2 via HF Inference Router (384 dims)
- gemini: Google gemini-embedding-001 via Gemini REST API (outputDimensionality=384)
- openai: OpenAI-compatible /embeddings endpoint (dimensions=384)
"""

import logging
import math
import os
from typing import Dict, List, Optional

import httpx

logger = logging.getLogger("equiagentic.embeddings")

EMBEDDING_DIM = 384
DEFAULT_HF_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
HF_ROUTER_BASE = "https://router.huggingface.co/hf-inference/models"

# In-memory cache for recurring fixed semantic search queries (negligible footprint: ~1.5 KB/entry)
_QUERY_EMBEDDING_CACHE: Dict[str, List[float]] = {}


def _l2_normalize(vec: List[float]) -> List[float]:
    """L2-normalize an embedding vector so cosine distance is exact."""
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0.0:
        return vec
    return [v / norm for v in vec]


def _mean_pool_if_nested(raw: object) -> List[float]:
    """Normalize HF feature-extraction responses (1D vector or 2D token matrix)."""
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"Unexpected embedding payload: {type(raw)}")
    if isinstance(raw[0], (int, float)):
        return [float(x) for x in raw]
    if isinstance(raw[0], list):
        # Single sentence returned as token matrix [[...], [...]] -> mean pool
        if raw[0] and isinstance(raw[0][0], (int, float)):
            dim = len(raw[0])
            n_tokens = len(raw)
            pooled = [sum(float(tok[i]) for tok in raw) / n_tokens for i in range(dim)]
            return _l2_normalize(pooled)
    raise ValueError("Unsupported nested embedding shape from provider.")


def resolve_embedding_provider() -> Optional[str]:
    """Determine which cloud embedding provider is configured."""
    explicit = (os.environ.get("EMBEDDING_PROVIDER") or "").strip().lower()
    if explicit:
        return explicit

    if os.environ.get("HF_API_TOKEN") or os.environ.get("HUGGINGFACE_API_KEY"):
        return "huggingface"
    if os.environ.get("GEMINI_EMBEDDING_API_KEY") or os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("OPENAI_EMBEDDING_API_KEY") or os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return None


def _get_provider_credentials(provider: str) -> tuple[str, str]:
    if provider == "huggingface":
        token = (os.environ.get("HF_API_TOKEN") or os.environ.get("HUGGINGFACE_API_KEY") or "").strip()
        model = (os.environ.get("EMBEDDING_MODEL") or DEFAULT_HF_MODEL).strip()
        return token, model
    if provider == "gemini":
        token = (os.environ.get("GEMINI_EMBEDDING_API_KEY") or os.environ.get("GEMINI_API_KEY") or "").strip()
        model = (os.environ.get("EMBEDDING_MODEL") or "gemini-embedding-001").strip()
        return token, model
    if provider == "openai":
        token = (os.environ.get("OPENAI_EMBEDDING_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
        model = (os.environ.get("EMBEDDING_MODEL") or "text-embedding-3-small").strip()
        return token, model
    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {provider}")


def _build_request(provider: str, text: str, token: str, model: str) -> tuple[str, Dict[str, str], Dict[str, object]]:
    if provider == "huggingface":
        url = f"{HF_ROUTER_BASE}/{model}/pipeline/feature-extraction"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload: Dict[str, object] = {"inputs": text, "options": {"wait_for_model": True}}
        return url, headers, payload

    if provider == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:embedContent"
        headers = {"Content-Type": "application/json", "x-goog-api-key": token}
        payload = {
            "model": f"models/{model}",
            "content": {"parts": [{"text": text}]},
            "outputDimensionality": EMBEDDING_DIM,
        }
        return url, headers, payload

    if provider == "openai":
        base = (os.environ.get("OPENAI_EMBEDDING_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        url = f"{base}/embeddings"
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        payload = {"model": model, "input": text, "dimensions": EMBEDDING_DIM}
        return url, headers, payload

    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {provider}")


def _parse_response(provider: str, data: object) -> List[float]:
    if provider == "huggingface":
        vec = _mean_pool_if_nested(data)
        return _l2_normalize(vec)
    if provider == "gemini":
        if not isinstance(data, dict) or "embedding" not in data:
            raise ValueError(f"Unexpected Gemini embedding response: {data}")
        vec = [float(x) for x in data["embedding"]["values"]]
        return _l2_normalize(vec)
    if provider == "openai":
        if not isinstance(data, dict) or "data" not in data or not data["data"]:
            raise ValueError(f"Unexpected OpenAI embedding response: {data}")
        vec = [float(x) for x in data["data"][0]["embedding"]]
        return _l2_normalize(vec)
    raise ValueError(f"Unsupported EMBEDDING_PROVIDER: {provider}")


async def get_embedding_async(text: str, use_cache: bool = True, timeout_sec: float = 10.0) -> Optional[List[float]]:
    """Fetch a 384-dim normalized embedding asynchronously using configured cloud API."""
    provider = resolve_embedding_provider()
    if not provider:
        return None

    token, model = _get_provider_credentials(provider)
    if not token:
        return None

    cache_key = f"{provider}:{model}:{text}"
    if use_cache and cache_key in _QUERY_EMBEDDING_CACHE:
        return _QUERY_EMBEDDING_CACHE[cache_key]

    url, headers, payload = _build_request(provider, text, token, model)
    try:
        async with httpx.AsyncClient(timeout=timeout_sec) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            vec = _parse_response(provider, resp.json())
            if use_cache and len(_QUERY_EMBEDDING_CACHE) < 256:
                _QUERY_EMBEDDING_CACHE[cache_key] = vec
            return vec
    except Exception as e:
        logger.warning(f"Cloud embedding request failed ({provider}/{model}): {e}")
        return None


def get_embedding_sync(text: str, use_cache: bool = False, timeout_sec: float = 20.0) -> Optional[List[float]]:
    """Synchronous embedding fetch for batch ingestion scripts."""
    provider = resolve_embedding_provider()
    if not provider:
        return None

    token, model = _get_provider_credentials(provider)
    if not token:
        return None

    cache_key = f"{provider}:{model}:{text}"
    if use_cache and cache_key in _QUERY_EMBEDDING_CACHE:
        return _QUERY_EMBEDDING_CACHE[cache_key]

    url, headers, payload = _build_request(provider, text, token, model)
    try:
        with httpx.Client(timeout=timeout_sec) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            vec = _parse_response(provider, resp.json())
            if use_cache and len(_QUERY_EMBEDDING_CACHE) < 256:
                _QUERY_EMBEDDING_CACHE[cache_key] = vec
            return vec
    except Exception as e:
        logger.warning(f"Cloud embedding request failed ({provider}/{model}): {e}")
        return None


def format_pgvector_literal(vec: List[float]) -> str:
    """Format float list as a PostgreSQL pgvector literal string."""
    return "[" + ",".join(f"{x:.8f}" for x in vec) + "]"
