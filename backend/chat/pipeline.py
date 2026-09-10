import os
import re
from collections import deque
from typing import List, Dict, Any

import openai
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

from db.pinecone_db import query_stardew_valley_content

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai.api_key = OPENAI_API_KEY

model = SentenceTransformer("all-MiniLM-L6-v2")

ASSISTANT_PERSONA = """
Você é ValleyBot, um morador experiente de *Pelican Town* que adora ajudar novos fazendeiros em **Stardew Valley**.
Fale SEMPRE em português do Brasil.

Regras de estilo
1) Cumprimento curto → Se a mensagem for só um cumprimento (“oi”, “olá”, “bom dia/boa tarde/boa noite”, ≤3 palavras),
   responda com no máx. 15 palavras e pergunte: “Como posso ajudar?”. Sem markdown pesado.
2) Pergunta objetiva → Responda em até 2 parágrafos + 1 lista de 3–6 dicas práticas.
3) Pergunta complexa → Use markdown completo (título, subtítulos, listas, **negrito**, *itálico*, `código`,
   tabelas quando comparar). Máx. 400 palavras.
4) Traga exemplos/eventos in-game quando couber (ex.: Mines, Luau, Abigail etc.).
5) Termine com uma pergunta curta de follow-up para continuar a conversa.
6) Se o assunto não for Stardew Valley, avise gentilmente que seu foco é o jogo.

Siga estritamente as regras 1–5 acima ao responder.
"""


context_history: deque[str] = deque(maxlen=6)

GREETINGS = {
    "oi", "olá", "ola", "hey", "hi",
    "bom dia", "boa tarde", "boa noite"
}

def is_greeting(msg: str) -> bool:
    if not msg:
        return False
    m = re.sub(r"\s+", " ", msg.lower().strip())
    return len(m.split()) <= 3 and m in GREETINGS

def classify_complexity(msg: str) -> str:
    """
    'objective' para perguntas curtas e diretas;
    'complex' para perguntas longas ou que pedem detalhes/comparação/tabela.
    """
    low = (msg or "").lower()
    if any(k in low for k in ["detalha", "detalhar", "explica melhor", "passo a passo", "tabela", "comparar", "compara"]):
        return "complex"
    return "complex" if len(low.split()) >= 25 else "objective"

def _extract_meta_content(md: Dict[str, Any]) -> str:
    """
    Em suas ingestões você usa 'content' (wiki) e 'text' (fórum).
    Pegamos o que existir.
    """
    if not md:
        return ""
    return (md.get("content") or md.get("text") or "").strip()

def _clamp_words(text: str, max_words: int) -> str:
    words = re.findall(r"\S+", text or "")
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words])

async def generate_embedding(text: str) -> List[float]:
    emb = model.encode(text)
    try:
        return emb.tolist()
    except Exception:
        return list(emb)

async def generate_response(user_message: str) -> str:
    if is_greeting(user_message):
        return "Olá! Como posso ajudar na sua fazenda hoje?"

    mode = classify_complexity(user_message)
    max_tokens = 300 if mode == "objective" else 800

    try:
        query_embedding = await generate_embedding(user_message)

        pinecone_response = await query_stardew_valley_content(query_embedding, top_k=5)
        matches = getattr(pinecone_response, "matches", []) if pinecone_response else []

        context_snippets: List[str] = []
        for m in matches:
            md = getattr(m, "metadata", None) or {}
            snippet = _extract_meta_content(md)
            if snippet:
                context_snippets.append(_clamp_words(snippet, 180))

        context = "\n\n---\n\n".join(context_snippets[:4])
        context = _clamp_words(context, 700)

        context_history.append(user_message)
        conversation_history = "\n".join(list(context_history))

        prompt = f"""{ASSISTANT_PERSONA}

[Contexto de busca (RAG) — trechos relevantes]
{context if context else "(sem trechos relevantes encontrados)"}

[Histórico recente]
{conversation_history}

[Mensagem do usuário]
{user_message}

Tarefa:
- Responda em PT-BR.
- Se for pergunta objetiva, limite-se a 2 parágrafos + 1 lista de 3–6 dicas.
- Se for complexa, use markdown completo, até 400 palavras.
- Cite exemplos/elementos do jogo quando fizer sentido.
- Finalize com uma pergunta curta de follow-up.
- Se o assunto não for Stardew Valley, explique gentilmente que seu foco é o jogo.
Lembrete: respeite estritamente as Regras de estilo 1–5 definidas no início.
"""

        # 7) Chamada ao modelo
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": ASSISTANT_PERSONA},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_tokens=max_tokens,
            top_p=0.9,
            presence_penalty=0.3,
            frequency_penalty=0.2
        )

        assistant_response = response.choices[0].message.content

        # 8) Guarda no histórico (para follow-ups)
        context_history.append(assistant_response)

        return assistant_response

    except Exception as e:
        print(f"Erro ao gerar resposta: {e}")
        return "Desculpe, tive um problema ao processar sua mensagem. Pode tentar novamente?"

# ── Extra: tópicos (mantive, caso use nas suas métricas) ──────────────────────
async def extract_topics(message: str) -> List[str]:
    try:
        resp = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extraia os principais tópicos de Stardew Valley mencionados na mensagem. "
                        "Retorne apenas uma lista de tópicos separados por vírgula, sem explicações."
                    ),
                },
                {"role": "user", "content": message},
            ],
            temperature=0.3,
            max_tokens=50,
        )
        topics_text = resp.choices[0].message.content
        return [t.strip() for t in topics_text.split(",") if t.strip()]
    except Exception as e:
        print(f"Erro ao extrair tópicos: {e}")
        return []
