"""
Integração com a Open-Meteo Forecast API — indicadores meteorológicos
diários (chuva, rajada de vento, temperatura máxima/mínima).

Documentação: https://open-meteo.com/en/docs

API pública, sem chave para uso não comercial. Aceita várias coordenadas
na mesma requisição (latitude/longitude separadas por vírgula), devolvendo
uma lista de respostas na mesma ordem — por isso consultamos os pontos em
lotes, em vez de uma requisição por capital.

Endpoint real (documentado):
https://api.open-meteo.com/v1/forecast?latitude={lat1,lat2}&longitude={lon1,lon2}
    &daily=temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max
    &past_days=30&forecast_days=7&timezone=America/Sao_Paulo

Os últimos 30 dias formam a linha de base de temperatura de cada ponto e
os próximos 7 dias permitem alertar ANTES do evento. A API não fornece
limiares de risco — esses vêm do módulo de regras (seção 8).
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.integrations.base_integration import BaseIntegration, ColetaResultado
from app.utils.brazil_boundary import validate_point_in_brazil
from app.utils.pontos_monitoramento_clima import PONTOS_CLIMA_CACHE

logger = logging.getLogger(__name__)

FORECAST_API_URL = "https://api.open-meteo.com/v1/forecast"
# relative_humidity_2m_min: umidade mínima do dia, usada no índice de risco de
# fogo (Fórmula de Monte Alegre, ver app/bots/risco_fogo.py).
VARIAVEIS_DIARIAS = (
    "temperature_2m_max,temperature_2m_min,precipitation_sum,wind_gusts_10m_max,relative_humidity_2m_min"
)
FUSO = "America/Sao_Paulo"
TAMANHO_LOTE = 10


class OpenMeteoClimaIntegration(BaseIntegration):
    fonte_codigo = "open_meteo_clima"
    fonte_nome = "Open-Meteo Forecast API — Indicadores Meteorológicos"

    def is_configured(self) -> bool:
        return True  # API pública, não exige chave

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    async def _fetch_json(self, client: httpx.AsyncClient, params: dict):
        resp = await client.get(FORECAST_API_URL, params=params)
        resp.raise_for_status()
        return resp.json()

    async def coletar(self, past_days: int = 30, forecast_days: int = 7) -> ColetaResultado:
        registros = []
        erros = []
        hoje = datetime.now(ZoneInfo(FUSO)).date()

        async with httpx.AsyncClient(timeout=30.0) as client:
            for i in range(0, len(PONTOS_CLIMA_CACHE), TAMANHO_LOTE):
                lote = PONTOS_CLIMA_CACHE[i:i + TAMANHO_LOTE]
                params = {
                    "latitude": ",".join(str(p["lat"]) for p in lote),
                    "longitude": ",".join(str(p["lon"]) for p in lote),
                    "daily": VARIAVEIS_DIARIAS,
                    "past_days": past_days,
                    "forecast_days": forecast_days,
                    "timezone": FUSO,
                    "wind_speed_unit": "kmh",
                }
                nomes = ", ".join(p["nome"] for p in lote)
                try:
                    data = await self._fetch_json(client, params)
                except httpx.HTTPStatusError as exc:
                    erros.append(f"{nomes}: HTTP {exc.response.status_code}")
                    continue
                except httpx.TransportError as exc:
                    erros.append(f"{nomes}: falha de rede ({exc})")
                    continue

                # Com uma única coordenada a API devolve um objeto, com várias, uma lista.
                respostas = data if isinstance(data, list) else [data]
                for ponto, resposta in zip(lote, respostas):
                    registros.extend(self._registros_do_ponto(ponto, resposta, hoje))

        if not registros and erros:
            return ColetaResultado(sucesso=False, erro="; ".join(erros), fonte_codigo=self.fonte_codigo)

        logger.info(
            "Open-Meteo Clima: %d registros coletados de %d pontos (%d erros parciais)",
            len(registros), len(PONTOS_CLIMA_CACHE), len(erros),
        )
        return ColetaResultado(sucesso=True, registros=registros, fonte_codigo=self.fonte_codigo)

    def _registros_do_ponto(self, ponto: dict, resposta: dict, hoje) -> list[dict]:
        # Pontos vêm de uma lista curada de capitais: não descartamos o
        # ponto se cair fora do polígono (litoral), só registramos o método.
        validacao = validate_point_in_brazil(ponto["lat"], ponto["lon"])
        daily = resposta.get("daily", {})
        colunas = zip(
            daily.get("time", []),
            daily.get("temperature_2m_max", []),
            daily.get("temperature_2m_min", []),
            daily.get("precipitation_sum", []),
            daily.get("wind_gusts_10m_max", []),
            # Sem a chave (ex.: resposta antiga/mock), umidade fica None.
            daily.get("relative_humidity_2m_min") or [None] * len(daily.get("time", [])),
        )
        registros = []
        for data_str, tmax, tmin, chuva, rajada, umidade in colunas:
            if tmax is None and tmin is None and chuva is None and rajada is None:
                continue
            try:
                data_ref = datetime.strptime(data_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            registros.append({
                "latitude": ponto["lat"],
                "longitude": ponto["lon"],
                "nome_ponto": ponto["nome"],
                "estado": ponto["estado"],
                "data_referencia": data_ref,
                # O dia de hoje ainda não terminou: tratado como previsão.
                "tipo_dado": "previsao" if data_ref.date() >= hoje else "observado",
                "temp_max_c": tmax,
                "temp_min_c": tmin,
                "precipitacao_mm": chuva,
                "rajada_vento_kmh": rajada,
                "umidade_min_pct": umidade,
                "fonte_codigo": self.fonte_codigo,
                "geo_validation_method": validacao["method"],
                "coletado_em": datetime.now(timezone.utc),
                "dados_brutos": {
                    "raw_date": data_str, "temperature_2m_max": tmax, "temperature_2m_min": tmin,
                    "precipitation_sum": chuva, "wind_gusts_10m_max": rajada,
                    "relative_humidity_2m_min": umidade,
                },
            })
        return registros
