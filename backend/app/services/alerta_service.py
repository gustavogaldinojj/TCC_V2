"""
Avaliação de risco por estado + disparo de alerta por e-mail para os
usuários responsáveis (seção "alertas por responsabilidade regional").

Dois gatilhos:
 - `avaliar_riscos_por_estado`: roda periodicamente via
   `app/tasks/scheduler.py`, depois que a coleta mais recente já populou o
   banco — segue o mesmo princípio dos bots ("nunca chama API externa
   diretamente", só lê dados já persistidos). Cobre queimadas, hidrologia
   (incluindo previsão de cheia), desmatamento e clima.
 - `alertar_sensor_nivel_agua`: disparado na hora em que o ESP32 envia
   uma leitura acima do limiar (ver `api/v1/sensores.py`), sem esperar o
   próximo ciclo do job.
"""
from __future__ import annotations
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.base_bot import AnaliseBotResultado, ORDEM_RISCO
from app.bots.bot_queimadas import BotQueimadas
from app.bots.bot_hidrologico import BotHidrologico
from app.bots.bot_desmatamento import BotDesmatamento
from app.bots.bot_clima import BotClima
from app.bots.bot_sensor_nivel_agua import BotSensorNivelAgua
from app.core.database import SessionLocal
from app.models.models import (
    Usuario, ResponsabilidadeEstado, AlertaEnviado, ClassificacaoRisco, RiskLevel,
    LeituraNivelAgua,
)
from app.services.email_service import enviar_email, montar_email_alerta, montar_email_sensor
from app.utils.estados_brasil import resolver_estado_por_coordenada
from app.core.config import settings

logger = logging.getLogger(__name__)

CATEGORIAS = ["queimada", "hidrologia", "desmatamento", "clima"]
BOTS = {
    "queimada": BotQueimadas,
    "hidrologia": BotHidrologico,
    "desmatamento": BotDesmatamento,
    "clima": BotClima,
}
NIVEIS_QUE_ALERTAM = {RiskLevel.ALTO.value, RiskLevel.CRITICO.value}
# Bots cujo gráfico é caro e que o alerta não usa.
CATEGORIAS_SEM_GRAFICO = {"queimada", "desmatamento"}
CATEGORIA_SENSOR = "sensor_nivel_agua"


def _ultimo_alerta_recente(
    db: Session, usuario_id: str, estado: str, categoria: str, sensor_id: int | None = None,
) -> AlertaEnviado | None:
    """Alerta mais recente do mesmo (usuário, estado, categoria[, sensor])
    dentro da janela de cooldown, ou None."""
    limite = datetime.now(timezone.utc) - timedelta(hours=settings.ALERTA_COOLDOWN_HORAS)
    query = db.query(AlertaEnviado).filter(
        AlertaEnviado.usuario_id == usuario_id,
        AlertaEnviado.estado == estado,
        AlertaEnviado.categoria_ambiental == categoria,
        AlertaEnviado.enviado_em >= limite,
    )
    if sensor_id is not None:
        query = query.filter(AlertaEnviado.sensor_id == sensor_id)
    return query.order_by(AlertaEnviado.enviado_em.desc()).first()


def _deve_enviar(
    db: Session, usuario_id: str, estado: str, categoria: str, nivel: RiskLevel, sensor_id: int | None = None,
) -> bool:
    """Respeita o cooldown, exceto quando o risco PIOROU desde o último
    e-mail (ex.: ALTO -> CRÍTICO avisa na hora)."""
    ultimo = _ultimo_alerta_recente(db, usuario_id, estado, categoria, sensor_id)
    if ultimo is None:
        return True
    return ORDEM_RISCO[nivel] > ORDEM_RISCO[RiskLevel(ultimo.nivel_risco)]


async def _notificar_usuarios(
    db: Session,
    usuario_ids: list[str],
    estado: str,
    categoria: str,
    resultado: AnaliseBotResultado,
    nivel: RiskLevel,
    mensagem: tuple[str, str, str] | None = None,
    sensor_id: int | None = None,
) -> int:
    """Envia o e-mail de alerta a cada usuário elegível e registra o envio.
    `mensagem` = (assunto, texto, html) já montada, para alertas com e-mail
    próprio (ex.: sensor); senão usa o modelo genérico. Retorna quantos
    e-mails saíram."""
    assunto, corpo_texto, corpo_html = mensagem or montar_email_alerta(
        estado=estado,
        categoria=categoria,
        nivel_risco=nivel.value,
        resumo=resultado.resumo,
        limitacoes=resultado.limitacoes,
        fonte_dados=resultado.fonte_dados,
    )
    enviados = 0
    for usuario_id in dict.fromkeys(usuario_ids):  # remove duplicados, mantém a ordem
        if not _deve_enviar(db, usuario_id, estado, categoria, nivel, sensor_id):
            continue
        usuario = db.get(Usuario, usuario_id)
        if usuario is None or not usuario.ativo:
            continue

        if await enviar_email(usuario.email, assunto, corpo_texto, corpo_html):
            db.add(AlertaEnviado(
                usuario_id=usuario_id,
                estado=estado,
                categoria_ambiental=categoria,
                nivel_risco=nivel,
                resumo=resultado.resumo,
                sensor_id=sensor_id,
            ))
            db.commit()
            enviados += 1
    return enviados


