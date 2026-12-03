"""add registros_meteorologicos.umidade_min_pct (risco de fogo — FMA)

Revision ID: 0011_umidade_clima
Revises: 0010_reduzir_armazenamento
Create Date: 2026-11-25

"""
from alembic import op
import sqlalchemy as sa

revision = "0011_umidade_clima"
down_revision = "0010_reduzir_armazenamento"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Coluna nula: as linhas antigas são preenchidas pela próxima coleta de
    # clima (o upsert atualiza os 30 dias passados de cada ponto).
    op.add_column("registros_meteorologicos", sa.Column("umidade_min_pct", sa.Float, nullable=True))


def downgrade() -> None:
    op.drop_column("registros_meteorologicos", "umidade_min_pct")
