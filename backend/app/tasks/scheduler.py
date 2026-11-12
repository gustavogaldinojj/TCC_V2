"""
Agendador de coletas periódicas (seção 13), desacoplado das requisições
de usuários — roda em background dentro do processo do backend.
"""
import asyncio
import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.core.config import settings
from app.core.database import SessionLocal
from app.services.coleta_service import executar_coleta, INTEGRATIONS
from app.services.alerta_service import avaliar_riscos_por_estado

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()

INTERVALOS_MIN = {
    "nasa_firms": settings.COLETA_INTERVALO_QUEIMADAS_MIN,
    "open_meteo_flood": settings.COLETA_INTERVALO_HIDROLOGIA_MIN,
    "global_forest_watch": settings.COLETA_INTERVALO_DESMATAMENTO_MIN,
    "open_meteo_clima": settings.COLETA_INTERVALO_CLIMA_MIN,
}


async def _job_coleta(fonte_codigo: str):
    db = SessionLocal()
    try:
        await executar_coleta(db, fonte_codigo)
    except Exception:
        logger.exception("Job de coleta falhou para %s (isolado, não afeta as demais fontes)", fonte_codigo)
    finally:
        db.close()


async def _job_alertas():
    db = SessionLocal()
    try:
        await avaliar_riscos_por_estado(db)
    except Exception:
        logger.exception("Job de alertas por estado falhou (isolado, não afeta as coletas)")
    finally:
        db.close()


def iniciar_scheduler():
    for fonte_codigo in INTEGRATIONS:
        intervalo = INTERVALOS_MIN.get(fonte_codigo, 60)
        scheduler.add_job(
            _job_coleta,
            "interval",
            minutes=intervalo,
            args=[fonte_codigo],
            id=f"coleta_{fonte_codigo}",
            replace_existing=True,
        )
        logger.info("Job agendado: coleta de %s a cada %d minutos", fonte_codigo, intervalo)

    scheduler.add_job(
        _job_alertas,
        "interval",
        minutes=settings.COLETA_INTERVALO_ALERTAS_MIN,
        id="avaliacao_alertas_estado",
        replace_existing=True,
    )
    logger.info(
        "Job agendado: avaliação de alertas por estado a cada %d minutos",
        settings.COLETA_INTERVALO_ALERTAS_MIN,
    )
    scheduler.start()


def parar_scheduler():
    scheduler.shutdown(wait=False)