def _interessados_por_estado_categoria(db: Session) -> dict[tuple[str, str], list[str]]:
    """{(estado, categoria): [usuario_id, ...]} — expande responsabilidades
    "todas as categorias" (categoria_ambiental=None) em todas as categorias."""
    responsabilidades = (
        db.query(ResponsabilidadeEstado)
        .join(Usuario, ResponsabilidadeEstado.usuario_id == Usuario.id)
        .filter(Usuario.ativo.is_(True))
        .all()
    )
    interessados: dict[tuple[str, str], list[str]] = {}
    for r in responsabilidades:
        categorias = [r.categoria_ambiental] if r.categoria_ambiental else CATEGORIAS
        for categoria in categorias:
            interessados.setdefault((r.estado, categoria), []).append(r.usuario_id)
    return interessados


async def avaliar_riscos_por_estado(db: Session) -> None:
    interessados = _interessados_por_estado_categoria(db)
    if not interessados:
        return

    for (estado, categoria), usuario_ids in interessados.items():
        bot_cls = BOTS.get(categoria)
        if bot_cls is None:
            continue

        opcoes = {"com_grafico": False} if categoria in CATEGORIAS_SEM_GRAFICO else {}
        try:
            # Análise é síncrona e pode levar segundos: numa thread, para o
            # job (que roda no loop do backend) não congelar a API enquanto isso.
            resultado = await asyncio.to_thread(bot_cls().analisar, db, regiao=estado, **opcoes)
        except Exception:
            logger.exception(
                "Falha ao avaliar risco de %s em %s para alertas (isolado, segue para o próximo)",
                categoria, estado,
            )
            db.rollback()
            continue

        if resultado.nivel_risco not in NIVEIS_QUE_ALERTAM:
            continue

        nivel = RiskLevel(resultado.nivel_risco)
        db.add(ClassificacaoRisco(
            categoria_ambiental=categoria,
            nivel=nivel,
            estado=estado,
            periodo_inicio=None,
            periodo_fim=None,
            justificativa=resultado.resumo,
            gerado_por="alerta_service",
        ))
        db.commit()

        await _notificar_usuarios(db, usuario_ids, estado, categoria, resultado, nivel)


def _destinatarios_sensor(db: Session, estado: str | None, dono_id: str | None = None) -> list[str]:
    """Dono do sensor + responsáveis pelo estado dele (categoria hidrologia
    ou todas), sem repetir; se não sobrar ninguém (sensor sem dono e sem
    responsável), os admins ativos."""
    ids: list[str] = []
    if dono_id:
        dono = db.get(Usuario, dono_id)
        if dono is not None and dono.ativo:
            ids.append(dono_id)
    if estado:
        ids += [
            r.usuario_id
            for r in (
                db.query(ResponsabilidadeEstado)
                .join(Usuario, ResponsabilidadeEstado.usuario_id == Usuario.id)
                .filter(Usuario.ativo.is_(True), ResponsabilidadeEstado.estado == estado)
                .all()
            )
            if r.categoria_ambiental in (None, "hidrologia")
        ]
    if not ids:
        ids = [u.id for u in db.query(Usuario).filter(Usuario.is_admin.is_(True), Usuario.ativo.is_(True)).all()]
    return list(dict.fromkeys(ids))


async def alertar_sensor_nivel_agua(leitura_id: str) -> None:
    """Chamado em background logo após uma leitura do ESP32 acima do
    limiar. Abre a própria sessão (a da requisição já foi fechada)."""
    db = SessionLocal()
    try:
        leitura = db.get(LeituraNivelAgua, leitura_id)
        config = leitura.sensor if leitura is not None else None
        if leitura is None or config is None or not config.limiar_alerta_cm:
            return
        if leitura.nivel_agua_cm < config.limiar_alerta_cm:
            return

        estado = resolver_estado_por_coordenada(config.latitude, config.longitude)
        # O limiar é único (definido pelo usuário na aba Sensor): cruzá-lo = ALTO.
        nivel = RiskLevel.ALTO
        resultado = BotSensorNivelAgua().analisar(db, sensor_id=config.id, janela_dias=1)
        resultado.nivel_risco = nivel.value

        destinatarios = _destinatarios_sensor(db, estado, config.usuario_id)
        if not destinatarios:
            logger.warning(
                "Sensor '%s' acima do limiar (%.1f cm), mas não há destinatário: dono inativo, "
                "nenhum responsável ativo pelo estado %s e nenhuma conta admin ativa. Nenhum e-mail enviado.",
                config.nome, leitura.nivel_agua_cm, estado or "(não identificado)",
            )
            return

        mensagem = montar_email_sensor(
            nome_sensor=config.nome,
            nivel_cm=leitura.nivel_agua_cm,
            limiar_cm=config.limiar_alerta_cm,
            distancia_cm=leitura.distancia_cm,
            tendencia=resultado.detalhes.get("tendencia", "indisponível"),
            data_leitura=leitura.data_leitura,
            estado=estado or "não identificado",
        )
        enviados = await _notificar_usuarios(
            db, destinatarios, estado or "--", CATEGORIA_SENSOR, resultado, nivel, mensagem,
            sensor_id=config.id,
        )
        logger.info(
            "Sensor '%s' acima do limiar (%.1f cm >= %.1f cm): %d alerta(s) enviado(s).",
            config.nome, leitura.nivel_agua_cm, config.limiar_alerta_cm, enviados,
        )
    except Exception:
        logger.exception("Falha ao processar alerta do sensor de nível de água (isolado)")
    finally:
        db.close()
