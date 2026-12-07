"""Mods com base própria no ValleyBot (cada um num namespace do Pinecone).

Fonte única dos ids aceitos pela API (`mods` no /chat/send e /chat/edit), dos
rótulos mostrados no material/fontes e da detecção por palavra-chave.
"""
from __future__ import annotations

import re
from typing import Literal

ModKey = Literal["sve", "rsv"]

MOD_KEYS: tuple[str, ...] = ("sve", "rsv")

# Rótulo curto (material de referência e linha de fontes) e nome completo.
MOD_LABELS = {"sve": "SVE", "rsv": "Ridgeside"}
MOD_NAMES = {"sve": "Stardew Valley Expanded", "rsv": "Ridgeside Village"}

# Namespace do Pinecone de cada mod (o jogo base fica no namespace padrão).
MOD_NAMESPACES = {"sve": "sve", "rsv": "rsv"}

# Menção explícita ao mod na mensagem. Nomes de personagens/lugares exclusivos
# ficam a cargo da etapa de entendimento (IA), que vê o histórico também.
_MOD_PATTERNS = {
    "sve": re.compile(r"\b(sve|stardew\s+valley\s+expanded|expanded)\b", re.I),
    "rsv": re.compile(r"\b(rsv|ridge\s*side(\s+village)?)\b", re.I),
}


def detect_mods(text: str) -> list[str]:
    """Mods citados pelo nome na mensagem, na ordem de MOD_KEYS."""
    return [k for k in MOD_KEYS if _MOD_PATTERNS[k].search(text or "")]


def normalize_mods(mods) -> list[str]:
    """Lista sem repetição, só ids conhecidos, na ordem de MOD_KEYS."""
    got = {str(m).strip().lower() for m in (mods or [])}
    return [k for k in MOD_KEYS if k in got]
