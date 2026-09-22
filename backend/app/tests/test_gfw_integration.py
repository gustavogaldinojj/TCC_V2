import pytest

from app.integrations.global_forest_watch import GlobalForestWatchIntegration
from app.core.config import settings


@pytest.mark.asyncio
async def test_gfw_sem_chave_retorna_nao_configurada(monkeypatch):
    monkeypatch.setattr(settings, "GFW_API_KEY", None)

    integration = GlobalForestWatchIntegration()
    assert integration.is_configured() is False

    resultado = await integration.coletar()
    assert resultado.sucesso is False
    assert "não configurada" in resultado.erro.lower()
    assert resultado.registros == []
