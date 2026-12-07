"""Cliente Supabase + acesso a dados de usuário (perfil, chats, mensagens, stats).

Autenticação (signup/login/OAuth) é responsabilidade do Supabase Auth no front —
aqui a gente só lê/escreve dados de aplicação, com a `id` do usuário já verificada.

O cliente é preguiçoso: `import` deste módulo não falha se faltar env (bom p/ testes/CLI).

Toda função aqui é `async def`, mas o client `supabase-py` em si é **síncrono**
(cada `.execute()` é uma chamada de rede bloqueante). Sem isso, um `await` nessas
funções não cede o controle pra ninguém — ele trava o event loop inteiro durante
a chamada de rede, igual travava o `embed()` antes de ir pra thread (ver
`backend/rag/retrieval.py`). Por isso cada função roda seu bloco de chamadas via
`asyncio.to_thread`, deixando o processo livre pra atender outras requisições
enquanto espera a rede.
"""
from __future__ import annotations

import asyncio
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import UploadFile

from backend.config import settings


_local = threading.local()


def get_supabase():
    """Cliente Supabase, um POR THREAD. Levanta erro só quando de fato usado sem config.

    Por que por thread: toda função daqui roda em `asyncio.to_thread`, e o client
    do supabase-py (httpx por baixo) não é thread-safe. Com um cliente único,
    duas requisições usando o banco ao mesmo tempo dividiam a mesma conexão e
    davam erro de soquete (`WinError 10035`, `ReadError`) ou travavam — achado
    testando dois envios simultâneos. As threads do executor são reaproveitadas,
    então na prática são poucos clientes (um por thread do pool).

    Usa a service_role key: o backend já validou o JWT do usuário e escopa toda
    escrita/leitura pelo `id` extraído dele (nunca por um id vindo do body) — a
    autorização é feita aqui em código, não pela RLS. Com a chave anon, as
    policies de `auth.uid() = id` nunca passam (o client não está autenticado
    como o usuário) e updates/inserts falham silenciosamente (0 linhas afetadas).
    """
    client = getattr(_local, "client", None)
    if client is not None:
        return client
    key = settings.SUPABASE_SERVICE_KEY or settings.SUPABASE_KEY
    if not settings.SUPABASE_URL or not key:
        raise RuntimeError(
            "SUPABASE_URL e SUPABASE_SERVICE_KEY (ou SUPABASE_KEY) não configurados no .env"
        )
    from supabase import create_client

    _local.client = create_client(settings.SUPABASE_URL, key)
    return _local.client


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --------------------------------------------------------------------------- #
# Perfil (public.profiles — 1:1 com auth.users)
# --------------------------------------------------------------------------- #
async def get_profile(user_id: str) -> Optional[dict]:
    def _do():
        res = get_supabase().table("profiles").select("*").eq("id", user_id).limit(1).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_profile: {e}")
        return None


async def ensure_profile(user_id: str, email: Optional[str] = None) -> Optional[dict]:
    """Cria o perfil se ainda não existir (normalmente um trigger no banco já faz isso)."""
    existing = await get_profile(user_id)
    if existing:
        return existing

    row = {
        "id": user_id,
        "email": email,
        "username": (email.split("@")[0] if email else f"fazendeiro_{user_id[:8]}"),
        "is_admin": False,
        "created_at": _now(),
        "updated_at": _now(),
    }

    def _do():
        res = get_supabase().table("profiles").insert(row).execute()
        return res.data[0] if res.data else row

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] ensure_profile: {e}")
        return None


async def update_profile(user_id: str, data: dict) -> Optional[dict]:
    payload = {k: v for k, v in data.items() if v is not None}
    payload["updated_at"] = _now()

    def _do():
        res = get_supabase().table("profiles").update(payload).eq("id", user_id).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] update_profile: {e}")
        return None


async def upload_user_avatar(user_id: str, content: bytes, mime: str, ext: str) -> Optional[str]:
    """Sobe o avatar já validado (backend/auth/avatar.py). Caminho = id do
    usuário autenticado + extensão derivada do conteúdo, nunca do nome do
    arquivo. Devolve a URL pública com `?v=` pra furar o cache do navegador
    quando a pessoa troca a foto."""
    path = f"{user_id}.{ext}"

    def _do():
        storage = get_supabase().storage.from_("avatars")
        storage.upload(path, content, {"upsert": "true", "content-type": mime})
        return storage.get_public_url(path)

    try:
        url = await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] upload_user_avatar: {e}")
        return None
    if not url:
        return None
    base = url.split("?", 1)[0]
    return f"{base}?v={int(datetime.now(timezone.utc).timestamp())}"


