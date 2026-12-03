"""
Bot gerenciador: recebe perguntas do chatbot, decide quais fontes
consultar, monta o contexto real (dados do PostgreSQL) e encaminha ao
Gemini. Nunca permite que o modelo execute SQL arbitrário — todo acesso
ao banco é feito por funções Python fixas e parametrizadas (seção 9).
"""
from __future__ import annotations
import json
import logging
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai.gemini_client import gerar_resposta_chat, GeminiIndisponivelError
from app.bots.base_bot import AnaliseBotResultado, formatar_periodo, sem_series
from app.bots.bot_queimadas import BotQueimadas
from app.bots.bot_hidrologico import BotHidrologico
from app.bots.bot_desmatamento import BotDesmatamento
from app.bots.bot_sensor_nivel_agua import BotSensorNivelAgua
from app.bots.correlacao import calcular_correlacao_queimada_desmatamento
from app.models.models import (
    FocoCalor, RegistroHidrologico, AlertaDesmatamento, AlertaEnviado, LeituraNivelAgua, SensorConfig, Usuario,
)
from app.services.sensor_service import resumo_sensor, status_sensor, ultimas_leituras

logger = logging.getLogger(__name__)

# Termos sem acento e em minúsculas (a pergunta é normalizada igual). Cada
# termo casa no INÍCIO de uma palavra: "rio" acha "rio"/"rios", mas não
# "usuário" nem "relatório"; "hidrolog" acha "hidrológico".
PALAVRAS_CHAVE = {
    "queimada": ["queimada", "foco de calor", "focos de calor", "fogo", "incendio"],
    "hidrologia": ["inundacao", "enchente", "vazao", "rio", "rios", "hidrolog", "cheia"],
    "desmatamento": ["desmatamento", "floresta", "cobertura florestal", "arvores"],
    "sensor": [
        "sensor", "sensores", "nivel da agua", "nivel de agua", "caixa d'agua", "caixa dagua",
        "caixa d agua", "reservatorio", "esp32", "transbord", "ultrassonico", "ultrasonico",
    ],
}
# Categorias consultadas quando a pergunta não cita nenhuma. O sensor só
# entra se o usuário tiver sensores (ver `_identificar_categorias`).
CATEGORIAS_PADRAO = ["queimada", "hidrologia", "desmatamento"]
MAX_SENSORES_CONTEXTO = 10
FUSO_BR = ZoneInfo("America/Sao_Paulo")

SEM_DADOS = "Nenhum dado disponível no momento."

# Frase mostrada ao usuário quando a IA não respondeu, por motivo
# (ver `GeminiIndisponivelError.motivo`). O erro técnico vai só para o log.
MOTIVOS_SEM_IA = {
    "sobrecarga": (
        "Não consegui gerar uma resposta com a IA agora: o serviço do Gemini está "
        "sobrecarregado no momento. Tente novamente em alguns instantes."
    ),
    "cota": (
        "Não consegui gerar uma resposta com a IA agora: o limite de uso gratuito do "
        "Gemini foi atingido. Aguarde cerca de 1 minuto e tente novamente."
    ),
    "sem_chave": (
        "O assistente de IA ainda não está configurado neste servidor "
        "(falta a chave do Gemini)."
    ),
    "erro": (
        "Não consegui gerar uma resposta com a IA agora por uma falha ao falar com o "
        "Gemini. Tente novamente em alguns instantes."
    ),
}


@dataclass
class SecaoContexto:
    """Uma categoria consultada, em forma legível para pessoas (usada na
    resposta sem IA) — o contexto do LLM é montado à parte, com os detalhes."""
    titulo: str
    fonte: str
    periodo: str
    resumo: str


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFD", texto).encode("ascii", "ignore").decode()
    return " ".join(sem_acento.lower().replace("’", "'").split())


def _cita(pergunta_normalizada: str, termo: str) -> bool:
    return re.search(rf"\b{re.escape(_normalizar(termo))}", pergunta_normalizada) is not None


def _identificar_categorias(
    pergunta: str, nomes_sensores: list[str] | None = None, tem_sensores: bool = False,
) -> list[str]:
    """`nomes_sensores`: nomes dos sensores do usuário logado — "como está a
    Caixa d'agua?" também é pergunta de sensor."""
    texto = _normalizar(pergunta)
    categorias = [
        cat for cat, termos in PALAVRAS_CHAVE.items()
        if any(_cita(texto, termo) for termo in termos)
    ]
    if "sensor" not in categorias and any(_cita(texto, nome) for nome in (nomes_sensores or [])):
        categorias.append("sensor")
    if categorias:
        return categorias
    # Se não identificar, consulta todas (o sensor só para quem tem um).
    return CATEGORIAS_PADRAO + (["sensor"] if tem_sensores else [])


