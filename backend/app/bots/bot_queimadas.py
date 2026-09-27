"""Bot especializado em análise de focos de calor (NASA FIRMS)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.bots.base_bot import BaseBot, AnaliseBotResultado, classificar_por_limiar
from app.models.models import FocoCalor, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

# Limiares de concentração espacial (regra "queimadas_concentracao_espacial",
# ver app/services/regras_risco_seed.py): >=10 focos próximos = atenção;
# >=30 = alto.
LIMIAR_ATENCAO_CLUSTER = 10
LIMIAR_ALTO_CLUSTER = 30


class BotQueimadas(BaseBot):
    nome_bot = "bot_queimadas"

    def analisar(self, db: Session, janela_horas: int = 24, regiao: str | None = None) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(hours=janela_horas)

        query = (
            db.query(FocoCalor)
            .filter(FocoCalor.data_hora_deteccao >= inicio)
            .filter(FocoCalor.confianca.notin_(["l", "low", "0", "low_confidence"]))
        )
        focos = filtrar_por_regiao(query, FocoCalor, regiao).all()

        if not focos:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=(
                    f"Nenhum foco de calor com confiança nominal/alta registrado "
                    f"nas últimas {janela_horas}h no Brasil (fonte: NASA FIRMS)."
                ),
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="nasa_firms",
                detalhes={"total_focos": 0},
                limitacoes="Ausência de focos pode indicar cobertura de nuvens sobre a área, não necessariamente ausência real de queimadas.",
                nivel_risco=RiskLevel.NORMAL.value,
            )

        por_estado: dict[str, int] = {}
        for f in focos:
            estado = f.estado or "desconhecido"
            por_estado[estado] = por_estado.get(estado, 0) + 1

        estado_top = max(por_estado, key=por_estado.get)

        # Concentração espacial simplificada: agrupamento por arredondamento
        # de coordenadas (~5km), conforme regra "queimadas_concentracao_espacial".
        clusters: dict[tuple, int] = {}
        for f in focos:
            chave = (round(f.latitude, 2), round(f.longitude, 2))
            clusters[chave] = clusters.get(chave, 0) + 1
        maior_cluster = max(clusters.values()) if clusters else 0
        nivel_risco = classificar_por_limiar(maior_cluster, LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER)

        aviso_nivel = ""
        if nivel_risco == RiskLevel.ALTO:
            aviso_nivel = " Nível ALTO: concentração espacial elevada de focos, acima do limiar de referência."
        elif nivel_risco == RiskLevel.ATENCAO:
            aviso_nivel = " Nível de ATENÇÃO: concentração espacial de focos acima do usual."

        resumo = (
            f"{len(focos)} focos de calor com confiança nominal/alta detectados "
            f"nas últimas {janela_horas}h no Brasil. Estado com mais ocorrências: "
            f"{estado_top} ({por_estado[estado_top]} focos). Maior concentração "
            f"espacial observada: {maior_cluster} focos próximos entre si."
            f"{aviso_nivel}"
        )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
            fonte_dados="nasa_firms",
            detalhes={
                "total_focos": len(focos),
                "por_estado": por_estado,
                "estado_mais_afetado": estado_top,
                "maior_cluster_espacial": maior_cluster,
            },
            limitacoes=(
                "Um foco de calor detectado por satélite não confirma incêndio "
                "de grandes proporções; pode incluir queimadas controladas, "
                "atividade agrícola e outras fontes de calor."
            ),
            nivel_risco=nivel_risco.value,
        )
