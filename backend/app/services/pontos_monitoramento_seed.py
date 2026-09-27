"""
Seed inicial dos pontos de referência usados pela integração Open-Meteo
Flood (a API exige coordenadas específicas — não existe um "modo Brasil
inteiro"). Lista provisória para fins de demonstração acadêmica — deve ser
expandida/validada com dados hidrográficos oficiais (ANA — Agência
Nacional de Águas) antes de qualquer uso além do TCC.

Este arquivo é executado uma única vez (idempotente) para popular a
tabela `pontos_monitoramento_hidrologico`.
"""

FONTE_PROVISORIA = "Lista provisória (demonstração acadêmica) — pendente validação com dados oficiais da ANA"

PONTOS_MONITORAMENTO_SEED = [
    {"nome": "Rio Amazonas (Manaus)", "latitude": -3.10, "longitude": -60.02, "estado": "AM", "bacia_hidrografica": "Amazônica", "fonte": FONTE_PROVISORIA},
    {"nome": "Rio Negro (Manaus)", "latitude": -3.13, "longitude": -59.98, "estado": "AM", "bacia_hidrografica": "Amazônica", "fonte": FONTE_PROVISORIA},
    {"nome": "Rio Paraná (Porto Rico)", "latitude": -22.77, "longitude": -53.25, "estado": "PR", "bacia_hidrografica": "Platina", "fonte": FONTE_PROVISORIA},
    {"nome": "Rio São Francisco (Petrolina)", "latitude": -9.39, "longitude": -40.50, "estado": "PE", "bacia_hidrografica": "São Francisco", "fonte": FONTE_PROVISORIA},
    {"nome": "Rio Tietê (São Paulo)", "latitude": -23.53, "longitude": -46.63, "estado": "SP", "bacia_hidrografica": "Paraná/Tietê", "fonte": FONTE_PROVISORIA},
]