def _sensores_do_usuario(db: Session, usuario: Usuario | None) -> list[SensorConfig]:
    """Mesma regra de GET /sensores/meus: o dono vê os seus; admin, todos."""
    if usuario is None:
        return []
    query = db.query(SensorConfig)
    if not usuario.is_admin:
        query = query.filter(SensorConfig.usuario_id == usuario.id)
    return query.order_by(SensorConfig.nome).limit(MAX_SENSORES_CONTEXTO).all()


def _hora_br(dt: datetime) -> str:
    return dt.astimezone(FUSO_BR).strftime("%d/%m às %H:%M")


def _cm(valor: float | None) -> str:
    return f"{valor:.1f} cm" if valor is not None else "não configurado"


def _bloco_sensor_privado(db: Session, sensor: SensorConfig, ultima, usuario: Usuario) -> str:
    """Dados completos de UM sensor — só para o dono (ou admin)."""
    agora = datetime.now(timezone.utc)
    analise = BotSensorNivelAgua().analisar(db, sensor_id=sensor.id, janela_dias=7)
    maximo_24h = (
        db.query(func.max(LeituraNivelAgua.nivel_agua_cm))
        .filter(LeituraNivelAgua.sensor_id == sensor.id, LeituraNivelAgua.data_leitura >= agora - timedelta(hours=24))
        .scalar()
    )
    ultimo_alerta = (
        db.query(AlertaEnviado)
        .filter(AlertaEnviado.sensor_id == sensor.id)
        .order_by(AlertaEnviado.enviado_em.desc())
        .first()
    )
    linhas = [
        f"Sensor '{sensor.nome}'"
        + (f" (dono: {sensor.usuario.nome})" if sensor.usuario_id != usuario.id and sensor.usuario else ""),
        f"- Status: {status_sensor(sensor, ultima)}",
    ]
    if ultima is not None:
        linhas += [
            f"- Nível atual da água: {ultima.nivel_agua_cm:.1f} cm (leitura de {_hora_br(ultima.data_leitura)}, horário de Brasília)",
            f"- Distância entre a água e o sensor: {ultima.distancia_cm:.1f} cm",
        ]
    else:
        linhas.append("- Nenhuma leitura recebida ainda (o ESP32 ainda não enviou dados).")
    linhas += [
        f"- Limite de alerta definido pelo dono: {_cm(sensor.limiar_alerta_cm)}",
        f"- Altura de instalação (sensor até o fundo): {_cm(sensor.altura_instalacao_cm)}",
        f"- Nível máximo nas últimas 24h: {_cm(maximo_24h) if maximo_24h is not None else 'sem leituras nas últimas 24h'}",
        f"- Tendência (últimos 7 dias): {analise.detalhes.get('tendencia', 'indisponível')}"
        f"; leituras nos últimos 7 dias: {analise.detalhes.get('total_leituras', 0)}",
        f"- Último e-mail de alerta deste sensor: "
        + (f"{_hora_br(ultimo_alerta.enviado_em)}" if ultimo_alerta else "nenhum enviado"),
        f"- Resumo da análise: {analise.resumo}",
    ]
    return "\n".join(linhas)


