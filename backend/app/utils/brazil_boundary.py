"""
Validação geográfica do território brasileiro.

Requisito do projeto (seção 6): não usar apenas uma caixa retangular de
coordenadas para afirmar que um registro pertence ao Brasil. Este módulo
usa a caixa delimitadora (bounding box) apenas como um FILTRO RÁPIDO de
pré-seleção (para descartar, de forma barata, pontos claramente fora da
América do Sul) e depois valida o ponto contra a geometria oficial do
território brasileiro (polígono, via shapely), carregada de um GeoJSON
de limites administrativos.

Se o arquivo de geometria oficial não estiver disponível, o sistema
DEGRADA de forma explícita para o modo "somente bounding box" e sinaliza
esse fato nos metadados do registro (campo `geo_validation_method`), em
vez de fingir uma validação completa que não ocorreu.

Arquivo usado: backend/app/utils/data/brasil_limites.geojson — malha do
país do IBGE, qualidade máxima, baixada da API de malhas:
https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo+json&qualidade=maxima

Tolerância de ~1 km (TOLERANCIA_GRAUS): a malha simplifica a linha da
costa e ilhas pequenas; sem tolerância, pontos reais do litoral (ex.:
Ilhabela) e um sensor numa casa à beira-mar seriam recusados. O custo é
aceitar uma faixa de até ~1 km do lado estrangeiro da fronteira (ex.:
Letícia/COL, colada em Tabatinga/AM) — desprezível frente ao que o filtro
por retângulo deixava passar.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Bounding box aproximada do Brasil — usada SOMENTE como pré-filtro barato,
# nunca como confirmação final de pertencimento ao território.
BRAZIL_BBOX = {
    "min_lat": -33.75,
    "max_lat": 5.27,
    "min_lon": -73.99,
    "max_lon": -28.63,
}

_GEOJSON_PATH = Path(__file__).parent / "data" / "brasil_limites.geojson"

# ~1 km (0,01° de latitude ≈ 1,1 km) — ver docstring do módulo.
TOLERANCIA_GRAUS = 0.01

_brazil_polygon = None
_geometry_load_attempted = False


def _try_load_official_geometry():
    """Carrega o polígono oficial do Brasil, se o arquivo GeoJSON existir."""
    global _brazil_polygon, _geometry_load_attempted
    _geometry_load_attempted = True

    if not _GEOJSON_PATH.exists():
        logger.warning(
            "Geometria oficial do Brasil não encontrada em %s. "
            "O sistema usará apenas bounding box como pré-filtro, "
            "e sinalizará isso em cada registro (geo_validation_method='bbox_only').",
            _GEOJSON_PATH,
        )
        return None

    try:
        from shapely.geometry import shape
        from shapely.prepared import prep

        with open(_GEOJSON_PATH, "r", encoding="utf-8") as f:
            geojson = json.load(f)
        # `prep` monta um índice espacial uma vez: cada coleta valida dezenas
        # de milhares de pontos (~0,2s para 50 mil).
        _brazil_polygon = prep(shape(geojson["features"][0]["geometry"]).buffer(TOLERANCIA_GRAUS))
        logger.info("Geometria oficial do Brasil carregada (%s).", _GEOJSON_PATH.name)
        return _brazil_polygon
    except ImportError:
        logger.warning("Biblioteca shapely não instalada. Validação usará apenas bbox.")
        return None
    except Exception as exc:
        logger.error("Falha ao carregar geometria oficial do Brasil: %s", exc)
        return None


def is_within_brazil_bbox(lat: float, lon: float) -> bool:
    return (
        BRAZIL_BBOX["min_lat"] <= lat <= BRAZIL_BBOX["max_lat"]
        and BRAZIL_BBOX["min_lon"] <= lon <= BRAZIL_BBOX["max_lon"]
    )


def validate_point_in_brazil(lat: float, lon: float) -> dict:
    """
    Valida se um ponto (lat, lon) está dentro do território brasileiro.

    Retorna um dicionário com:
      - is_valid: bool
      - method: "official_polygon" | "bbox_only"
    O campo `method` deve ser persistido junto ao registro, para
    rastreabilidade (requisito de transparência do projeto).
    """
    if not is_within_brazil_bbox(lat, lon):
        return {"is_valid": False, "method": "bbox_only"}

    global _brazil_polygon
    if not _geometry_load_attempted:
        _try_load_official_geometry()

    if _brazil_polygon is not None:
        from shapely.geometry import Point

        point = Point(lon, lat)
        return {"is_valid": _brazil_polygon.covers(point), "method": "official_polygon"}

    # Degradação explícita: sem geometria oficial disponível.
    return {"is_valid": True, "method": "bbox_only"}
