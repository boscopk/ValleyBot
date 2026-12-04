"""Rotas de doação via Pix (Mercado Pago).

Fluxo:
1. `POST /donations/pix` — cria a doação como 'pending', gera uma order Pix no
   MP (API de Orders) e devolve QR code + copia-e-cola. Visitante e logado podem doar.
2. O front consulta `GET /donations/{id}` a cada poucos segundos até o status
   sair de 'pending'.
3. `POST /donations/webhook` — o MP avisa que a order mudou (evento "order").

Em (2) e (3) o status só muda depois de consultar a order na API do MP com o
nosso token. O corpo do webhook e o front nunca decidem se uma doação foi paga.
"""
from __future__ import annotations

import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status

from backend.errors import db_error

from backend.auth.security import get_current_active_user_optional
from backend.config import settings
from backend.db.supabase import create_donation, get_donation, update_donation
from backend.models import DonationPixRequest, DonationPixResponse, DonationStatusResponse
from backend.payments import mercadopago as mp
from backend.rate_limit import enforce_donation_limit, enforce_donation_status_limit

router = APIRouter(prefix="/donations", tags=["donations"])


def _parse_uuid(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doação não encontrada")


async def _sync_from_order(donation: dict[str, Any], order: dict[str, Any]) -> dict[str, Any]:
    """Aplica na doação o status de uma order lida da API do MP.

    Confere que a order é mesmo desta doação (id e external_reference) e que o
    valor pago bate antes de aceitar 'completed'.
    """
    if str(order.get("id")) != str(donation.get("mp_order_id")):
        print(f"[donations] order {order.get('id')} não bate com a doação {donation['id']}")
        return donation
    if order.get("external_reference") != donation["id"]:
        print(f"[donations] external_reference diferente na doação {donation['id']}")
        return donation

    new_status = mp.map_status(order.get("status"))
    if new_status == "completed":
        paid = mp.paid_amount(order)
        if round(paid, 2) != round(float(donation["amount"]), 2):
            print(f"[donations] valor pago {paid} != valor da doação {donation['id']}")
            return donation

    if new_status == donation.get("status"):
        return donation

    updated = await update_donation(
        donation["id"],
        {
            "status": new_status,
            "payment_data": {
                "mp_status": order.get("status"),
                "mp_status_detail": order.get("status_detail"),
                "last_updated": order.get("last_updated_date"),
            },
        },
    )
    print(f"[donations] {donation['id']}: {donation.get('status')} -> {new_status}")
    return updated or {**donation, "status": new_status}


@router.post(
    "/pix",
    response_model=DonationPixResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Gera uma cobrança Pix de doação",
    description=(
        "Visitante precisa mandar `email` (o Mercado Pago exige no Pix); logado usa o "
        "e-mail da conta. Devolve o Pix copia-e-cola e o QR code. Rate limit por IP."
    ),
    responses={
        429: {"description": "Muitas cobranças geradas pelo mesmo IP"},
        503: {"description": "Doações não configuradas no servidor"},
    },
)
async def create_pix_donation(
    request: Request,
    payload: DonationPixRequest,
    current_user: Optional[dict] = Depends(get_current_active_user_optional),
):
    if not mp.is_configured():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Doações indisponíveis no momento")

    amount = round(payload.amount, 2)
    if not (settings.DONATION_MIN_AMOUNT <= amount <= settings.DONATION_MAX_AMOUNT):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            f"O valor precisa estar entre R$ {settings.DONATION_MIN_AMOUNT:.2f} "
            f"e R$ {settings.DONATION_MAX_AMOUNT:.2f}",
        )

    email = (current_user or {}).get("email") or payload.email
    if not email:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Informe um e-mail pra gerar o Pix")

    enforce_donation_limit(request)

    donation_id = str(uuid.uuid4())
    user_id = current_user["id"] if current_user else None
    if not await create_donation(donation_id, user_id, amount):
        raise db_error("registrar a doação")

    try:
        order = await mp.create_pix_order(
            amount=amount,
            payer_email=str(email),
            donation_id=donation_id,
            expires_in_minutes=settings.DONATION_PIX_EXPIRATION_MINUTES,
        )
        pix = mp.pix_data(order)
        # A resposta da criação pode vir sem a imagem do QR; a consulta traz.
        if pix["qr_code"] and not pix["qr_code_base64"]:
            fresh = mp.pix_data(await mp.get_order(order["id"]))
            pix = {k: pix[k] or fresh[k] for k in pix}
    except Exception as e:  # noqa: BLE001
        print(f"[donations] erro ao criar Pix: {e}")
        await update_donation(donation_id, {"status": "failed"})
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "O Mercado Pago não respondeu e o Pix não foi gerado. Tente de novo em alguns segundos.")

    if not pix["qr_code"]:
        await update_donation(donation_id, {"status": "failed"})
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "O Mercado Pago não respondeu e o Pix não foi gerado. Tente de novo em alguns segundos.")

    await update_donation(
        donation_id,
        {
            "mp_order_id": str(order["id"]),
            "expires_at": pix["expires_at"],
            "payment_data": {"mp_status": order.get("status"), "mp_status_detail": order.get("status_detail")},
        },
    )
    return {"donation_id": donation_id, "status": "pending", "amount": amount, **pix}