def _bloco_sensores(db: Session, usuario: Usuario | None, meus: list[SensorConfig]) -> tuple[str, SecaoContexto]:
    """Contexto dos sensores de nível de água. Logado com sensores: dados
    completos dos próprios sensores. Sem login (ou sem sensores): só o resumo
    público, o mesmo que o mapa mostra a qualquer visitante."""
    titulo = "Sensores de nível de água"
    fonte = "Sensores ESP32 dos usuários"
    if meus:
        ultimas = ultimas_leituras(db, [s.id for s in meus])
        blocos = [_bloco_sensor_privado(db, s, ultimas.get(s.id), usuario) for s in meus]
        texto = (
            "SENSORES DE NÍVEL DE ÁGUA DO USUÁRIO (fonte: ESP32 do próprio usuário, dados em tempo real):\n"
            + "\n\n".join(blocos)
        )
        resumo = "; ".join(
            f"{s.nome}: {status_sensor(s, ultimas.get(s.id))}"
            + (f", {ultimas[s.id].nivel_agua_cm:.1f} cm" if s.id in ultimas else "")
            for s in meus
        )
        return texto, SecaoContexto(titulo=titulo, fonte=fonte, periodo="tempo real", resumo=resumo)

    publicos = db.query(SensorConfig).order_by(SensorConfig.nome).limit(MAX_SENSORES_CONTEXTO).all()
    aviso_login = (
        "Os detalhes (histórico, tendência e limite de alerta) só aparecem para o dono de cada "
        "sensor, que precisa entrar na conta no EcoSmart Monitor."
        if usuario is None else
        "O usuário está logado, mas ainda não cadastrou nenhum sensor (aba \"Meus sensores\")."
    )
    if not publicos:
        texto = (
            "SENSORES DE NÍVEL DE ÁGUA: nenhum sensor cadastrado no sistema. Qualquer pessoa com conta "
            "pode cadastrar um sensor ESP32 na aba \"Meus sensores\"."
        )
        return texto, SecaoContexto(titulo=titulo, fonte=fonte, periodo="tempo real", resumo="Nenhum sensor cadastrado.")

    ultimas = ultimas_leituras(db, [s.id for s in publicos])
    linhas = []
    for s in publicos:
        r = resumo_sensor(s, ultimas.get(s.id))
        u = r["ultima_leitura"]
        linhas.append(
            f"- {r['nome']} ({r['estado'] or 'UF não identificada'}): status {r['status']}"
            + (f", último nível {u['nivel_agua_cm']:.1f} cm em {_hora_br(u['data_leitura'])}" if u else "")
        )
    texto = (
        "SENSORES DE NÍVEL DE ÁGUA (resumo público, igual ao mapa):\n" + "\n".join(linhas)
        + f"\n{aviso_login}"
    )
    return texto, SecaoContexto(titulo=titulo, fonte=fonte, periodo="tempo real", resumo=f"{len(publicos)} sensor(es) cadastrado(s). {aviso_login}")


def _bloco_categoria(
    titulo: str, fonte_nome: str, resultado: AnaliseBotResultado, total_geral: int, rotulo_total: str,
) -> tuple[str, SecaoContexto]:
    periodo = formatar_periodo(resultado.periodo_analisado)
    texto = (
        f"{titulo.upper()} (fonte: {fonte_nome}, período: {periodo}):\n"
        f"{resultado.resumo}\n"
        # Sem as séries diárias dos gráficos: são milhares de tokens que não
        # ajudam a responder e deixam a chamada lenta e cara.
        f"Detalhes: {json.dumps(sem_series(resultado.detalhes), default=str, ensure_ascii=False)}\n"
        f"Limitações: {resultado.limitacoes}\n"
        f"{rotulo_total}: {total_geral}"
    )
    return texto, SecaoContexto(titulo=titulo, fonte=fonte_nome, periodo=periodo, resumo=resultado.resumo)


def montar_contexto(
    db: Session, categorias: list[str], usuario: Usuario | None = None,
    sensores_usuario: list[SensorConfig] | None = None,
) -> tuple[str, dict, list[SecaoContexto]]:
    """Consulta o banco (nunca via SQL do modelo) e monta o contexto textual
    para o LLM, as fontes usadas e as seções legíveis (para a resposta sem IA)."""
    partes: list[str] = []
    secoes: list[SecaoContexto] = []
    fontes_utilizadas = {}
    agora = datetime.now(timezone.utc)

    if "queimada" in categorias:
        resultado = BotQueimadas().analisar(db, com_grafico=False)
        texto, secao = _bloco_categoria(
            "Queimadas", "NASA FIRMS", resultado,
            db.query(FocoCalor).count(), "Total histórico de focos no banco",
        )
        partes.append(texto)
        secoes.append(secao)
        fontes_utilizadas["queimadas"] = {"fonte": "nasa_firms", "periodo": resultado.periodo_analisado}

    if "hidrologia" in categorias:
        resultado = BotHidrologico().analisar(db)
        texto, secao = _bloco_categoria(
            "Hidrologia", "Open-Meteo Flood API", resultado,
            db.query(RegistroHidrologico).count(), "Total histórico de registros no banco",
        )
        partes.append(texto)
        secoes.append(secao)
        fontes_utilizadas["hidrologia"] = {"fonte": "open_meteo_flood", "periodo": resultado.periodo_analisado}

    if "desmatamento" in categorias:
        resultado = BotDesmatamento().analisar(db, com_grafico=False)
        texto, secao = _bloco_categoria(
            "Desmatamento", "Global Forest Watch", resultado,
            db.query(AlertaDesmatamento).count(), "Total histórico de alertas no banco",
        )
        partes.append(texto)
        secoes.append(secao)
        fontes_utilizadas["desmatamento"] = {"fonte": "global_forest_watch", "periodo": resultado.periodo_analisado}

    # Pergunta cruza as duas categorias: calcula uma correlação espacial/
    # temporal real entre elas, em vez de só concatenar dois resumos
    # independentes (bot_analitico.py deliberadamente não faz esse cruzamento).
    if "queimada" in categorias and "desmatamento" in categorias:
        fim = agora
        inicio = agora - timedelta(days=30)
        correlacao = calcular_correlacao_queimada_desmatamento(db, inicio, fim)
        partes.append(
            f"CORRELAÇÃO ESPAÇO-TEMPORAL (queimadas × desmatamento, últimos 30 dias, "
            f"raio {correlacao['raio_km']:.0f}km, janela {correlacao['janela_dias']} dias):\n"
            f"{correlacao['resumo']}"
        )
        secoes.append(SecaoContexto(
            titulo="Queimadas × desmatamento",
            fonte="NASA FIRMS e Global Forest Watch",
            periodo=f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}",
            resumo=correlacao["resumo"],
        ))

    if "sensor" in categorias:
        texto, secao = _bloco_sensores(db, usuario, sensores_usuario or [])
        partes.append(texto)
        secoes.append(secao)
        fontes_utilizadas["sensor"] = {"fonte": "sensor_nivel_agua", "periodo": "tempo real (últimos 7 dias)"}

    contexto = "\n\n".join(partes) if partes else SEM_DADOS
    return contexto, fontes_utilizadas, secoes


