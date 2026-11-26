"""Interface base compartilhada por todos os bots especializados (seção 7)."""
from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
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


# Séries dos gráficos: úteis na tela de cada categoria, mas pesadas e sem
# uso em relatório/chat — ficam fora do JSON do relatório e do contexto do LLM.
CHAVES_SERIES = {"series_vazao", "series_concentracao", "serie_diaria", "series_risco_fogo"}


def sem_series(detalhes: dict) -> dict:
    return {k: v for k, v in detalhes.items() if k not in CHAVES_SERIES}


def formatar_periodo(periodo: str) -> str:
    """'2026-10-15T...+00:00 a 2026-11-14T...' -> '15/10/2026 a 14/11/2026'."""
    try:
        inicio, fim = periodo.split(" a ")
        return " a ".join(
            datetime.fromisoformat(p.strip()).strftime("%d/%m/%Y") for p in (inicio, fim)
        )
    except ValueError:
        return periodo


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


# Quantos estados entram no gráfico de concentração (os com mais registros
# na janela) — mais linhas que isso deixam o gráfico ilegível.
MAX_ESTADOS_GRAFICO = 5


def series_concentracao_por_estado(
    linhas: list,
    inicio: date,
    fim: date,
    raio_km: float,
    limiar_atencao: float,
    limiar_alto: float,
    acumulado: bool,
    valores_atuais: dict[str, int] | None = None,
    ajuste_inicio: date | None = None,
    ajuste_fim: date | None = None,
) -> list[dict]:
    """
    Série diária da MÉTRICA DE RISCO (maior concentração espacial) por
    estado, para o gráfico do frontend — mesma métrica e limiares usados
    na classificação do bot, em vez da simples contagem de registros.

    `linhas` = [(data_hora, lat, lon, estado), ...] dos estados escolhidos.
    `valores_atuais` (opcional) = valor que o bot usou na classificação de
    cada estado, quando a janela da regra não coincide com o dia de
    calendário (ex.: queimadas usam as últimas 24h).

    Previsão (opcional, ver `app/bots/previsao.py`): com `ajuste_inicio` e
    `ajuste_fim`, o bot projeta a série pelos próximos dias.
     - O ajuste usa só os dias entre os dois: antes de `ajuste_inicio` não
       havia coleta (zeros que simulariam um crescimento falso).
     - Dias observados depois de `ajuste_fim` saem da série: são o dia
       ainda incompleto (queimadas) ou dias ainda não publicados pela
       fonte (desmatamento) — no gráfico, viram parte da previsão.
    """
    from app.bots.clustering import maior_cluster_por_dia

    por_estado: dict[str, list] = {}
    for data_hora, lat, lon, estado in linhas:
        por_estado.setdefault(estado or "--", []).append((data_hora.date(), lat, lon))

    dias = [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]
    series = []
    for indice_cor, estado in enumerate(sorted(por_estado)):
        pontos = por_estado[estado]
        maiores, amostrado = maior_cluster_por_dia(pontos, raio_km, acumulado=acumulado)
        serie, anterior = [], 0
        for d in dias:
            # Acumulado: dia sem registros novos mantém o valor anterior.
            valor = maiores.get(d, anterior if acumulado else 0)
            anterior = valor
            serie.append({"data": d.isoformat(), "valor": valor})

        valor_atual = (valores_atuais or {}).get(estado, serie[-1]["valor"] if serie else 0)

        previsao: dict = {}
        if ajuste_inicio is not None and ajuste_fim is not None:
            serie = [p for p in serie if p["data"] <= ajuste_fim.isoformat()]
            previsao = _projetar_serie(serie, ajuste_inicio, ajuste_fim, fim, acumulado, limiar_atencao, limiar_alto)

        pico = max(serie, key=lambda p: p["valor"], default=None)
        series.append({
            "estado": estado,
            "indice_cor": indice_cor,
            "total": len(pontos),
            "valor_atual": valor_atual,
            "nivel_risco": classificar_por_limiar(valor_atual, limiar_atencao, limiar_alto).value,
            "pico": pico if pico and pico["valor"] > 0 else None,
            "amostrado": amostrado,
            "serie": serie,
            **previsao,
        })
    return series


def _projetar_serie(
    serie: list[dict], ajuste_inicio: date, ajuste_fim: date, fim: date,
    acumulado: bool, limiar_atencao: float, limiar_alto: float,
) -> dict:
    """Campos de previsão de um estado: `previsao` (pontos futuros),
    `pico_previsto`, `dias_ajuste` e `confianca_previsao`."""
    from app.bots.previsao import DIAS_PREVISAO, MIN_DIAS_PREVISAO, holt_amortecido, rotulo_confianca

    valores = [
        p["valor"] for p in serie
        if ajuste_inicio.isoformat() <= p["data"] <= ajuste_fim.isoformat()
    ]
    vazio = {"previsao": [], "pico_previsto": None, "dias_ajuste": len(valores), "confianca_previsao": None}
    if len(valores) < MIN_DIAS_PREVISAO:
        return vazio

    # Do dia seguinte ao último usado no ajuste até DIAS_PREVISAO dias além de `fim`.
    horizonte = (fim - ajuste_fim).days + DIAS_PREVISAO - 1
    projecao = holt_amortecido(valores, horizonte)
    piso = valores[-1] if acumulado else 0  # acumulado: a linha só sobe
    previsao, minimo = [], piso
    for i, v in enumerate(projecao, start=1):
        valor = max(round(v), minimo)
        if acumulado:
            minimo = valor
        previsao.append({"data": (ajuste_fim + timedelta(days=i)).isoformat(), "valor": valor})

    pico = max(previsao, key=lambda p: p["valor"])
    return {
        "previsao": previsao,
        "pico_previsto": {
            **pico,
            "nivel_risco": classificar_por_limiar(pico["valor"], limiar_atencao, limiar_alto).value,
        },
        "dias_ajuste": len(valores),
        "confianca_previsao": rotulo_confianca(len(valores)),
    }
