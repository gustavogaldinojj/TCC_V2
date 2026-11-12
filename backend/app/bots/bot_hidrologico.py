"""Bot especializado em análise hidrológica (Open-Meteo Flood API)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import statistics

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado, classificar_por_limiar, pior_nivel
from app.models.models import RegistroHidrologico, RiskLevel
from app.utils.regioes_brasil import filtrar_por_regiao
from app.utils.pontos_monitoramento_hidrologico import PONTOS_MONITORAMENTO_CACHE

# Limiares de variação de vazão frente à média histórica do próprio ponto
# (regra "hidrologia_variacao_vazao", ver app/services/regras_risco_seed.py):
# >=50% acima da média = atenção; >=100% = alto. Só avalia a direção "acima"
# (risco de cheia), documentada pela regra — sem limiar sourced para queda
# de vazão (seca), não classificamos essa direção.
LIMIAR_ATENCAO_VARIACAO = 50.0
LIMIAR_ALTO_VARIACAO = 100.0
# Horizonte da previsão de vazão considerado para alertar ANTES da cheia.
DIAS_PREVISAO = 7


class BotHidrologico(BaseBot):
    nome_bot = "bot_hidrologico"

    def analisar(self, db: Session, janela_dias: int = 30, regiao: str | None = None) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)
        fim_previsao = agora + timedelta(days=DIAS_PREVISAO)

        query = db.query(RegistroHidrologico).filter(
            RegistroHidrologico.data_referencia >= inicio,
            RegistroHidrologico.data_referencia <= fim_previsao,
        )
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
                detalhes={"series_vazao": []},
                limitacoes="Sem dados suficientes para avaliar tendências.",
                nivel_risco=RiskLevel.INDETERMINADO.value,
            )

        por_ponto: dict[str, list[RegistroHidrologico]] = {}
        for r in registros:
            por_ponto.setdefault(r.nome_ponto_monitoramento or "desconhecido", []).append(r)

        alertas = []
        alertas_previsao = []
        pontos_classificados: list[dict] = []
        pontos_indeterminados = 0
        series_vazao: list[dict] = []

        for ponto, regs in por_ponto.items():
            observados = sorted(
                [r for r in regs if r.tipo_dado == "observado" and r.vazao_m3s is not None],
                key=lambda x: x.data_referencia,
            )
            media_historica = statistics.mean(r.vazao_m3s for r in observados) if len(observados) >= 5 else None
            # Série do gráfico: criada para TODO ponto (inclusive sem linha de
            # base) e completada com o nível de risco mais abaixo.
            serie_ponto = _serie_vazao_do_ponto(ponto, regs, media_historica, agora)
            series_vazao.append(serie_ponto)

            if not media_historica:
                pontos_indeterminados += 1
                continue  # dados insuficientes para linha de base -> não classifica

            vazao_recente = observados[-1].vazao_m3s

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
            serie_ponto["nivel_risco"] = nivel_ponto.value
            serie_ponto["variacao_atual_pct"] = round(variacao_pct, 1)
            if nivel_ponto in (RiskLevel.ATENCAO, RiskLevel.ALTO):
                alertas.append(info_ponto)

            # Previsão de cheia: maior vazão prevista nos próximos dias,
            # comparada com a MESMA linha de base observada do ponto.
            previstos = [
                r for r in regs
                if r.tipo_dado == "previsao" and r.vazao_m3s is not None and r.data_referencia >= agora
            ]
            if previstos:
                pico = max(previstos, key=lambda r: r.vazao_m3s)
                variacao_prev = ((pico.vazao_m3s - media_historica) / media_historica) * 100
                serie_ponto["pico_previsto"] = {
                    "data": pico.data_referencia.date().isoformat(),
                    "vazao_m3s": pico.vazao_m3s,
                    "variacao_pct": round(variacao_prev, 1),
                }
                if variacao_prev > 0:
                    nivel_prev = classificar_por_limiar(
                        variacao_prev, LIMIAR_ATENCAO_VARIACAO, LIMIAR_ALTO_VARIACAO
                    )
                    serie_ponto["nivel_risco"] = pior_nivel([serie_ponto["nivel_risco"], nivel_prev]).value
                    if nivel_prev in (RiskLevel.ATENCAO, RiskLevel.ALTO):
                        alertas_previsao.append({
                            "ponto": ponto,
                            "variacao_pct": round(variacao_prev, 1),
                            "vazao_prevista_m3s": pico.vazao_m3s,
                            "data_prevista": pico.data_referencia.date().isoformat(),
                            "media_historica_m3s": round(media_historica, 2),
                            "nivel_risco": nivel_prev.value,
                        })

        if pontos_classificados:
            nivel_risco = pior_nivel(
                [p["nivel_risco"] for p in pontos_classificados]
                + [p["nivel_risco"] for p in alertas_previsao]
            )
        else:
            nivel_risco = RiskLevel.INDETERMINADO

        partes_resumo = []
        if alertas:
            nomes = ", ".join(a["ponto"] for a in alertas)
            partes_resumo.append(
                f"{len(alertas)} ponto(s) de monitoramento com vazão observada "
                f"significativamente acima da média histórica do próprio ponto "
                f"nos últimos {janela_dias} dias: {nomes}."
            )
        if alertas_previsao:
            previsoes = "; ".join(
                f"{a['ponto']} (+{a['variacao_pct']:.0f}% em "
                f"{datetime.fromisoformat(a['data_prevista']).strftime('%d/%m')})"
                for a in alertas_previsao
            )
            partes_resumo.append(
                f"Previsão de vazão acima da média histórica nos próximos {DIAS_PREVISAO} dias: {previsoes}."
            )
        if partes_resumo:
            aviso_nivel = " Nível ALTO em pelo menos um ponto." if nivel_risco == RiskLevel.ALTO else " Nível de ATENÇÃO."
            resumo = " ".join(partes_resumo) + aviso_nivel
        else:
            resumo = (
                f"Nenhum ponto de monitoramento apresentou variação relevante de "
                f"vazão frente à sua média histórica nos últimos {janela_dias} dias, "
                f"nem há previsão de alta relevante para os próximos {DIAS_PREVISAO} dias."
            )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
            fonte_dados="open_meteo_flood",
            detalhes={
                "pontos_com_alerta": alertas,
                "pontos_com_alerta_previsao": alertas_previsao,
                "pontos_classificados": pontos_classificados,
                "total_pontos_monitorados": len(por_ponto),
                "pontos_indeterminados": pontos_indeterminados,
                "pontos_em_alerta": len({a["ponto"] for a in alertas + alertas_previsao}),
                "series_vazao": sorted(series_vazao, key=lambda s: s["indice_cor"]),
            },
            limitacoes=(
                "Vazão estimada por modelo hidrológico global não equivale ao "
                "nível real de água em ruas ou bairros. Pontos com menos de 5 "
                "observações históricas não são classificados (dados insuficientes). "
                "Previsões de vazão têm incerteza crescente com o horizonte."
            ),
            nivel_risco=nivel_risco.value,
        )


def _serie_vazao_do_ponto(ponto: str, regs: list, media_historica: float | None, agora: datetime) -> dict:
    """Vazão diária do ponto (observada no passado, prevista no futuro) e
    seus limiares em m³/s, para o gráfico de risco de cheia do frontend.
    Numa mesma data pode existir uma previsão antiga e a observação que a
    substituiu: datas passadas usam só a observação; futuras, só a previsão."""
    por_data: dict = {}
    for r in sorted(regs, key=lambda x: x.data_referencia):
        if r.vazao_m3s is None:
            continue
        futuro = r.data_referencia >= agora
        if r.tipo_dado == ("previsao" if futuro else "observado"):
            por_data[r.data_referencia.date()] = r

    serie = []
    for d, r in sorted(por_data.items()):
        serie.append({
            "data": d.isoformat(),
            "vazao_m3s": round(r.vazao_m3s, 2),
            "tipo": r.tipo_dado,
            "variacao_pct": (
                round(((r.vazao_m3s - media_historica) / media_historica) * 100, 1)
                if media_historica else None
            ),
        })

    nomes = [p["nome"] for p in PONTOS_MONITORAMENTO_CACHE]
    return {
        "ponto": ponto,
        # Posição fixa na lista global de pontos: a cor de um rio no
        # gráfico não muda quando o filtro de região muda.
        "indice_cor": nomes.index(ponto) if ponto in nomes else len(nomes),
        "media_historica_m3s": round(media_historica, 2) if media_historica else None,
        "limiar_atencao_m3s": round(media_historica * (1 + LIMIAR_ATENCAO_VARIACAO / 100), 2) if media_historica else None,
        "limiar_alto_m3s": round(media_historica * (1 + LIMIAR_ALTO_VARIACAO / 100), 2) if media_historica else None,
        "nivel_risco": RiskLevel.INDETERMINADO.value,
        "variacao_atual_pct": None,
        "pico_previsto": None,
        "serie": serie,
    }
