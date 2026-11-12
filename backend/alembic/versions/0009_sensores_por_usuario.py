"""sensores por usuário: dono do sensor, leituras por sensor, cooldown por sensor

Revision ID: 0009_sensores_por_usuario
Revises: 0008_clima_alertas
Create Date: 2026-11-12

"""
from alembic import op
import sqlalchemy as sa

revision = "0009_sensores_por_usuario"
down_revision = "0008_clima_alertas"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "sensor_config",
        sa.Column("usuario_id", sa.String(36), sa.ForeignKey("usuarios.id"), nullable=True),
    )
    op.create_index("ix_sensor_config_usuario_id", "sensor_config", ["usuario_id"])
    op.create_unique_constraint("uq_sensor_config_device_token", "sensor_config", ["device_token"])

    op.add_column(
        "leituras_nivel_agua",
        sa.Column(
            "sensor_id", sa.Integer,
            sa.ForeignKey("sensor_config.id", ondelete="CASCADE"), nullable=True,
        ),
    )
    op.create_index(
        "ix_leitura_nivel_agua_sensor_data", "leituras_nivel_agua", ["sensor_id", "data_leitura"]
    )

    op.add_column("alertas_enviados", sa.Column("sensor_id", sa.Integer, nullable=True))

    # Até aqui só existia UM sensor (linha única): todas as leituras são dele.
    op.execute("UPDATE leituras_nivel_agua SET sensor_id = (SELECT min(id) FROM sensor_config)")
    # Sensor legado ganha como dono a conta admin mais antiga, se houver.
    # Se ainda não houver, `_promover_admin_inicial` (main.py) resolve no startup.
    op.execute(
        """
        UPDATE sensor_config SET usuario_id = (
            SELECT id FROM usuarios WHERE is_admin ORDER BY criado_em LIMIT 1
        )
        WHERE usuario_id IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("alertas_enviados", "sensor_id")
    op.drop_index("ix_leitura_nivel_agua_sensor_data", table_name="leituras_nivel_agua")
    op.drop_column("leituras_nivel_agua", "sensor_id")
    op.drop_constraint("uq_sensor_config_device_token", "sensor_config", type_="unique")
    op.drop_index("ix_sensor_config_usuario_id", table_name="sensor_config")
    op.drop_column("sensor_config", "usuario_id")
