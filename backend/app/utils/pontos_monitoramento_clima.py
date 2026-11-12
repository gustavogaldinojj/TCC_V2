"""
Cache em memória dos pontos de monitoramento meteorológico (tabela
`pontos_monitoramento_clima`) — mesmo motivo de
`pontos_monitoramento_hidrologico.py`: integrações não acessam o banco.
`carregar_cache(db)` é chamado uma vez no startup (ver `main.py`).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

PONTOS_CLIMA_CACHE: list[dict] = []


def carregar_cache(db: Session) -> None:
    """Carrega os pontos ativos do banco para memória (processo)."""
    from app.models.models import PontoMonitoramentoClima

    PONTOS_CLIMA_CACHE.clear()
    for p in db.query(PontoMonitoramentoClima).filter_by(ativo=True).all():
        PONTOS_CLIMA_CACHE.append({
            "nome": p.nome,
            "lat": p.latitude,
            "lon": p.longitude,
            "estado": p.estado,
        })
