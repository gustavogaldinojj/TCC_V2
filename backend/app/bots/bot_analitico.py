"""
Bot analítico: consolida os resultados dos bots especializados sem somar
indicadores incompatíveis entre categorias ambientais (seção 7).
"""
from __future__ import annotations
from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado
from app.bots.bot_queimadas import BotQueimadas
from app.bots.bot_hidrologico import BotHidrologico
from app.bots.bot_desmatamento import BotDesmatamento


class BotAnalitico(BaseBot):
    nome_bot = "bot_analitico"

    def analisar(self, db: Session, **kwargs) -> AnaliseBotResultado:
        queimadas = BotQueimadas().analisar(db)
        hidrologia = BotHidrologico().analisar(db)
        desmatamento = BotDesmatamento().analisar(db)

        partes = [
            f"[Queimadas] {queimadas.resumo}",
            f"[Hidrologia] {hidrologia.resumo}",
            f"[Desmatamento] {desmatamento.resumo}",
        ]

        return AnaliseBotResultado(
            sucesso=True,
            resumo=" \n".join(partes),
            periodo_analisado="consolidado (ver período de cada categoria individualmente)",
            fonte_dados="nasa_firms, open_meteo_flood, global_forest_watch",
            detalhes={
                "queimadas": queimadas.detalhes,
                "hidrologia": hidrologia.detalhes,
                "desmatamento": desmatamento.detalhes,
            },
            limitacoes=(
                "Os indicadores de cada categoria ambiental NÃO são somados nem "
                "combinados em um único índice — cada categoria usa unidades e "
                "critérios próprios, incompatíveis entre si."
            ),
        )
