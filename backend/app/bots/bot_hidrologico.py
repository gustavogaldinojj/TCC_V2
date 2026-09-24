"""Bot especializado em análise hidrológica (Open-Meteo Flood API)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone
import statistics

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado
from app.models.models import RegistroHidrologico
from app.utils.regioes_brasil import filtrar_por_regiao


class BotHidrologico(BaseBot):
    nome_bot = "bot_hidrologico"

    def analisar(self, db: Session, janela_dias: int = 30, regiao: str | None = None) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)

        query = db.query(RegistroHidrologico).filter(RegistroHidrologico.data_referencia >= inicio)
        registros = filtrar_por_regiao(query, RegistroHidrologico, regiao).all()

        if not registros:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=f"Nenhum dado hidrológico disponível para os últimos {janela_dias} dias.",
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="open_meteo_flood",
                detalhes={},
                limitacoes="Sem dados suficientes para avaliar tendências.",
            )

        por_ponto: dict[str, list[RegistroHidrologico]] = {}
        for r in registros:
            por_ponto.setdefault(r.nome_ponto_monitoramento or "desconhecido", []).append(r)

        alertas = []
        for ponto, regs in por_ponto.items():
            observados = sorted(
                [r for r in regs if r.tipo_dado == "observado"],
                key=lambda x: x.data_referencia,
            )
            previstos = sorted(
                [r for r in regs if r.tipo_dado == "previsao"],
                key=lambda x: x.data_referencia,
            )
            if len(observados) < 5:
                continue  # dados insuficientes para linha de base -> não classifica

            media_historica = statistics.mean(r.vazao_m3s for r in observados if r.vazao_m3s is not None)
            vazao_recente = observados[-1].vazao_m3s

            if media_historica and vazao_recente is not None:
                variacao_pct = ((vazao_recente - media_historica) / media_historica) * 100
                if variacao_pct >= 50:
                    alertas.append({
                        "ponto": ponto,
                        "variacao_pct": round(variacao_pct, 1),
                        "vazao_recente_m3s": vazao_recente,
                        "media_historica_m3s": round(media_historica, 2),
                    })

        if alertas:
            nomes = ", ".join(a["ponto"] for a in alertas)
            resumo = (
                f"{len(alertas)} ponto(s) de monitoramento com vazão observada "
                f"significativamente acima da média histórica do próprio ponto "
                f"nos últimos {janela_dias} dias: {nomes}."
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
            detalhes={"pontos_com_alerta": alertas, "total_pontos_monitorados": len(por_ponto)},
            limitacoes=(
                "Vazão estimada por modelo hidrológico global não equivale ao "
                "nível real de água em ruas ou bairros. Pontos com menos de 5 "
                "observações históricas não são classificados (dados insuficientes)."
            ),
        )
