"""add usuarios, responsabilidades_estado, alertas_enviados

Revision ID: 0007_usuarios_alertas
Revises: 0006_indice_estado
Create Date: 2026-10-05

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_usuarios_alertas"
down_revision = "0006_indice_estado"
branch_labels = None
depends_on = None

RISK_LEVEL_VALUES = ("normal", "atencao", "moderado", "alto", "critico", "indeterminado")


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("nome", sa.String(200), nullable=False),
        sa.Column("email", sa.String(300), nullable=False),
        sa.Column("senha_hash", sa.String(300), nullable=False),
        sa.Column("is_admin", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("ativo", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )
    op.create_unique_constraint("uq_usuarios_email", "usuarios", ["email"])
    op.create_index("ix_usuarios_email", "usuarios", ["email"])

    op.create_table(
        "responsabilidades_estado",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("usuario_id", sa.String(36), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("estado", sa.String(2), nullable=False),
        sa.Column("categoria_ambiental", sa.String(30), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )
    op.create_unique_constraint(
        "uq_responsabilidade_usuario_estado_categoria",
        "responsabilidades_estado",
        ["usuario_id", "estado", "categoria_ambiental"],
    )

    risk_level_enum = postgresql.ENUM(*RISK_LEVEL_VALUES, name="risklevel", create_type=False)
    op.create_table(
        "alertas_enviados",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("usuario_id", sa.String(36), sa.ForeignKey("usuarios.id"), nullable=False),
        sa.Column("estado", sa.String(2), nullable=False),
        sa.Column("categoria_ambiental", sa.String(30), nullable=False),
        sa.Column("nivel_risco", risk_level_enum, nullable=False),
        sa.Column("enviado_em", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("alertas_enviados")
    op.drop_constraint(
        "uq_responsabilidade_usuario_estado_categoria", "responsabilidades_estado", type_="unique"
    )
    op.drop_table("responsabilidades_estado")
    op.drop_index("ix_usuarios_email", table_name="usuarios")
    op.drop_constraint("uq_usuarios_email", "usuarios", type_="unique")
    op.drop_table("usuarios")
