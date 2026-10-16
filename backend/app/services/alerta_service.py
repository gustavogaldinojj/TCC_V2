"""
Avaliação de risco por estado + disparo de alerta por e-mail para os
usuários responsáveis (seção "alertas por responsabilidade regional").

Roda periodicamente via `app/tasks/scheduler.py`, depois que a coleta mais
recente já populou o banco — segue o mesmo princípio dos bots ("nunca
chama API externa diretamente", só lê dados já persistidos).
"""
from __future__ import annotations
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.bot_queimadas import BotQueimadas
from app.bots.bot_hidrologico import BotHidrologico
from app.bots.bot_desmatamento import BotDesmatamento
from app.models.models import (
    Usuario, ResponsabilidadeEstado, AlertaEnviado, ClassificacaoRisco, RiskLevel,
)
from app.services.email_service import enviar_email
from app.core.config import settings

logger = logging.getLogger(__name__)

CATEGORIAS = ["queimada", "hidrologia", "desmatamento"]
BOTS = {
    "queimada": BotQueimadas,
    "hidrologia": BotHidrologico,
    "desmatamento": BotDesmatamento,
}
NIVEIS_QUE_ALERTAM = {RiskLevel.ALTO.value, RiskLevel.CRITICO.value}
# Não reenvia o mesmo alerta (usuário+estado+categoria) dentro dessa
# janela, mesmo que o risco continue alto a cada ciclo do job.
COOLDOWN_HORAS = 6


def _ja_alertado_recentemente(db: Session, usuario_id: str, estado: str, categoria: str) -> bool:
    limite = datetime.now(timezone.utc) - timedelta(hours=COOLDOWN_HORAS)
    return db.query(AlertaEnviado).filter(
        AlertaEnviado.usuario_id == usuario_id,
        AlertaEnviado.estado == estado,
        AlertaEnviado.categoria_ambiental == categoria,
        AlertaEnviado.enviado_em >= limite,
    ).first() is not None


def _interessados_por_estado_categoria(db: Session) -> dict[tuple[str, str], list[str]]:
    """{(estado, categoria): [usuario_id, ...]} — expande responsabilidades
    "todas as categorias" (categoria_ambiental=None) nas 3 categorias."""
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

        try:
            resultado = bot_cls().analisar(db, regiao=estado)
        except Exception:
            logger.exception(
                "Falha ao avaliar risco de %s em %s para alertas (isolado, segue para o próximo)",
                categoria, estado,
            )
            continue

        if resultado.nivel_risco not in NIVEIS_QUE_ALERTAM:
            continue

        db.add(ClassificacaoRisco(
            categoria_ambiental=categoria,
            nivel=RiskLevel(resultado.nivel_risco),
            estado=estado,
            periodo_inicio=None,
            periodo_fim=None,
            justificativa=resultado.resumo,
            gerado_por="alerta_service",
        ))
        db.commit()

        for usuario_id in usuario_ids:
            if _ja_alertado_recentemente(db, usuario_id, estado, categoria):
                continue
            usuario = db.get(Usuario, usuario_id)
            if usuario is None or not usuario.ativo:
                continue

            assunto = f"[EcoSmart Monitor] Risco {resultado.nivel_risco.upper()} em {estado} ({categoria})"
            corpo = (
                f"{resultado.resumo}\n\n"
                f"Você está recebendo este e-mail porque é responsável por {estado} "
                f"no EcoSmart Monitor.\n"
                f"Veja mais em: {settings.FRONTEND_URL}/dashboard"
            )
            enviado = await enviar_email(usuario.email, assunto, corpo)
            if enviado:
                db.add(AlertaEnviado(
                    usuario_id=usuario_id,
                    estado=estado,
                    categoria_ambiental=categoria,
                    nivel_risco=RiskLevel(resultado.nivel_risco),
                ))
                db.commit()
