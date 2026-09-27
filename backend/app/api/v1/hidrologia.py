from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import RegistroHidrologico
from app.schemas.schemas import RegistroHidrologicoOut
from app.bots.bot_hidrologico import BotHidrologico
from app.utils.regioes_brasil import filtrar_por_regiao

router = APIRouter()


@router.get("/hidrologia", response_model=list[RegistroHidrologicoOut])
def listar_hidrologia(
    data_inicio: Optional[datetime] = None,
    data_fim: Optional[datetime] = None,
    estado: Optional[str] = None,
    regiao: Optional[str] = None,
    tipo_dado: Optional[str] = None,
    limit: int = Query(500, le=5000),
    offset: int = 0,
    db: Session = Depends(get_db),
):
    query = db.query(RegistroHidrologico)
    if data_inicio:
        query = query.filter(RegistroHidrologico.data_referencia >= data_inicio)
    if data_fim:
        query = query.filter(RegistroHidrologico.data_referencia <= data_fim)
    if estado:
        query = query.filter(RegistroHidrologico.estado == estado.upper())
    query = filtrar_por_regiao(query, RegistroHidrologico, regiao)
    if tipo_dado:
        query = query.filter(RegistroHidrologico.tipo_dado == tipo_dado)

    return (
        query.order_by(RegistroHidrologico.data_referencia.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/hidrologia/estatisticas")
def estatisticas_hidrologia(
    janela_dias: int = 30, regiao: Optional[str] = None, db: Session = Depends(get_db)
):
    resultado = BotHidrologico().analisar(db, janela_dias=janela_dias, regiao=regiao)
    return {
        "resumo": resultado.resumo,
        "periodo_analisado": resultado.periodo_analisado,
        "fonte_dados": resultado.fonte_dados,
        "detalhes": resultado.detalhes,
        "limitacoes": resultado.limitacoes,
    }
