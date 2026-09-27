import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.logging_config import configure_logging
from app.core.database import SessionLocal
from app.api.v1 import (
    health, dashboard, queimadas, hidrologia, desmatamento,
    mapa, fontes, chat, admin, relatorios, sensores,
)
from app.tasks.scheduler import iniciar_scheduler, parar_scheduler
from app.models.models import DataSource, RegraRisco
from app.services.regras_risco_seed import REGRAS_SEED
from app.services.coleta_service import executar_todas_coletas

configure_logging()
logger = logging.getLogger(__name__)


def _seed_dados_iniciais():
    """Popula fontes de dados e regras de risco na primeira subida (idempotente)."""
    db = SessionLocal()
    try:
        fontes_iniciais = [
            ("nasa_firms", "NASA FIRMS — Focos de Calor", "https://firms.modaps.eosdis.nasa.gov/api/"),
            ("open_meteo_flood", "Open-Meteo Flood API", "https://open-meteo.com/en/docs/flood-api"),
            ("global_forest_watch", "Global Forest Watch", "https://data.globalforestwatch.org/api/search/definition/"),
            ("sensor_nivel_agua", "Sensor ESP32 — Nível de Água", None),
        ]
        for codigo, nome, url in fontes_iniciais:
            if not db.query(DataSource).filter_by(codigo=codigo).first():
                db.add(DataSource(codigo=codigo, nome=nome, url_documentacao=url, status="nao_configurada"))

        for regra in REGRAS_SEED:
            existe = (
                db.query(RegraRisco)
                .filter_by(codigo=regra["codigo"], versao=regra["versao"])
                .first()
            )
            if not existe:
                db.add(RegraRisco(**regra))

        db.commit()
        logger.info("Seed inicial de fontes e regras de risco concluído.")
    except Exception:
        logger.exception("Falha ao popular dados iniciais (seed)")
        db.rollback()
    finally:
        db.close()


async def _coleta_inicial():
    """Popula os dados assim que o backend sobe, sem esperar o primeiro
    intervalo do scheduler (roda em background, não bloqueia o startup)."""
    db = SessionLocal()
    try:
        await executar_todas_coletas(db)
    except Exception:
        logger.exception("Falha ao executar coleta inicial na subida do backend")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Iniciando EcoSmart Monitor (ambiente=%s)", settings.APP_ENV)
    _seed_dados_iniciais()
    asyncio.create_task(_coleta_inicial())
    iniciar_scheduler()
    yield
    parar_scheduler()
    logger.info("Encerrando EcoSmart Monitor")


app = FastAPI(
    title="EcoSmart Monitor API",
    description="Plataforma de monitoramento ambiental do Brasil — queimadas, hidrologia e desmatamento.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PREFIX = "/api/v1"
app.include_router(health.router, prefix=PREFIX, tags=["health"])
app.include_router(dashboard.router, prefix=PREFIX, tags=["dashboard"])
app.include_router(queimadas.router, prefix=PREFIX, tags=["queimadas"])
app.include_router(hidrologia.router, prefix=PREFIX, tags=["hidrologia"])
app.include_router(desmatamento.router, prefix=PREFIX, tags=["desmatamento"])
app.include_router(mapa.router, prefix=PREFIX, tags=["mapa"])
app.include_router(fontes.router, prefix=PREFIX, tags=["fontes"])
app.include_router(chat.router, prefix=PREFIX, tags=["chat"])
app.include_router(admin.router, prefix=PREFIX, tags=["admin"])
app.include_router(relatorios.router, prefix=PREFIX, tags=["relatorios"])
app.include_router(sensores.router, prefix=PREFIX, tags=["sensores"])


@app.get("/")
def root():
    return {
        "app": "EcoSmart Monitor",
        "docs": "/docs",
        "health": f"{PREFIX}/health",
    }
