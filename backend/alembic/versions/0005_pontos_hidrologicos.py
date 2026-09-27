"""add pontos_monitoramento_hidrologico

Revision ID: 0005_pontos_hidrologicos
Revises: 0004_regioes_geograficas
Create Date: 2026-09-24

"""
from alembic import op
import sqlalchemy as sa

revision = "0005_pontos_hidrologicos"
down_revision = "0004_regioes_geograficas"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "pontos_monitoramento_hidrologico",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("nome", sa.String(150), nullable=False),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("estado", sa.String(2)),
        sa.Column("bacia_hidrografica", sa.String(100)),
        sa.Column("fonte", sa.String(300)),
        sa.Column("ativo", sa.Boolean, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )
    op.create_unique_constraint(
        "uq_pontos_monitoramento_hidrologico_nome", "pontos_monitoramento_hidrologico", ["nome"]
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_pontos_monitoramento_hidrologico_nome", "pontos_monitoramento_hidrologico", type_="unique"
    )
    op.drop_table("pontos_monitoramento_hidrologico")