# --------------------------------------------------------------------------- #
# Chats e mensagens
# --------------------------------------------------------------------------- #
async def create_chat(user_id, title, season, day, last_message, mods=None):
    row: dict[str, Any] = {
        "user_id": user_id, "title": title, "season": season,
        "day": day, "last_message": last_message,
    }
    # Só manda a coluna com mod marcado (conversa de jogo base continua
    # funcionando mesmo antes da migration 0012).
    if mods:
        row["mods"] = list(mods)

    def _do():
        res = get_supabase().table("chat_history").insert(row).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] create_chat: {e}")
        return None


async def get_user_chats(user_id):
    def _do():
        res = (
            get_supabase().table("chat_history").select("*")
            .eq("user_id", user_id).order("updated_at", desc=True).execute()
        )
        return res.data

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_user_chats: {e}")
        return []


async def update_chat(chat_id, title=None, last_message=None, mods=None, touch=True):
    # touch=False: troca de mods não sobe a conversa pro topo do histórico
    payload: dict[str, Any] = {"updated_at": _now()} if touch else {}
    if title:
        payload["title"] = title
    if last_message:
        payload["last_message"] = last_message
    if mods is not None:
        payload["mods"] = list(mods)

    def _do():
        res = get_supabase().table("chat_history").update(payload).eq("id", chat_id).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] update_chat: {e}")
        return None


async def delete_chat(chat_id):
    def _do():
        get_supabase().table("messages").delete().eq("chat_id", chat_id).execute()
        get_supabase().table("chat_history").delete().eq("id", chat_id).execute()
        return True

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] delete_chat: {e}")
        return False


async def create_message(chat_id, user_id, role, content):
    def _do():
        res = get_supabase().table("messages").insert({
            "chat_id": chat_id, "user_id": user_id, "role": role, "content": content,
        }).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] create_message: {e}")
        return None


def _is_unique_violation(e: Exception) -> bool:
    return getattr(e, "code", None) == "23505" or "23505" in str(e)


async def get_chat_by_import_id(user_id: str, import_id: str) -> Optional[dict]:
    def _do():
        res = (
            get_supabase().table("chat_history").select("*")
            .eq("user_id", user_id).eq("import_id", import_id).limit(1).execute()
        )
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_chat_by_import_id: {e}")
        return None


async def create_imported_chat(
    user_id: str, import_id: str, title: str, last_message: str
) -> tuple[str, Optional[dict]]:
    """Cria o chat da conversa importada. Devolve ("created", chat),
    ("exists", chat) se outra requisição com o mesmo import_id chegou antes
    (índice único no banco, migration 0007) ou ("error", None)."""

    def _do():
        res = get_supabase().table("chat_history").insert({
            "user_id": user_id, "title": title, "season": "spring", "day": 1,
            "last_message": last_message, "import_id": import_id,
        }).execute()
        return res.data[0] if res.data else None

    try:
        row = await asyncio.to_thread(_do)
        return ("created", row) if row else ("error", None)
    except Exception as e:  # noqa: BLE001
        if _is_unique_violation(e):
            existing = await get_chat_by_import_id(user_id, import_id)
            return ("exists", existing) if existing else ("error", None)
        print(f"[supabase] create_imported_chat: {e}")
        return ("error", None)


def _message_rows(chat_id: str, user_id: str, turns: list[dict]) -> list[dict]:
    """Linhas pro INSERT, com timestamp explícito (1 ms entre cada): num INSERT
    só, o default now() daria o mesmo horário pra todas e a ordem da conversa
    (que é por timestamp) ficaria indefinida."""
    base = datetime.now(timezone.utc)
    rows = []
    for i, t in enumerate(turns):
        row = {
            "chat_id": chat_id, "user_id": user_id, "role": t["role"], "content": t["content"],
            "timestamp": (base + timedelta(milliseconds=i)).isoformat(),
        }
        if t.get("client_id"):
            row["client_id"] = t["client_id"]
        rows.append(row)
    return rows


async def insert_messages(chat_id: str, user_id: str, turns: list[dict]) -> str:
    """Insere todas as mensagens num único INSERT (atômico: ou entram todas ou
    nenhuma). Devolve "ok", "duplicate" (client_id já usado — migration 0009)
    ou "error"."""
    rows = _message_rows(chat_id, user_id, turns)

    def _do():
        res = get_supabase().table("messages").insert(rows).execute()
        return len(res.data or []) == len(rows)

    try:
        return "ok" if await asyncio.to_thread(_do) else "error"
    except Exception as e:  # noqa: BLE001
        if _is_unique_violation(e):
            return "duplicate"
        print(f"[supabase] insert_messages: {e}")
        return "error"


async def create_messages_bulk(chat_id: str, user_id: str, turns: list[dict]) -> bool:
    return await insert_messages(chat_id, user_id, turns) == "ok"


