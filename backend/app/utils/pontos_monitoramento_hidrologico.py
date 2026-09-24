"""
Cache em memória dos pontos de monitoramento hidrológico (tabela
`pontos_monitoramento_hidrologico`), no mesmo formato usado pela
integração Open-Meteo Flood. `carregar_cache(db)` deve ser chamado uma vez
no startup da aplicação (ver `main.py`), antes de qualquer coleta usar
este módulo — `open_meteo_flood.py.coletar()` não tem acesso a `db`
(integrations não acessam o banco diretamente, por design).
"""
from __future__ import annotations

from sqlalchemy.orm import Session

PONTOS_MONITORAMENTO_CACHE: list[dict] = []


def carregar_cache(db: Session) -> None:
    """Carrega os pontos de monitoramento ativos do banco para memória (processo)."""
    from app.models.models import PontoMonitoramentoHidrologico

    PONTOS_MONITORAMENTO_CACHE.clear()
    pontos = db.query(PontoMonitoramentoHidrologico).filter_by(ativo=True).all()
    for p in pontos:
        PONTOS_MONITORAMENTO_CACHE.append({
            "nome": p.nome,
            "lat": p.latitude,
            "lon": p.longitude,
            "estado": p.estado,
            "bacia": p.bacia_hidrografica,
        })
