"""
Filtro por macrorregião do Brasil, usando bounding boxes aproximadas
carregadas do banco (tabela `regioes_geograficas`, tipo="macrorregiao") em
vez de hardcoded no código — permite auditar/corrigir os valores sem
depender de deploy, mesmo princípio de rastreabilidade de `RegraRisco`.

Como em `BRAZIL_BBOX` (brazil_boundary.py), estas são caixas retangulares
aproximadas — usadas como filtro barato por latitude/longitude, não como
geometria exata dos limites estaduais. Servem duas finalidades:
 - Dividir consultas geograficamente pesadas (ex: GFW Data API) em pedaços
   menores, evitando timeout ao processar o Brasil inteiro de uma vez.
 - Permitir filtrar por região qualquer registro que já tenha
   latitude/longitude.

`carregar_cache(db)` deve ser chamado uma vez no startup da aplicação
(ver `main.py`), antes de qualquer coleta ou requisição usar este módulo.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.utils.estados_brasil import ESTADOS_BBOX_CACHE

REGIOES_BBOX_CACHE: dict[str, dict] = {}


def _resolver_bbox(regiao: str) -> dict | None:
    """`regiao` pode ser um código de macrorregião ("norte") ou uma sigla
    de UF ("SP") — usado tanto pelo seletor de região do dashboard quanto
    pela avaliação de risco por estado dos alertas."""
    return REGIOES_BBOX_CACHE.get(regiao.lower()) or ESTADOS_BBOX_CACHE.get(regiao.upper())


def carregar_cache(db: Session) -> None:
    """Carrega os bboxes de macrorregião do banco para memória (processo)."""
    from app.models.models import RegiaoGeografica

    REGIOES_BBOX_CACHE.clear()
    for r in db.query(RegiaoGeografica).filter_by(tipo="macrorregiao").all():
        REGIOES_BBOX_CACHE[r.codigo] = {
            "min_lat": r.min_lat, "max_lat": r.max_lat,
            "min_lon": r.min_lon, "max_lon": r.max_lon,
        }


def filtrar_por_regiao(query, model, regiao: str | None):
    """
    Aplica o filtro de bbox de uma região (se reconhecida) a uma query
    SQLAlchemy sobre um modelo que tenha colunas latitude/longitude.
    Região desconhecida ou None: retorna a query sem alterações.
    """
    if not regiao:
        return query
    bbox = _resolver_bbox(regiao)
    if not bbox:
        return query
    return query.filter(
        model.latitude >= bbox["min_lat"],
        model.latitude <= bbox["max_lat"],
        model.longitude >= bbox["min_lon"],
        model.longitude <= bbox["max_lon"],
    )


def ponto_na_regiao(lat: float, lon: float, regiao: str | None) -> bool:
    """Mesma lógica de filtrar_por_regiao, para um ponto único (não uma query)."""
    if not regiao:
        return True
    bbox = _resolver_bbox(regiao)
    if not bbox:
        return True
    return bbox["min_lat"] <= lat <= bbox["max_lat"] and bbox["min_lon"] <= lon <= bbox["max_lon"]


def bbox_to_geojson_polygon(bbox: dict) -> dict:
    """Converte uma bbox {min_lat, max_lat, min_lon, max_lon} num GeoJSON Polygon."""
    return {
        "type": "Polygon",
        "coordinates": [[
            [bbox["min_lon"], bbox["min_lat"]],
            [bbox["max_lon"], bbox["min_lat"]],
            [bbox["max_lon"], bbox["max_lat"]],
            [bbox["min_lon"], bbox["max_lat"]],
            [bbox["min_lon"], bbox["min_lat"]],
        ]],
    }