async def get_exchange_by_client_id(user_id: str, client_id: str) -> Optional[dict]:
    """Troca (pergunta + resposta) já salva com esse client_id, ou None.
    Devolve {"chat_id", "response"}. A resposta é a mensagem do bot logo depois
    da pergunta (as duas entram juntas, 1 ms de diferença)."""

    def _do():
        db = get_supabase()
        q = (
            db.table("messages").select("chat_id,timestamp")
            .eq("user_id", user_id).eq("client_id", client_id).limit(1).execute()
        )
        if not q.data:
            return None
        asked = q.data[0]
        a = (
            db.table("messages").select("content")
            .eq("chat_id", asked["chat_id"]).eq("role", "assistant")
            .gt("timestamp", asked["timestamp"])
            .order("timestamp", desc=False).limit(1).execute()
        )
        if not a.data:
            return None
        return {"chat_id": asked["chat_id"], "response": a.data[0]["content"]}

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_exchange_by_client_id: {e}")
        return None


async def delete_exchange_by_client_id(user_id: str, client_id: str) -> Optional[str]:
    """Apaga a troca (pergunta com esse client_id + a resposta logo depois) —
    usado quando o "Parar" chega depois de a resposta já ter sido salva. Se a
    conversa ficar vazia, apaga ela também. Devolve o chat_id afetado (ou None
    se não havia nada salvo)."""

    def _do():
        db = get_supabase()
        q = (
            db.table("messages").select("id,chat_id,timestamp")
            .eq("user_id", user_id).eq("client_id", client_id).limit(1).execute()
        )
        if not q.data:
            return None
        asked = q.data[0]
        chat_id = asked["chat_id"]
        a = (
            db.table("messages").select("id")
            .eq("chat_id", chat_id).eq("role", "assistant")
            .gt("timestamp", asked["timestamp"])
            .order("timestamp", desc=False).limit(1).execute()
        )
        ids = [asked["id"]] + [r["id"] for r in (a.data or [])]
        db.table("messages").delete().in_("id", ids).eq("user_id", user_id).execute()
        rest = (
            db.table("messages").select("content,role")
            .eq("chat_id", chat_id).order("timestamp", desc=True).execute()
        ).data or []
        if not rest:
            db.table("chat_history").delete().eq("id", chat_id).eq("user_id", user_id).execute()
        else:
            last_q = next((r["content"] for r in rest if r["role"] == "user"), rest[0]["content"])
            db.table("chat_history").update(
                {"last_message": last_q, "updated_at": _now()}
            ).eq("id", chat_id).eq("user_id", user_id).execute()
        return chat_id

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] delete_exchange_by_client_id: {e}")
        raise


async def replace_chat_tail(
    user_id: str, chat_id: str, from_id: str, client_id: str, question: str, answer: str
) -> str:
    """Edição de pergunta: apaga `from_id` e tudo depois dela na conversa e grava
    a pergunta nova + resposta, numa transação só (função da migration 0010).
    Devolve "ok", "not_found" (conversa/pergunta não é da pessoa ou não existe
    mais), "duplicate" (client_id já usado — nada foi alterado) ou "error"."""

    def _do():
        res = get_supabase().rpc(
            "replace_chat_tail",
            {
                "p_user_id": user_id, "p_chat_id": chat_id, "p_from_id": from_id,
                "p_client_id": client_id, "p_question": question, "p_answer": answer,
            },
        ).execute()
        return res.data

    try:
        out = await asyncio.to_thread(_do)
        return out if out in ("ok", "not_found") else "error"
    except Exception as e:  # noqa: BLE001
        if _is_unique_violation(e):
            return "duplicate"
        print(f"[supabase] replace_chat_tail: {e}")
        return "error"


async def get_chat_messages(chat_id):
    def _do():
        res = (
            get_supabase().table("messages").select("*")
            .eq("chat_id", chat_id).order("timestamp", desc=False).execute()
        )
        return res.data

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_chat_messages: {e}")
        return []


# --------------------------------------------------------------------------- #
# Logs, estatísticas, feedback, doações
# --------------------------------------------------------------------------- #
async def create_user_log(user_id, action, details=None):
    def _do():
        res = get_supabase().table("user_logs").insert({
            "user_id": user_id, "action": action, "details": details,
        }).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] create_user_log: {e}")
        return None


