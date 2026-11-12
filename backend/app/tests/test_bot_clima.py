from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from app.bots.bot_clima import BotClima, avaliar_ponto
from app.models.models import RiskLevel

HOJE = date(2026, 10, 22)


def _registro(dias_offset, tipo=None, tmax=28.0, tmin=18.0, chuva=0.0, rajada=20.0, nome="Porto Alegre", estado="RS"):
    d = HOJE + timedelta(days=dias_offset)
    return SimpleNamespace(
        nome_ponto=nome,
        estado=estado,
        data_referencia=datetime(d.year, d.month, d.day, tzinfo=timezone.utc),
        tipo_dado=tipo or ("previsao" if dias_offset >= 0 else "observado"),
        temp_max_c=tmax,
        temp_min_c=tmin,
        precipitacao_mm=chuva,
        rajada_vento_kmh=rajada,
    )


def _historico_normal(dias=30, **kwargs):
    return [_registro(-i, **kwargs) for i in range(dias, 0, -1)]


def _eventos_do_tipo(eventos, tipo):
    return [e for e in eventos if e["tipo"] == tipo]


def test_sem_eventos_quando_tudo_normal():
    registros = _historico_normal() + [_registro(i) for i in range(0, 4)]
    assert avaliar_ponto(registros, HOJE) == []


def test_chuva_classificada_nas_tres_faixas():
    for chuva, esperado in [(35, RiskLevel.ATENCAO), (60, RiskLevel.ALTO), (120, RiskLevel.CRITICO)]:
        registros = _historico_normal() + [_registro(1, chuva=chuva)]
        eventos = _eventos_do_tipo(avaliar_ponto(registros, HOJE), "chuva_intensa")
        assert len(eventos) == 1
        assert eventos[0]["nivel_risco"] == esperado.value
        assert eventos[0]["previsto"] is True
        assert "previsto para" in eventos[0]["descricao"]


def test_chuva_abaixo_do_limiar_nao_gera_evento():
    registros = _historico_normal() + [_registro(1, chuva=29.9)]
    assert _eventos_do_tipo(avaliar_ponto(registros, HOJE), "chuva_intensa") == []


def test_rajada_de_vento_critica():
    registros = _historico_normal() + [_registro(2, rajada=110)]
    eventos = _eventos_do_tipo(avaliar_ponto(registros, HOJE), "vento_forte")
    assert eventos[0]["nivel_risco"] == RiskLevel.CRITICO.value


def test_previsao_alem_do_horizonte_e_ignorada():
    registros = _historico_normal() + [_registro(5, chuva=150)]
    assert avaliar_ponto(registros, HOJE, dias_previsao=3) == []


def test_evento_observado_no_ultimo_dia_aparece_como_registrado():
    historico = _historico_normal()
    historico[-1].precipitacao_mm = 70
    eventos = _eventos_do_tipo(avaliar_ponto(historico, HOJE), "chuva_intensa")
    assert eventos[0]["previsto"] is False
    assert "registrado em" in eventos[0]["descricao"]


def test_onda_de_calor_por_duracao():
    # Média recente de máxima = 28 °C -> limiar de calor anômalo = 33 °C.
    for dias_quentes, esperado in [(2, RiskLevel.ATENCAO), (3, RiskLevel.ALTO), (6, RiskLevel.CRITICO)]:
        historico = _historico_normal()
        # Os últimos (dias_quentes - 3) dias observados também quentes, quando >3.
        observados_quentes = max(0, dias_quentes - 3)
        for r in historico[len(historico) - observados_quentes:]:
            r.temp_max_c = 36.0
        previstos = [
            _registro(i, tmax=36.0 if i < min(dias_quentes, 3) else 28.0) for i in range(0, 4)
        ]
        eventos = _eventos_do_tipo(avaliar_ponto(historico + previstos, HOJE), "onda_calor")
        assert len(eventos) == 1, dias_quentes
        assert eventos[0]["nivel_risco"] == esperado.value, dias_quentes


def test_calor_sem_linha_de_base_nao_classifica():
    registros = [_registro(-1)] + [_registro(i, tmax=40.0) for i in range(0, 4)]
    assert _eventos_do_tipo(avaliar_ponto(registros, HOJE), "onda_calor") == []


def test_declinio_de_temperatura():
    registros = _historico_normal() + [_registro(1, tmin=10.0), _registro(2, tmin=11.0)]
    eventos = _eventos_do_tipo(avaliar_ponto(registros, HOJE), "declinio_temperatura")
    assert eventos[0]["nivel_risco"] == RiskLevel.ALTO.value


def test_bot_sem_dados_retorna_indeterminado():
    agora = datetime.now(timezone.utc)
    resultado = BotClima().analisar_registros([], HOJE, 3, agora, agora)
    assert resultado.nivel_risco == RiskLevel.INDETERMINADO.value
    assert "Nenhum dado meteorológico" in resultado.resumo


def test_bot_usa_pior_nivel_entre_pontos():
    registros = (
        _historico_normal() + [_registro(1, chuva=60)]
        + _historico_normal(nome="Curitiba", estado="PR") + [_registro(1, rajada=105, nome="Curitiba", estado="PR")]
    )
    agora = datetime.now(timezone.utc)
    resultado = BotClima().analisar_registros(registros, HOJE, 3, agora, agora)
    assert resultado.nivel_risco == RiskLevel.CRITICO.value
    assert resultado.detalhes["pontos_avaliados"] == 2
    # Evento mais grave vem primeiro no resumo e nos detalhes.
    assert resultado.detalhes["eventos"][0]["tipo"] == "vento_forte"
