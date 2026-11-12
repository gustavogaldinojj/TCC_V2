from datetime import date, datetime, timezone

from app.bots.base_bot import series_concentracao_por_estado
from app.bots.clustering import maior_cluster_por_dia
from app.models.models import RiskLevel

D1, D2, D3 = date(2026, 11, 1), date(2026, 11, 2), date(2026, 11, 3)


def _proximos(dia, n, lat=-10.0, lon=-50.0):
    """n pontos a ~100m um do outro (um único cluster num raio de 1km)."""
    return [(dia, lat + i * 0.001, lon) for i in range(n)]


def test_por_dia_clusteriza_cada_dia_isoladamente():
    pontos = _proximos(D1, 4) + _proximos(D2, 2)
    maiores, amostrado = maior_cluster_por_dia(pontos, raio_km=1.0)
    assert maiores == {D1: 4, D2: 2}
    assert amostrado is False


def test_acumulado_soma_dias_anteriores_no_mesmo_cluster():
    # Mesmo local nos dois dias: o cluster acumulado cresce.
    pontos = _proximos(D1, 4) + _proximos(D2, 3, lat=-10.004)
    maiores, _ = maior_cluster_por_dia(pontos, raio_km=1.0, acumulado=True)
    assert maiores == {D1: 4, D2: 7}


def test_acumulado_nao_junta_locais_distantes():
    pontos = _proximos(D1, 4) + _proximos(D2, 3, lat=-12.0)
    maiores, _ = maior_cluster_por_dia(pontos, raio_km=1.0, acumulado=True)
    assert maiores == {D1: 4, D2: 4}


def _linhas(estado, dia, n, lat=-10.0):
    dt = datetime(dia.year, dia.month, dia.day, 12, tzinfo=timezone.utc)
    return [(dt, la, lo, estado) for _, la, lo in _proximos(dia, n, lat=lat)]


def test_series_por_estado_preenche_dias_e_classifica():
    linhas = _linhas("PA", D1, 12) + _linhas("MT", D2, 2, lat=-14.0)
    series = series_concentracao_por_estado(
        linhas, D1, D3, raio_km=1.0, limiar_atencao=10, limiar_alto=30, acumulado=False,
    )
    por_uf = {s["estado"]: s for s in series}

    # Cor por ordem alfabética: estável para o mesmo conjunto de estados.
    assert [s["estado"] for s in series] == ["MT", "PA"]
    assert [p["valor"] for p in por_uf["PA"]["serie"]] == [12, 0, 0]
    assert por_uf["PA"]["pico"] == {"data": D1.isoformat(), "valor": 12}
    # Valor atual = último dia (0), não o pico.
    assert por_uf["PA"]["nivel_risco"] == RiskLevel.NORMAL.value
    assert por_uf["MT"]["total"] == 2


def test_series_acumuladas_mantem_valor_em_dias_sem_registro():
    linhas = _linhas("PA", D1, 12)
    series = series_concentracao_por_estado(
        linhas, D1, D3, raio_km=1.0, limiar_atencao=3, limiar_alto=10, acumulado=True,
    )
    assert [p["valor"] for p in series[0]["serie"]] == [12, 12, 12]
    assert series[0]["nivel_risco"] == RiskLevel.ALTO.value


def test_valor_atual_externo_define_o_nivel():
    linhas = _linhas("PA", D1, 2)
    series = series_concentracao_por_estado(
        linhas, D1, D1, raio_km=1.0, limiar_atencao=10, limiar_alto=30, acumulado=False,
        valores_atuais={"PA": 31},
    )
    assert series[0]["valor_atual"] == 31
    assert series[0]["nivel_risco"] == RiskLevel.ALTO.value
