"""
Correlação espaço-temporal entre focos de calor e alertas de desmatamento.

Não infere causalidade — só reporta coincidência: quantos alertas de
desmatamento tiveram um foco de calor próximo (raio) e dentro de uma
janela de dias. Reaproveita a mesma técnica de grade hash de
`clustering.py`, mas para um cruzamento entre dois conjuntos de pontos
(join espacial), não para agrupar um único conjunto.
"""
from __future__ import annotations
from datetime import timedelta

from sqlalchemy.orm import Session

from app.bots.clustering import _haversine_km
from app.models.models import FocoCalor, AlertaDesmatamento
from app.utils.regioes_brasil import filtrar_por_regiao

RAIO_CORRELACAO_KM = 5.0
JANELA_CORRELACAO_DIAS = 7
# Teto de alertas checados por chamada — mantém a resposta do chat rápida
# mesmo com centenas de milhares de alertas no período; uma amostra dos
# mais recentes já é representativa para um percentual aproximado.
MAX_ALERTAS_AMOSTRA = 5000
# Mesma ideia para os focos usados como candidatos de proximidade — uma
# região com focos extremamente concentrados não pode deixar a grade de
# busca virar um gargalo (ver mesma proteção em clustering.py).
MAX_FOCOS_AMOSTRA = 8000


def calcular_correlacao_queimada_desmatamento(
    db: Session, inicio, fim, regiao: str | None = None
) -> dict:
    # Colunas leves + LIMIT no próprio SQL (não busca tudo para depois
    # amostrar em Python) — com centenas de milhares de linhas nas tabelas,
    # hidratar o objeto ORM inteiro por linha é o custo dominante.
    query_focos = (
        db.query(FocoCalor.latitude, FocoCalor.longitude, FocoCalor.data_hora_deteccao)
        .filter(
            FocoCalor.data_hora_deteccao >= inicio - timedelta(days=JANELA_CORRELACAO_DIAS),
            FocoCalor.data_hora_deteccao <= fim + timedelta(days=JANELA_CORRELACAO_DIAS),
        )
        .order_by(FocoCalor.data_hora_deteccao.desc())
        .limit(MAX_FOCOS_AMOSTRA)
    )
    focos = filtrar_por_regiao(query_focos, FocoCalor, regiao).all()

    query_alertas = (
        db.query(AlertaDesmatamento.latitude, AlertaDesmatamento.longitude,
                 AlertaDesmatamento.data_alerta, AlertaDesmatamento.estado)
        .filter(
            AlertaDesmatamento.data_alerta >= inicio,
            AlertaDesmatamento.data_alerta <= fim,
        )
        .order_by(AlertaDesmatamento.data_alerta.desc())
        .limit(MAX_ALERTAS_AMOSTRA)
    )
    alertas = filtrar_por_regiao(query_alertas, AlertaDesmatamento, regiao).all()

    if not alertas or not focos:
        return {
            "raio_km": RAIO_CORRELACAO_KM,
            "janela_dias": JANELA_CORRELACAO_DIAS,
            "total_alertas_amostrados": len(alertas),
            "alertas_com_foco_proximo": 0,
            "percentual": 0.0,
            "exemplos": [],
            "resumo": (
                "Não há dados suficientes de focos de calor e/ou alertas de "
                "desmatamento no período para calcular correlação espaço-temporal."
            ),
        }

    tamanho_celula = max(RAIO_CORRELACAO_KM / 111.0, 1e-6)
    grade_focos: dict[tuple[int, int], list] = {}
    for f in focos:
        chave = (int(f.latitude // tamanho_celula), int(f.longitude // tamanho_celula))
        grade_focos.setdefault(chave, []).append(f)

    alertas_com_foco = 0
    exemplos: list[dict] = []
    for a in alertas:
        cx = int(a.latitude // tamanho_celula)
        cy = int(a.longitude // tamanho_celula)
        encontrado = False
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for f in grade_focos.get((cx + dx, cy + dy), []):
                    if abs((f.data_hora_deteccao - a.data_alerta).days) > JANELA_CORRELACAO_DIAS:
                        continue
                    if _haversine_km(a.latitude, a.longitude, f.latitude, f.longitude) <= RAIO_CORRELACAO_KM:
                        encontrado = True
                        break
                if encontrado:
                    break
            if encontrado:
                break
        if encontrado:
            alertas_com_foco += 1
            if len(exemplos) < 3:
                exemplos.append({
                    "estado": a.estado or "desconhecido",
                    "data": a.data_alerta.date().isoformat(),
                })

    percentual = round((alertas_com_foco / len(alertas)) * 100, 1)
    aviso_amostra = (
        f" (amostra dos {MAX_ALERTAS_AMOSTRA} alertas mais recentes no período)"
        if len(alertas) == MAX_ALERTAS_AMOSTRA else ""
    )
    resumo = (
        f"{alertas_com_foco} de {len(alertas)} alertas de desmatamento analisados{aviso_amostra} "
        f"({percentual}%) tiveram ao menos um foco de calor registrado num raio de "
        f"{RAIO_CORRELACAO_KM:.0f}km e até {JANELA_CORRELACAO_DIAS} dias de distância. "
        f"Isso NÃO implica causalidade — é apenas coincidência espaço-temporal entre os "
        f"dois conjuntos de dados; ambos são comuns em áreas de pressão de uso do solo."
    )

    return {
        "raio_km": RAIO_CORRELACAO_KM,
        "janela_dias": JANELA_CORRELACAO_DIAS,
        "total_alertas_amostrados": len(alertas),
        "alertas_com_foco_proximo": alertas_com_foco,
        "percentual": percentual,
        "exemplos": exemplos,
        "resumo": resumo,
    }
