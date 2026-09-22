from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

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


def test_bot_queimadas_sem_dados_retorna_resumo_honesto():
    db = MagicMock()
    db.query.return_value.filter.return_value.filter.return_value.all.return_value = []

    resultado = BotQueimadas().analisar(db, janela_horas=24)

    assert resultado.sucesso is True
    assert "Nenhum foco de calor" in resultado.resumo
    assert resultado.detalhes["total_focos"] == 0


def test_bot_queimadas_agrupa_por_estado():
    focos = [
        _fake_foco(-15.79, -47.88, "DF"),
        _fake_foco(-15.80, -47.89, "DF"),
        _fake_foco(-3.10, -60.02, "AM"),
    ]
    db = MagicMock()
    db.query.return_value.filter.return_value.filter.return_value.all.return_value = focos

    resultado = BotQueimadas().analisar(db, janela_horas=24)

    assert resultado.detalhes["total_focos"] == 3
    assert resultado.detalhes["por_estado"]["DF"] == 2
    assert resultado.detalhes["por_estado"]["AM"] == 1
