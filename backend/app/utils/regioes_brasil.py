"""
Bounding boxes aproximadas das 5 regiões oficiais do Brasil (IBGE).

Assim como BRAZIL_BBOX (brazil_boundary.py), estas são caixas retangulares
aproximadas — usadas como filtro barato por latitude/longitude, não como
geometria exata dos limites estaduais. Servem duas finalidades:
 - Dividir consultas geograficamente pesadas (ex: GFW Data API) em pedaços
   menores, evitando timeout ao processar o Brasil inteiro de uma vez.
 - Permitir filtrar por região qualquer registro que já tenha
   latitude/longitude, sem precisar de reverse-geocoding por estado.
"""

REGIOES_BRASIL_BBOX = {
    "norte": {"min_lat": -18.0, "max_lat": 5.3, "min_lon": -74.0, "max_lon": -46.0},
    "nordeste": {"min_lat": -18.5, "max_lat": -1.0, "min_lon": -48.5, "max_lon": -34.0},
    "centro_oeste": {"min_lat": -24.0, "max_lat": -7.0, "min_lon": -61.0, "max_lon": -45.5},
    "sudeste": {"min_lat": -25.5, "max_lat": -14.0, "min_lon": -51.5, "max_lon": -39.5},
    "sul": {"min_lat": -34.0, "max_lat": -22.0, "min_lon": -58.0, "max_lon": -47.0},
}


def filtrar_por_regiao(query, model, regiao: str | None):
    """
    Aplica o filtro de bbox de uma região (se reconhecida) a uma query
    SQLAlchemy sobre um modelo que tenha colunas latitude/longitude.
    Região desconhecida ou None: retorna a query sem alterações.
    """
    if not regiao:
        return query
    bbox = REGIOES_BRASIL_BBOX.get(regiao.lower())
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
    bbox = REGIOES_BRASIL_BBOX.get(regiao.lower())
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
