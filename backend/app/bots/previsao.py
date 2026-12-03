"""
Previsões calculadas pelos próprios bots (fontes sem previsão pronta).

- Séries diárias (concentração de focos de calor e de alertas de
  desmatamento): suavização exponencial de Holt com tendência AMORTECIDA
  (Gardner & McKenzie, 1985). Método clássico de séries temporais, robusto
  com poucos pontos; o amortecimento (phi < 1) faz a tendência perder força
  a cada passo, evitando que uma subida de poucos dias "exploda" em 7 dias.

- Sensor de nível de água: regressão linear (mínimos quadrados) das
  leituras recentes — o nível varia de forma contínua, e a inclinação é a
  velocidade de subida/descida em cm/h.

São projeções de TENDÊNCIA: não incorporam clima, sazonalidade nem
causas; servem para indicar a direção provável dos próximos dias.
"""
from __future__ import annotations

# Mínimo de dias observados para projetar; abaixo disso não há tendência.
MIN_DIAS_PREVISAO = 4
# Horizonte padrão das séries diárias (dias).
DIAS_PREVISAO = 7
# Abaixo disso, a confiança da projeção é rotulada como baixa.
DIAS_CONFIANCA_MODERADA = 14


def holt_amortecido(
    valores: list[float], horizonte: int, alpha: float = 0.5, beta: float = 0.3, phi: float = 0.8,
) -> list[float]:
    """Previsão dos próximos `horizonte` passos. Nível e tendência iniciam
    pelos dois primeiros pontos; com um ponto só, a previsão é constante."""
    if not valores or horizonte <= 0:
        return []
    nivel = float(valores[0])
    tendencia = float(valores[1] - valores[0]) if len(valores) > 1 else 0.0
    for y in valores[1:]:
        nivel_anterior = nivel
        nivel = alpha * y + (1 - alpha) * (nivel_anterior + phi * tendencia)
        tendencia = beta * (nivel - nivel_anterior) + (1 - beta) * phi * tendencia

    previsoes = []
    soma_phi = 0.0
    for h in range(1, horizonte + 1):
        soma_phi += phi ** h
        previsoes.append(nivel + soma_phi * tendencia)
    return previsoes


def regressao_linear(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """(inclinação, intercepto) por mínimos quadrados. Exige 2+ pontos com
    xs distintos."""
    n = len(xs)
    media_x = sum(xs) / n
    media_y = sum(ys) / n
    var_x = sum((x - media_x) ** 2 for x in xs)
    if var_x == 0:
        raise ValueError("xs precisam variar para a regressão")
    cov = sum((x - media_x) * (y - media_y) for x, y in zip(xs, ys))
    inclinacao = cov / var_x
    return inclinacao, media_y - inclinacao * media_x


def rotulo_confianca(n_dias: int) -> str:
    return "baixa" if n_dias < DIAS_CONFIANCA_MODERADA else "moderada"
