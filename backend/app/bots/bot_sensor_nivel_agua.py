"""Bot especializado em análise do sensor local de nível de água (ESP32)."""
from __future__ import annotations
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.bots.base_bot import BaseBot, AnaliseBotResultado
from app.models.models import LeituraNivelAgua, SensorConfig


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
            },
            limitacoes=(
                "Limiar de alerta definido manualmente pelo usuário na aba Sensor, "
                "sem validação científica — não substitui alertas oficiais de Defesa Civil."
            ),
        )
