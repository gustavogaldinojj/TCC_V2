"""
Integração com o Global Forest Watch (GFW) Data API — alertas de perda
de cobertura florestal.

Documentação: https://data.globalforestwatch.org/api/search/definition/
Portal de cadastro de API key: https://www.globalforestwatch.org/help/developers/

IMPORTANTE (transparência exigida na seção 5.3 do escopo):
A GFW Data API exige uma API key emitida mediante cadastro
(https://data-api.globalforestwatch.org/), obtida via um fluxo de
autenticação por aplicação (sign-up + API key), e as consultas são
feitas por dataset versionado usando uma sintaxe do tipo SQL sobre
endpoints REST, por exemplo:

    POST https://data-api.globalforestwatch.org/dataset/{dataset}/{version}/query/json
        Body JSON: {"sql": "SELECT * FROM data WHERE ..."}

(A API exige POST com o SQL no corpo JSON — uma requisição GET com o SQL
na querystring é rejeitada com redirecionamento/403 pela borda da GFW.)

O dataset mais relevante para alertas de perda de cobertura florestal é
o "gfw_integrated_alerts" (alertas integrados de desmatamento por
satélite). Esta implementação NÃO inventa parâmetros: ela usa a
sintaxe documentada publicamente pela GFW, mas só executa a consulta
se uma GFW_API_KEY estiver configurada. Sem a chave, a integração
retorna status "não configurada" de forma explícita, como exigido —
em vez de simular dados.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.integrations.base_integration import BaseIntegration, ColetaResultado
from app.utils.brazil_boundary import validate_point_in_brazil

logger = logging.getLogger(__name__)

GFW_DATA_API_BASE = "https://data-api.globalforestwatch.org"
DATASET = "gfw_integrated_alerts"
DATASET_VERSION = "latest"

# Bounding box da Amazônia Legal (delimitação oficial brasileira, mesma
# região usada pelo PRODES/DETER do INPE) — usada em vez do Brasil inteiro
# porque uma consulta raster-tile sobre todo o país excede o timeout da
# GFW Data API. É também a área onde a grande maioria dos alertas de
# desmatamento do país realmente ocorre.
AMAZONIA_LEGAL_BBOX = {
    "min_lat": -18.04,
    "max_lat": 5.27,
    "min_lon": -73.99,
    "max_lon": -44.0,
}


class GlobalForestWatchIntegration(BaseIntegration):
    fonte_codigo = "global_forest_watch"
    fonte_nome = "Global Forest Watch — Alertas de Desmatamento"

    def is_configured(self) -> bool:
        return bool(settings.GFW_API_KEY)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    async def _fetch_json(self, client: httpx.AsyncClient, url: str, sql: str, geometry: dict) -> dict:
        resp = await client.post(url, json={"sql": sql, "geometry": geometry})
        resp.raise_for_status()
        return resp.json()

    async def coletar(self, dias_retroativos: int = 7) -> ColetaResultado:
        if not self.is_configured():
            return self.status_nao_configurada(
                "Defina GFW_API_KEY no .env. Cadastre-se em "
                "https://data-api.globalforestwatch.org/ para obter uma chave. "
                "Sem a chave, esta integração permanece inativa — nenhum dado "
                "de desmatamento é simulado."
            )

        data_limite = (datetime.now(timezone.utc) - timedelta(days=dias_retroativos)).strftime("%Y-%m-%d")

        # "gfw_integrated_alerts" é um dataset raster-tile: o filtro espacial é
        # feito via um campo "geometry" (GeoJSON) na requisição, não via WHERE
        # latitude/longitude no SQL — e a tabela consultável se chama "results",
        # não "data" (nomes documentados pela GFW para esse tipo de dataset).
        sql = (
            "SELECT latitude, longitude, gfw_integrated_alerts__date, "
            "gfw_integrated_alerts__confidence "
            f"FROM results WHERE gfw_integrated_alerts__date >= '{data_limite}' "
            "LIMIT 10000"
        )
        geometry = {
            "type": "Polygon",
            "coordinates": [[
                [AMAZONIA_LEGAL_BBOX["min_lon"], AMAZONIA_LEGAL_BBOX["min_lat"]],
                [AMAZONIA_LEGAL_BBOX["max_lon"], AMAZONIA_LEGAL_BBOX["min_lat"]],
                [AMAZONIA_LEGAL_BBOX["max_lon"], AMAZONIA_LEGAL_BBOX["max_lat"]],
                [AMAZONIA_LEGAL_BBOX["min_lon"], AMAZONIA_LEGAL_BBOX["max_lat"]],
                [AMAZONIA_LEGAL_BBOX["min_lon"], AMAZONIA_LEGAL_BBOX["min_lat"]],
            ]],
        }

        url = f"{GFW_DATA_API_BASE}/dataset/{DATASET}/{DATASET_VERSION}/query/json"
        headers = {
            "x-api-key": settings.GFW_API_KEY,
            "Origin": settings.GFW_ORIGIN_HEADER,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0, headers=headers, follow_redirects=True) as client:
                data = await self._fetch_json(client, url, sql, geometry)
        except httpx.HTTPStatusError as exc:
            return ColetaResultado(
                sucesso=False,
                erro=(
                    f"Global Forest Watch retornou HTTP {exc.response.status_code}: "
                    f"{exc.response.text[:500]}. Verifique se a GFW_API_KEY é válida "
                    "e se o domínio configurado em GFW_ORIGIN_HEADER está cadastrado "
                    "nos 'domains' permitidos dessa chave na conta GFW."
                ),
                fonte_codigo=self.fonte_codigo,
            )
        except httpx.TransportError as exc:
            return ColetaResultado(
                sucesso=False,
                erro=f"Falha de rede ao acessar Global Forest Watch: {exc}",
                fonte_codigo=self.fonte_codigo,
            )

        registros = []
        for row in data.get("data", []):
            try:
                lat = float(row["latitude"])
                lon = float(row["longitude"])
            except (KeyError, ValueError, TypeError):
                continue

            validacao = validate_point_in_brazil(lat, lon)
            if not validacao["is_valid"]:
                continue

            data_alerta_str = row.get("gfw_integrated_alerts__date")
            try:
                data_alerta = datetime.strptime(data_alerta_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue

            registros.append({
                "latitude": lat,
                "longitude": lon,
                "data_alerta": data_alerta,
                "tipo_alerta": "integrated_deforestation_alert",
                "dataset": f"{DATASET}/{DATASET_VERSION}",
                "resolucao_metros": 10.0,  # resolução documentada do gfw_integrated_alerts
                "geo_validation_method": validacao["method"],
                "fonte_codigo": self.fonte_codigo,
                "dados_brutos": dict(row),
            })

        logger.info("Global Forest Watch: %d alertas coletados no Brasil", len(registros))
        return ColetaResultado(sucesso=True, registros=registros, fonte_codigo=self.fonte_codigo)
