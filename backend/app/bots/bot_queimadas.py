"""Bot especializado em análise de focos de calor (NASA FIRMS)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bots.base_bot import (
    BaseBot, AnaliseBotResultado, classificar_por_limiar, variacao_pct,
    series_concentracao_por_estado, MAX_ESTADOS_GRAFICO,
)
from app.bots.clustering import clusterizar_com_amostra
from app.models.models import FocoCalor, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

# Limiares de concentração espacial (regra "queimadas_concentracao_espacial",
# ver app/services/regras_risco_seed.py): raio de 5km, >=10 focos = atenção;
# >=30 = alto.
LIMIAR_ATENCAO_CLUSTER = 10
LIMIAR_ALTO_CLUSTER = 30
RAIO_CLUSTER_KM = 5.0

# Janela usada só para a comparação com o histórico (não afeta a
# classificação de risco, que continua baseada nos limiares acima — a
# comparação é informativa, para não introduzir um segundo limiar sem fonte).
JANELA_COMPARACAO_DIAS = 14
# Janela fixa (independente de `janela_horas`) para o gráfico de tendência.
JANELA_SERIE_DIAS = 30


class BotQueimadas(BaseBot):
    nome_bot = "bot_queimadas"

    def _query_base(self, db: Session, inicio, fim, regiao: str | None, *colunas):
        # Seleciona só as colunas realmente usadas (lat/lon/estado) — evita
        # hidratar o objeto ORM inteiro (incluindo o JSONB de payload bruto)
        # por linha; gargalo real quando o volume cresce, não a clusterização.
        colunas = colunas or (FocoCalor.latitude, FocoCalor.longitude, FocoCalor.estado)
        q = (
            db.query(*colunas)
            .filter(FocoCalor.data_hora_deteccao >= inicio)
            .filter(FocoCalor.data_hora_deteccao < fim)
            .filter(FocoCalor.confianca.notin_(["l", "low", "0", "low_confidence"]))
        )
        return filtrar_por_regiao(q, FocoCalor, regiao)

    def _series_grafico(self, db: Session, agora, regiao: str | None, focos: list) -> list[dict]:
        """Maior concentração de focos por dia, nos estados com mais focos
        dos últimos JANELA_SERIE_DIAS dias — a mesma métrica e limiares da
        classificação de risco, para o gráfico do frontend."""
        inicio_serie = agora - timedelta(days=JANELA_SERIE_DIAS)
        top = [
            estado for estado, _ in
            self._query_base(db, inicio_serie, agora, regiao, FocoCalor.estado, func.count())
            .filter(FocoCalor.estado.isnot(None))
            .group_by(FocoCalor.estado)
            .order_by(func.count().desc())
            .limit(MAX_ESTADOS_GRAFICO)
            .all()
        ]
        if not top:
            return []
        linhas = (
            self._query_base(
                db, inicio_serie, agora, regiao,
                FocoCalor.data_hora_deteccao, FocoCalor.latitude, FocoCalor.longitude, FocoCalor.estado,
            )
            .filter(FocoCalor.estado.in_(top))
            .all()
        )
        # Valor "atual" de cada estado = mesma janela de 24h usada na classificação.
        valores_atuais = {}
        for estado in top:
            pts = [(f.latitude, f.longitude) for f in focos if f.estado == estado]
            tamanhos, _ = clusterizar_com_amostra(pts, raio_km=RAIO_CLUSTER_KM)
            valores_atuais[estado] = max(tamanhos, default=0)
        return series_concentracao_por_estado(
            linhas, inicio_serie.date(), agora.date(), RAIO_CLUSTER_KM,
            LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER, acumulado=False,
            valores_atuais=valores_atuais,
        )

    def analisar(
        self, db: Session, janela_horas: int = 24, regiao: str | None = None, com_grafico: bool = True,
    ) -> AnaliseBotResultado:
        """`com_grafico=False` pula a série por estado do gráfico (cara de
        calcular) — para quem só precisa do nível e do resumo: relatório,
        chatbot e avaliação de alertas."""
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(hours=janela_horas)

        focos = self._query_base(db, inicio, agora, regiao).all()

        # Comparação com histórico: média diária dos JANELA_COMPARACAO_DIAS
        # dias imediatamente anteriores à janela atual.
        inicio_baseline = inicio - timedelta(days=JANELA_COMPARACAO_DIAS)
        total_baseline = self._query_base(db, inicio_baseline, inicio, regiao).count()
        media_historica_diaria = total_baseline / JANELA_COMPARACAO_DIAS
        dias_equivalentes = janela_horas / 24
        atual_diario = len(focos) / dias_equivalentes if dias_equivalentes else len(focos)
        var_pct = variacao_pct(atual_diario, media_historica_diaria)

        comparacao_texto = ""
        if var_pct is not None:
            direcao = "acima" if var_pct >= 0 else "abaixo"
            comparacao_texto = (
                f" Isso é {abs(var_pct):.0f}% {direcao} da média diária dos "
                f"{JANELA_COMPARACAO_DIAS} dias anteriores ({media_historica_diaria:.1f} focos/dia)."
            )

        series_concentracao = self._series_grafico(db, agora, regiao, focos) if com_grafico else []
        grafico = {
            "series_concentracao": series_concentracao,
            "limiar_atencao": LIMIAR_ATENCAO_CLUSTER,
            "limiar_alto": LIMIAR_ALTO_CLUSTER,
            "raio_km": RAIO_CLUSTER_KM,
        }

        if not focos:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=(
                    f"Nenhum foco de calor com confiança nominal/alta registrado "
                    f"nas últimas {janela_horas}h no Brasil (fonte: NASA FIRMS)."
                    f"{comparacao_texto}"
                ),
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="nasa_firms",
                detalhes={
                    "total_focos": 0,
                    **grafico,
                    "media_historica_diaria": round(media_historica_diaria, 1),
                    "variacao_pct_vs_historico": var_pct,
                },
                limitacoes="Ausência de focos pode indicar cobertura de nuvens sobre a área, não necessariamente ausência real de queimadas.",
                nivel_risco=RiskLevel.NORMAL.value,
            )

        por_estado: dict[str, int] = {}
        for f in focos:
            estado = f.estado or "desconhecido"
            por_estado[estado] = por_estado.get(estado, 0) + 1

        estado_top = max(por_estado, key=por_estado.get)

        # Concentração espacial por raio real (grade + união-busca, ver
        # app/bots/clustering.py), conforme regra "queimadas_concentracao_espacial".
        tamanhos, cluster_amostrado = clusterizar_com_amostra(
            [(f.latitude, f.longitude) for f in focos], raio_km=RAIO_CLUSTER_KM
        )
        maior_cluster = max(tamanhos) if tamanhos else 0
        nivel_risco = classificar_por_limiar(maior_cluster, LIMIAR_ATENCAO_CLUSTER, LIMIAR_ALTO_CLUSTER)

        aviso_nivel = ""
        if nivel_risco == RiskLevel.ALTO:
            aviso_nivel = " Nível ALTO: concentração espacial elevada de focos, acima do limiar de referência."
        elif nivel_risco == RiskLevel.ATENCAO:
            aviso_nivel = " Nível de ATENÇÃO: concentração espacial de focos acima do usual."

        aviso_amostra = " (estimado por amostragem, volume muito alto de focos)" if cluster_amostrado else ""
        resumo = (
            f"{len(focos)} focos de calor com confiança nominal/alta detectados "
            f"nas últimas {janela_horas}h no Brasil. Estado com mais ocorrências: "
            f"{estado_top} ({por_estado[estado_top]} focos). Maior concentração "
            f"espacial observada: {maior_cluster} focos num raio de {RAIO_CLUSTER_KM:.0f}km{aviso_amostra}."
            f"{aviso_nivel}{comparacao_texto}"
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
                **grafico,
                "media_historica_diaria": round(media_historica_diaria, 1),
                "variacao_pct_vs_historico": var_pct,
                "maior_cluster_espacial": maior_cluster,
                "cluster_amostrado": cluster_amostrado,
            },
            limitacoes=(
                "Um foco de calor detectado por satélite não confirma incêndio "
                "de grandes proporções; pode incluir queimadas controladas, "
                "atividade agrícola e outras fontes de calor."
            ),
            nivel_risco=nivel_risco.value,
        )
