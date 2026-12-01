import pytest

from backend.llm import _FallbackLLM, get_llm
from backend.llm.base import LLMError, LLMProvider


class _FakeProvider(LLMProvider):
    def __init__(self, name: str, *, fails: bool = False):
        self.name = name
        self.model = f"{name}-model"
        self._fails = fails
        self.calls = 0

    async def complete(self, **kwargs) -> str:
        self.calls += 1
        if self._fails:
            raise LLMError(f"{self.name} indisponível")
        return f"resposta de {self.name}"


@pytest.mark.asyncio
async def test_fallback_not_used_when_primary_ok():
    primary = _FakeProvider("primary")
    fallback = _FakeProvider("fallback")
    llm = _FallbackLLM(primary, fallback)

    result = await llm.complete(system="s", user="u")

    assert result == "resposta de primary"
    assert fallback.calls == 0


@pytest.mark.asyncio
async def test_fallback_used_when_primary_fails():
    primary = _FakeProvider("primary", fails=True)
    fallback = _FakeProvider("fallback")
    llm = _FallbackLLM(primary, fallback)

    result = await llm.complete(system="s", user="u")

    assert result == "resposta de fallback"
    assert primary.calls == 1
    assert fallback.calls == 1


@pytest.mark.asyncio
async def test_fallback_propagates_error_when_both_fail():
    primary = _FakeProvider("primary", fails=True)
    fallback = _FakeProvider("fallback", fails=True)
    llm = _FallbackLLM(primary, fallback)

    with pytest.raises(LLMError):
        await llm.complete(system="s", user="u")


def test_get_llm_skips_fallback_when_same_as_primary(monkeypatch):
    monkeypatch.setattr("backend.config.settings.LLM_PROVIDER", "gemini")
    monkeypatch.setattr("backend.config.settings.LLM_FALLBACK_PROVIDER", "gemini")
    monkeypatch.setattr("backend.config.settings.GEMINI_API_KEY", "fake-key")
    get_llm.cache_clear()

    llm = get_llm()

    assert llm.name == "gemini"
    get_llm.cache_clear()


def test_get_llm_skips_fallback_when_groq_key_missing(monkeypatch):
    monkeypatch.setattr("backend.config.settings.LLM_PROVIDER", "gemini")
    monkeypatch.setattr("backend.config.settings.LLM_FALLBACK_PROVIDER", "groq")
    monkeypatch.setattr("backend.config.settings.GEMINI_API_KEY", "fake-key")
    monkeypatch.setattr("backend.config.settings.GROQ_API_KEY", None)
    get_llm.cache_clear()

    llm = get_llm()

    assert llm.name == "gemini"
    get_llm.cache_clear()
