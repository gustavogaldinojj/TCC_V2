"""
Envio de e-mail de alerta por dois provedores, escolhidos via .env:

 - SMTP (ex.: Gmail com senha de app) — usa `smtplib` da biblioteca
   padrão dentro de uma thread, sem dependência nova. Permite enviar para
   qualquer destinatário sem domínio próprio.
 - Resend (API HTTP) — reaproveita o `httpx` já usado nas integrações.
   No plano gratuito sem domínio verificado só entrega para o e-mail dono
   da conta.

Segue o mesmo padrão de "credencial no .env, degrada graciosamente se não
configurada" das demais integrações.
"""
from __future__ import annotations
import asyncio
import html
import logging
import smtplib
from email.message import EmailMessage
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from app.core.config import settings
from app.models.models import RiskLevel

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"
FUSO_BR = ZoneInfo("America/Sao_Paulo")

CORES_NIVEL = {
    RiskLevel.ATENCAO.value: "#ca8a04",
    RiskLevel.MODERADO.value: "#ea580c",
    RiskLevel.ALTO.value: "#dc2626",
    RiskLevel.CRITICO.value: "#7f1d1d",
}

NOMES_CATEGORIA = {
    "queimada": "Queimadas",
    "hidrologia": "Hidrologia (cheias)",
    "desmatamento": "Desmatamento",
    "clima": "Clima (chuva, vento, temperatura)",
    "sensor_nivel_agua": "Sensor de nível de água",
}


def provedor_ativo() -> str | None:
    """Provedor que será usado no próximo envio, ou None se nenhum estiver configurado."""
    provedor = settings.EMAIL_PROVEDOR.lower()
    if provedor == "smtp":
        return "smtp" if settings.SMTP_HOST else None
    if provedor == "resend":
        return "resend" if settings.RESEND_API_KEY else None
    if settings.SMTP_HOST:
        return "smtp"
    if settings.RESEND_API_KEY:
        return "resend"
    return None


def email_configurado() -> bool:
    return provedor_ativo() is not None


def _enviar_smtp_bloqueante(destinatario: str, assunto: str, corpo_texto: str, corpo_html: str | None):
    msg = EmailMessage()
    msg["From"] = settings.EMAIL_REMETENTE
    msg["To"] = destinatario
    msg["Subject"] = assunto
    msg.set_content(corpo_texto)
    if corpo_html:
        msg.add_alternative(corpo_html, subtype="html")

    # Porta 465 = SSL implícito; demais (ex.: 587) = conexão simples + STARTTLS.
    if settings.SMTP_PORT == 465:
        conexao = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20)
    else:
        conexao = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20)
    with conexao as smtp:
        if settings.SMTP_USE_TLS and settings.SMTP_PORT != 465:
            smtp.starttls()
        if settings.SMTP_USUARIO and settings.SMTP_SENHA:
            smtp.login(settings.SMTP_USUARIO, settings.SMTP_SENHA)
        smtp.send_message(msg)


