"""Contrato comum para provedores de LLM."""
from __future__ import annotations

import abc


class LLMProvider(abc.ABC):
    """Todo provedor implementa `complete`. Nada de estado global de conversa aqui:
    o histórico chega pronto no parâmetro `user`/`system` montado pelo pipeline."""

    name: str = "base"
    model: str = ""

    @abc.abstractmethod
    async def complete(
        self,
        *,
        system: str,
        user: str,
        max_tokens: int = 800,
        temperature: float = 0.5,
        reasoning: str | None = None,
    ) -> str:
        """Recebe prompt de sistema + mensagem do usuário, devolve o texto da resposta.

        `reasoning` ("low"/"medium"): quanto o modelo pode raciocinar antes de
        responder, pros provedores que suportam (hoje só o Groq/gpt-oss); os
        outros ignoram."""
        raise NotImplementedError


class LLMError(RuntimeError):
    pass
