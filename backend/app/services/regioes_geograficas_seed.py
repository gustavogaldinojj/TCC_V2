"""
Seed inicial das regiões geográficas de referência (macrorregiões e estados
do Brasil), usadas para filtro por região e resolução de UF a partir de
latitude/longitude.

Bounding boxes aproximadas (não geometria exata — fronteiras reais são
irregulares; estados vizinhos podem ter bboxes sobrepostas). Suficiente
como filtro barato/pré-seleção, seguindo o mesmo princípio já documentado
em `app/utils/brazil_boundary.py`.

Este arquivo é executado uma única vez (idempotente) para popular a
tabela `regioes_geograficas`.
"""

FONTE_APROXIMADA = "IBGE (bounding box aproximada, não geometria exata)"

REGIOES_SEED = [
    {"codigo": "norte", "nome": "Região Norte", "tipo": "macrorregiao",
     "min_lat": -18.0, "max_lat": 5.3, "min_lon": -74.0, "max_lon": -46.0, "fonte": FONTE_APROXIMADA},
    {"codigo": "nordeste", "nome": "Região Nordeste", "tipo": "macrorregiao",
     "min_lat": -18.5, "max_lat": -1.0, "min_lon": -48.5, "max_lon": -34.0, "fonte": FONTE_APROXIMADA},
    {"codigo": "centro_oeste", "nome": "Região Centro-Oeste", "tipo": "macrorregiao",
     "min_lat": -24.0, "max_lat": -7.0, "min_lon": -61.0, "max_lon": -45.5, "fonte": FONTE_APROXIMADA},
    {"codigo": "sudeste", "nome": "Região Sudeste", "tipo": "macrorregiao",
     "min_lat": -25.5, "max_lat": -14.0, "min_lon": -51.5, "max_lon": -39.5, "fonte": FONTE_APROXIMADA},
    {"codigo": "sul", "nome": "Região Sul", "tipo": "macrorregiao",
     "min_lat": -34.0, "max_lat": -22.0, "min_lon": -58.0, "max_lon": -47.0, "fonte": FONTE_APROXIMADA},
]

ESTADOS_SEED = [
    {"codigo": "AC", "nome": "Acre", "min_lat": -11.14, "max_lat": -7.35, "min_lon": -73.99, "max_lon": -66.62},
    {"codigo": "AL", "nome": "Alagoas", "min_lat": -10.50, "max_lat": -8.81, "min_lon": -38.24, "max_lon": -35.15},
    {"codigo": "AM", "nome": "Amazonas", "min_lat": -9.82, "max_lat": 2.25, "min_lon": -73.80, "max_lon": -56.09},
    {"codigo": "AP", "nome": "Amapá", "min_lat": -1.24, "max_lat": 4.43, "min_lon": -54.88, "max_lon": -49.86},
    {"codigo": "BA", "nome": "Bahia", "min_lat": -18.35, "max_lat": -8.53, "min_lon": -46.62, "max_lon": -37.34},
    {"codigo": "CE", "nome": "Ceará", "min_lat": -7.87, "max_lat": -2.78, "min_lon": -41.42, "max_lon": -37.25},
    {"codigo": "DF", "nome": "Distrito Federal", "min_lat": -16.05, "max_lat": -15.50, "min_lon": -48.28, "max_lon": -47.31},
    {"codigo": "ES", "nome": "Espírito Santo", "min_lat": -21.30, "max_lat": -17.89, "min_lon": -41.88, "max_lon": -39.68},
    {"codigo": "GO", "nome": "Goiás", "min_lat": -19.50, "max_lat": -12.39, "min_lon": -53.26, "max_lon": -45.90},
    {"codigo": "MA", "nome": "Maranhão", "min_lat": -10.26, "max_lat": -1.04, "min_lon": -48.76, "max_lon": -41.79},
    {"codigo": "MG", "nome": "Minas Gerais", "min_lat": -22.92, "max_lat": -14.23, "min_lon": -51.05, "max_lon": -39.86},
    {"codigo": "MS", "nome": "Mato Grosso do Sul", "min_lat": -24.07, "max_lat": -17.17, "min_lon": -58.17, "max_lon": -50.92},
    {"codigo": "MT", "nome": "Mato Grosso", "min_lat": -18.04, "max_lat": -7.35, "min_lon": -61.63, "max_lon": -50.22},
    {"codigo": "PA", "nome": "Pará", "min_lat": -9.84, "max_lat": 2.59, "min_lon": -58.90, "max_lon": -46.06},
    {"codigo": "PB", "nome": "Paraíba", "min_lat": -8.30, "max_lat": -6.02, "min_lon": -38.76, "max_lon": -34.79},
    {"codigo": "PE", "nome": "Pernambuco", "min_lat": -9.48, "max_lat": -7.28, "min_lon": -41.36, "max_lon": -34.80},
    {"codigo": "PI", "nome": "Piauí", "min_lat": -10.93, "max_lat": -2.74, "min_lon": -45.99, "max_lon": -40.37},
    {"codigo": "PR", "nome": "Paraná", "min_lat": -26.72, "max_lat": -22.51, "min_lon": -54.62, "max_lon": -48.02},
    {"codigo": "RJ", "nome": "Rio de Janeiro", "min_lat": -23.37, "max_lat": -20.76, "min_lon": -44.89, "max_lon": -40.96},
    {"codigo": "RN", "nome": "Rio Grande do Norte", "min_lat": -6.98, "max_lat": -4.83, "min_lon": -38.58, "max_lon": -34.97},
    {"codigo": "RO", "nome": "Rondônia", "min_lat": -13.69, "max_lat": -7.97, "min_lon": -66.81, "max_lon": -59.77},
    {"codigo": "RR", "nome": "Roraima", "min_lat": -1.58, "max_lat": 5.27, "min_lon": -64.82, "max_lon": -58.89},
    {"codigo": "RS", "nome": "Rio Grande do Sul", "min_lat": -33.75, "max_lat": -27.08, "min_lon": -57.65, "max_lon": -49.69},
    {"codigo": "SC", "nome": "Santa Catarina", "min_lat": -29.35, "max_lat": -25.95, "min_lon": -53.84, "max_lon": -48.32},
    {"codigo": "SE", "nome": "Sergipe", "min_lat": -11.57, "max_lat": -9.51, "min_lon": -38.24, "max_lon": -36.39},
    {"codigo": "SP", "nome": "São Paulo", "min_lat": -25.31, "max_lat": -19.78, "min_lon": -53.11, "max_lon": -44.16},
    {"codigo": "TO", "nome": "Tocantins", "min_lat": -13.46, "max_lat": -5.17, "min_lon": -50.74, "max_lon": -45.70},
]
for _estado in ESTADOS_SEED:
    _estado["tipo"] = "estado"
    _estado["fonte"] = FONTE_APROXIMADA

REGIOES_GEOGRAFICAS_SEED = REGIOES_SEED + ESTADOS_SEED