async def _enviar_resend(destinatario: str, assunto: str, corpo_texto: str, corpo_html: str | None):
    payload = {
        "from": settings.EMAIL_REMETENTE,
        "to": [destinatario],
        "subject": assunto,
        "text": corpo_texto,
    }
    if corpo_html:
        payload["html"] = corpo_html
    headers = {"Authorization": f"Bearer {settings.RESEND_API_KEY}"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(RESEND_API_URL, json=payload, headers=headers)
        resp.raise_for_status()


async def enviar_email(
    destinatario: str, assunto: str, corpo_texto: str, corpo_html: str | None = None,
) -> bool:
    """Retorna True se enviado com sucesso. Nunca lança — um alerta que
    falha ao enviar não deve derrubar o job de avaliação de risco."""
    provedor = provedor_ativo()
    if provedor is None:
        logger.warning(
            "Nenhum provedor de e-mail configurado (SMTP_HOST / RESEND_API_KEY) — "
            "alerta para %s não foi enviado (apenas logado).",
            destinatario,
        )
        return False

    try:
        if provedor == "smtp":
            await asyncio.to_thread(_enviar_smtp_bloqueante, destinatario, assunto, corpo_texto, corpo_html)
        else:
            await _enviar_resend(destinatario, assunto, corpo_texto, corpo_html)
        return True
    except (httpx.HTTPError, smtplib.SMTPException, OSError) as exc:
        logger.warning("Falha ao enviar e-mail (%s) para %s: %s", provedor, destinatario, exc)
        return False


def montar_email_alerta(
    *,
    estado: str,
    categoria: str,
    nivel_risco: str,
    resumo: str,
    limitacoes: str = "",
    fonte_dados: str = "",
) -> tuple[str, str, str]:
    """Retorna (assunto, corpo_texto, corpo_html) de um alerta de risco."""
    nome_categoria = NOMES_CATEGORIA.get(categoria, categoria)
    link = f"{settings.FRONTEND_URL}/dashboard"
    aviso_oficial = (
        "Este alerta é gerado automaticamente a partir de dados públicos e regras "
        "experimentais do EcoSmart Monitor — não substitui alertas oficiais da "
        "Defesa Civil, INMET ou ANA."
    )

    assunto = f"[EcoSmart Monitor] Risco {nivel_risco.upper()} em {estado} — {nome_categoria}"

    corpo_texto = (
        f"Nível de risco: {nivel_risco.upper()}\n"
        f"Estado: {estado}\n"
        f"Categoria: {nome_categoria}\n\n"
        f"{resumo}\n\n"
        + (f"Fonte dos dados: {fonte_dados}\n" if fonte_dados else "")
        + (f"Limitações: {limitacoes}\n" if limitacoes else "")
        + f"\n{aviso_oficial}\n\n"
        f"Você está recebendo este e-mail porque é responsável por {estado} "
        f"no EcoSmart Monitor.\n"
        f"Veja mais em: {link}"
    )

    cor = CORES_NIVEL.get(nivel_risco, "#475569")
    e = html.escape
    corpo_html = f"""\
<div style="font-family:Arial,Helvetica,sans-serif;max-width:600px;margin:0 auto;color:#1e293b">
  <div style="background:#15803d;color:#ffffff;padding:16px 20px;border-radius:8px 8px 0 0">
    <strong style="font-size:18px">EcoSmart Monitor</strong>
  </div>
  <div style="border:1px solid #e2e8f0;border-top:none;padding:20px;border-radius:0 0 8px 8px">
    <p style="margin:0 0 12px">
      <span style="display:inline-block;background:{cor};color:#ffffff;padding:4px 10px;border-radius:4px;font-weight:bold">
        RISCO {e(nivel_risco.upper())}
      </span>
    </p>
    <p style="margin:0 0 4px"><strong>Estado:</strong> {e(estado)}</p>
    <p style="margin:0 0 16px"><strong>Categoria:</strong> {e(nome_categoria)}</p>
    <p style="margin:0 0 16px;line-height:1.5">{e(resumo)}</p>
    {f'<p style="margin:0 0 4px;font-size:13px;color:#475569"><strong>Fonte dos dados:</strong> {e(fonte_dados)}</p>' if fonte_dados else ''}
    {f'<p style="margin:0 0 16px;font-size:13px;color:#475569"><strong>Limitações:</strong> {e(limitacoes)}</p>' if limitacoes else ''}
    <p style="margin:0 0 20px">
      <a href="{e(link)}" style="background:#15803d;color:#ffffff;padding:10px 16px;border-radius:6px;text-decoration:none">
        Abrir o dashboard
      </a>
    </p>
    <p style="margin:0 0 8px;font-size:12px;color:#64748b">{e(aviso_oficial)}</p>
    <p style="margin:0;font-size:12px;color:#64748b">
      Você está recebendo este e-mail porque é responsável por {e(estado)} no EcoSmart Monitor.
    </p>
  </div>
</div>"""
    return assunto, corpo_texto, corpo_html


def montar_email_sensor(
    *,
    nome_sensor: str,
    nivel_cm: float,
    limiar_cm: float,
    distancia_cm: float,
    tendencia: str,
    data_leitura: datetime,
    estado: str,
) -> tuple[str, str, str]:
    """E-mail específico do sensor de nível de água: diz em linguagem direta
    que a água passou do nível configurado e quanto falta para chegar ao sensor."""
    acima_cm = nivel_cm - limiar_cm
    pct_limiar = (nivel_cm / limiar_cm) * 100 if limiar_cm else 0
    quando = data_leitura.astimezone(FUSO_BR).strftime("%d/%m/%Y às %H:%M")
    link = f"{settings.FRONTEND_URL}/sensor"
    aviso = (
        "Alerta automático do seu sensor EcoSmart (ESP32). O limite foi definido por você "
        "na aba Sensor e não substitui alertas oficiais da Defesa Civil."
    )

    assunto = f"[EcoSmart Monitor] ALERTA: nível da água muito alto em '{nome_sensor}'"
    frase = (
        f"O nível da água em '{nome_sensor}' está chegando a níveis muito altos: "
        f"{nivel_cm:.1f} cm, acima do limite de alerta configurado de {limiar_cm:.1f} cm "
        f"({acima_cm:.1f} cm acima, {pct_limiar:.0f}% do limite)."
    )
    linhas = [
        ("Nível atual da água", f"{nivel_cm:.1f} cm"),
        ("Limite de alerta configurado", f"{limiar_cm:.1f} cm"),
        ("Distância da água até o sensor", f"{distancia_cm:.1f} cm"),
        ("Tendência recente", tendencia),
        ("Leitura feita em", quando),
        ("Estado", estado),
    ]

    corpo_texto = (
        f"{frase}\n\n"
        + "\n".join(f"{rotulo}: {valor}" for rotulo, valor in linhas)
        + "\n\nVerifique o local o quanto antes.\n\n"
        f"{aviso}\nAcompanhe as leituras em: {link}"
    )

    e = html.escape
    linhas_html = "".join(
        f'<tr><td style="padding:4px 12px 4px 0;color:#64748b">{e(rotulo)}</td>'
        f'<td style="padding:4px 0;font-weight:bold">{e(valor)}</td></tr>'
        for rotulo, valor in linhas
    )
    corpo_html = f"""\
<div style="font-family:Arial,Helvetica,sans-serif;max-width:600px;margin:0 auto;color:#1e293b">
  <div style="background:#b91c1c;color:#ffffff;padding:16px 20px;border-radius:8px 8px 0 0">
    <strong style="font-size:18px">⚠ Nível da água muito alto</strong>
  </div>
  <div style="border:1px solid #e2e8f0;border-top:none;padding:20px;border-radius:0 0 8px 8px">
    <p style="margin:0 0 16px;line-height:1.5;font-size:15px">{e(frase)}</p>
    <table style="border-collapse:collapse;font-size:14px;margin:0 0 16px">{linhas_html}</table>
    <p style="margin:0 0 20px;font-weight:bold">Verifique o local o quanto antes.</p>
    <p style="margin:0 0 20px">
      <a href="{e(link)}" style="background:#15803d;color:#ffffff;padding:10px 16px;border-radius:6px;text-decoration:none">
        Ver leituras do sensor
      </a>
    </p>
    <p style="margin:0;font-size:12px;color:#64748b">{e(aviso)}</p>
  </div>
</div>"""
    return assunto, corpo_texto, corpo_html