@router.get(
    "/{donation_id}",
    response_model=DonationStatusResponse,
    summary="Status de uma doação",
    description="O front consulta até sair de 'pending'. O id é um UUID aleatório.",
    responses={404: {"description": "Doação não encontrada"}},
)
async def donation_status(donation_id: str, request: Request):
    enforce_donation_status_limit(request)
    donation = await get_donation(_parse_uuid(donation_id))
    if not donation:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Doação não encontrada")

    # Sem depender do webhook (ex.: dev local sem URL pública): enquanto estiver
    # pendente, confere direto no MP.
    if donation.get("status") == "pending" and donation.get("mp_order_id") and mp.is_configured():
        try:
            order = await mp.get_order(donation["mp_order_id"])
            donation = await _sync_from_order(donation, order)
        except Exception as e:  # noqa: BLE001
            print(f"[donations] consulta ao MP falhou: {e}")

    return {
        "donation_id": donation["id"],
        "status": donation["status"],
        "amount": float(donation["amount"]),
    }


@router.post(
    "/webhook",
    summary="Webhook do Mercado Pago",
    description=(
        "Chamado pelo Mercado Pago. Valida `x-signature` quando "
        "`MERCADOPAGO_WEBHOOK_SECRET` está configurado e sempre reconsulta a "
        "order na API do MP antes de mudar o status. Configurar no painel do MP "
        "com o evento \"Order\"."
    ),
    include_in_schema=True,
)
async def mercadopago_webhook(
    request: Request,
    x_signature: Optional[str] = Header(None),
    x_request_id: Optional[str] = Header(None),
):
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        body = {}

    params = request.query_params
    topic = params.get("type") or params.get("topic") or body.get("type") or body.get("topic")
    data_id = params.get("data.id") or params.get("id") or (body.get("data") or {}).get("id")
    data_id = str(data_id) if data_id is not None else None

    secret = settings.MERCADOPAGO_WEBHOOK_SECRET
    if secret:
        ok = mp.verify_webhook_signature(
            x_signature=x_signature, x_request_id=x_request_id, data_id=data_id, secret=secret
        )
        if not ok:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Assinatura inválida")

    # Só order interessa; outros avisos recebem 200 pra o MP não reenviar.
    if topic != "order" or not data_id or not mp.is_configured():
        return {"ok": True}

    try:
        order = await mp.get_order(data_id)
    except Exception as e:  # noqa: BLE001
        print(f"[donations] webhook: consulta ao MP falhou: {e}")
        # 500 faz o MP tentar de novo mais tarde.
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Falha ao consultar a order")

    ref = order.get("external_reference")
    try:
        donation = await get_donation(_parse_uuid(ref)) if ref else None
    except HTTPException:
        donation = None
    if not donation:
        print(f"[donations] webhook: order {data_id} sem doação correspondente")
        return {"ok": True}

    await _sync_from_order(donation, order)
    return {"ok": True}
