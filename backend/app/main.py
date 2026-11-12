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
    mapa, fontes, chat, admin, relatorios, sensores, regioes, auth, usuarios, alertas,
)
from app.tasks.scheduler import iniciar_scheduler, parar_scheduler
from app.models.models import (
    DataSource, RegraRisco, RegiaoGeografica, FocoCalor, AlertaDesmatamento,
    PontoMonitoramentoHidrologico, PontoMonitoramentoClima, Usuario, SensorConfig,
)
from app.services.regras_risco_seed import REGRAS_SEED
from app.services.regioes_geograficas_seed import REGIOES_GEOGRAFICAS_SEED
from app.services.pontos_monitoramento_seed import PONTOS_MONITORAMENTO_SEED
from app.services.pontos_clima_seed import PONTOS_CLIMA_SEED
from app.services.email_service import email_configurado
from app.services.coleta_service import executar_todas_coletas
from app.utils import (
    regioes_brasil, estados_brasil, pontos_monitoramento_hidrologico, pontos_monitoramento_clima,
)
from sqlalchemy import update

configure_logging()
logger = logging.getLogger(__name__)


def _seed_dados_iniciais():
    """Popula fontes de dados e regras de risco na primeira subida (idempotente)."""
    db = SessionLocal()
    try:
        fontes_iniciais = [
            ("nasa_firms", "NASA FIRMS — Focos de Calor", "https://firms.modaps.eosdis.nasa.gov/api/"),
            ("open_meteo_flood", "Open-Meteo Flood API", "https://open-meteo.com/en/docs/flood-api"),
            ("open_meteo_clima", "Open-Meteo Forecast API — Clima", "https://open-meteo.com/en/docs"),
            ("global_forest_watch", "Global Forest Watch", "https://data.globalforestwatch.org/api/search/definition/"),
            ("sensor_nivel_agua", "Sensor ESP32 — Nível de Água", None),
            ("email_alertas", "E-mail de Alertas (SMTP / Resend)", "https://resend.com/docs"),
        ]
        for codigo, nome, url in fontes_iniciais:
            if not db.query(DataSource).filter_by(codigo=codigo).first():
                status_inicial = (
                    settings.integration_status(settings.RESEND_API_KEY)
                    if codigo == "email_alertas" else "nao_configurada"
                )
                db.add(DataSource(codigo=codigo, nome=nome, url_documentacao=url, status=status_inicial))

        # Status do e-mail reflete o .env a cada subida (credenciais podem
        # ter sido adicionadas/removidas desde a última vez).
        fonte_email = db.query(DataSource).filter_by(codigo="email_alertas").first()
        if fonte_email is not None:
            fonte_email.status = "configurada" if email_configurado() else "nao_configurada"

        for regra in REGRAS_SEED:
            existe = (
                db.query(RegraRisco)
                .filter_by(codigo=regra["codigo"], versao=regra["versao"])
                .first()
            )
            if not existe:
                db.add(RegraRisco(**regra))

        for regiao in REGIOES_GEOGRAFICAS_SEED:
            if not db.query(RegiaoGeografica).filter_by(codigo=regiao["codigo"]).first():
                db.add(RegiaoGeografica(**regiao))

        for ponto in PONTOS_MONITORAMENTO_SEED:
            if not db.query(PontoMonitoramentoHidrologico).filter_by(nome=ponto["nome"]).first():
                db.add(PontoMonitoramentoHidrologico(**ponto))

        for ponto in PONTOS_CLIMA_SEED:
            if not db.query(PontoMonitoramentoClima).filter_by(nome=ponto["nome"]).first():
                db.add(PontoMonitoramentoClima(**ponto))

        db.commit()
        logger.info("Seed inicial de fontes, regras de risco, regiões geográficas e pontos hidrológicos concluído.")
    except Exception:
        logger.exception("Falha ao popular dados iniciais (seed)")
        db.rollback()
    finally:
        db.close()


