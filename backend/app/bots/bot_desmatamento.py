"""Bot especializado em análise de alertas de perda de cobertura florestal (GFW)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado, classificar_por_limiar
from app.models.models import AlertaDesmatamento, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

# Limiares de concentração de alertas (regra "desmatamento_area_concentrada",
# ver app/services/regras_risco_seed.py): >=3 alertas próximos = atenção;
# >=10 = alto.
LIMIAR_ATENCAO_CLUSTER = 3
LIMIAR_ALTO_CLUSTER = 10


class BotDesmatamento(BaseBot):
    nome_bot = "bot_desmatamento"

    def analisar(self, db: Session, janela_dias: int = 30, regiao: str | None = None) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)

        query = db.query(AlertaDesmatamento).filter(AlertaDesmatamento.data_alerta >= inicio)
        alertas = filtrar_por_regiao(query, AlertaDesmatamento, regiao).all()

        if not alertas:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=(
                    f"Nenhum alerta de perda de cobertura florestal registrado "
                    f"nos últimos {janela_dias} dias (fonte: Global Forest Watch). "
                    f"Isso pode refletir ausência real de alertas ou a integração "
                    f"GFW ainda não estar configurada com uma API key válida."
                ),
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="global_forest_watch",
                detalhes={"total_alertas": 0},
                limitacoes="Verifique em /api/v1/fontes/status se a integração GFW está configurada.",
                nivel_risco=RiskLevel.NORMAL.value,
            )

        por_estado: dict[str, int] = {}
        for a in alertas:
            estado = a.estado or "desconhecido"
            por_estado[estado] = por_estado.get(estado, 0) + 1

        clusters: dict[tuple, int] = {}
        for a in alertas:
            chave = (round(a.latitude, 2), round(a.longitude, 2))
            clusters[chave] = clusters.get(chave, 0) + 1
        maior_cluster = max(clusters.values()) if clusters else 0

        estado_top = max(por_estado, key=por_estado.get) if por_estado else "desconhecido"
        nivel_risco = classificar_por_limiar(maior_cluster, LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER)

        aviso_nivel = ""
        if nivel_risco == RiskLevel.ALTO:
            aviso_nivel = " Nível ALTO: concentração de alertas próximos entre si acima do limiar de referência."
        elif nivel_risco == RiskLevel.ATENCAO:
            aviso_nivel = " Nível de ATENÇÃO: concentração de alertas próximos entre si acima do usual."

        resumo = (
            f"{len(alertas)} alertas de perda de cobertura florestal nos últimos "
            f"{janela_dias} dias. Maior concentração espacial: {maior_cluster} "
            f"alertas próximos entre si. Estado com mais ocorrências: {estado_top}."
            f"{aviso_nivel}"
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
                "maior_cluster_espacial": maior_cluster,
            },
            limitacoes=(
                "Um alerta de perda de cobertura florestal NÃO é confirmação "
                "automática de desmatamento ilegal — pode incluir manejo "
                "florestal legal ou eventos naturais."
            ),
            nivel_risco=nivel_risco.value,
        )
