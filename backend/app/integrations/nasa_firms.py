"""
Integração com a API pública da NASA FIRMS (Fire Information for Resource
Management System) — focos de calor por satélite.

Documentação oficial: https://firms.modaps.eosdis.nasa.gov/api/

Esta integração usa o endpoint de "area" do FIRMS API v4, que retorna CSV
com detecções recentes (NRT) para uma bounding box e um produto (satélite),
nas últimas N dias (1 a 10, conforme a API).

Endpoint real (documentado publicamente):
https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{AREA}/{DAY_RANGE}

Onde:
  - SOURCE: produto do satélite, ex. "VIIRS_SNPP_NRT", "MODIS_NRT"
  - AREA: bounding box "min_lon,min_lat,max_lon,max_lat" ou "world"
  - DAY_RANGE: 1-10

Nenhum endpoint, parâmetro ou produto foi inventado: os nomes de produto
seguem exatamente a nomenclatura publicada pela NASA FIRMS.
"""
from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timezone

import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.integrations.base_integration import BaseIntegration, ColetaResultado
from app.utils.brazil_boundary import validate_point_in_brazil, BRAZIL_BBOX
from app.utils.estados_brasil import resolver_estado_por_coordenada

logger = logging.getLogger(__name__)

FIRMS_BASE_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv"

# Produto padrão: VIIRS NOAA-21 NRT, com boa resolução espacial (375m) e cobertura
# recente. Outros produtos válidos: "MODIS_NRT", "VIIRS_NOAA20_NRT", "VIIRS_SNPP_NRT".
# Obs.: o VIIRS_SNPP_NRT parou de publicar dados em 2026-11-02 (ver
# /api/data_availability/csv/{MAP_KEY}/ALL) e passou a retornar CSV vazio.
DEFAULT_PRODUCT = "VIIRS_NOAA21_NRT"


class NasaFirmsIntegration(BaseIntegration):
    fonte_codigo = "nasa_firms"
    fonte_nome = "NASA FIRMS — Focos de Calor"

    def is_configured(self) -> bool:
        return bool(settings.NASA_FIRMS_MAP_KEY)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=20),
        retry=retry_if_exception_type((httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    async def _fetch_csv(self, url: str) -> str:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.text

    async def coletar(self, day_range: int = 3, product: str = DEFAULT_PRODUCT) -> ColetaResultado:
        if not self.is_configured():
            return self.status_nao_configurada(
                "Defina NASA_FIRMS_MAP_KEY no .env. Obtenha a chave em "
                "https://firms.modaps.eosdis.nasa.gov/api/map_key/"
            )

        area = (
            f"{BRAZIL_BBOX['min_lon']},{BRAZIL_BBOX['min_lat']},"
            f"{BRAZIL_BBOX['max_lon']},{BRAZIL_BBOX['max_lat']}"
        )
        url = f"{FIRMS_BASE_URL}/{settings.NASA_FIRMS_MAP_KEY}/{product}/{area}/{day_range}"

        try:
            csv_text = await self._fetch_csv(url)
        except httpx.HTTPStatusError as exc:
            return ColetaResultado(
                sucesso=False,
                erro=f"NASA FIRMS retornou HTTP {exc.response.status_code}",
                fonte_codigo=self.fonte_codigo,
            )
        except httpx.TransportError as exc:
            return ColetaResultado(
                sucesso=False,
                erro=f"Falha de rede ao acessar NASA FIRMS: {exc}",
                fonte_codigo=self.fonte_codigo,
            )

        if csv_text.strip().lower().startswith(("invalid", "error")):
            return ColetaResultado(
                sucesso=False,
                erro=f"NASA FIRMS retornou erro no corpo da resposta: {csv_text[:200]}",
                fonte_codigo=self.fonte_codigo,
            )

        registros = []
        rejeitados_fora_brasil = 0
        reader = csv.DictReader(io.StringIO(csv_text))
        for row in reader:
            try:
                lat = float(row["latitude"])
                lon = float(row["longitude"])
            except (KeyError, ValueError):
                continue

            validacao = validate_point_in_brazil(lat, lon)
            if not validacao["is_valid"]:
                rejeitados_fora_brasil += 1
                continue

            data_str = row.get("acq_date", "")
            hora_str = row.get("acq_time", "0000").zfill(4)
            try:
                data_hora = datetime.strptime(
                    f"{data_str} {hora_str}", "%Y-%m-%d %H%M"
                ).replace(tzinfo=timezone.utc)
            except ValueError:
                continue

            registros.append({
                "latitude": lat,
                "longitude": lon,
                "data_hora_deteccao": data_hora,
                "satelite": row.get("satellite"),
                "instrumento": row.get("instrument"),
                "confianca": row.get("confidence"),
                "frp": float(row["frp"]) if row.get("frp") else None,
                "geo_validation_method": validacao["method"],
                "estado": resolver_estado_por_coordenada(lat, lon),
                "fonte_codigo": self.fonte_codigo,
                "dados_brutos": dict(row),
            })

        logger.info(
            "NASA FIRMS: %d registros válidos, %d rejeitados por estarem fora do Brasil",
            len(registros), rejeitados_fora_brasil,
        )

        return ColetaResultado(sucesso=True, registros=registros, fonte_codigo=self.fonte_codigo)
