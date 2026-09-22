import pytest
import respx
import httpx

from app.integrations.nasa_firms import NasaFirmsIntegration
from app.core.config import settings


FAKE_CSV = (
    "latitude,longitude,acq_date,acq_time,satellite,instrument,confidence,frp\n"
    "-15.79,-47.88,2026-09-20,1345,N,VIIRS,n,12.3\n"     # Brasília - válido
    "-34.60,-58.38,2026-09-20,1345,N,VIIRS,n,8.1\n"      # Buenos Aires - deve ser rejeitado
)


@pytest.mark.asyncio
@respx.mock
async def test_coleta_filtra_pontos_fora_do_brasil(monkeypatch):
    monkeypatch.setattr(settings, "NASA_FIRMS_MAP_KEY", "fake_key_for_test")

    respx.get(url__regex=r"https://firms\.modaps\.eosdis\.nasa\.gov/api/area/csv/.*").mock(
        return_value=httpx.Response(200, text=FAKE_CSV)
    )

    integration = NasaFirmsIntegration()
    resultado = await integration.coletar(day_range=1)

    assert resultado.sucesso is True
    assert len(resultado.registros) == 1  # apenas o ponto no Brasil
    assert resultado.registros[0]["latitude"] == -15.79


@pytest.mark.asyncio
async def test_integracao_nao_configurada_sem_chave(monkeypatch):
    monkeypatch.setattr(settings, "NASA_FIRMS_MAP_KEY", None)

    integration = NasaFirmsIntegration()
    resultado = await integration.coletar()

    assert resultado.sucesso is False
    assert "não configurada" in resultado.erro.lower()
