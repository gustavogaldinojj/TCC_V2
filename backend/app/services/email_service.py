"""
Envio de e-mail de alerta via API HTTP de um provedor transacional (ex.
Resend) — reaproveita o `httpx` já usado em todas as integrações do
projeto, em vez de SMTP, seguindo o mesmo padrão de "API key no .env,
degrada graciosamente se não configurada" das demais integrações.
"""
from __future__ import annotations
import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


def email_configurado() -> bool:
    return bool(settings.RESEND_API_KEY)


async def enviar_email(destinatario: str, assunto: str, corpo_texto: str) -> bool:
    """Retorna True se enviado com sucesso. Nunca lança — um alerta que
    falha ao enviar não deve derrubar o job de avaliação de risco."""
    if not email_configurado():
        logger.warning(
            "RESEND_API_KEY não configurada — alerta para %s não foi enviado (apenas logado).",
            destinatario,
        )
        return False

    payload = {
        "from": settings.EMAIL_REMETENTE,
        "to": [destinatario],
        "subject": assunto,
        "text": corpo_texto,
    }
    headers = {"Authorization": f"Bearer {settings.RESEND_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(RESEND_API_URL, json=payload, headers=headers)
            resp.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        logger.warning("Falha ao enviar e-mail de alerta para %s: %s", destinatario, exc)
        return False
