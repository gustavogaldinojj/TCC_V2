"""reduz armazenamento: marco da mudança (JSON bruto da GFW só com a confiança)

Revision ID: 0010_reduzir_armazenamento
Revises: 0009_sensores_por_usuario
Create Date: 2026-11-23

"""
from alembic import op

revision = "0010_reduzir_armazenamento"
down_revision = "0009_sensores_por_usuario"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Intencionalmente sem UPDATE aqui: reescrever as centenas de milhares de
    # linhas de alertas_desmatamento duplicaria a tabela temporariamente (cada
    # UPDATE grava uma cópia nova da linha até o VACUUM) — num banco perto do
    # limite (Neon grátis, 0,5 GB) isso estouraria o espaço no meio do deploy.
    # O enxugamento do JSON antigo é feito pela manutenção
    # (POST /admin/manutencao/limpeza), DEPOIS de apagar o que sobra e em
    # lotes; as linhas antigas também somem sozinhas pela retenção (65 dias).
    pass


def downgrade() -> None:
    # Os campos removidos repetiam colunas da própria linha; não há o que restaurar.
    pass
