"""Testes da Fórmula de Monte Alegre (app/bots/risco_fogo.py)."""
from datetime import date, timedelta

import pytest

from app.bots.risco_fogo import DiaClima, calcular_fma, classificar_fma, fator_chuva
from app.models.models import RiskLevel


def _dias(*valores):
    """valores = [(umidade, chuva), ...] em dias consecutivos."""
    inicio = date(2026, 11, 1)
    return [
        DiaClima(data=inicio + timedelta(days=i), umidade_pct=u, chuva_mm=c, previsto=False)
        for i, (u, c) in enumerate(valores)
    ]


def test_acumula_100_sobre_h_sem_chuva():
    assert calcular_fma(_dias((50, 0), (25, 0), (20, None))) == [2.0, 6.0, 11.0]


@pytest.mark.parametrize("chuva, fator", [
    (0, 1.0), (2.4, 1.0), (2.5, 0.7), (4.9, 0.7), (5.0, 0.4), (9.9, 0.4), (10.0, 0.2), (12.9, 0.2),
])
def test_faixas_de_chuva(chuva, fator):
    assert fator_chuva(chuva) == fator


def test_chuva_forte_zera_e_o_dia_nao_soma():
    assert fator_chuva(13.0) is None
    # 10 acumulado -> chuva de 20 mm zera -> recomeça no dia seguinte
    assert calcular_fma(_dias((10, 0), (50, 20), (50, 0))) == [10.0, 0.0, 2.0]


def test_chuva_moderada_abate_antes_de_somar():
    # 10 × 0,4 (chuva de 6 mm) + 100/50 = 6
    assert calcular_fma(_dias((10, 0), (50, 6))) == [10.0, 6.0]


def test_dia_sem_umidade_nao_soma_mas_aplica_chuva():
    assert calcular_fma(_dias((10, 0), (None, 0), (None, 3))) == [10.0, 10.0, 7.0]


@pytest.mark.parametrize("valor, classe, nivel", [
    (0.5, "nulo", RiskLevel.NORMAL),
    (1.0, "nulo", RiskLevel.NORMAL),
    (3.0, "pequeno", RiskLevel.NORMAL),
    (3.1, "médio", RiskLevel.ATENCAO),
    (8.0, "médio", RiskLevel.ATENCAO),
    (8.1, "alto", RiskLevel.ALTO),
    (20.0, "alto", RiskLevel.ALTO),
    (20.1, "muito alto", RiskLevel.CRITICO),
])
def test_classes(valor, classe, nivel):
    assert classificar_fma(valor) == (classe, nivel)
