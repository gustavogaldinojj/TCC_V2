"""Interface base compartilhada por todos os bots especializados (seção 7)."""
from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import RiskLevel

logger = logging.getLogger(__name__)


@dataclass
class AnaliseBotResultado:
    sucesso: bool
    resumo: str
    periodo_analisado: str
    fonte_dados: str
    detalhes: dict[str, Any] = field(default_factory=dict)
    limitacoes: str = ""
    erro: str | None = None
    nivel_risco: str | None = None


def classificar_por_limiar(valor: float, limite_atencao: float, limite_alto: float) -> RiskLevel:
    """Classifica um valor numérico em normal/atenção/alto conforme dois limiares
    documentados em `RegraRisco` (ver `regras_risco_seed.py`)."""
    if valor >= limite_alto:
        return RiskLevel.ALTO
    if valor >= limite_atencao:
        return RiskLevel.ATENCAO
    return RiskLevel.NORMAL


def classificar_por_limiares_3(
    valor: float, limite_atencao: float, limite_alto: float, limite_critico: float,
) -> RiskLevel:
    """Mesma ideia de `classificar_por_limiar`, com um terceiro degrau
    (crítico) — usado pelas regras de clima, que seguem as 3 faixas de
    severidade dos avisos do INMET."""
    if valor >= limite_critico:
        return RiskLevel.CRITICO
    return classificar_por_limiar(valor, limite_atencao, limite_alto)


# Ordem de gravidade, para comparar e escolher o "pior" nível entre vários.
ORDEM_RISCO = {
    RiskLevel.INDETERMINADO: -1,
    RiskLevel.NORMAL: 0,
    RiskLevel.ATENCAO: 1,
    RiskLevel.MODERADO: 2,
    RiskLevel.ALTO: 3,
    RiskLevel.CRITICO: 4,
}


def pior_nivel(niveis) -> RiskLevel:
    """Nível mais grave de uma coleção (NORMAL se vazia)."""
    return RiskLevel(max(niveis, key=lambda n: ORDEM_RISCO[RiskLevel(n)], default=RiskLevel.NORMAL))


def serie_diaria_de_query(query, coluna_data) -> list[dict]:
    """A partir de uma query SQLAlchemy já filtrada (WHERE/região aplicados,
    sem SELECT/GROUP BY definidos), agrega no próprio banco a contagem de
    registros por dia. `coluna_data` é a coluna de data/hora do modelo
    usada na query. Usado para alimentar gráficos de tendência no frontend
    sem trazer as linhas inteiras para o Python."""
    dia = func.date_trunc("day", coluna_data).label("dia")
    agregada = query.with_entities(dia, func.count().label("total")).group_by(dia).order_by(dia)
    return [{"data": linha.dia.date().isoformat(), "total": linha.total} for linha in agregada.all()]


def variacao_pct(atual: float, historico: float) -> float | None:
    """Variação percentual de `atual` frente a uma média histórica
    `historico` (mesma unidade/normalização). None se não houver base
    histórica para comparar (evita divisão por zero e falsas certezas)."""
    if not historico:
        return None
    return round(((atual - historico) / historico) * 100, 1)


class BaseBot(ABC):
    """
    Cada bot deve:
      - Consultar SOMENTE dados já persistidos no PostgreSQL (nunca
        chamar a API externa diretamente durante uma análise sob demanda).
      - Declarar a fonte e o período dos dados usados na análise.
      - Registrar sua execução (via ExecucaoBot) para rastreabilidade.
      - Nunca somar indicadores incompatíveis entre categorias ambientais.
    """
    nome_bot: str = "base_bot"

    @abstractmethod
    def analisar(self, db: Session, **kwargs) -> AnaliseBotResultado:
        ...

    def registrar_execucao(self, db: Session, resultado: AnaliseBotResultado):
        from app.models.models import ExecucaoBot

        execucao = ExecucaoBot(
            nome_bot=self.nome_bot,
            iniciado_em=datetime.now(timezone.utc),
            finalizado_em=datetime.now(timezone.utc),
            sucesso=resultado.sucesso,
            resumo=resultado.resumo,
            erro=resultado.erro,
        )
        db.add(execucao)
        db.commit()
