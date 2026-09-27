from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import FocoCalor
from app.schemas.schemas import FocoCalorOut
from app.bots.bot_queimadas import BotQueimadas
from app.utils.regioes_brasil import filtrar_por_regiao

router = APIRouter()


@router.get("/queimadas", response_model=list[FocoCalorOut])
def listar_queimadas(
    data_inicio: Optional[datetime] = None,
    data_fim: Optional[datetime] = None,
    estado: Optional[str] = None,
    regiao: Optional[str] = None,
    limit: int = Query(500, le=5000),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(FocoCalor)
    if data_inicio:
        query = query.filter(FocoCalor.data_hora_deteccao >= data_inicio)
    if data_fim:
        query = query.filter(FocoCalor.data_hora_deteccao <= data_fim)
    if estado:
        query = query.filter(FocoCalor.estado == estado.upper())
    query = filtrar_por_regiao(query, FocoCalor, regiao)

    return (
        query.order_by(FocoCalor.data_hora_deteccao.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/queimadas/estatisticas")
def estatisticas_queimadas(
    janela_horas: int = 24, regiao: Optional[str] = None, db: Session = Depends(get_db)
):
    resultado = BotQueimadas().analisar(db, janela_horas=janela_horas, regiao=regiao)
    return {
        "resumo": resultado.resumo,
        "periodo_analisado": resultado.periodo_analisado,
        "fonte_dados": resultado.fonte_dados,
        "detalhes": resultado.detalhes,
        "limitacoes": resultado.limitacoes,
    }
