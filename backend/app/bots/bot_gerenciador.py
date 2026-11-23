"""
Bot gerenciador: recebe perguntas do chatbot, decide quais fontes
consultar, monta o contexto real (dados do PostgreSQL) e encaminha ao
Gemini. Nunca permite que o modelo execute SQL arbitrário — todo acesso
ao banco é feito por funções Python fixas e parametrizadas (seção 9).
"""
from __future__ import annotations
import json
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.ai.gemini_client import gerar_resposta_chat, GeminiIndisponivelError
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


def _identificar_categorias(pergunta: str) -> list[str]:
    pergunta_lower = pergunta.lower()
    categorias = [
        cat for cat, termos in PALAVRAS_CHAVE.items()
        if any(termo in pergunta_lower for termo in termos)
    ]
    return categorias or list(PALAVRAS_CHAVE.keys())  # se não identificar, consulta todas


def montar_contexto(db: Session, categorias: list[str]) -> tuple[str, dict]:
    """Consulta o banco (nunca via SQL do modelo) e monta um contexto textual."""
    partes = []
    fontes_utilizadas = {}
    agora = datetime.now(timezone.utc)

    if "queimada" in categorias:
        resultado = BotQueimadas().analisar(db, com_grafico=False)
        total_geral = db.query(FocoCalor).count()
        partes.append(
            f"QUEIMADAS (fonte: NASA FIRMS, período: {resultado.periodo_analisado}):\n"
            f"{resultado.resumo}\nDetalhes: {json.dumps(resultado.detalhes, default=str)}\n"
            f"Limitações: {resultado.limitacoes}\n"
            f"Total histórico de focos no banco: {total_geral}"
        )
        fontes_utilizadas["queimadas"] = {
            "fonte": "nasa_firms",
            "periodo": resultado.periodo_analisado,
        }

    if "hidrologia" in categorias:
        resultado = BotHidrologico().analisar(db)
        total_geral = db.query(RegistroHidrologico).count()
        partes.append(
            f"HIDROLOGIA (fonte: Open-Meteo Flood API, período: {resultado.periodo_analisado}):\n"
            f"{resultado.resumo}\nDetalhes: {json.dumps(resultado.detalhes, default=str)}\n"
            f"Limitações: {resultado.limitacoes}\n"
            f"Total histórico de registros no banco: {total_geral}"
        )
        fontes_utilizadas["hidrologia"] = {
            "fonte": "open_meteo_flood",
            "periodo": resultado.periodo_analisado,
        }

    if "desmatamento" in categorias:
        resultado = BotDesmatamento().analisar(db, com_grafico=False)
        total_geral = db.query(AlertaDesmatamento).count()
        partes.append(
            f"DESMATAMENTO (fonte: Global Forest Watch, período: {resultado.periodo_analisado}):\n"
            f"{resultado.resumo}\nDetalhes: {json.dumps(resultado.detalhes, default=str)}\n"
            f"Limitações: {resultado.limitacoes}\n"
            f"Total histórico de alertas no banco: {total_geral}"
        )
        fontes_utilizadas["desmatamento"] = {
            "fonte": "global_forest_watch",
            "periodo": resultado.periodo_analisado,
        }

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

    contexto = "\n\n".join(partes) if partes else "Nenhum dado disponível no momento."
    return contexto, fontes_utilizadas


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
        contexto, fontes_utilizadas = montar_contexto(db, categorias)

        if contexto == "Nenhum dado disponível no momento.":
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
            logger.warning("Gemini indisponível: %s", exc)
            return {
                "resposta": (
                    "O modelo de IA (Gemini) não está disponível no momento "
                    f"({exc}). Segue o resumo bruto dos dados consultados:\n\n{contexto}"
                ),
                "fontes_utilizadas": fontes_utilizadas,
                "aviso": "Resposta gerada sem IA generativa — Gemini indisponível ou não configurado.",
            }