async def update_user_stats(user_id, increment_messages=0, increment_sessions=0, topic=None):
    def _do():
        sb = get_supabase()
        res = sb.table("user_stats").select("*").eq("user_id", user_id).execute()
        if res.data:
            stats = res.data[0]
            favorite = stats.get("favorite_topics") or {}
            if topic:
                favorite[topic] = favorite.get(topic, 0) + 1
            payload = {
                "total_messages": (stats.get("total_messages", 0) or 0) + increment_messages,
                "total_sessions": (stats.get("total_sessions", 0) or 0) + increment_sessions,
                "favorite_topics": favorite,
                "last_active": _now(),
            }
            out = sb.table("user_stats").update(payload).eq("user_id", user_id).execute()
        else:
            out = sb.table("user_stats").insert({
                "user_id": user_id,
                "total_messages": increment_messages,
                "total_sessions": increment_sessions,
                "favorite_topics": {topic: 1} if topic else {},
                "last_active": _now(),
            }).execute()
        return out.data[0] if out.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] update_user_stats: {e}")
        return None


async def create_user_feedback(user_id: Optional[str], type: str, title: str, content: str):
    def _do():
        res = get_supabase().table("feedback").insert({
            "user_id": user_id, "type": type, "title": title,
            "content": content, "status": "pending",
        }).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] create_user_feedback: {e}")
        return None


async def create_donation(donation_id: str, user_id: Optional[str], amount: float):
    """Cria a doação como 'pending', antes de chamar o Mercado Pago.

    O id é gerado pelo backend pra virar external_reference/idempotência no MP.
    """
    def _do():
        res = get_supabase().table("donations").insert({
            "id": donation_id, "user_id": user_id, "amount": amount,
            "currency": "BRL", "status": "pending", "payment_method": "pix",
        }).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] create_donation: {e}")
        return None


async def get_donation(donation_id: str):
    def _do():
        res = (
            get_supabase().table("donations").select("*")
            .eq("id", donation_id).limit(1).execute()
        )
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_donation: {e}")
        return None


async def update_donation(donation_id: str, fields: dict[str, Any]):
    def _do():
        payload = {**fields, "updated_at": datetime.now(timezone.utc).isoformat()}
        res = get_supabase().table("donations").update(payload).eq("id", donation_id).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] update_donation: {e}")
        return None


# --------------------------------------------------------------------------- #
# Admin
# --------------------------------------------------------------------------- #
async def get_all_users(skip: int = 0, limit: int = 100):
    def _do():
        res = (
            get_supabase().table("profiles").select("*")
            .range(skip, skip + max(limit - 1, 0)).execute()
        )
        return res.data

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_all_users: {e}")
        return []


async def get_all_donations(skip: int = 0, limit: int = 100):
    def _do():
        res = (
            get_supabase().table("donations").select("*")
            .range(skip, skip + max(limit - 1, 0)).execute()
        )
        return res.data

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_all_donations: {e}")
        return []


async def get_all_feedback(status: Optional[str] = None, skip: int = 0, limit: int = 100):
    def _do():
        q = get_supabase().table("feedback").select("*")
        if status:
            q = q.eq("status", status)
        return q.range(skip, skip + max(limit - 1, 0)).execute().data

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_all_feedback: {e}")
        return []


async def update_feedback_status(feedback_id: str, status: str):
    def _do():
        res = get_supabase().table("feedback").update({"status": status}).eq("id", feedback_id).execute()
        return res.data[0] if res.data else None

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] update_feedback_status: {e}")
        return None


async def get_system_stats():
    def _do():
        sb = get_supabase()

        def _count(table: str) -> int:
            r = sb.table(table).select("id", count="exact").limit(1).execute()
            return r.count or 0

        return {
            "total_users": _count("profiles"),
            "total_chats": _count("chat_history"),
            "total_messages": _count("messages"),
        }

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] get_system_stats: {e}")
        return {}


# --------------------------------------------------------------------------- #
# Métricas do admin (leitura em lote)
# --------------------------------------------------------------------------- #
_PAGE = 1000  # teto padrão de linhas por requisição do PostgREST


async def fetch_rows(
    table: str,
    columns: str,
    *,
    since: Optional[str] = None,
    ts_column: str = "created_at",
    max_rows: int = 50_000,
) -> list[dict[str, Any]]:
    """Busca linhas (opcionalmente a partir de `since`), paginando de 1000 em 1000."""
    def _do():
        rows: list[dict[str, Any]] = []
        offset = 0
        while offset < max_rows:
            q = get_supabase().table(table).select(columns)
            if since:
                q = q.gte(ts_column, since)
            res = q.order(ts_column, desc=True).range(offset, offset + _PAGE - 1).execute()
            batch = res.data or []
            rows.extend(batch)
            if len(batch) < _PAGE:
                break
            offset += _PAGE
        return rows

    try:
        return await asyncio.to_thread(_do)
    except Exception as e:  # noqa: BLE001
        print(f"[supabase] fetch_rows({table}): {e}")
        return []
