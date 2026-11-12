"""add registros_meteorologicos, pontos_monitoramento_clima, alertas_enviados.resumo

Revision ID: 0008_clima_alertas
Revises: 0007_usuarios_alertas
Create Date: 2026-10-22

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0008_clima_alertas"
down_revision = "0007_usuarios_alertas"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registros_meteorologicos",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("nome_ponto", sa.String(150)),
        sa.Column("estado", sa.String(2)),
        sa.Column("data_referencia", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tipo_dado", sa.String(20), nullable=False),
        sa.Column("temp_max_c", sa.Float),
        sa.Column("temp_min_c", sa.Float),
        sa.Column("precipitacao_mm", sa.Float),
        sa.Column("rajada_vento_kmh", sa.Float),
        sa.Column("fonte_codigo", sa.String(50)),
        sa.Column("geo_validation_method", sa.String(30)),
        sa.Column("coletado_em", sa.DateTime(timezone=True)),
        sa.Column("dados_brutos", postgresql.JSONB),
    )
    op.create_unique_constraint(
        "uq_meteo_dedup", "registros_meteorologicos", ["latitude", "longitude", "data_referencia"]
    )
    op.create_index("ix_meteo_estado_data", "registros_meteorologicos", ["estado", "data_referencia"])

    op.create_table(
        "pontos_monitoramento_clima",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("nome", sa.String(150), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("estado", sa.String(2), nullable=False),
        sa.Column("fonte", sa.String(300)),
        sa.Column("ativo", sa.Boolean, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )
    op.create_unique_constraint(
        "uq_pontos_monitoramento_clima_nome", "pontos_monitoramento_clima", ["nome"]
    )

    op.add_column("alertas_enviados", sa.Column("resumo", sa.Text, nullable=True))


def downgrade() -> None:
    op.drop_column("alertas_enviados", "resumo")
    op.drop_constraint("uq_pontos_monitoramento_clima_nome", "pontos_monitoramento_clima", type_="unique")
    op.drop_table("pontos_monitoramento_clima")
    op.drop_index("ix_meteo_estado_data", table_name="registros_meteorologicos")
    op.drop_constraint("uq_meteo_dedup", "registros_meteorologicos", type_="unique")
    op.drop_table("registros_meteorologicos")
