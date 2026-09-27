"""
Resolução de UF (estado) a partir de latitude/longitude, usando bounding
boxes aproximadas carregadas do banco (tabela `regioes_geograficas`,
tipo="estado") — mesmo princípio de `regioes_brasil.py`, mas por estado em
vez de macrorregião.

`carregar_cache(db)` deve ser chamado uma vez no startup da aplicação
(ver `main.py`), antes de qualquer coleta usar `resolver_estado_por_coordenada`.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

ESTADOS_BBOX_CACHE: dict[str, dict] = {}


def carregar_cache(db: Session) -> None:
    """Carrega os bboxes de estado do banco para memória (processo)."""
    from app.models.models import RegiaoGeografica

    ESTADOS_BBOX_CACHE.clear()
    for r in db.query(RegiaoGeografica).filter_by(tipo="estado").all():
        ESTADOS_BBOX_CACHE[r.codigo] = {
            "min_lat": r.min_lat, "max_lat": r.max_lat,
            "min_lon": r.min_lon, "max_lon": r.max_lon,
        }


def _area(bbox: dict) -> float:
    return (bbox["max_lat"] - bbox["min_lat"]) * (bbox["max_lon"] - bbox["min_lon"])


def estados_ordenados_por_area() -> list[tuple[str, dict]]:
    """Estados em cache, do de menor área (mais específico) para o maior —
    usado pelo backfill em lote, mesma regra de desempate do resolver."""
    return sorted(ESTADOS_BBOX_CACHE.items(), key=lambda item: _area(item[1]))


def resolver_estado_por_coordenada(lat: float, lon: float) -> str | None:
    """
    Retorna a UF cuja bbox contém o ponto (lat, lon).

    Como bboxes de estados vizinhos se sobrepõem (formas reais irregulares
    aproximadas por retângulos), quando mais de uma UF combina, escolhe a
    de MENOR área (bbox mais específica/apertada, menos sujeita a "roubar"
    pontos de vizinhos maiores). Retorna None se nenhuma bbox contiver o
    ponto (ex.: litoral/ilhas nas bordas) — aceitável, mesma tolerância
    para aproximação já assumida no resto do projeto.
    """
    candidatos = [
        (codigo, bbox)
        for codigo, bbox in ESTADOS_BBOX_CACHE.items()
        if bbox["min_lat"] <= lat <= bbox["max_lat"] and bbox["min_lon"] <= lon <= bbox["max_lon"]
    ]
    if not candidatos:
        return None
    return min(candidatos, key=lambda item: _area(item[1]))[0]
