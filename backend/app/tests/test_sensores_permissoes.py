from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.api.v1 import sensores
from app.models.models import SensorConfig
from app.schemas.schemas import SensorIn, SensorLeituraIn

DONO = SimpleNamespace(id="dono", is_admin=False)
OUTRO = SimpleNamespace(id="outro", is_admin=False)
ADMIN = SimpleNamespace(id="admin", is_admin=True)


def _sensor(**kw):
    dados = dict(
        id=1, usuario_id="dono", nome="Caixa", latitude=-23.4, longitude=-46.7,
        altura_instalacao_cm=15.0, limiar_alerta_cm=8.0, device_token="tok", usuario=None,
        atualizado_em=None, criado_em=None,
    )
    dados.update(kw)
    return SimpleNamespace(**dados)


def _db_com(sensor):
    db = MagicMock()
    db.get.return_value = sensor
    return db


def test_dono_acessa_o_proprio_sensor():
    s = _sensor()
    assert sensores._sensor_autorizado(_db_com(s), 1, DONO) is s


def test_outro_usuario_recebe_403():
    with pytest.raises(HTTPException) as exc:
        sensores._sensor_autorizado(_db_com(_sensor()), 1, OUTRO)
    assert exc.value.status_code == 403


def test_admin_acessa_sensor_de_qualquer_um():
    s = _sensor()
    assert sensores._sensor_autorizado(_db_com(s), 1, ADMIN) is s


def test_sensor_inexistente_404():
    with pytest.raises(HTTPException) as exc:
        sensores._sensor_autorizado(_db_com(None), 99, DONO)
    assert exc.value.status_code == 404


def test_criar_sensor_associa_ao_usuario_logado_e_gera_token():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None
    payload = SensorIn(nome="Riacho", latitude=-23.4, longitude=-46.7, altura_instalacao_cm=50, limiar_alerta_cm=30)

    with patch.object(sensores, "resumo_sensor", side_effect=lambda s, u, privado: s):
        criado = sensores.criar_sensor(payload, db=db, usuario=DONO)

    assert criado.usuario_id == "dono"
    assert len(criado.device_token) == 48
    db.add.assert_called_once_with(criado)


def test_dispositivo_identificado_pelo_token():
    s = _sensor(device_token="abc")
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = s
    assert sensores.verificar_token_dispositivo(x_device_token="abc", db=db) is s
    db.query.return_value.filter_by.assert_called_with(device_token="abc")


def test_token_invalido_403():
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None
    with pytest.raises(HTTPException) as exc:
        sensores.verificar_token_dispositivo(x_device_token="xyz", db=db)
    assert exc.value.status_code == 403


def test_leitura_gravada_no_sensor_do_token():
    config = SensorConfig(id=7, altura_instalacao_cm=15.0, latitude=-23.4, longitude=-46.7, limiar_alerta_cm=None)
    db = MagicMock()
    db.query.return_value.filter_by.return_value.first.return_value = None
    leitura = sensores.receber_leitura_sensor(
        SensorLeituraIn(distancia_cm=5.0), background_tasks=MagicMock(), config=config, db=db,
    )
    assert leitura.sensor_id == 7
    assert leitura.nivel_agua_cm == 10.0
