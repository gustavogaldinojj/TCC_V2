"""add composite (estado, data) indexes

Revision ID: 0006_indice_estado
Revises: 0005_pontos_hidrologicos
Create Date: 2026-09-29

"""
from alembic import op

revision = "0006_indice_estado"
down_revision = "0005_pontos_hidrologicos"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_foco_calor_estado_data", "focos_calor", ["estado", "data_hora_deteccao"]
    )
    op.create_index(
        "ix_hidro_estado_data", "registros_hidrologicos", ["estado", "data_referencia"]
    )
    op.create_index(
        "ix_desmatamento_estado_data", "alertas_desmatamento", ["estado", "data_alerta"]
    )


def downgrade() -> None:
    op.drop_index("ix_desmatamento_estado_data", table_name="alertas_desmatamento")
    op.drop_index("ix_hidro_estado_data", table_name="registros_hidrologicos")
    op.drop_index("ix_foco_calor_estado_data", table_name="focos_calor")
