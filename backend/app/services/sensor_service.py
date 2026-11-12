"""
Regras compartilhadas sobre os sensores de nível de água — usadas pela aba
"Meus sensores", pelo mapa e pelo dashboard, para que todos mostrem o mesmo
status (normal/alerta) a partir da mesma última leitura.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.models import LeituraNivelAgua, SensorConfig
from app.utils.estados_brasil import resolver_estado_por_coordenada


def ultimas_leituras(db: Session, sensor_ids: list[int]) -> dict[int, LeituraNivelAgua]:
    """Leitura mais recente de cada sensor, numa única consulta
    (DISTINCT ON do Postgres) — evita uma query por sensor na listagem."""
    if not sensor_ids:
        return {}
    linhas = (
        db.query(LeituraNivelAgua)
        .filter(LeituraNivelAgua.sensor_id.in_(sensor_ids))
        .distinct(LeituraNivelAgua.sensor_id)
        .order_by(LeituraNivelAgua.sensor_id, LeituraNivelAgua.data_leitura.desc())
        .all()
    )
    return {leitura.sensor_id: leitura for leitura in linhas}


def status_sensor(sensor: SensorConfig, ultima: LeituraNivelAgua | None) -> str:
    if ultima is None:
        return "sem_leituras"
    if sensor.limiar_alerta_cm is not None and ultima.nivel_agua_cm >= sensor.limiar_alerta_cm:
        return "alerta"
    return "normal"


def resumo_sensor(sensor: SensorConfig, ultima: LeituraNivelAgua | None, privado: bool = False) -> dict:
    """Dicionário no formato de `SensorPublicoOut` (ou `SensorOut` se
    `privado=True`, com token do dispositivo e dono — só para dono/admin)."""
    dados = {
        "id": sensor.id,
        "nome": sensor.nome,
        "latitude": sensor.latitude,
        "longitude": sensor.longitude,
        "estado": resolver_estado_por_coordenada(sensor.latitude, sensor.longitude),
        "limiar_alerta_cm": sensor.limiar_alerta_cm,
        "status": status_sensor(sensor, ultima),
        "ultima_leitura": (
            {
                "nivel_agua_cm": ultima.nivel_agua_cm,
                "distancia_cm": ultima.distancia_cm,
                "data_leitura": ultima.data_leitura,
            }
            if ultima else None
        ),
    }
    if privado:
        dados.update({
            "altura_instalacao_cm": sensor.altura_instalacao_cm,
            "dono_nome": sensor.usuario.nome if sensor.usuario else None,
            "device_token": sensor.device_token,
            "atualizado_em": sensor.atualizado_em,
        })
    return dados
