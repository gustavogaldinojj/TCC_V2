import secrets
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import LeituraNivelAgua, SensorConfig, DataSource
from app.schemas.schemas import (
    SensorLeituraIn, SensorLeituraOut,
    SensorConfigIn, SensorConfigOut, SensorConfigComTokenOut,
    AnaliseBotOut,
)
from app.bots.bot_sensor_nivel_agua import BotSensorNivelAgua
from app.utils.brazil_boundary import validate_point_in_brazil
from app.api.v1.admin import verificar_token_admin
from app.services.alerta_service import alertar_sensor_nivel_agua

router = APIRouter()

FONTE_CODIGO = "sensor_nivel_agua"


def verificar_token_dispositivo(
    x_device_token: str = Header(...),
    db: Session = Depends(get_db),
) -> SensorConfig:
    config = db.query(SensorConfig).first()
    if config is None or x_device_token != config.device_token:
        raise HTTPException(status_code=403, detail="Token do dispositivo inválido.")
    return config


@router.get("/sensores/config", response_model=Optional[SensorConfigOut])
def obter_config_sensor(db: Session = Depends(get_db)):
    return db.query(SensorConfig).first()


@router.put(
    "/sensores/config",
    response_model=SensorConfigComTokenOut,
    dependencies=[Depends(verificar_token_admin)],
)
def salvar_config_sensor(payload: SensorConfigIn, db: Session = Depends(get_db)):
    validacao = validate_point_in_brazil(payload.latitude, payload.longitude)
    if not validacao["is_valid"]:
        raise HTTPException(status_code=400, detail="Localização fora do território brasileiro.")

    config = db.query(SensorConfig).first()
    if config is None:
        config = SensorConfig(device_token=secrets.token_hex(24))
        db.add(config)

    config.nome = payload.nome
    config.latitude = payload.latitude
    config.longitude = payload.longitude
    config.altura_instalacao_cm = payload.altura_instalacao_cm
    config.limiar_alerta_cm = payload.limiar_alerta_cm

    fonte = db.query(DataSource).filter_by(codigo=FONTE_CODIGO).first()
    if fonte:
        fonte.status = "configurada"

    db.commit()
    db.refresh(config)
    return config


@router.post("/sensores/nivel-agua", response_model=SensorLeituraOut)
def receber_leitura_sensor(
    payload: SensorLeituraIn,
    background_tasks: BackgroundTasks,
    config: SensorConfig = Depends(verificar_token_dispositivo),
    db: Session = Depends(get_db),
):
    nivel_agua_cm = max(0.0, config.altura_instalacao_cm - payload.distancia_cm)

    leitura = LeituraNivelAgua(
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


@router.get("/sensores/leituras", response_model=list[SensorLeituraOut])
def listar_leituras_sensor(
    data_inicio: Optional[datetime] = None,
    data_fim: Optional[datetime] = None,
    limit: int = Query(500, le=5000),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(LeituraNivelAgua)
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


@router.get("/sensores/estatisticas", response_model=AnaliseBotOut)
def estatisticas_sensor(janela_dias: int = 30, db: Session = Depends(get_db)):
    return BotSensorNivelAgua().analisar(db, janela_dias=janela_dias)
