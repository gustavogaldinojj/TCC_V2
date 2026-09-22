"""add sensor_config and leituras_nivel_agua

Revision ID: 0002_sensor_nivel_agua
Revises: 0001_initial
Create Date: 2026-09-22

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0002_sensor_nivel_agua"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "sensor_config",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("nome", sa.String(200), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("altura_instalacao_cm", sa.Float, nullable=False),
        sa.Column("limiar_alerta_cm", sa.Float),
        sa.Column("device_token", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
        sa.Column("atualizado_em", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "leituras_nivel_agua",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("distancia_cm", sa.Float, nullable=False),
        sa.Column("nivel_agua_cm", sa.Float, nullable=False),
        sa.Column("data_leitura", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fonte_codigo", sa.String(50), server_default="sensor_nivel_agua"),
        sa.Column("geo_validation_method", sa.String(30)),
        sa.Column("coletado_em", sa.DateTime(timezone=True)),
        sa.Column("dados_brutos", postgresql.JSONB),
    )
    op.create_index("ix_leitura_nivel_agua_data", "leituras_nivel_agua", ["data_leitura"])


def downgrade() -> None:
    op.drop_table("leituras_nivel_agua")
    op.drop_table("sensor_config")
