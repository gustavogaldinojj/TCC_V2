"""Bot especializado em análise hidrológica (Open-Meteo Flood API)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import statistics

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado, classificar_por_limiar, serie_diaria_de_query
from app.models.models import RegistroHidrologico, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao

# Limiares de variação de vazão frente à média histórica do próprio ponto
# (regra "hidrologia_variacao_vazao", ver app/services/regras_risco_seed.py):
# >=50% acima da média = atenção; >=100% = alto. Só avalia a direção "acima"
# (risco de cheia), documentada pela regra — sem limiar sourced para queda
# de vazão (seca), não classificamos essa direção.
LIMIAR_ATENCAO_VARIACAO = 50.0
LIMIAR_ALTO_VARIACAO = 100.0


class BotHidrologico(BaseBot):
    nome_bot = "bot_hidrologico"

    def analisar(self, db: Session, janela_dias: int = 30, regiao: str | None = None) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)

        query = db.query(RegistroHidrologico).filter(RegistroHidrologico.data_referencia >= inicio)
        registros = filtrar_por_regiao(query, RegistroHidrologico, regiao).all()

        # Série diária (registros observados por dia) para o gráfico de
        # tendência — mesmo formato usado por queimadas/desmatamento.
        query_observados = db.query(RegistroHidrologico).filter(
            RegistroHidrologico.data_referencia >= inicio,
            RegistroHidrologico.tipo_dado == "observado",
        )
        serie_diaria = serie_diaria_de_query(
            filtrar_por_regiao(query_observados, RegistroHidrologico, regiao),
            RegistroHidrologico.data_referencia,
        )

        if not registros:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=f"Nenhum dado hidrológico disponível para os últimos {janela_dias} dias.",
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="open_meteo_flood",
                detalhes={"serie_diaria": serie_diaria},
                limitacoes="Sem dados suficientes para avaliar tendências.",
                nivel_risco=RiskLevel.INDETERMINADO.value,
            )

        por_ponto: dict[str, list[RegistroHidrologico]] = {}
        for r in registros:
            por_ponto.setdefault(r.nome_ponto_monitoramento or "desconhecido", []).append(r)

        alertas = []
        pontos_classificados: list[dict] = []
        pontos_indeterminados = 0

        for ponto, regs in por_ponto.items():
            observados = sorted(
                [r for r in regs if r.tipo_dado == "observado"],
                key=lambda x: x.data_referencia,
            )
            if len(observados) < 5:
                pontos_indeterminados += 1
                continue  # dados insuficientes para linha de base -> não classifica

            media_historica = statistics.mean(r.vazao_m3s for r in observados if r.vazao_m3s is not None)
            vazao_recente = observados[-1].vazao_m3s

            if not media_historica or vazao_recente is None:
                pontos_indeterminados += 1
                continue

            variacao_pct = ((vazao_recente - media_historica) / media_historica) * 100
            # Só avalia variação positiva (risco de cheia) — ver nota sobre
            # ausência de limiar sourced para queda de vazão, no topo do arquivo.
            nivel_ponto = (
                classificar_por_limiar(variacao_pct, LIMIAR_ATENCAO_VARIACAO, LIMIAR_ALTO_VARIACAO)
                if variacao_pct >= 0
                else RiskLevel.NORMAL
            )
            info_ponto = {
                "ponto": ponto,
                "variacao_pct": round(variacao_pct, 1),
                "vazao_recente_m3s": vazao_recente,
                "media_historica_m3s": round(media_historica, 2),
                "nivel_risco": nivel_ponto.value,
            }
            pontos_classificados.append(info_ponto)
            if nivel_ponto in (RiskLevel.ATENCAO, RiskLevel.ALTO):
                alertas.append(info_ponto)

        if pontos_classificados:
            piores = [RiskLevel(p["nivel_risco"]) for p in pontos_classificados]
            if RiskLevel.ALTO in piores:
                nivel_risco = RiskLevel.ALTO
            elif RiskLevel.ATENCAO in piores:
                nivel_risco = RiskLevel.ATENCAO
            else:
                nivel_risco = RiskLevel.NORMAL
        else:
            nivel_risco = RiskLevel.INDETERMINADO

        if alertas:
            nomes = ", ".join(a["ponto"] for a in alertas)
            aviso_nivel = " Nível ALTO em pelo menos um ponto." if nivel_risco == RiskLevel.ALTO else " Nível de ATENÇÃO."
            resumo = (
                f"{len(alertas)} ponto(s) de monitoramento com vazão observada "
                f"significativamente acima da média histórica do próprio ponto "
                f"nos últimos {janela_dias} dias: {nomes}.{aviso_nivel}"
            )
        else:
            resumo = (
                f"Nenhum ponto de monitoramento apresentou variação relevante de "
                f"vazão frente à sua média histórica nos últimos {janela_dias} dias."
            )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
            fonte_dados="open_meteo_flood",
            detalhes={
                "pontos_com_alerta": alertas,
                "pontos_classificados": pontos_classificados,
                "total_pontos_monitorados": len(por_ponto),
                "pontos_indeterminados": pontos_indeterminados,
                "serie_diaria": serie_diaria,
            },
            limitacoes=(
                "Vazão estimada por modelo hidrológico global não equivale ao "
                "nível real de água em ruas ou bairros. Pontos com menos de 5 "
                "observações históricas não são classificados (dados insuficientes)."
            ),
            nivel_risco=nivel_risco.value,
        )
