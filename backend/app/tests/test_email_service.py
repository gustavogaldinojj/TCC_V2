import smtplib

import httpx
import pytest
import respx

from app.services import email_service
from app.services.email_service import enviar_email, montar_email_alerta, provedor_ativo


@pytest.fixture
def config_email(monkeypatch):
    def _config(provedor="auto", smtp_host=None, resend_key=None):
        monkeypatch.setattr(email_service.settings, "EMAIL_PROVEDOR", provedor)
        monkeypatch.setattr(email_service.settings, "SMTP_HOST", smtp_host)
        monkeypatch.setattr(email_service.settings, "RESEND_API_KEY", resend_key)
    return _config


def test_auto_prefere_smtp_quando_configurado(config_email):
    config_email(smtp_host="smtp.gmail.com", resend_key="re_123")
    assert provedor_ativo() == "smtp"


def test_auto_usa_resend_sem_smtp(config_email):
    config_email(resend_key="re_123")
    assert provedor_ativo() == "resend"


def test_provedor_forcado_sem_credencial_fica_desconfigurado(config_email):
    config_email(provedor="smtp", resend_key="re_123")
    assert provedor_ativo() is None


async def test_sem_provedor_retorna_false(config_email):
    config_email()
    assert await enviar_email("a@b.com", "assunto", "corpo") is False


@respx.mock
async def test_resend_envia_html(config_email):
    config_email(resend_key="re_123")
    rota = respx.post(email_service.RESEND_API_URL).mock(return_value=httpx.Response(200, json={"id": "x"}))

    assert await enviar_email("a@b.com", "assunto", "texto", "<p>html</p>") is True
    payload = rota.calls.last.request.read().decode()
    assert '"html"' in payload and "<p>html</p>" in payload


@respx.mock
async def test_falha_http_nao_lanca(config_email):
    config_email(resend_key="re_123")
    respx.post(email_service.RESEND_API_URL).mock(return_value=httpx.Response(403))
    assert await enviar_email("a@b.com", "assunto", "texto") is False


async def test_falha_smtp_nao_lanca(config_email, monkeypatch):
    config_email(smtp_host="smtp.invalido")

    def _falha(*args, **kwargs):
        raise smtplib.SMTPAuthenticationError(535, b"auth failed")

    monkeypatch.setattr(email_service, "_enviar_smtp_bloqueante", _falha)
    assert await enviar_email("a@b.com", "assunto", "texto") is False


def test_template_escapa_html_e_inclui_nivel():
    assunto, texto, html = montar_email_alerta(
        estado="RS", categoria="clima", nivel_risco="critico", resumo="Chuva <forte> prevista",
    )
    assert "CRITICO" in assunto and "RS" in assunto
    assert "Chuva <forte> prevista" in texto
    assert "&lt;forte&gt;" in html
    assert "não substitui alertas oficiais" in html


def test_email_do_sensor_diz_que_agua_passou_do_limite():
    from datetime import datetime, timezone
    from app.services.email_service import montar_email_sensor

    assunto, texto, html_ = montar_email_sensor(
        nome_sensor="Caixa d'agua", nivel_cm=12.0, limiar_cm=8.0, distancia_cm=3.0,
        tendencia="subindo", data_leitura=datetime(2026, 11, 12, 18, 30, tzinfo=timezone.utc), estado="SP",
    )
    assert "nível da água muito alto" in assunto
    assert "chegando a níveis muito altos: 12.0 cm" in texto
    assert "limite de alerta configurado de 8.0 cm" in texto
    assert "12/11/2026 às 15:30" in texto  # horário de Brasília
    assert "Caixa d&#x27;agua" in html_  # escapado no HTML
