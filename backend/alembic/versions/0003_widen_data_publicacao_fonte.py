"""widen regras_risco.data_publicacao_fonte

Revision ID: 0003_widen_data_publicacao_fonte
Revises: 0002_sensor_nivel_agua
Create Date: 2026-09-22

"""
from alembic import op
import sqlalchemy as sa

revision = "0003_widen_data_publicacao_fonte"
down_revision = "0002_sensor_nivel_agua"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "regras_risco", "data_publicacao_fonte",
        type_=sa.String(300), existing_type=sa.String(50),
    )


def downgrade() -> None:
    op.alter_column(
        "regras_risco", "data_publicacao_fonte",
        type_=sa.String(50), existing_type=sa.String(300),
    )
