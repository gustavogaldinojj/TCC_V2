from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

from app.bots.bot_queimadas import BotQueimadas
from app.models.models import FocoCalor


def _fake_foco(lat, lon, estado, confianca="n", horas_atras=1):
    foco = MagicMock(spec=FocoCalor)
    foco.latitude = lat
    foco.longitude = lon
    foco.estado = estado
    foco.confianca = confianca
    foco.data_hora_deteccao = datetime.now(timezone.utc) - timedelta(hours=horas_atras)
    return foco


def _analisar(focos):
    """Isola o bot do banco: a query base devolve `focos` (janela atual) e
    contagem 0 (histórico); a série do gráfico é testada à parte."""
    query = MagicMock()
    query.all.return_value = focos
    query.count.return_value = 0
    with patch.object(BotQueimadas, "_query_base", return_value=query), \
         patch.object(BotQueimadas, "_series_grafico", return_value=[]):
        return BotQueimadas().analisar(MagicMock(), janela_horas=24)


def test_bot_queimadas_sem_dados_retorna_resumo_honesto():
    resultado = _analisar([])

    assert resultado.sucesso is True
    assert "Nenhum foco de calor" in resultado.resumo
    assert resultado.detalhes["total_focos"] == 0
    assert resultado.detalhes["series_concentracao"] == []


def test_bot_queimadas_agrupa_por_estado():
    focos = [
        _fake_foco(-15.79, -47.88, "DF"),
        _fake_foco(-15.80, -47.89, "DF"),
        _fake_foco(-3.10, -60.02, "AM"),
    ]

    resultado = _analisar(focos)

    assert resultado.detalhes["total_focos"] == 3
    assert resultado.detalhes["por_estado"]["DF"] == 2
    assert resultado.detalhes["por_estado"]["AM"] == 1
    assert resultado.detalhes["limiar_atencao"] == 10
    assert resultado.detalhes["limiar_alto"] == 30
