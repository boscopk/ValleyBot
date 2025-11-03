from typing import Optional, Dict, Any
from chat.pipeline import generate_response

def _fmt_ctx(ctx: Dict[str, Any]) -> str:
    return (
        f"[Contexto do jogo]\n"
        f"Jogador: {ctx.get('name')}\n"
        f"Local: {ctx.get('location')} | Estação: {ctx.get('season')} | Clima: {ctx.get('weather')}\n"
        f"Dia/Ano: {ctx.get('day')}/{ctx.get('year')}\n"
    )

async def answer(message: str, game_ctx: Optional[Dict[str, Any]] = None) -> str:
    if game_ctx:
        enriched = f"{_fmt_ctx(game_ctx)}\nPergunta: {message}"
    else:
        enriched = message
    return await generate_response(enriched)
