"""Bot especializado em análise do sensor local de nível de água (ESP32)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado
from app.bots.previsao import regressao_linear
from app.models.models import LeituraNivelAgua, SensorConfig

# Previsão do bot (regressão linear do nível × tempo, ver app/bots/previsao.py):
# ajusta nas leituras dos últimos minutos e projeta o curto prazo.
JANELA_AJUSTE_MIN = 30
MIN_LEITURAS_AJUSTE = 10
MIN_DURACAO_AJUSTE_MIN = 5
HORIZONTE_PREVISAO_MIN = 30
# 1 ponto/min: o eixo X do gráfico é categórico (cada ponto tem a mesma
# largura) e as leituras chegam a cada 10 s; com passo maior, o trecho
# previsto ficaria espremido no fim do gráfico.
PASSO_PREVISAO_MIN = 1
# Só anuncia o cruzamento do limiar se ele ocorrer dentro deste prazo.
HORIZONTE_CRUZAMENTO_H = 24


def prever_nivel(
    leituras: list[tuple[datetime, float]], altura_cm: float, limiar_cm: float | None, agora: datetime,
) -> dict:
    """`leituras` = [(data_leitura, nivel_cm), ...] em ordem cronológica.
    Retorna os campos de previsão (vazios se não houver dados suficientes)."""
    vazio = {"previsao": [], "taxa_cm_h": None, "previsao_cruza_limiar_em": None}
    if len(leituras) < MIN_LEITURAS_AJUSTE:
        return vazio
    t0 = leituras[0][0]
    xs = [(t - t0).total_seconds() / 3600 for t, _ in leituras]  # horas
    if xs[-1] * 60 < MIN_DURACAO_AJUSTE_MIN:
        return vazio
    inclinacao, intercepto = regressao_linear(xs, [n for _, n in leituras])

    def nivel_em(t: datetime) -> float:
        h = (t - t0).total_seconds() / 3600
        return min(max(intercepto + inclinacao * h, 0.0), altura_cm)

    ultima = leituras[-1][0]
    previsao = [
        {"data": (ultima + timedelta(minutes=m)).isoformat(), "valor": round(nivel_em(ultima + timedelta(minutes=m)), 1)}
        for m in range(PASSO_PREVISAO_MIN, HORIZONTE_PREVISAO_MIN + 1, PASSO_PREVISAO_MIN)
    ]

    cruza_em = None
    nivel_agora = nivel_em(agora)
    if limiar_cm and inclinacao > 0 and nivel_agora < limiar_cm:
        horas = (limiar_cm - (intercepto + inclinacao * (agora - t0).total_seconds() / 3600)) / inclinacao
        if 0 < horas <= HORIZONTE_CRUZAMENTO_H:
            cruza_em = (agora + timedelta(hours=horas)).isoformat()

    return {"previsao": previsao, "taxa_cm_h": round(inclinacao, 2), "previsao_cruza_limiar_em": cruza_em}


class BotSensorNivelAgua(BaseBot):
    nome_bot = "bot_sensor_nivel_agua"

    def analisar(self, db: Session, sensor_id: int, janela_dias: int = 30) -> AnaliseBotResultado:
        agora = datetime.now(timezone.utc)
        inicio = agora - timedelta(days=janela_dias)

        config = db.get(SensorConfig, sensor_id)
        if config is None:
            return AnaliseBotResultado(
                sucesso=True,
                resumo="Sensor de nível de água não encontrado.",
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="sensor_nivel_agua",
                detalhes={},
                limitacoes="Cadastre o sensor (nome, localização, altura de instalação) para habilitar leituras.",
            )

        leituras = (
            db.query(LeituraNivelAgua)
            .filter(LeituraNivelAgua.sensor_id == sensor_id)
            .filter(LeituraNivelAgua.data_leitura >= inicio)
            .order_by(LeituraNivelAgua.data_leitura.asc())
            .all()
        )

        if not leituras:
            return AnaliseBotResultado(
                sucesso=True,
                resumo=f"Nenhuma leitura recebida do sensor '{config.nome}' nos últimos {janela_dias} dias.",
                periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
                fonte_dados="sensor_nivel_agua",
                detalhes={},
                limitacoes="Sem leituras suficientes para avaliar tendência ou risco.",
            )

        nivel_atual = leituras[-1].nivel_agua_cm
        tendencia = "estável"
        if len(leituras) >= 2:
            diff = nivel_atual - leituras[0].nivel_agua_cm
            if diff > 2:
                tendencia = "subindo"
            elif diff < -2:
                tendencia = "descendo"

        status = "normal"
        if config.limiar_alerta_cm and nivel_atual >= config.limiar_alerta_cm:
            status = "alerta"

        recentes = [
            (l.data_leitura, l.nivel_agua_cm) for l in leituras
            if l.data_leitura >= agora - timedelta(minutes=JANELA_AJUSTE_MIN)
        ]
        previsao = prever_nivel(recentes, config.altura_instalacao_cm, config.limiar_alerta_cm, agora)

        resumo = (
            f"Nível atual em '{config.nome}': {nivel_atual:.1f} cm (tendência {tendencia}). "
            + (
                f"Acima do limiar de alerta configurado ({config.limiar_alerta_cm:.1f} cm)."
                if status == "alerta"
                else "Dentro do limiar configurado."
                if config.limiar_alerta_cm
                else "Nenhum limiar de alerta configurado."
            )
        )

        return AnaliseBotResultado(
            sucesso=True,
            resumo=resumo,
            periodo_analisado=f"{inicio.isoformat()} a {agora.isoformat()}",
            fonte_dados="sensor_nivel_agua",
            detalhes={
                "nivel_atual_cm": nivel_atual,
                "tendencia": tendencia,
                "status": status,
                "limiar_alerta_cm": config.limiar_alerta_cm,
                "total_leituras": len(leituras),
                **previsao,
            },
            limitacoes=(
                "Limiar de alerta definido manualmente pelo usuário na aba Sensor, "
                "sem validação científica — não substitui alertas oficiais de Defesa Civil. "
                f"A previsão projeta a tendência linear dos últimos {JANELA_AJUSTE_MIN} minutos e "
                "não considera chuva futura nem mudanças bruscas de vazão."
            ),
        )