def _resposta_sem_ia(secoes: list[SecaoContexto], motivo: str) -> str:
    """Resposta em texto simples quando o Gemini não respondeu: explica o
    motivo de forma amigável e mostra só os resumos de cada categoria."""
    blocos = [
        MOTIVOS_SEM_IA.get(motivo, MOTIVOS_SEM_IA["erro"]),
        "Enquanto isso, este é o resumo dos dados mais recentes:",
    ]
    blocos += [f"{s.titulo} ({s.fonte}, {s.periodo})\n{s.resumo}" for s in secoes]
    return "\n\n".join(blocos)


def _formatar_historico(historico: list | None) -> str:
    """Monta um bloco de texto com as últimas mensagens da conversa, para o
    bot responder perguntas de acompanhamento com memória do que já foi
    perguntado (ex.: "e no Pará?" depois de uma pergunta sobre queimadas)."""
    if not historico:
        return ""
    linhas = [
        f"{'Usuário' if m.autor == 'user' else 'Assistente'}: {m.conteudo}"
        for m in historico
    ]
    return "HISTÓRICO RECENTE DESTA CONVERSA:\n" + "\n".join(linhas) + "\n\n"


class BotGerenciador:
    nome_bot = "bot_gerenciador"

    def responder(
        self, db: Session, pergunta: str, historico: list | None = None, usuario: Usuario | None = None,
    ) -> dict:
        sensores_usuario = _sensores_do_usuario(db, usuario)
        categorias = _identificar_categorias(
            pergunta, nomes_sensores=[s.nome for s in sensores_usuario], tem_sensores=bool(sensores_usuario),
        )
        contexto, fontes_utilizadas, secoes = montar_contexto(db, categorias, usuario, sensores_usuario)

        if contexto == SEM_DADOS:
            return {
                "resposta": (
                    "Ainda não há dados suficientes coletados para responder essa "
                    "pergunta. Verifique o status das integrações em "
                    "/api/v1/fontes/status ou aguarde a próxima coleta automática."
                ),
                "fontes_utilizadas": {},
                "aviso": "Sem dados disponíveis no banco para as categorias identificadas.",
            }

        historico_texto = _formatar_historico(historico)
        try:
            # Sem cache quando há sensor: a leitura muda a cada ~10s e é dado
            # pessoal (o cache é por pergunta, igual para qualquer usuário).
            resposta = gerar_resposta_chat(
                pergunta, contexto, historico_texto=historico_texto, usar_cache="sensor" not in categorias,
            )
            return {"resposta": resposta, "fontes_utilizadas": fontes_utilizadas, "aviso": None}
        except GeminiIndisponivelError as exc:
            logger.warning("Gemini indisponível (%s): %s", exc.motivo, exc)
            return {
                "resposta": _resposta_sem_ia(secoes, exc.motivo),
                "fontes_utilizadas": fontes_utilizadas,
                "aviso": "Resposta gerada sem IA: o Gemini não está disponível no momento.",
            }
