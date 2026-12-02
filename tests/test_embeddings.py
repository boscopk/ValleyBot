from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import backend.rag.embeddings as emb


@pytest.fixture
def provider(monkeypatch):
    def _set(name: str):
        monkeypatch.setattr(emb.settings, "EMBEDDING_PROVIDER", name)

    return _set


# --------------------------------------------------------------------------- #
# Pinecone (padrão)
# --------------------------------------------------------------------------- #
def _fake_pinecone(monkeypatch, embed):
    pc = SimpleNamespace(inference=SimpleNamespace(embed=embed))
    monkeypatch.setattr("backend.db.pinecone_db._client", lambda: pc)


def _pc_resp(n, dim=3):
    return [SimpleNamespace(values=[float(i)] * dim) for i in range(n)]


@pytest.mark.asyncio
async def test_pinecone_is_default_and_uses_query_input_type(monkeypatch):
    call = MagicMock(return_value=_pc_resp(1))
    _fake_pinecone(monkeypatch, call)

    assert emb.settings.EMBEDDING_PROVIDER == "pinecone"
    assert await emb.embed("presentes da Abigail") == [0.0, 0.0, 0.0]
    assert call.call_args.kwargs["parameters"]["input_type"] == "query"


@pytest.mark.asyncio
async def test_pinecone_batch_splits_in_chunks_of_96_as_passages(monkeypatch):
    call = MagicMock(side_effect=lambda **kw: _pc_resp(len(kw["inputs"])))
    _fake_pinecone(monkeypatch, call)

    vecs = await emb.embed_batch([f"chunk {i}" for i in range(200)])

    assert len(vecs) == 200
    assert [len(c.kwargs["inputs"]) for c in call.call_args_list] == [96, 96, 8]
    assert call.call_args.kwargs["parameters"]["input_type"] == "passage"


@pytest.mark.asyncio
async def test_pinecone_retries_on_rate_limit(monkeypatch):
    attempts = {"n": 0}

    def flaky(**kw):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("(429) Too Many Requests")
        return _pc_resp(len(kw["inputs"]))

    _fake_pinecone(monkeypatch, flaky)
    monkeypatch.setattr(emb.asyncio, "sleep", AsyncMock())

    assert len(await emb.embed_batch(["a", "b"])) == 2
    assert attempts["n"] == 2


# --------------------------------------------------------------------------- #
# Gemini
# --------------------------------------------------------------------------- #
def _fake_gemini(embed_content):
    return SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(embed_content=embed_content)))


def _gemini_resp(n, dim=3):
    return SimpleNamespace(embeddings=[SimpleNamespace(values=[float(i)] * dim) for i in range(n)])


@pytest.mark.asyncio
async def test_gemini_embed_uses_retrieval_query_task(monkeypatch, provider):
    provider("gemini")
    call = AsyncMock(return_value=_gemini_resp(1))
    monkeypatch.setattr(emb, "_client", lambda: _fake_gemini(call))

    assert await emb.embed("presentes da Abigail") == [0.0, 0.0, 0.0]
    assert call.await_args.kwargs["config"].task_type == "RETRIEVAL_QUERY"


@pytest.mark.asyncio
async def test_gemini_batch_splits_in_chunks_of_100(monkeypatch, provider):
    provider("gemini")
    call = AsyncMock(side_effect=lambda **kw: _gemini_resp(len(kw["contents"])))
    monkeypatch.setattr(emb, "_client", lambda: _fake_gemini(call))

    vecs = await emb.embed_batch([f"chunk {i}" for i in range(250)])

    assert len(vecs) == 250
    assert [len(c.kwargs["contents"]) for c in call.await_args_list] == [100, 100, 50]
    assert call.await_args.kwargs["config"].task_type == "RETRIEVAL_DOCUMENT"


@pytest.mark.asyncio
async def test_gemini_retries_on_rate_limit(monkeypatch, provider):
    provider("gemini")
    attempts = {"n": 0}

    async def flaky(**kw):
        attempts["n"] += 1
        if attempts["n"] == 1:
            raise RuntimeError("429 RESOURCE_EXHAUSTED")
        return _gemini_resp(len(kw["contents"]))

    monkeypatch.setattr(emb, "_client", lambda: _fake_gemini(flaky))
    monkeypatch.setattr(emb.asyncio, "sleep", AsyncMock())

    assert len(await emb.embed_batch(["a", "b"])) == 2
    assert attempts["n"] == 2


@pytest.mark.asyncio
async def test_gemini_does_not_retry_daily_quota(monkeypatch, provider):
    provider("gemini")
    call = AsyncMock(side_effect=RuntimeError(
        "429 RESOURCE_EXHAUSTED quotaId: EmbedContentRequestsPerDayPerProjectPerModel-FreeTier"
    ))
    monkeypatch.setattr(emb, "_client", lambda: _fake_gemini(call))
    monkeypatch.setattr(emb.asyncio, "sleep", AsyncMock())

    with pytest.raises(RuntimeError):
        await emb.embed_batch(["a"])
    assert call.await_count == 1


@pytest.mark.asyncio
async def test_gemini_does_not_retry_other_errors(monkeypatch, provider):
    provider("gemini")
    monkeypatch.setattr(
        emb, "_client", lambda: _fake_gemini(AsyncMock(side_effect=RuntimeError("400 bad request")))
    )

    with pytest.raises(RuntimeError):
        await emb.embed_batch(["a"])


# --------------------------------------------------------------------------- #
# Local
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_local_provider_dispatches_to_local_module(monkeypatch, provider):
    from backend.rag import local_embeddings

    provider("local")
    monkeypatch.setattr(local_embeddings, "_encode", lambda texts: [[1.0, 2.0]] * len(texts))
    remote = MagicMock()
    _fake_pinecone(monkeypatch, remote)

    assert await emb.embed("pergunta") == [1.0, 2.0]
    assert await emb.embed_batch(["a", "b"]) == [[1.0, 2.0], [1.0, 2.0]]
    remote.assert_not_called()
