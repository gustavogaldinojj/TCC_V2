"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-09-21

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "data_sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("codigo", sa.String(50), unique=True, nullable=False),
        sa.Column("nome", sa.String(200), nullable=False),
        sa.Column("url_documentacao", sa.String(500)),
        sa.Column("status", sa.String(30), server_default="nao_configurada"),
        sa.Column("ultima_coleta_sucesso", sa.DateTime(timezone=True)),
        sa.Column("ultima_coleta_tentativa", sa.DateTime(timezone=True)),
        sa.Column("ultimo_erro", sa.Text),
    )

    op.create_table(
        "coleta_execucoes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("fonte_codigo", sa.String(50), nullable=False),
        sa.Column("iniciado_em", sa.DateTime(timezone=True)),
        sa.Column("finalizado_em", sa.DateTime(timezone=True)),
        sa.Column("sucesso", sa.Boolean, server_default=sa.false()),
        sa.Column("registros_coletados", sa.Integer, server_default="0"),
        sa.Column("registros_novos", sa.Integer, server_default="0"),
        sa.Column("registros_duplicados", sa.Integer, server_default="0"),
        sa.Column("mensagem_erro", sa.Text),
        sa.Column("disparado_manualmente", sa.Boolean, server_default=sa.false()),
    )
    op.create_index("ix_coleta_execucoes_fonte_codigo", "coleta_execucoes", ["fonte_codigo"])

    op.create_table(
        "focos_calor",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("data_hora_deteccao", sa.DateTime(timezone=True), nullable=False),
        sa.Column("satelite", sa.String(50)),
        sa.Column("instrumento", sa.String(50)),
        sa.Column("confianca", sa.String(20)),
        sa.Column("frp", sa.Float),
        sa.Column("estado", sa.String(2)),
        sa.Column("municipio", sa.String(200)),
        sa.Column("bioma", sa.String(50)),
        sa.Column("fonte_codigo", sa.String(50), server_default="nasa_firms"),
        sa.Column("geo_validation_method", sa.String(30)),
        sa.Column("coletado_em", sa.DateTime(timezone=True)),
        sa.Column("dados_brutos", postgresql.JSONB),
        sa.UniqueConstraint("latitude", "longitude", "data_hora_deteccao", "satelite",
                             name="uq_foco_calor_dedup"),
    )
    op.create_index("ix_foco_calor_data_hora", "focos_calor", ["data_hora_deteccao"])
    op.create_index("ix_foco_calor_geo", "focos_calor", ["latitude", "longitude"])

    op.create_table(
        "registros_hidrologicos",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("nome_ponto_monitoramento", sa.String(200)),
        sa.Column("data_referencia", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tipo_dado", sa.String(20), nullable=False),
        sa.Column("vazao_m3s", sa.Float),
        sa.Column("unidade", sa.String(20), server_default="m3/s"),
        sa.Column("modelo_origem", sa.String(100)),
        sa.Column("estado", sa.String(2)),
        sa.Column("bacia_hidrografica", sa.String(200)),
        sa.Column("fonte_codigo", sa.String(50), server_default="open_meteo_flood"),
        sa.Column("geo_validation_method", sa.String(30)),
        sa.Column("coletado_em", sa.DateTime(timezone=True)),
        sa.Column("dados_brutos", postgresql.JSONB),
        sa.UniqueConstraint("latitude", "longitude", "data_referencia", "tipo_dado", "modelo_origem",
                             name="uq_hidro_dedup"),
    )
    op.create_index("ix_hidro_data", "registros_hidrologicos", ["data_referencia"])

    op.create_table(
        "alertas_desmatamento",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("latitude", sa.Float, nullable=False),
        sa.Column("longitude", sa.Float, nullable=False),
        sa.Column("data_alerta", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tipo_alerta", sa.String(100)),
        sa.Column("dataset", sa.String(150)),
        sa.Column("resolucao_metros", sa.Float),
        sa.Column("area_hectares", sa.Float),
        sa.Column("bioma", sa.String(50)),
        sa.Column("estado", sa.String(2)),
        sa.Column("fonte_codigo", sa.String(50), server_default="global_forest_watch"),
        sa.Column("geo_validation_method", sa.String(30)),
        sa.Column("coletado_em", sa.DateTime(timezone=True)),
        sa.Column("dados_brutos", postgresql.JSONB),
        sa.UniqueConstraint("latitude", "longitude", "data_alerta", "dataset",
                             name="uq_desmatamento_dedup"),
    )
    op.create_index("ix_desmatamento_data", "alertas_desmatamento", ["data_alerta"])

    op.create_table(
        "regras_risco",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("codigo", sa.String(100), nullable=False),
        sa.Column("versao", sa.String(20), nullable=False, server_default="1.0.0"),
        sa.Column("categoria_ambiental", sa.String(30), nullable=False),
        sa.Column("nome_indicador", sa.String(200), nullable=False),
        sa.Column("valor_referencia", sa.String(500)),
        sa.Column("unidade_medida", sa.String(50)),
        sa.Column("regiao_aplicabilidade", sa.String(200)),
        sa.Column("fonte_nome", sa.String(300)),
        sa.Column("fonte_url", sa.String(500)),
        sa.Column("data_publicacao_fonte", sa.String(50)),
        sa.Column("justificativa_tecnica", sa.Text),
        sa.Column("limitacoes_conhecidas", sa.Text),
        sa.Column("metodo_classificacao", sa.Text),
        sa.Column("experimental", sa.Boolean, server_default=sa.true()),
        sa.Column("ativo", sa.Boolean, server_default=sa.true()),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("codigo", "versao", name="uq_regra_codigo_versao"),
    )
    op.create_index("ix_regras_risco_codigo", "regras_risco", ["codigo"])

    op.create_table(
        "classificacoes_risco",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("categoria_ambiental", sa.String(30), nullable=False),
        sa.Column("regra_id", sa.Integer, sa.ForeignKey("regras_risco.id")),
        sa.Column(
            "nivel",
            sa.Enum("normal", "atencao", "moderado", "alto", "critico", "indeterminado",
                    name="risklevel"),
            nullable=False,
        ),
        sa.Column("estado", sa.String(2)),
        sa.Column("periodo_inicio", sa.DateTime(timezone=True)),
        sa.Column("periodo_fim", sa.DateTime(timezone=True)),
        sa.Column("justificativa", sa.Text),
        sa.Column("gerado_por", sa.String(50)),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
        sa.Column("metadados", postgresql.JSONB),
    )

    op.create_table(
        "execucoes_bot",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("nome_bot", sa.String(50), nullable=False),
        sa.Column("iniciado_em", sa.DateTime(timezone=True)),
        sa.Column("finalizado_em", sa.DateTime(timezone=True)),
        sa.Column("sucesso", sa.Boolean, server_default=sa.false()),
        sa.Column("resumo", sa.Text),
        sa.Column("erro", sa.Text),
    )

    op.create_table(
        "conversas_chat",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("iniciado_em", sa.DateTime(timezone=True)),
        sa.Column("sessao_id", sa.String(100)),
    )
    op.create_index("ix_conversas_chat_sessao_id", "conversas_chat", ["sessao_id"])

    op.create_table(
        "mensagens_chat",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("conversa_id", sa.String(36), sa.ForeignKey("conversas_chat.id")),
        sa.Column("autor", sa.String(10)),
        sa.Column("conteudo", sa.Text, nullable=False),
        sa.Column("fontes_utilizadas", postgresql.JSONB),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "relatorios_gerados",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("titulo", sa.String(300)),
        sa.Column("periodo_inicio", sa.DateTime(timezone=True)),
        sa.Column("periodo_fim", sa.DateTime(timezone=True)),
        sa.Column("categoria_ambiental", sa.String(30)),
        sa.Column("estado_filtro", sa.String(2)),
        sa.Column("conteudo_json", postgresql.JSONB),
        sa.Column("criado_em", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("relatorios_gerados")
    op.drop_table("mensagens_chat")
    op.drop_table("conversas_chat")
    op.drop_table("execucoes_bot")
    op.drop_table("classificacoes_risco")
    op.drop_table("regras_risco")
    op.drop_table("alertas_desmatamento")
    op.drop_table("registros_hidrologicos")
    op.drop_table("focos_calor")
    op.drop_table("coleta_execucoes")
    op.drop_table("data_sources")
    op.execute("DROP TYPE IF EXISTS risklevel")
