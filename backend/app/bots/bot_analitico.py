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
from app.bots.bot_clima import BotClima


class BotAnalitico(BaseBot):
    nome_bot = "bot_analitico"

    def analisar_categorias(
        self, db: Session, regiao: str | None = None, janela_dias: int = 30,
    ) -> dict[str, AnaliseBotResultado]:
        """Resultado completo de cada bot especializado (nível, resumo,
        período, limitações) — usado pelo relatório para montar as seções.
        Queimadas mantêm a janela de 24h da própria regra de risco; as demais
        categorias usam o período pedido."""
        return {
            "queimadas": BotQueimadas().analisar(db, regiao=regiao, com_grafico=False),
            "hidrologia": BotHidrologico().analisar(db, janela_dias=janela_dias, regiao=regiao),
            "desmatamento": BotDesmatamento().analisar(
                db, janela_dias=janela_dias, regiao=regiao, com_grafico=False,
            ),
            "clima": BotClima().analisar(db, regiao=regiao),
        }

    def analisar(
        self, db: Session, regiao: str | None = None, janela_dias: int = 30, **kwargs,
    ) -> AnaliseBotResultado:
        return self.consolidar(self.analisar_categorias(db, regiao, janela_dias))

    def consolidar(self, resultados: dict[str, AnaliseBotResultado]) -> AnaliseBotResultado:
        queimadas, hidrologia = resultados["queimadas"], resultados["hidrologia"]
        desmatamento, clima = resultados["desmatamento"], resultados["clima"]

        partes = [
            f"[Queimadas] {queimadas.resumo}",
            f"[Hidrologia] {hidrologia.resumo}",
            f"[Desmatamento] {desmatamento.resumo}",
            f"[Clima] {clima.resumo}",
        ]

        return AnaliseBotResultado(
            sucesso=True,
            resumo=" \n".join(partes),
            periodo_analisado="consolidado (ver período de cada categoria individualmente)",
            fonte_dados="nasa_firms, open_meteo_flood, global_forest_watch, open_meteo_clima",
            detalhes={
                "queimadas": queimadas.detalhes,
                "hidrologia": hidrologia.detalhes,
                "desmatamento": desmatamento.detalhes,
                "clima": clima.detalhes,
            },
            limitacoes=(
                "Os indicadores de cada categoria ambiental NÃO são somados nem "
                "combinados em um único índice — cada categoria usa unidades e "
                "critérios próprios, incompatíveis entre si."
            ),
        )
