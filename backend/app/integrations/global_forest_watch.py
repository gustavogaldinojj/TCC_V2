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
        Body JSON: {"sql": "SELECT * FROM results WHERE ...", "geometry": {...}}

(A API exige POST com o SQL no corpo JSON — uma requisição GET com o SQL
na querystring é rejeitada com redirecionamento/403 pela borda da GFW.
"gfw_integrated_alerts" é um dataset raster-tile: o filtro espacial é
feito via um campo "geometry" GeoJSON, não via WHERE latitude/longitude.)

Uma única consulta cobrindo o Brasil inteiro de uma vez excede o timeout
da GFW para esse dataset — por isso a coleta é dividida em 5 consultas
menores (uma por região do Brasil, rodadas em paralelo), reaproveitando
as mesmas bounding boxes usadas pelo filtro de região do resto da API
(app.utils.regioes_brasil). Uma região que falhar isoladamente não
derruba as demais — mesmo princípio de isolamento de falha que o projeto
já aplica entre fontes diferentes (coleta_service.py), aqui aplicado
dentro de uma única fonte.

O dataset mais relevante para alertas de perda de cobertura florestal é
o "gfw_integrated_alerts" (alertas integrados de desmatamento por
satélite). Esta implementação NÃO inventa parâmetros: ela usa a
sintaxe documentada publicamente pela GFW, mas só executa a consulta
se uma GFW_API_KEY estiver configurada. Sem a chave, a integração
retorna status "não configurada" de forma explícita, como exigido —
em vez de simular dados.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone, timedelta

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.integrations.base_integration import BaseIntegration, ColetaResultado
from app.utils.brazil_boundary import validate_point_in_brazil
from app.utils.regioes_brasil import REGIOES_BBOX_CACHE, bbox_to_geojson_polygon
from app.utils.estados_brasil import resolver_estado_por_coordenada

logger = logging.getLogger(__name__)

GFW_DATA_API_BASE = "https://data-api.globalforestwatch.org"
DATASET = "gfw_integrated_alerts"
DATASET_VERSION = "latest"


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

    def _parse_registros(self, rows: list[dict]) -> list[dict]:
        registros = []
        for row in rows:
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
                "estado": resolver_estado_por_coordenada(lat, lon),
                "fonte_codigo": self.fonte_codigo,
                # Só o que não tem coluna própria: lat/lon/data já estão nas
                # colunas — repetir a linha inteira custava ~155 B por alerta
                # (centenas de milhares por mês) sem nenhum código lendo.
                "dados_brutos": {"confianca": row.get("gfw_integrated_alerts__confidence")},
            })
        return registros

    async def _coletar_regiao(
        self, client: httpx.AsyncClient, url: str, sql: str, nome_regiao: str, bbox: dict,
    ) -> tuple[str, list[dict] | None, str | None]:
        geometry = bbox_to_geojson_polygon(bbox)
        try:
            data = await self._fetch_json(client, url, sql, geometry)
        except httpx.HTTPStatusError as exc:
            return nome_regiao, None, f"HTTP {exc.response.status_code}: {exc.response.text[:300]}"
        except httpx.TransportError as exc:
            return nome_regiao, None, f"falha de rede: {exc}"

        return nome_regiao, self._parse_registros(data.get("data", [])), None

    async def coletar(self, dias_retroativos: int = 7) -> ColetaResultado:
        if not self.is_configured():
            return self.status_nao_configurada(
                "Defina GFW_API_KEY no .env. Cadastre-se em "
                "https://data-api.globalforestwatch.org/ para obter uma chave. "
                "Sem a chave, esta integração permanece inativa — nenhum dado "
                "de desmatamento é simulado."
            )

        data_limite = (datetime.now(timezone.utc) - timedelta(days=dias_retroativos)).strftime("%Y-%m-%d")
        sql = (
            "SELECT latitude, longitude, gfw_integrated_alerts__date, "
            "gfw_integrated_alerts__confidence "
            f"FROM results WHERE gfw_integrated_alerts__date >= '{data_limite}' "
            "LIMIT 10000"
        )

        url = f"{GFW_DATA_API_BASE}/dataset/{DATASET}/{DATASET_VERSION}/query/json"
        headers = {
            "x-api-key": settings.GFW_API_KEY,
            "Origin": settings.GFW_ORIGIN_HEADER,
        }

        async with httpx.AsyncClient(timeout=60.0, headers=headers, follow_redirects=True) as client:
            resultados = await asyncio.gather(*[
                self._coletar_regiao(client, url, sql, nome, bbox)
                for nome, bbox in REGIOES_BBOX_CACHE.items()
            ])

        registros: list[dict] = []
        falhas: list[str] = []
        for nome_regiao, registros_regiao, erro in resultados:
            if erro is not None:
                falhas.append(f"{nome_regiao} ({erro})")
                logger.warning("Global Forest Watch: falha ao coletar região '%s': %s", nome_regiao, erro)
            else:
                registros.extend(registros_regiao)

        if not registros and falhas:
            return ColetaResultado(
                sucesso=False,
                erro=(
                    "Falha em todas as regiões ao consultar Global Forest Watch: "
                    + "; ".join(falhas)
                ),
                fonte_codigo=self.fonte_codigo,
            )

        if falhas:
            logger.warning(
                "Global Forest Watch: %d região(ões) falharam e foram ignoradas (%s); "
                "demais regiões coletadas normalmente.",
                len(falhas), ", ".join(falhas),
            )

        logger.info("Global Forest Watch: %d alertas coletados no Brasil", len(registros))
        return ColetaResultado(sucesso=True, registros=registros, fonte_codigo=self.fonte_codigo)
