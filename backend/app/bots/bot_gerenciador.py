"""
Bot gerenciador: recebe perguntas do chatbot, decide quais fontes
consultar, monta o contexto real (dados do PostgreSQL) e encaminha ao
Gemini. Nunca permite que o modelo execute SQL arbitrário — todo acesso
ao banco é feito por funções Python fixas e parametrizadas (seção 9).
"""
from __future__ import annotations
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.ai.gemini_client import gerar_resposta_chat, GeminiIndisponivelError
from app.bots.base_bot import AnaliseBotResultado, formatar_periodo, sem_series
from app.bots.bot_queimadas import BotQueimadas
from app.bots.bot_hidrologico import BotHidrologico
from app.bots.bot_desmatamento import BotDesmatamento
from app.bots.correlacao import calcular_correlacao_queimada_desmatamento
from app.models.models import FocoCalor, RegistroHidrologico, AlertaDesmatamento

logger = logging.getLogger(__name__)

PALAVRAS_CHAVE = {
    "queimada": ["queimada", "foco de calor", "fogo", "incêndio", "incendio"],
    "hidrologia": ["inundação", "inundacao", "enchente", "vazão", "vazao", "rio", "hidrológ", "hidrolog"],
    "desmatamento": ["desmatamento", "floresta", "cobertura florestal", "árvores", "arvores"],
}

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


def _identificar_categorias(pergunta: str) -> list[str]:
    pergunta_lower = pergunta.lower()
    categorias = [
        cat for cat, termos in PALAVRAS_CHAVE.items()
        if any(termo in pergunta_lower for termo in termos)
    ]
    return categorias or list(PALAVRAS_CHAVE.keys())  # se não identificar, consulta todas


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


def montar_contexto(db: Session, categorias: list[str]) -> tuple[str, dict, list[SecaoContexto]]:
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

    def responder(self, db: Session, pergunta: str, historico: list | None = None) -> dict:
        categorias = _identificar_categorias(pergunta)
        contexto, fontes_utilizadas, secoes = montar_contexto(db, categorias)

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
            resposta = gerar_resposta_chat(pergunta, contexto, historico_texto=historico_texto)
            return {"resposta": resposta, "fontes_utilizadas": fontes_utilizadas, "aviso": None}
        except GeminiIndisponivelError as exc:
            logger.warning("Gemini indisponível (%s): %s", exc.motivo, exc)
            return {
                "resposta": _resposta_sem_ia(secoes, exc.motivo),
                "fontes_utilizadas": fontes_utilizadas,
                "aviso": "Resposta gerada sem IA: o Gemini não está disponível no momento.",
            }
