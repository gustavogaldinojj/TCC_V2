"""Interface base para integrações com fontes de dados externas."""
from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class ColetaResultado:
    sucesso: bool
    registros: list[dict] = field(default_factory=list)
    erro: str | None = None
    fonte_codigo: str = ""
    coletado_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class BaseIntegration(ABC):
    """
    Toda integração deve:
      - Declarar seu código (`fonte_codigo`) e nome legível.
      - Implementar `is_configured()` verificando as credenciais necessárias.
      - Implementar `coletar()` retornando um ColetaResultado.
      - Nunca inventar dados quando a API estiver indisponível: retornar
        sucesso=False com o erro real.
    """
    fonte_codigo: str = "base"
    fonte_nome: str = "Fonte base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    async def coletar(self, **kwargs) -> ColetaResultado:
        ...

    def status_nao_configurada(self, instrucoes: str) -> ColetaResultado:
        logger.warning("Integração %s não configurada: %s", self.fonte_codigo, instrucoes)
        return ColetaResultado(
            sucesso=False,
            erro=f"Integração não configurada. {instrucoes}",
            fonte_codigo=self.fonte_codigo,
        )
