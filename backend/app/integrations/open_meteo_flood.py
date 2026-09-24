"""
Integração com a Open-Meteo Flood API — vazão fluvial e indicadores
hidrológicos.

Documentação: https://open-meteo.com/en/docs/flood-api

Esta API é pública e, para uso não comercial, normalmente não exige chave.
A variável OPEN_METEO_FLOOD_API_KEY é suportada caso o usuário utilize um
plano comercial com API key (Open-Meteo oferece isso), mas não é
obrigatória — a integração funciona em modo gratuito por padrão.

Endpoint real (documentado):
https://flood-api.open-meteo.com/v1/flood?latitude={lat}&longitude={lon}
    &daily=river_discharge&past_days=92&forecast_days=92

O parâmetro `daily=river_discharge` é o indicador de vazão oficial da API.
A API não fornece limiares de risco — esses vêm do módulo de regras
(seção 8), nunca inventados aqui.

Pontos de monitoramento: como a API exige coordenadas específicas (não
há um "modo Brasil inteiro"), usamos uma lista de pontos de referência em
grandes bacias brasileiras, mantida no banco (tabela
`pontos_monitoramento_hidrologico`, ver `app/utils/pontos_monitoramento_hidrologico.py`
para o cache carregado no startup) — não hardcoded aqui. Esta lista deve
ser expandida/validada com dados hidrográficos oficiais (ANA — Agência
Nacional de Águas) antes de qualquer uso além de demonstração acadêmica.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.integrations.base_integration import BaseIntegration, ColetaResultado
from app.utils.brazil_boundary import validate_point_in_brazil
from app.utils.pontos_monitoramento_hidrologico import PONTOS_MONITORAMENTO_CACHE

logger = logging.getLogger(__name__)

FLOOD_API_URL = "https://flood-api.open-meteo.com/v1/flood"


class OpenMeteoFloodIntegration(BaseIntegration):
    fonte_codigo = "open_meteo_flood"
    fonte_nome = "Open-Meteo Flood API — Indicadores Hidrológicos"

    def is_configured(self) -> bool:
        # A API funciona sem chave no plano gratuito; consideramos "configurada"
        # por padrão, mas registramos se uma chave comercial foi definida.
        return True

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    async def _fetch_json(self, client: httpx.AsyncClient, params: dict) -> dict:
        resp = await client.get(FLOOD_API_URL, params=params)
        resp.raise_for_status()
        return resp.json()

    async def coletar(self, past_days: int = 30, forecast_days: int = 14) -> ColetaResultado:
        registros = []
        erros = []

        async with httpx.AsyncClient(timeout=30.0) as client:
            for ponto in PONTOS_MONITORAMENTO_CACHE:
                validacao = validate_point_in_brazil(ponto["lat"], ponto["lon"])
                if not validacao["is_valid"]:
                    continue

                params = {
                    "latitude": ponto["lat"],
                    "longitude": ponto["lon"],
                    "daily": "river_discharge",
                    "past_days": past_days,
                    "forecast_days": forecast_days,
                }
                if settings.OPEN_METEO_FLOOD_API_KEY:
                    params["apikey"] = settings.OPEN_METEO_FLOOD_API_KEY

                try:
                    data = await self._fetch_json(client, params)
                except httpx.HTTPStatusError as exc:
                    erros.append(f"{ponto['nome']}: HTTP {exc.response.status_code}")
                    continue
                except httpx.TransportError as exc:
                    erros.append(f"{ponto['nome']}: falha de rede ({exc})")
                    continue

                daily = data.get("daily", {})
                datas = daily.get("time", [])
                vazoes = daily.get("river_discharge", [])
                hoje = datetime.now(timezone.utc).date()

                for data_str, vazao in zip(datas, vazoes):
                    if vazao is None:
                        continue
                    try:
                        data_ref = datetime.strptime(data_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                    except ValueError:
                        continue

                    tipo_dado = "previsao" if data_ref.date() > hoje else "observado"

                    registros.append({
                        "latitude": ponto["lat"],
                        "longitude": ponto["lon"],
                        "nome_ponto_monitoramento": ponto["nome"],
                        "data_referencia": data_ref,
                        "tipo_dado": tipo_dado,
                        "vazao_m3s": float(vazao),
                        "unidade": "m3/s",
                        "modelo_origem": data.get("daily_units", {}).get("river_discharge", "unknown_model"),
                        "estado": ponto["estado"],
                        "bacia_hidrografica": ponto["bacia"],
                        "geo_validation_method": validacao["method"],
                        "fonte_codigo": self.fonte_codigo,
                        "dados_brutos": {"raw_value": vazao, "raw_date": data_str},
                    })

        if not registros and erros:
            return ColetaResultado(
                sucesso=False,
                erro="; ".join(erros),
                fonte_codigo=self.fonte_codigo,
            )

        logger.info(
            "Open-Meteo Flood: %d registros coletados de %d pontos (%d erros parciais)",
            len(registros), len(PONTOS_MONITORAMENTO_CACHE), len(erros),
        )
        return ColetaResultado(sucesso=True, registros=registros, fonte_codigo=self.fonte_codigo)
