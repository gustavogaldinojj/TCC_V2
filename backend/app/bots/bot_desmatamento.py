"""Bot especializado em análise de alertas de perda de cobertura florestal (GFW)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bots.base_bot import (
    BaseBot, AnaliseBotResultado, classificar_por_limiar, variacao_pct,
    series_concentracao_por_estado, MAX_ESTADOS_GRAFICO,
)
from app.bots.clustering import clusterizar_com_amostra
from app.models.models import AlertaDesmatamento, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

# Limiares de concentração de alertas (regra "desmatamento_area_concentrada",
# ver app/services/regras_risco_seed.py): raio de 1km, >=3 alertas =
# atenção; >=10 = alto.
LIMIAR_ATENCAO_CLUSTER = 3
LIMIAR_ALTO_CLUSTER = 10
RAIO_CLUSTER_KM = 1.0

# Cache do gráfico por (região, janela, total de alertas, dia) — ver
# `_series_grafico_em_cache`. Pequeno: uma entrada por região consultada.
_CACHE_SERIES: dict[tuple, list[dict]] = {}
_CACHE_MAX = 32


class BotDesmatamento(BaseBot):
    nome_bot = "bot_desmatamento"

    def _query_base(self, db: Session, inicio, fim, regiao: str | None, *colunas):
        # Seleciona só as colunas realmente usadas (lat/lon/estado) — com a
        # tabela na casa das centenas de milhares de linhas, hidratar o
        # objeto ORM inteiro (incluindo o JSONB de payload bruto) por linha
        # é o gargalo real desta consulta, não a clusterização em si.
        colunas = colunas or (AlertaDesmatamento.latitude, AlertaDesmatamento.longitude, AlertaDesmatamento.estado)
        q = (
            db.query(*colunas)
            .filter(AlertaDesmatamento.data_alerta >= inicio)
            .filter(AlertaDesmatamento.data_alerta < fim)
        )
        return filtrar_por_regiao(q, AlertaDesmatamento, regiao)

    def _series_grafico_em_cache(
        self, db: Session, inicio, agora, regiao: str | None, janela_dias: int, total_alertas: int,
    ) -> list[dict]:
        """Os alertas só mudam a cada coleta da GFW (horas), mas a tela pede o
        gráfico a cada acesso. A chave inclui o total de alertas da janela
        (muda quando chega coleta nova) e o dia (a janela anda um dia)."""
        chave = (regiao, janela_dias, total_alertas, agora.date())
        if chave not in _CACHE_SERIES:
            if len(_CACHE_SERIES) >= _CACHE_MAX:
                _CACHE_SERIES.pop(next(iter(_CACHE_SERIES)))  # descarta o mais antigo
            _CACHE_SERIES[chave] = self._series_grafico(db, inicio, agora, regiao)
        return _CACHE_SERIES[chave]

    def _series_grafico(self, db: Session, inicio, agora, regiao: str | None) -> list[dict]:
        """Concentração ACUMULADA de alertas desde o início da janela, por
        dia, nos estados com mais alertas — a regra de risco vale para a
        janela inteira (30 dias), então o valor de um dia considera todos os
        alertas da janela até ele. No último dia, é o mesmo valor que o bot
        usa para classificar o estado."""
        top = [
            estado for estado, _ in
            self._query_base(db, inicio, agora, regiao, AlertaDesmatamento.estado, func.count())
            .filter(AlertaDesmatamento.estado.isnot(None))
            .group_by(AlertaDesmatamento.estado)
            .order_by(func.count().desc())
            .limit(MAX_ESTADOS_GRAFICO)
            .all()
        ]
        if not top:
            return []
        linhas = (
            self._query_base(
                db, inicio, agora, regiao,
                AlertaDesmatamento.data_alerta, AlertaDesmatamento.latitude,
                AlertaDesmatamento.longitude, AlertaDesmatamento.estado,
            )
            .filter(AlertaDesmatamento.estado.in_(top))
            .all()
        )
        # Previsão do bot: ajuste do primeiro ao ÚLTIMO dia com alertas — a GFW
        # publica com atraso, então os dias seguintes (até hoje) ainda não
        # têm dados e entram como previsão.
        primeiro, ultimo = self._query_base(
            db, inicio, agora, regiao,
            func.min(AlertaDesmatamento.data_alerta), func.max(AlertaDesmatamento.data_alerta),
        ).one()
        return series_concentracao_por_estado(
            linhas, inicio.date(), agora.date(), RAIO_CLUSTER_KM,
            LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER, acumulado=True,
            ajuste_inicio=primeiro.date() if primeiro else None,
            ajuste_fim=ultimo.date() if ultimo else None,
        )

    def analisar(
        self, db: Session, janela_dias: int = 30, regiao: str | None = None, com_grafico: bool = True,
    ) -> AnaliseBotResultado:
        """`com_grafico=False` pula a série acumulada do gráfico (a parte mais
        cara: dezenas de milhares de alertas) — para quem só precisa do nível
        e do resumo: relatório, chatbot e avaliação de alertas."""
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)

        alertas = self._query_base(db, inicio, agora, regiao).all()

        # Comparação com histórico: período de igual duração imediatamente
        # anterior à janela atual (period-over-period).
        inicio_baseline = inicio - timedelta(days=janela_dias)
        total_baseline = self._query_base(db, inicio_baseline, inicio, regiao).count()
        baseline_diario = total_baseline / janela_dias
        atual_diario = len(alertas) / janela_dias
        var_pct = variacao_pct(atual_diario, baseline_diario)

        comparacao_texto = ""
        if var_pct is not None:
            direcao = "acima" if var_pct >= 0 else "abaixo"
            comparacao_texto = (
                f" Isso é {abs(var_pct):.0f}% {direcao} da média diária dos "
                f"{janela_dias} dias anteriores ({baseline_diario:.1f} alertas/dia)."
            )

        grafico = {
            "series_concentracao": (
                self._series_grafico_em_cache(db, inicio, agora, regiao, janela_dias, len(alertas))
                if com_grafico else []
            ),
            "limiar_atencao": LIMIAR_ATENCAO_CLUSTER,
            "limiar_alto": LIMIAR_ALTO_CLUSTER,
            "raio_km": RAIO_CLUSTER_KM,
        }

        if not alertas:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=(
                    f"Nenhum alerta de perda de cobertura florestal registrado "
                    f"nos últimos {janela_dias} dias (fonte: Global Forest Watch). "
                    f"Isso pode refletir ausência real de alertas ou a integração "
                    f"GFW ainda não estar configurada com uma API key válida."
                    f"{comparacao_texto}"
                ),
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="global_forest_watch",
                detalhes={
                    "total_alertas": 0,
                    **grafico,
                    "media_historica_diaria": round(baseline_diario, 1),
                    "variacao_pct_vs_historico": var_pct,
                },
                limitacoes="Verifique em /api/v1/fontes/status se a integração GFW está configurada.",
                nivel_risco=RiskLevel.NORMAL.value,
            )

        por_estado: dict[str, int] = {}
        for a in alertas:
            estado = a.estado or "desconhecido"
            por_estado[estado] = por_estado.get(estado, 0) + 1

        tamanhos, cluster_amostrado = clusterizar_com_amostra(
            [(a.latitude, a.longitude) for a in alertas], raio_km=RAIO_CLUSTER_KM
        )
        maior_cluster = max(tamanhos) if tamanhos else 0

        estado_top = max(por_estado, key=por_estado.get) if por_estado else "desconhecido"
        nivel_risco = classificar_por_limiar(maior_cluster, LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER)

        aviso_nivel = ""
        if nivel_risco == RiskLevel.ALTO:
            aviso_nivel = " Nível ALTO: concentração de alertas próximos entre si acima do limiar de referência."
        elif nivel_risco == RiskLevel.ATENCAO:
            aviso_nivel = " Nível de ATENÇÃO: concentração de alertas próximos entre si acima do usual."

        aviso_amostra = " (estimado por amostragem, volume muito alto de alertas)" if cluster_amostrado else ""
        resumo = (
            f"{len(alertas)} alertas de perda de cobertura florestal nos últimos "
            f"{janela_dias} dias. Maior concentração espacial: {maior_cluster} "
            f"alertas num raio de {RAIO_CLUSTER_KM:.0f}km{aviso_amostra}. Estado com mais ocorrências: {estado_top}."
            f"{aviso_nivel}{comparacao_texto}"
        )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
            fonte_dados="global_forest_watch",
            detalhes={
                "total_alertas": len(alertas),
                "por_estado": por_estado,
                "estado_mais_afetado": estado_top,
                **grafico,
                "media_historica_diaria": round(baseline_diario, 1),
                "variacao_pct_vs_historico": var_pct,
                "maior_cluster_espacial": maior_cluster,
                "cluster_amostrado": cluster_amostrado,
            },
            limitacoes=(
                "Um alerta de perda de cobertura florestal NÃO é confirmação "
                "automática de desmatamento ilegal — pode incluir manejo "
                "florestal legal ou eventos naturais."
            ),
            nivel_risco=nivel_risco.value,
        )
