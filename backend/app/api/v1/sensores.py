"""
Sensores de nível de água (ESP32). Cada usuário logado cadastra e gerencia
os PRÓPRIOS sensores (admins veem todos); qualquer visitante vê só o resumo
público (mapa/dashboard). O dispositivo continua enviando leituras com o
header `X-Device-Token` — o token identifica de qual sensor é a leitura.
"""
import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.api.v1.auth import get_usuario_atual
from app.core.database import get_db
from app.models.models import LeituraNivelAgua, SensorConfig, DataSource, Usuario
from app.schemas.schemas import (
    SensorLeituraIn, SensorLeituraOut, SensorIn, SensorOut, SensorPublicoOut, AnaliseBotOut,
)
from app.bots.bot_sensor_nivel_agua import BotSensorNivelAgua
from app.services.alerta_service import alertar_sensor_nivel_agua
from app.services.sensor_service import resumo_sensor, ultimas_leituras
from app.utils.brazil_boundary import validate_point_in_brazil

router = APIRouter()

FONTE_CODIGO = "sensor_nivel_agua"


def _novo_token() -> str:
    return secrets.token_hex(24)


def _sensor_autorizado(db: Session, sensor_id: int, usuario: Usuario) -> SensorConfig:
    """Sensor existente cujo dono é `usuario` (ou `usuario` é admin)."""
    sensor = db.get(SensorConfig, sensor_id)
    if sensor is None:
        raise HTTPException(status_code=404, detail="Sensor não encontrado.")
    if sensor.usuario_id != usuario.id and not usuario.is_admin:
        raise HTTPException(status_code=403, detail="Este sensor pertence a outra conta.")
    return sensor


def _validar_local(payload: SensorIn) -> None:
    if not validate_point_in_brazil(payload.latitude, payload.longitude)["is_valid"]:
        raise HTTPException(status_code=400, detail="Localização fora do território brasileiro.")


def _resumos(db: Session, sensores: list[SensorConfig], privado: bool) -> list[dict]:
    ultimas = ultimas_leituras(db, [s.id for s in sensores])
    return [resumo_sensor(s, ultimas.get(s.id), privado=privado) for s in sensores]


def verificar_token_dispositivo(
    x_device_token: str = Header(...),
    db: Session = Depends(get_db),
) -> SensorConfig:
    sensor = db.query(SensorConfig).filter_by(device_token=x_device_token).first()
    if sensor is None:
        raise HTTPException(status_code=403, detail="Token do dispositivo inválido.")
    return sensor


# ---------------------- Público ----------------------

@router.get("/sensores", response_model=list[SensorPublicoOut])
def listar_sensores_publicos(db: Session = Depends(get_db)):
    """Resumo de todos os sensores (sem token nem dados do dono)."""
    return _resumos(db, db.query(SensorConfig).order_by(SensorConfig.nome).all(), privado=False)


# ---------------------- Dono / admin ----------------------

