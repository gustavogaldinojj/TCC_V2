"""Interface base compartilhada por todos os bots especializados (seção 7)."""
from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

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
