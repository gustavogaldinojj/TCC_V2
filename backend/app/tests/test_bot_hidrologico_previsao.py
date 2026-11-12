from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.bots.bot_hidrologico import BotHidrologico
from app.models.models import RiskLevel


def _registro(dias_offset, vazao, tipo):
    return SimpleNamespace(
        nome_ponto_monitoramento="Rio Teste",
        data_referencia=datetime.now(timezone.utc) + timedelta(days=dias_offset),
        tipo_dado=tipo,
        vazao_m3s=vazao,
    )


def _analisar(registros):
    db = MagicMock()
    db.query.return_value.filter.return_value.all.return_value = registros
    return BotHidrologico().analisar(db, janela_dias=30)


def test_previsao_de_cheia_eleva_risco_mesmo_com_observado_normal():
    observados = [_registro(-i, 100.0, "observado") for i in range(10, 0, -1)]
    previstos = [_registro(2, 150.0, "previsao"), _registro(4, 230.0, "previsao")]

    resultado = _analisar(observados + previstos)

    assert resultado.nivel_risco == RiskLevel.ALTO.value
    assert resultado.detalhes["pontos_com_alerta"] == []
    previsao = resultado.detalhes["pontos_com_alerta_previsao"]
    assert len(previsao) == 1
    assert previsao[0]["vazao_prevista_m3s"] == 230.0
    assert "Previsão de vazão" in resultado.resumo


def test_sem_previsao_relevante_mantem_normal():
    observados = [_registro(-i, 100.0, "observado") for i in range(10, 0, -1)]
    previstos = [_registro(3, 120.0, "previsao")]

    resultado = _analisar(observados + previstos)

    assert resultado.nivel_risco == RiskLevel.NORMAL.value
    assert resultado.detalhes["pontos_com_alerta_previsao"] == []


def test_serie_de_vazao_por_ponto_para_o_grafico():
    observados = [_registro(-i, 100.0, "observado") for i in range(10, 0, -1)]
    # Previsão antiga para uma data já observada deve ser ignorada.
    previsao_antiga = _registro(-1, 999.0, "previsao")
    previstos = [_registro(2, 160.0, "previsao")]

    resultado = _analisar(observados + [previsao_antiga] + previstos)

    serie = resultado.detalhes["series_vazao"][0]
    assert serie["media_historica_m3s"] == 100.0
    assert serie["limiar_atencao_m3s"] == 150.0
    assert serie["limiar_alto_m3s"] == 200.0
    assert serie["nivel_risco"] == RiskLevel.ATENCAO.value
    assert serie["pico_previsto"]["variacao_pct"] == 60.0
    assert all(p["vazao_m3s"] != 999.0 for p in serie["serie"])
    assert serie["serie"][-1]["tipo"] == "previsao"
    assert resultado.detalhes["pontos_em_alerta"] == 1


def test_ponto_sem_linha_de_base_aparece_no_grafico_sem_classificacao():
    resultado = _analisar([_registro(-2, 50.0, "observado"), _registro(-1, 55.0, "observado")])
    serie = resultado.detalhes["series_vazao"][0]
    assert serie["nivel_risco"] == RiskLevel.INDETERMINADO.value
    assert serie["media_historica_m3s"] is None
    assert len(serie["serie"]) == 2