@router.get("/sensores/meus", response_model=list[SensorOut])
def listar_meus_sensores(
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Sensores do usuário logado — admin vê todos (com o nome do dono)."""
    query = db.query(SensorConfig)
    if not usuario.is_admin:
        query = query.filter(SensorConfig.usuario_id == usuario.id)
    return _resumos(db, query.order_by(SensorConfig.nome).all(), privado=True)


@router.post("/sensores", response_model=SensorOut, status_code=201)
def criar_sensor(
    payload: SensorIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    _validar_local(payload)
    sensor = SensorConfig(**payload.model_dump(), usuario_id=usuario.id, device_token=_novo_token())
    db.add(sensor)

    fonte = db.query(DataSource).filter_by(codigo=FONTE_CODIGO).first()
    if fonte:
        fonte.status = "configurada"

    db.commit()
    db.refresh(sensor)
    return resumo_sensor(sensor, None, privado=True)


@router.put("/sensores/{sensor_id}", response_model=SensorOut)
def atualizar_sensor(
    sensor_id: int,
    payload: SensorIn,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    sensor = _sensor_autorizado(db, sensor_id, usuario)
    _validar_local(payload)
    for campo, valor in payload.model_dump().items():
        setattr(sensor, campo, valor)
    db.commit()
    db.refresh(sensor)
    return _resumos(db, [sensor], privado=True)[0]


@router.delete("/sensores/{sensor_id}", status_code=204)
def excluir_sensor(
    sensor_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Remove o sensor e todas as leituras dele."""
    sensor = _sensor_autorizado(db, sensor_id, usuario)
    db.query(LeituraNivelAgua).filter_by(sensor_id=sensor.id).delete()
    db.delete(sensor)
    db.commit()
    return Response(status_code=204)


@router.post("/sensores/{sensor_id}/novo-token", response_model=SensorOut)
def gerar_novo_token(
    sensor_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    """Troca o token do dispositivo (ex.: se o antigo vazou). O ESP32 com o
    token antigo passa a receber 403 até ser regravado com o novo."""
    sensor = _sensor_autorizado(db, sensor_id, usuario)
    sensor.device_token = _novo_token()
    db.commit()
    db.refresh(sensor)
    return _resumos(db, [sensor], privado=True)[0]


@router.get("/sensores/{sensor_id}/leituras", response_model=list[SensorLeituraOut])
def listar_leituras_sensor(
    sensor_id: int,
    data_inicio: Optional[datetime] = None,
    data_fim: Optional[datetime] = None,
    limit: int = Query(500, le=5000),
    offset: int = 0,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    _sensor_autorizado(db, sensor_id, usuario)
    query = db.query(LeituraNivelAgua).filter(LeituraNivelAgua.sensor_id == sensor_id)
    if data_inicio:
        query = query.filter(LeituraNivelAgua.data_leitura >= data_inicio)
    if data_fim:
        query = query.filter(LeituraNivelAgua.data_leitura <= data_fim)

    return (
        query.order_by(LeituraNivelAgua.data_leitura.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/sensores/{sensor_id}/estatisticas", response_model=AnaliseBotOut)
def estatisticas_sensor(
    sensor_id: int,
    janela_dias: int = 30,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(get_usuario_atual),
):
    _sensor_autorizado(db, sensor_id, usuario)
    return BotSensorNivelAgua().analisar(db, sensor_id=sensor_id, janela_dias=janela_dias)


# ---------------------- Dispositivo (ESP32) ----------------------

@router.post("/sensores/nivel-agua", response_model=SensorLeituraOut)
def receber_leitura_sensor(
    payload: SensorLeituraIn,
    background_tasks: BackgroundTasks,
    config: SensorConfig = Depends(verificar_token_dispositivo),
    db: Session = Depends(get_db),
):
    nivel_agua_cm = max(0.0, config.altura_instalacao_cm - payload.distancia_cm)

    leitura = LeituraNivelAgua(
        sensor_id=config.id,
        distancia_cm=payload.distancia_cm,
        nivel_agua_cm=nivel_agua_cm,
        data_leitura=datetime.now(timezone.utc),
        fonte_codigo=FONTE_CODIGO,
        geo_validation_method=validate_point_in_brazil(config.latitude, config.longitude)["method"],
        dados_brutos=payload.model_dump(),
    )
    db.add(leitura)

    fonte = db.query(DataSource).filter_by(codigo=FONTE_CODIGO).first()
    if fonte:
        fonte.status = "configurada"
        fonte.ultima_coleta_sucesso = leitura.data_leitura
        fonte.ultima_coleta_tentativa = leitura.data_leitura

    db.commit()
    db.refresh(leitura)

    # Alerta imediato (depois da resposta ao ESP32), sem esperar o job horário.
    if config.limiar_alerta_cm and nivel_agua_cm >= config.limiar_alerta_cm:
        background_tasks.add_task(alertar_sensor_nivel_agua, leitura.id)
    return leitura
