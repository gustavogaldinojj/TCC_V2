from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import AlertaDesmatamento
from app.schemas.schemas import AlertaDesmatamentoOut
from app.bots.bot_desmatamento import BotDesmatamento
from app.utils.regioes_brasil import filtrar_por_regiao

router = APIRouter()


@router.get("/desmatamento", response_model=list[AlertaDesmatamentoOut])
def listar_desmatamento(
    data_inicio: Optional[datetime] = None,
    data_fim: Optional[datetime] = None,
    estado: Optional[str] = None,
    regiao: Optional[str] = None,
    limit: int = Query(500, le=5000),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(AlertaDesmatamento)
    if data_inicio:
        query = query.filter(AlertaDesmatamento.data_alerta >= data_inicio)
    if data_fim:
        query = query.filter(AlertaDesmatamento.data_alerta <= data_fim)
    if estado:
        query = query.filter(AlertaDesmatamento.estado == estado.upper())
    query = filtrar_por_regiao(query, AlertaDesmatamento, regiao)

    return (
        query.order_by(AlertaDesmatamento.data_alerta.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/desmatamento/estatisticas")
def estatisticas_desmatamento(
    janela_dias: int = 30, regiao: Optional[str] = None, db: Session = Depends(get_db)
):
    resultado = BotDesmatamento().analisar(db, janela_dias=janela_dias, regiao=regiao)
    return {
        "resumo": resultado.resumo,
        "periodo_analisado": resultado.periodo_analisado,
        "fonte_dados": resultado.fonte_dados,
        "detalhes": resultado.detalhes,
        "limitacoes": resultado.limitacoes,
    }
