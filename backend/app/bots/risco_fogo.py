"""
Índice de risco de fogo: Fórmula de Monte Alegre (FMA).

Referência: SOARES, R. V. Determinação de um índice de perigo de incêndio
para a região centro-paranaense, Brasil. Turrialba: CATIE/IICA, 1972.
Índice brasileiro, cumulativo, muito usado em trabalhos acadêmicos e em
órgãos florestais. Mede a PROPENSÃO meteorológica ao fogo (secura
acumulada), não prevê focos de calor.

A cada dia:
    FMA = FMA_anterior × fator_chuva(chuva do dia) + 100 / H
onde H é a umidade relativa do ar (%). Chuva forte (> 12,9 mm) zera o
acumulado e o dia não soma — o cálculo recomeça no dia seguinte.

Adaptação deste projeto (registrada nas limitações do bot): a FMA original
usa a umidade medida às 13h; aqui usamos a umidade MÍNIMA diária da
Open-Meteo, que ocorre em geral no início da tarde e é uma aproximação.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.models.models import RiskLevel

# Faixas de chuva do dia -> fator aplicado ao acumulado (Soares, 1972).
# (limite superior inclusivo em mm, fator). Acima da última faixa: zera.
FAIXAS_CHUVA = (
    (2.4, 1.0),
    (4.9, 0.7),
    (9.9, 0.4),
    (12.9, 0.2),
)

# Classes da FMA (limite superior inclusivo, classe original, nível do projeto).
CLASSES_FMA = (
    (1.0, "nulo", RiskLevel.NORMAL),
    (3.0, "pequeno", RiskLevel.NORMAL),
    (8.0, "médio", RiskLevel.ATENCAO),
    (20.0, "alto", RiskLevel.ALTO),
)
CLASSE_MAXIMA = ("muito alto", RiskLevel.CRITICO)

# Limiares desenhados no gráfico (início das classes médio e alto).
LIMIAR_ATENCAO_FMA = 3.0
LIMIAR_ALTO_FMA = 8.0


@dataclass
class DiaClima:
    data: date
    umidade_pct: float | None
    chuva_mm: float | None
    previsto: bool


def fator_chuva(chuva_mm: float | None) -> float | None:
    """Fator de abatimento do acumulado pela chuva do dia. None = zera
    (chuva acima de 12,9 mm). Chuva desconhecida conta como sem chuva."""
    if chuva_mm is None:
        return 1.0
    for limite, fator in FAIXAS_CHUVA:
        if chuva_mm <= limite:
            return fator
    return None


def calcular_fma(dias: list[DiaClima]) -> list[float]:
    """FMA de cada dia, na mesma ordem de `dias` (que deve vir ordenada por
    data). Dia sem umidade: aplica a chuva, mas não soma (sem dado para
    `100 / H`)."""
    fma = 0.0
    valores = []
    for dia in dias:
        fator = fator_chuva(dia.chuva_mm)
        if fator is None:
            fma = 0.0  # chuva forte: interrompe; recomeça no dia seguinte
        else:
            fma *= fator
            if dia.umidade_pct is not None:
                fma += 100.0 / max(dia.umidade_pct, 1.0)
        valores.append(round(fma, 2))
    return valores


def classificar_fma(valor: float) -> tuple[str, RiskLevel]:
    """(classe original da FMA, nível de risco do projeto)."""
    for limite, classe, nivel in CLASSES_FMA:
        if valor <= limite:
            return classe, nivel
    return CLASSE_MAXIMA
