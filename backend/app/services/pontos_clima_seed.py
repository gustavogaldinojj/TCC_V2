"""
Seed inicial dos pontos consultados pela integração Open-Meteo Forecast
(indicadores meteorológicos) — uma capital por UF, para que todo estado
com responsável cadastrado tenha ao menos um ponto avaliado. Coordenadas
aproximadas do centro urbano (levemente deslocadas para o continente nas
capitais insulares/litorâneas, para cair dentro do polígono do Brasil).

Este arquivo é executado uma única vez (idempotente) para popular a
tabela `pontos_monitoramento_clima`.
"""

FONTE_PONTOS_CLIMA = "Capitais estaduais (IBGE) — coordenadas aproximadas do centro urbano"

PONTOS_CLIMA_SEED = [
    {"nome": "Rio Branco", "estado": "AC", "latitude": -9.97, "longitude": -67.81},
    {"nome": "Maceió", "estado": "AL", "latitude": -9.64, "longitude": -35.73},
    {"nome": "Macapá", "estado": "AP", "latitude": 0.04, "longitude": -51.10},
    {"nome": "Manaus", "estado": "AM", "latitude": -3.12, "longitude": -60.02},
    {"nome": "Salvador", "estado": "BA", "latitude": -12.97, "longitude": -38.48},
    {"nome": "Fortaleza", "estado": "CE", "latitude": -3.76, "longitude": -38.55},
    {"nome": "Brasília", "estado": "DF", "latitude": -15.79, "longitude": -47.88},
    {"nome": "Vitória", "estado": "ES", "latitude": -20.29, "longitude": -40.40},
    {"nome": "Goiânia", "estado": "GO", "latitude": -16.68, "longitude": -49.25},
    {"nome": "São Luís", "estado": "MA", "latitude": -2.55, "longitude": -44.25},
    {"nome": "Cuiabá", "estado": "MT", "latitude": -15.60, "longitude": -56.10},
    {"nome": "Campo Grande", "estado": "MS", "latitude": -20.47, "longitude": -54.62},
    {"nome": "Belo Horizonte", "estado": "MG", "latitude": -19.92, "longitude": -43.94},
    {"nome": "Belém", "estado": "PA", "latitude": -1.42, "longitude": -48.45},
    {"nome": "João Pessoa", "estado": "PB", "latitude": -7.13, "longitude": -34.88},
    {"nome": "Curitiba", "estado": "PR", "latitude": -25.43, "longitude": -49.27},
    {"nome": "Recife", "estado": "PE", "latitude": -8.06, "longitude": -34.92},
    {"nome": "Teresina", "estado": "PI", "latitude": -5.09, "longitude": -42.80},
    {"nome": "Rio de Janeiro", "estado": "RJ", "latitude": -22.90, "longitude": -43.25},
    {"nome": "Natal", "estado": "RN", "latitude": -5.81, "longitude": -35.23},
    {"nome": "Porto Alegre", "estado": "RS", "latitude": -30.03, "longitude": -51.23},
    {"nome": "Porto Velho", "estado": "RO", "latitude": -8.76, "longitude": -63.90},
    {"nome": "Boa Vista", "estado": "RR", "latitude": 2.82, "longitude": -60.67},
    {"nome": "Florianópolis", "estado": "SC", "latitude": -27.59, "longitude": -48.62},
    {"nome": "São Paulo", "estado": "SP", "latitude": -23.55, "longitude": -46.63},
    {"nome": "Aracaju", "estado": "SE", "latitude": -10.92, "longitude": -37.08},
    {"nome": "Palmas", "estado": "TO", "latitude": -10.18, "longitude": -48.33},
]

for _ponto in PONTOS_CLIMA_SEED:
    _ponto["fonte"] = FONTE_PONTOS_CLIMA
