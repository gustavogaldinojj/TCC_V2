"""Bot especializado em análise de focos de calor (NASA FIRMS)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bots.base_bot import (
    BaseBot, AnaliseBotResultado, classificar_por_limiar, variacao_pct,
    series_concentracao_por_estado, MAX_ESTADOS_GRAFICO,
)
from app.bots.clustering import clusterizar_com_amostra
from app.bots.risco_fogo import (
    DiaClima, calcular_fma, classificar_fma, LIMIAR_ATENCAO_FMA, LIMIAR_ALTO_FMA,
)
from app.models.models import FocoCalor, RegistroMeteorologico, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

FUSO = ZoneInfo("America/Sao_Paulo")
# Previsão de risco de fogo (FMA, ver app/bots/risco_fogo.py): os dias
# observados aquecem o acumulado; o gráfico mostra só o fim deles + a previsão.
DIAS_AQUECIMENTO_FMA = 30
DIAS_OBSERVADOS_GRAFICO_FMA = 14
DIAS_PREVISAO_FMA = 7
LIMITACAO_PREVISAO_FMA = (
    "A previsão de risco de fogo (Fórmula de Monte Alegre) mede a propensão meteorológica ao fogo, "
    "não prevê focos; usa a umidade mínima diária (a fórmula original usa a das 13h), não considera "
    "a vegetação e tem um único ponto por estado (a capital)."
)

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
        # Previsão do bot: ajuste do primeiro dia com focos até ONTEM — hoje
        # ainda está chegando (FIRMS é quase tempo real) e entra como previsão.
        primeiro = self._query_base(db, inicio_serie, agora, regiao, func.min(FocoCalor.data_hora_deteccao)).scalar()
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
            ajuste_inicio=primeiro.date() if primeiro else None,
            ajuste_fim=agora.date() - timedelta(days=1),
        )

    def _previsao_risco_fogo(self, db: Session, regiao: str | None) -> tuple[list[dict], dict | None]:
        """
        PREVISÃO feita pelo próprio bot: índice de risco de fogo (Fórmula de
        Monte Alegre) dos próximos DIAS_PREVISAO_FMA dias por UF, calculado a
        partir da umidade e da chuva (observadas e previstas) da coleta de
        clima — um ponto por capital.

        Retorna (séries dos estados com maior risco previsto, resumo do pior
        estado). Séries vazias se ainda não houver umidade coletada.
        """
        hoje = datetime.now(FUSO).date()
        inicio = datetime.combine(hoje - timedelta(days=DIAS_AQUECIMENTO_FMA), datetime.min.time(), tzinfo=timezone.utc)
        fim = datetime.combine(hoje + timedelta(days=DIAS_PREVISAO_FMA), datetime.min.time(), tzinfo=timezone.utc)

        query = db.query(
            RegistroMeteorologico.estado, RegistroMeteorologico.data_referencia, RegistroMeteorologico.tipo_dado,
            RegistroMeteorologico.umidade_min_pct, RegistroMeteorologico.precipitacao_mm,
        ).filter(
            RegistroMeteorologico.data_referencia >= inicio,
            RegistroMeteorologico.data_referencia <= fim,
            RegistroMeteorologico.estado.isnot(None),
        )
        # Mesmo filtro do bot de clima: UF pela coluna; macrorregião pelo bbox.
        if regiao and len(regiao) == 2:
            query = query.filter(RegistroMeteorologico.estado == regiao.upper())
        else:
            query = filtrar_por_regiao(query, RegistroMeteorologico, regiao)

        por_estado: dict[str, list[DiaClima]] = {}
        for estado, data_ref, tipo, umidade, chuva in query.order_by(RegistroMeteorologico.data_referencia).all():
            por_estado.setdefault(estado, []).append(
                DiaClima(data=data_ref.date(), umidade_pct=umidade, chuva_mm=chuva, previsto=tipo == "previsao")
            )

        calculados = []
        for estado, dias in por_estado.items():
            if not any(d.umidade_pct is not None for d in dias):
                continue  # coleta antiga, ainda sem umidade
            valores = calcular_fma(dias)
            pontos = [
                {"data": d.data.isoformat(), "valor": v, "tipo": "previsao" if d.previsto else "observado"}
                for d, v in zip(dias, valores)
            ]
            observados = [p for p in pontos if p["tipo"] == "observado"]
            previstos = [p for p in pontos if p["tipo"] == "previsao"]
            if not previstos:
                continue
            pico = max(previstos, key=lambda p: p["valor"])
            classe, nivel = classificar_fma(pico["valor"])
            calculados.append({
                "estado": estado,
                "nivel_risco": nivel.value,
                "classe_pico": classe,
                "valor_atual": observados[-1]["valor"] if observados else None,
                "pico_previsto": {"data": pico["data"], "valor": pico["valor"]},
                "serie": observados[-DIAS_OBSERVADOS_GRAFICO_FMA:] + previstos,
            })

        if not calculados:
            return [], None

        calculados.sort(key=lambda s: s["pico_previsto"]["valor"], reverse=True)
        pior = calculados[0]
        resumo = {
            "estado": pior["estado"],
            "pico_fma": pior["pico_previsto"]["valor"],
            "data": pior["pico_previsto"]["data"],
            "classe": pior["classe_pico"],
            "nivel_risco": pior["nivel_risco"],
            "estados_risco_alto_ou_mais": [
                s["estado"] for s in calculados if s["nivel_risco"] in (RiskLevel.ALTO.value, RiskLevel.CRITICO.value)
            ],
            "metodo": "Fórmula de Monte Alegre (Soares, 1972) sobre umidade mínima e chuva previstas",
        }
        series = [
            {**s, "indice_cor": i} for i, s in enumerate(calculados[:MAX_ESTADOS_GRAFICO])
        ]
        return series, resumo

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
        # Previsão é barata (27 pontos × ~37 dias): o resumo entra sempre
        # (chat/relatório); as séries só quando há gráfico.
        series_risco_fogo, risco_fogo_previsto = self._previsao_risco_fogo(db, regiao)
        grafico = {
            "series_concentracao": series_concentracao,
            "limiar_atencao": LIMIAR_ATENCAO_CLUSTER,
            "limiar_alto": LIMIAR_ALTO_CLUSTER,
            "raio_km": RAIO_CLUSTER_KM,
            "series_risco_fogo": series_risco_fogo if com_grafico else [],
            "risco_fogo_previsto": risco_fogo_previsto,
            "limiares_risco_fogo": {"atencao": LIMIAR_ATENCAO_FMA, "alto": LIMIAR_ALTO_FMA},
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
                limitacoes=(
                    "Ausência de focos pode indicar cobertura de nuvens sobre a área, não necessariamente "
                    "ausência real de queimadas. " + LIMITACAO_PREVISAO_FMA
                ),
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
                "atividade agrícola e outras fontes de calor. " + LIMITACAO_PREVISAO_FMA
            ),
            nivel_risco=nivel_risco.value,
        )
