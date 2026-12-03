"""Validação do upload de avatar.

Nada que o cliente declara é confiável: nem o `content_type` do multipart nem
o nome do arquivo. O tipo e a extensão saem dos primeiros bytes (assinatura
do formato), e o arquivo é lido com teto — sem isso um upload gigante ia
inteiro pra memória e dava pra derrubar o servidor.
"""
from __future__ import annotations

from typing import Optional

from fastapi import UploadFile

MAX_AVATAR_BYTES = 5 * 1024 * 1024  # mesmo limite do bucket (migration 0004)
_CHUNK = 64 * 1024


def sniff_image(head: bytes) -> Optional[tuple[str, str]]:
    """(mime, extensão) pela assinatura do arquivo; None se não for imagem aceita."""
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif", "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp", "webp"
    return None


class AvatarTooLarge(Exception):
    pass


async def read_limited(file: UploadFile, limit: int = MAX_AVATAR_BYTES) -> bytes:
    """Lê em pedaços e para assim que passar do limite."""
    buf = bytearray()
    while True:
        chunk = await file.read(_CHUNK)
        if not chunk:
            return bytes(buf)
        buf.extend(chunk)
        if len(buf) > limit:
            raise AvatarTooLarge
