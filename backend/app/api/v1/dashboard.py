from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import (
    FocoCalor, RegistroHidrologico, AlertaDesmatamento, DataSource, LeituraNivelAgua,
)
from app.schemas.schemas import DashboardSummaryOut

router = APIRouter()


@router.get("/dashboard/summary", response_model=DashboardSummaryOut)
def dashboard_summary(
    dias: int = Query(30, ge=1, le=365, description="Janela em dias para o resumo"),
    db: Session = Depends(get_db),
):
    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(days=dias)

    total_focos = (
        db.query(FocoCalor).filter(FocoCalor.data_hora_deteccao >= inicio).count()
    )
    total_hidro = (
        db.query(RegistroHidrologico).filter(RegistroHidrologico.data_referencia >= inicio).count()
    )
    total_desmatamento = (
        db.query(AlertaDesmatamento).filter(AlertaDesmatamento.data_alerta >= inicio).count()
    )
    fontes = db.query(DataSource).all()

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
