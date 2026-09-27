"""add regioes_geograficas

Revision ID: 0004_regioes_geograficas
Revises: 0003_widen_data_publicacao_fonte
Create Date: 2026-09-24

"""
from alembic import op
import sqlalchemy as sa

revision = "0004_regioes_geograficas"
down_revision = "0003_widen_data_publicacao_fonte"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "regioes_geograficas",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("codigo", sa.String(20), nullable=False),
        sa.Column("nome", sa.String(100), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("min_lat", sa.Float, nullable=False),
        sa.Column("max_lat", sa.Float, nullable=False),
        sa.Column("min_lon", sa.Float, nullable=False),
        sa.Column("max_lon", sa.Float, nullable=False),
        sa.Column("fonte", sa.String(200)),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )
    op.create_unique_constraint("uq_regioes_geograficas_codigo", "regioes_geograficas", ["codigo"])
    op.create_index("ix_regioes_geograficas_codigo", "regioes_geograficas", ["codigo"])


def downgrade() -> None:
    op.drop_index("ix_regioes_geograficas_codigo", table_name="regioes_geograficas")
    op.drop_constraint("uq_regioes_geograficas_codigo", "regioes_geograficas", type_="unique")
    op.drop_table("regioes_geograficas")
