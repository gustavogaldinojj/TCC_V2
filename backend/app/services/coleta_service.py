"""
Serviço de coleta: orquestra as integrações externas, persiste os
resultados e registra o histórico de execução (seção 13).

Uma falha em uma fonte NÃO deve impedir a coleta das demais — cada
integração é executada de forma isolada e com seu próprio tratamento
de erro.
"""
import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.integrations.nasa_firms import NasaFirmsIntegration
from app.integrations.open_meteo_flood import OpenMeteoFloodIntegration
from app.integrations.global_forest_watch import GlobalForestWatchIntegration
from app.integrations.open_meteo_clima import OpenMeteoClimaIntegration
from app.repositories.coleta_repository import bulk_upsert_ignore_duplicates, bulk_upsert_update
from app.models.models import (
    FocoCalor, RegistroHidrologico, AlertaDesmatamento, RegistroMeteorologico,
    DataSource, ColetaExecucao,
)

logger = logging.getLogger(__name__)

# Referência às tarefas em segundo plano (o asyncio só guarda referência fraca).
_TAREFAS_EM_SEGUNDO_PLANO: set[asyncio.Task] = set()

INTEGRATIONS = {
    "nasa_firms": (NasaFirmsIntegration(), FocoCalor),
    "open_meteo_flood": (OpenMeteoFloodIntegration(), RegistroHidrologico),
    "global_forest_watch": (GlobalForestWatchIntegration(), AlertaDesmatamento),
    "open_meteo_clima": (OpenMeteoClimaIntegration(), RegistroMeteorologico),
}

# Fontes com dados de previsão: em conflito, a linha existente é
# atualizada (constraint, campos) em vez de ignorada — senão a previsão
# de uma data ficaria congelada no valor da primeira coleta.
UPSERT_ATUALIZANDO = {
    "open_meteo_flood": ("uq_hidro_dedup", ["vazao_m3s", "dados_brutos"]),
    "open_meteo_clima": (
        "uq_meteo_dedup",
        [
            "tipo_dado", "temp_max_c", "temp_min_c", "precipitacao_mm", "rajada_vento_kmh",
            "umidade_min_pct", "dados_brutos",
        ],
    ),
}


async def executar_coleta(db: Session, fonte_codigo: str, manual: bool = False) -> ColetaExecucao:
    if fonte_codigo not in INTEGRATIONS:
        raise ValueError(f"Fonte desconhecida: {fonte_codigo}")

    integration, model = INTEGRATIONS[fonte_codigo]

    execucao = ColetaExecucao(
        fonte_codigo=fonte_codigo,
        iniciado_em=datetime.now(timezone.utc),
        disparado_manualmente=manual,
    )
    db.add(execucao)
    db.commit()
    db.refresh(execucao)

    fonte = db.query(DataSource).filter_by(codigo=fonte_codigo).first()
    if fonte is None:
        fonte = DataSource(codigo=fonte_codigo, nome=integration.fonte_nome)
        db.add(fonte)

    fonte.ultima_coleta_tentativa = datetime.now(timezone.utc)
    fonte.status = "configurada" if integration.is_configured() else "nao_configurada"

    try:
        resultado = await integration.coletar()

        if not resultado.sucesso:
            execucao.sucesso = False
            execucao.mensagem_erro = resultado.erro
            fonte.ultimo_erro = resultado.erro
            fonte.status = "erro" if integration.is_configured() else "nao_configurada"
            logger.warning("Coleta falhou para %s: %s", fonte_codigo, resultado.erro)
        else:
            if fonte_codigo in UPSERT_ATUALIZANDO:
                constraint, campos = UPSERT_ATUALIZANDO[fonte_codigo]
                novos, duplicados = bulk_upsert_update(db, model, resultado.registros, constraint, campos)
            else:
                novos, duplicados = bulk_upsert_ignore_duplicates(db, model, resultado.registros)
            execucao.sucesso = True
            execucao.registros_coletados = len(resultado.registros)
            execucao.registros_novos = novos
            execucao.registros_duplicados = duplicados
            fonte.ultima_coleta_sucesso = datetime.now(timezone.utc)
            fonte.ultimo_erro = None
            logger.info(
                "Coleta concluída para %s: %d novos, %d duplicados",
                fonte_codigo, novos, duplicados,
            )
    except Exception as exc:  # nunca deixar uma exceção derrubar as demais coletas
        logger.exception("Erro inesperado na coleta de %s", fonte_codigo)
        execucao.sucesso = False
        execucao.mensagem_erro = str(exc)
        fonte.ultimo_erro = str(exc)
        fonte.status = "erro"

    execucao.finalizado_em = datetime.now(timezone.utc)
    db.commit()

    if fonte_codigo == "global_forest_watch" and execucao.sucesso:
        # Em segundo plano e numa thread: são segundos de CPU, e nem o loop do
        # backend nem quem pediu a coleta (ex.: coleta manual) devem esperar.
        tarefa = asyncio.create_task(asyncio.to_thread(aquecer_cache_desmatamento))
        _TAREFAS_EM_SEGUNDO_PLANO.add(tarefa)
        tarefa.add_done_callback(_TAREFAS_EM_SEGUNDO_PLANO.discard)
    return execucao


def aquecer_cache_desmatamento() -> None:
    """Pré-calcula o gráfico de desmatamento (Brasil e macrorregiões) logo
    após uma coleta nova da GFW. Sem isso, a primeira pessoa a abrir a página
    de cada região esperaria ~15s pelo cálculo da concentração acumulada."""
    from app.bots.bot_desmatamento import BotDesmatamento
    from app.core.database import SessionLocal
    from app.utils.regioes_brasil import REGIOES_BBOX_CACHE

    db = SessionLocal()
    try:
        for regiao in [None, *REGIOES_BBOX_CACHE]:
            BotDesmatamento().analisar(db, regiao=regiao)
        logger.info("Cache do gráfico de desmatamento pré-calculado (%d regiões).", len(REGIOES_BBOX_CACHE) + 1)
    except Exception:
        logger.exception("Falha ao pré-calcular o cache do gráfico de desmatamento (isolado)")
    finally:
        db.close()


async def executar_todas_coletas(db: Session) -> list[ColetaExecucao]:
    """Executa a coleta de todas as fontes, isoladamente. Usado pelo scheduler."""
    resultados = []
    for fonte_codigo in INTEGRATIONS:
        resultado = await executar_coleta(db, fonte_codigo)
        resultados.append(resultado)
    return resultados
