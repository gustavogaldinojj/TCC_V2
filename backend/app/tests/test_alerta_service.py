from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.bots.base_bot import AnaliseBotResultado
from app.models.models import RiskLevel
from app.services import alerta_service


def _resultado(nivel="alto"):
    return AnaliseBotResultado(
        sucesso=True, resumo="Chuva forte prevista", periodo_analisado="",
        fonte_dados="open_meteo_clima", nivel_risco=nivel,
    )


@pytest.fixture
def db():
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id="u1", email="resp@ex.com", ativo=True)
    return db


@pytest.fixture
def enviar(monkeypatch):
    mock = AsyncMock(return_value=True)
    monkeypatch.setattr(alerta_service, "enviar_email", mock)
    return mock


def _com_ultimo_alerta(monkeypatch, nivel):
    ultimo = None if nivel is None else SimpleNamespace(nivel_risco=nivel, enviado_em=datetime.now(timezone.utc))
    monkeypatch.setattr(alerta_service, "_ultimo_alerta_recente", lambda *a: ultimo)


async def test_envia_quando_nao_ha_alerta_recente(db, enviar, monkeypatch):
    _com_ultimo_alerta(monkeypatch, None)
    enviados = await alerta_service._notificar_usuarios(
        db, ["u1"], "RS", "clima", _resultado(), RiskLevel.ALTO,
    )
    assert enviados == 1
    enviar.assert_awaited_once()
    registrado = db.add.call_args.args[0]
    assert registrado.categoria_ambiental == "clima"
    assert registrado.resumo == "Chuva forte prevista"


async def test_cooldown_bloqueia_mesmo_nivel(db, enviar, monkeypatch):
    _com_ultimo_alerta(monkeypatch, RiskLevel.ALTO)
    enviados = await alerta_service._notificar_usuarios(
        db, ["u1"], "RS", "clima", _resultado(), RiskLevel.ALTO,
    )
    assert enviados == 0
    enviar.assert_not_awaited()


async def test_escalonamento_ignora_cooldown(db, enviar, monkeypatch):
    _com_ultimo_alerta(monkeypatch, RiskLevel.ALTO)
    enviados = await alerta_service._notificar_usuarios(
        db, ["u1"], "RS", "clima", _resultado("critico"), RiskLevel.CRITICO,
    )
    assert enviados == 1


async def test_falha_no_envio_nao_registra_alerta(db, monkeypatch):
    _com_ultimo_alerta(monkeypatch, None)
    monkeypatch.setattr(alerta_service, "enviar_email", AsyncMock(return_value=False))
    enviados = await alerta_service._notificar_usuarios(
        db, ["u1"], "RS", "clima", _resultado(), RiskLevel.ALTO,
    )
    assert enviados == 0
    db.add.assert_not_called()


async def test_usuario_duplicado_recebe_um_email(db, enviar, monkeypatch):
    _com_ultimo_alerta(monkeypatch, None)
    await alerta_service._notificar_usuarios(
        db, ["u1", "u1"], "RS", "clima", _resultado(), RiskLevel.ALTO,
    )
    enviar.assert_awaited_once()


def test_responsabilidade_todas_inclui_clima():
    db = MagicMock()
    db.query.return_value.join.return_value.filter.return_value.all.return_value = [
        SimpleNamespace(estado="RS", categoria_ambiental=None, usuario_id="u1"),
    ]
    interessados = alerta_service._interessados_por_estado_categoria(db)
    assert ("RS", "clima") in interessados


def _db_destinatarios(responsaveis, dono_ativo=True, admins=()):
    db = MagicMock()
    db.get.return_value = SimpleNamespace(id="dono", ativo=dono_ativo)
    db.query.return_value.join.return_value.filter.return_value.all.return_value = responsaveis
    db.query.return_value.filter.return_value.all.return_value = list(admins)
    return db


def test_destinatarios_do_sensor_sao_dono_e_responsaveis_sem_repetir():
    responsaveis = [
        SimpleNamespace(usuario_id="resp", categoria_ambiental="hidrologia"),
        SimpleNamespace(usuario_id="dono", categoria_ambiental=None),  # dono também é responsável
        SimpleNamespace(usuario_id="fogo", categoria_ambiental="queimada"),  # outra categoria: fora
    ]
    ids = alerta_service._destinatarios_sensor(_db_destinatarios(responsaveis), "SP", "dono")
    assert ids == ["dono", "resp"]


def test_sensor_sem_dono_nem_responsavel_vai_para_admins():
    db = _db_destinatarios([], admins=[SimpleNamespace(id="admin")])
    assert alerta_service._destinatarios_sensor(db, "SP", None) == ["admin"]


async def test_cooldown_do_sensor_e_por_sensor(db, enviar, monkeypatch):
    chamadas = []

    def ultimo(db_, usuario_id, estado, categoria, sensor_id=None):
        chamadas.append(sensor_id)
        return None

    monkeypatch.setattr(alerta_service, "_ultimo_alerta_recente", ultimo)
    await alerta_service._notificar_usuarios(
        db, ["u1"], "SP", "sensor_nivel_agua", _resultado(), RiskLevel.ALTO, sensor_id=42,
    )
    assert chamadas == [42]
    assert db.add.call_args.args[0].sensor_id == 42
