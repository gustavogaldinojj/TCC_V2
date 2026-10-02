from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.models import RelatorioGerado
from app.schemas.schemas import RelatorioOut
from app.bots.bot_analitico import BotAnalitico

router = APIRouter()


@router.get("/relatorios", response_model=RelatorioOut)
def gerar_relatorio(
    dias: int = Query(30, ge=1, le=365),
    estado: Optional[str] = None,
    categoria: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """
    Gera um relatório consolidado (seção 11.7). Sempre inclui metodologia,
    fontes, período e limitações — nunca apenas os números.
    """
    agora = datetime.now(timezone.utc)
    inicio = agora - timedelta(days=dias)

    analise = BotAnalitico().analisar(db)

    relatorio = {
        "titulo": f"Relatório Ambiental EcoSmart Monitor — últimos {dias} dias",
        "periodo_inicio": inicio.isoformat(),
        "periodo_fim": agora.isoformat(),
        "filtros": {"estado": estado, "categoria": categoria},
        "resumo_consolidado": analise.resumo,
        "detalhes": analise.detalhes,
        "metodologia": (
            "Classificações de risco seguem regras documentadas em "
            "docs/risk-methodology.md, todas marcadas como experimentais "
            "até validação por especialista de domínio."
        ),
        "fontes": [
            "NASA FIRMS (https://firms.modaps.eosdis.nasa.gov/api/)",
            "Open-Meteo Flood API (https://open-meteo.com/en/docs/flood-api)",
            "Global Forest Watch (https://data.globalforestwatch.org/api/search/definition/)",
        ],
        "limitacoes": analise.limitacoes,
        "aviso": "Este relatório não substitui alertas oficiais de emergência.",
    }

    registro = RelatorioGerado(
        titulo=relatorio["titulo"],
        periodo_inicio=inicio,
        periodo_fim=agora,
        categoria_ambiental=categoria,
        estado_filtro=estado.upper() if estado else None,
        conteudo_json=relatorio,
    )
    db.add(registro)
    db.commit()

    return relatorio
