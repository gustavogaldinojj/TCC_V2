"""Testes das previsões calculadas pelos bots (app/bots/previsao.py e usos)."""
from datetime import date, datetime, timedelta, timezone

import pytest

from app.bots.base_bot import series_concentracao_por_estado
from app.bots.bot_sensor_nivel_agua import prever_nivel
from app.bots.previsao import holt_amortecido, regressao_linear, rotulo_confianca


# ---------------- Holt amortecido ----------------

def test_serie_constante_preve_constante():
    assert holt_amortecido([10, 10, 10, 10], 3) == pytest.approx([10, 10, 10])


def test_serie_crescente_sobe_com_passos_cada_vez_menores():
    prev = holt_amortecido([10, 20, 30, 40], 7)
    passos = [b - a for a, b in zip(prev, prev[1:])]
    assert all(p > 0 for p in passos)
    assert all(b < a for a, b in zip(passos, passos[1:]))  # amortecimento


def test_holt_sem_dados():
    assert holt_amortecido([], 3) == []


def test_regressao_linear():
    inclinacao, intercepto = regressao_linear([0, 1, 2, 3], [5, 7, 9, 11])
    assert inclinacao == pytest.approx(2)
    assert intercepto == pytest.approx(5)


def test_rotulo_confianca():
    assert rotulo_confianca(4) == "baixa"
    assert rotulo_confianca(14) == "moderada"


# ---------------- Séries de concentração com previsão ----------------

def _linhas(estado, por_dia: dict[date, int]):
    """Gera `n` pontos colados (mesmo cluster) por dia."""
    linhas = []
    for d, n in por_dia.items():
        for i in range(n):
            linhas.append((datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc), -10.0, -50.0 + i * 1e-5, estado))
    return linhas


INICIO, FIM = date(2026, 11, 1), date(2026, 11, 25)


def _serie(por_dia, acumulado=False, ajuste_inicio=date(2026, 11, 20), ajuste_fim=date(2026, 11, 24)):
    return series_concentracao_por_estado(
        _linhas("PA", por_dia), INICIO, FIM, 5.0, 10, 30, acumulado=acumulado,
        ajuste_inicio=ajuste_inicio, ajuste_fim=ajuste_fim,
    )[0]


def test_zeros_antes_do_inicio_ficam_fora_do_ajuste():
    # Dados só de 20 a 24/11, constantes: com os zeros de 1 a 19/11 no ajuste,
    # a "tendência" seria de alta; sem eles, a previsão é constante.
    s = _serie({date(2026, 11, d): 15 for d in range(20, 25)})
    assert {p["valor"] for p in s["previsao"]} == {15}
    assert s["dias_ajuste"] == 5
    assert s["confianca_previsao"] == "baixa"


def test_pontos_apos_ajuste_fim_saem_do_observado_e_previsao_cobre_o_horizonte():
    s = _serie({date(2026, 11, d): 15 for d in range(20, 26)})
    assert s["serie"][-1]["data"] == "2026-11-24"  # hoje (25) é incompleto: virou previsão
    datas = [p["data"] for p in s["previsao"]]
    assert datas[0] == "2026-11-25" and datas[-1] == "2026-12-01"


def test_menos_de_4_dias_nao_preve():
    s = _serie({date(2026, 11, d): 15 for d in range(22, 25)}, ajuste_inicio=date(2026, 11, 22))
    assert s["previsao"] == [] and s["pico_previsto"] is None


def test_acumulado_nunca_diminui():
    s = _serie({date(2026, 11, 20): 5, date(2026, 11, 21): 3, date(2026, 11, 22): 2,
                date(2026, 11, 23): 1, date(2026, 11, 24): 1}, acumulado=True)
    ultimo_obs = s["serie"][-1]["valor"]
    valores = [p["valor"] for p in s["previsao"]]
    assert valores[0] >= ultimo_obs
    assert all(b >= a for a, b in zip(valores, valores[1:]))


def test_pico_previsto_e_classificado():
    s = _serie({date(2026, 11, 20 + i): v for i, v in enumerate([10, 20, 30, 40, 50])})
    assert s["pico_previsto"]["nivel_risco"] == "alto"


def test_sem_ajuste_nao_muda_comportamento():
    s = series_concentracao_por_estado(
        _linhas("PA", {date(2026, 11, 24): 15}), INICIO, FIM, 5.0, 10, 30, acumulado=False,
    )[0]
    assert "previsao" not in s and s["serie"][-1]["data"] == "2026-11-25"


# ---------------- Sensor (regressão linear) ----------------

AGORA = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)


def _leituras_subindo(cm_por_hora: float, minutos: int = 20, inicio_cm: float = 40.0):
    # Uma leitura a cada 10 s, terminando em AGORA.
    n = minutos * 6
    return [
        (AGORA - timedelta(seconds=10 * (n - 1 - i)), inicio_cm + cm_por_hora * (i * 10 / 3600))
        for i in range(n)
    ]


def test_sensor_taxa_e_cruzamento_do_limiar():
    leituras = _leituras_subindo(6.0)
    r = prever_nivel(leituras, altura_cm=100, limiar_cm=50, agora=AGORA)
    assert r["taxa_cm_h"] == pytest.approx(6.0, abs=0.01)
    nivel_agora = leituras[-1][1]  # ~42 cm -> faltam ~8 cm a 6 cm/h = ~1h20
    esperado = AGORA + timedelta(hours=(50 - nivel_agora) / 6.0)
    assert abs(datetime.fromisoformat(r["previsao_cruza_limiar_em"]) - esperado) < timedelta(minutes=1)
    assert len(r["previsao"]) == 30  # 1 ponto/min por 30 min


def test_sensor_descendo_nao_anuncia_cruzamento_e_respeita_limites():
    r = prever_nivel(_leituras_subindo(-200.0, inicio_cm=60), altura_cm=100, limiar_cm=80, agora=AGORA)
    assert r["previsao_cruza_limiar_em"] is None
    assert all(0 <= p["valor"] <= 100 for p in r["previsao"])


def test_sensor_poucas_leituras_nao_preve():
    r = prever_nivel(_leituras_subindo(6.0)[:5], altura_cm=100, limiar_cm=50, agora=AGORA)
    assert r["previsao"] == [] and r["taxa_cm_h"] is None