def _promover_admin_inicial():
    """Promove a conta de ADMIN_EMAIL_INICIAL a admin, se ela já existir
    (idempotente) — único jeito de nascer o primeiro admin, já que o
    cadastro é aberto e não há fluxo de "promover a si mesmo". Não cria a
    conta sozinho: a pessoa precisa se registrar normalmente primeiro."""
    if not settings.ADMIN_EMAIL_INICIAL:
        return
    db = SessionLocal()
    try:
        usuario = db.query(Usuario).filter_by(email=settings.ADMIN_EMAIL_INICIAL).first()
        if usuario and not usuario.is_admin:
            usuario.is_admin = True
            db.commit()
            logger.info("Conta %s promovida a admin (ADMIN_EMAIL_INICIAL).", settings.ADMIN_EMAIL_INICIAL)
        if usuario:
            # Sensor criado antes de existir conta (cadastro antigo, por token
            # administrativo) fica sem dono: passa para o admin inicial.
            sem_dono = db.query(SensorConfig).filter(SensorConfig.usuario_id.is_(None)).all()
            for sensor in sem_dono:
                sensor.usuario_id = usuario.id
            if sem_dono:
                db.commit()
                logger.info("%d sensor(es) sem dono atribuído(s) a %s.", len(sem_dono), settings.ADMIN_EMAIL_INICIAL)
    except Exception:
        logger.exception("Falha ao promover admin inicial")
        db.rollback()
    finally:
        db.close()


def _backfill_estados_registros_existentes(db):
    """Preenche o campo `estado` de focos de calor e alertas de desmatamento
    já coletados antes desta funcionalidade existir (idempotente: só afeta
    linhas com estado ainda NULL)."""
    estados_ordenados = estados_brasil.estados_ordenados_por_area()
    if not estados_ordenados:
        return
    for model in (FocoCalor, AlertaDesmatamento):
        for codigo, bbox in estados_ordenados:
            db.execute(
                update(model)
                .where(model.estado.is_(None))
                .where(model.latitude >= bbox["min_lat"])
                .where(model.latitude <= bbox["max_lat"])
                .where(model.longitude >= bbox["min_lon"])
                .where(model.longitude <= bbox["max_lon"])
                .values(estado=codigo)
            )
    db.commit()


def _carregar_caches_geograficos_e_backfill():
    """Carrega em memória os bboxes de macrorregião/estado (recém-semeados)
    e preenche `estado` em registros antigos. Deve rodar após o seed e
    antes de qualquer coleta."""
    db = SessionLocal()
    try:
        regioes_brasil.carregar_cache(db)
        estados_brasil.carregar_cache(db)
        pontos_monitoramento_hidrologico.carregar_cache(db)
        pontos_monitoramento_clima.carregar_cache(db)
        _backfill_estados_registros_existentes(db)
        logger.info("Cache de regiões/estados/pontos hidrológicos carregado e backfill de UF concluído.")
    except Exception:
        logger.exception("Falha ao carregar cache geográfico / backfill de UF")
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
    _promover_admin_inicial()
    _carregar_caches_geograficos_e_backfill()
    asyncio.create_task(_coleta_inicial())
    iniciar_scheduler()
    yield
    parar_scheduler()
    logger.info("Encerrando EcoSmart Monitor")


app = FastAPI(
    title="EcoSmart Monitor API",
    description="Plataforma de monitoramento ambiental do Brasil — queimadas, hidrologia, desmatamento e clima.",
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
app.include_router(regioes.router, prefix=PREFIX, tags=["regioes"])
app.include_router(auth.router, prefix=PREFIX, tags=["auth"])
app.include_router(usuarios.router, prefix=PREFIX, tags=["usuarios"])
app.include_router(alertas.router, prefix=PREFIX, tags=["alertas"])


@app.get("/")
def root():
    return {
        "app": "EcoSmart Monitor",
        "docs": "/docs",
        "health": f"{PREFIX}/health",
    }
