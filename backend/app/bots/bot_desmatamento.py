"""Bot especializado em análise de alertas de perda de cobertura florestal (GFW)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.base_bot import (
    BaseBot, AnaliseBotResultado, classificar_por_limiar, serie_diaria_de_query, variacao_pct,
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


class BotDesmatamento(BaseBot):
    nome_bot = "bot_desmatamento"

    def _query_base(self, db: Session, inicio, fim, regiao: str | None):
        # Seleciona só as colunas realmente usadas (lat/lon/estado) — com a
        # tabela na casa das centenas de milhares de linhas, hidratar o
        # objeto ORM inteiro (incluindo o JSONB de payload bruto) por linha
        # é o gargalo real desta consulta, não a clusterização em si.
        q = (
            db.query(AlertaDesmatamento.latitude, AlertaDesmatamento.longitude, AlertaDesmatamento.estado)
            .filter(AlertaDesmatamento.data_alerta >= inicio)
            .filter(AlertaDesmatamento.data_alerta < fim)
        )
        return filtrar_por_regiao(q, AlertaDesmatamento, regiao)

    def analisar(self, db: Session, janela_dias: int = 30, regiao: str | None = None) -> AnaliseBotResultado:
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

        # Série diária, mesma janela da análise (para o gráfico de tendência).
        serie_diaria = serie_diaria_de_query(
            self._query_base(db, inicio, agora, regiao), AlertaDesmatamento.data_alerta
        )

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
                    "serie_diaria": serie_diaria,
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
                "serie_diaria": serie_diaria,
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
