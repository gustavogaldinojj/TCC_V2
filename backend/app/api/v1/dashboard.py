from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import (
    FocoCalor, RegistroHidrologico, AlertaDesmatamento, DataSource, LeituraNivelAgua, SensorConfig,
)
from app.schemas.schemas import DashboardSummaryOut
from app.utils.regioes_brasil import filtrar_por_regiao, ponto_na_regiao

router = APIRouter()


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(
    dias: int = Query(30, ge=1, le=365, description="Janela em dias para o resumo"),
    regiao: Optional[str] = None,
    db: Session = Depends(get_db),
):
    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(days=dias)

    total_focos = filtrar_por_regiao(
        db.query(FocoCalor).filter(FocoCalor.data_hora_deteccao >= inicio), FocoCalor, regiao
    ).count()
    total_hidro = filtrar_por_regiao(
        db.query(RegistroHidrologico).filter(RegistroHidrologico.data_referencia >= inicio),
        RegistroHidrologico, regiao,
    ).count()
    total_desmatamento = filtrar_por_regiao(
        db.query(AlertaDesmatamento).filter(AlertaDesmatamento.data_alerta >= inicio),
        AlertaDesmatamento, regiao,
    ).count()
    fontes = db.query(DataSource).all()

    ultima_leitura = None
    sensor_config = db.query(SensorConfig).first()
    if sensor_config and ponto_na_regiao(sensor_config.latitude, sensor_config.longitude, regiao):
        ultima_leitura = (
            db.query(LeituraNivelAgua).order_by(LeituraNivelAgua.data_leitura.desc()).first()
        )

    return DashboardSummaryOut(
        total_focos_calor=total_focos,
        total_alertas_hidrologicos=total_hidro,
        total_alertas_desmatamento=total_desmatamento,
        nivel_agua_atual_cm=ultima_leitura.nivel_agua_cm if ultima_leitura else None,
        fontes_status=fontes,
        periodo_inicio=inicio,
        periodo_fim=agora,
    )
