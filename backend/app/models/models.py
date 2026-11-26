"""
Modelos SQLAlchemy — EcoSmart Monitor.

Convenções:
 - Todos os timestamps são armazenados em UTC.
 - Todo registro coletado carrega a fonte original e o método de
   validação geográfica usado, para rastreabilidade (seção 12/6).
 - Nenhum resultado gerado pela IA é armazenado nas tabelas de
   medições reais — respostas do chatbot e classificações de risco
   ficam em tabelas próprias, claramente separadas.
"""
import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column, String, Float, DateTime, Integer, Text, Boolean,
    ForeignKey, UniqueConstraint, Index, Enum as SAEnum,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow():
    return datetime.now(timezone.utc)


def gen_uuid():
    return str(uuid.uuid4())


class RiskLevel(str, enum.Enum):
    NORMAL = "normal"
    ATENCAO = "atencao"
    MODERADO = "moderado"
    ALTO = "alto"
    CRITICO = "critico"
    INDETERMINADO = "indeterminado"


class DataSource(Base):
    """Catálogo das fontes de dados externas (seção 12)."""
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True)
    codigo = Column(String(50), unique=True, nullable=False)  # ex: "nasa_firms"
    nome = Column(String(200), nullable=False)
    url_documentacao = Column(String(500))
    status = Column(String(30), default="nao_configurada")  # configurada|nao_configurada|erro
    ultima_coleta_sucesso = Column(DateTime(timezone=True))
    ultima_coleta_tentativa = Column(DateTime(timezone=True))
    ultimo_erro = Column(Text)


class ColetaExecucao(Base):
    """Histórico de execuções de coleta (seção 12/13)."""
    __tablename__ = "coleta_execucoes"

    id = Column(Integer, primary_key=True)
    fonte_codigo = Column(String(50), nullable=False, index=True)
    iniciado_em = Column(DateTime(timezone=True), default=utcnow)
    finalizado_em = Column(DateTime(timezone=True))
    sucesso = Column(Boolean, default=False)
    registros_coletados = Column(Integer, default=0)
    registros_novos = Column(Integer, default=0)
    registros_duplicados = Column(Integer, default=0)
    mensagem_erro = Column(Text)
    disparado_manualmente = Column(Boolean, default=False)


class FocoCalor(Base):
    """Focos de calor — NASA FIRMS (seção 5.1)."""
    __tablename__ = "focos_calor"
    __table_args__ = (
        UniqueConstraint("latitude", "longitude", "data_hora_deteccao", "satelite",
                          name="uq_foco_calor_dedup"),
        Index("ix_foco_calor_data_hora", "data_hora_deteccao"),
        Index("ix_foco_calor_geo", "latitude", "longitude"),
        Index("ix_foco_calor_estado_data", "estado", "data_hora_deteccao"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    data_hora_deteccao = Column(DateTime(timezone=True), nullable=False)
    satelite = Column(String(50))
    instrumento = Column(String(50))
    confianca = Column(String(20))  # low/nominal/high, conforme produto FIRMS
    frp = Column(Float)  # Fire Radiative Power, quando disponível
    estado = Column(String(2))
    municipio = Column(String(200))
    bioma = Column(String(50))
    fonte_codigo = Column(String(50), default="nasa_firms")
    geo_validation_method = Column(String(30))  # official_polygon | bbox_only
    coletado_em = Column(DateTime(timezone=True), default=utcnow)
    dados_brutos = Column(JSONB)  # payload original, para auditoria


class RegistroHidrologico(Base):
    """Vazão fluvial e indicadores — Open-Meteo Flood API (seção 5.2)."""
    __tablename__ = "registros_hidrologicos"
    __table_args__ = (
        UniqueConstraint("latitude", "longitude", "data_referencia", "tipo_dado", "modelo_origem",
                          name="uq_hidro_dedup"),
        Index("ix_hidro_data", "data_referencia"),
        Index("ix_hidro_estado_data", "estado", "data_referencia"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    nome_ponto_monitoramento = Column(String(200))
    data_referencia = Column(DateTime(timezone=True), nullable=False)
    tipo_dado = Column(String(20), nullable=False)  # observado|estimado|previsao
    vazao_m3s = Column(Float)
    unidade = Column(String(20), default="m3/s")
    modelo_origem = Column(String(100))
    estado = Column(String(2))
    bacia_hidrografica = Column(String(200))
    fonte_codigo = Column(String(50), default="open_meteo_flood")
    geo_validation_method = Column(String(30))
    coletado_em = Column(DateTime(timezone=True), default=utcnow)
    dados_brutos = Column(JSONB)


class RegistroMeteorologico(Base):
    """
    Indicadores meteorológicos diários (chuva, vento, temperatura) —
    Open-Meteo Forecast API. Diferente das demais tabelas, a linha de um
    dia é ATUALIZADA a cada coleta (upsert), já que a previsão para uma
    data muda até ela virar observação.
    """
    __tablename__ = "registros_meteorologicos"
    __table_args__ = (
        UniqueConstraint("latitude", "longitude", "data_referencia", name="uq_meteo_dedup"),
        Index("ix_meteo_estado_data", "estado", "data_referencia"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    nome_ponto = Column(String(150))
    estado = Column(String(2))
    data_referencia = Column(DateTime(timezone=True), nullable=False)
    tipo_dado = Column(String(20), nullable=False)  # observado|previsao
    temp_max_c = Column(Float)
    temp_min_c = Column(Float)
    precipitacao_mm = Column(Float)
    rajada_vento_kmh = Column(Float)
    # Umidade relativa mínima do dia (%), usada no risco de fogo (FMA).
    umidade_min_pct = Column(Float)
    fonte_codigo = Column(String(50), default="open_meteo_clima")
    geo_validation_method = Column(String(30))
    coletado_em = Column(DateTime(timezone=True), default=utcnow)
    dados_brutos = Column(JSONB)


class AlertaDesmatamento(Base):
    """Alertas de perda de cobertura florestal — GFW (seção 5.3)."""
    __tablename__ = "alertas_desmatamento"
    __table_args__ = (
        UniqueConstraint("latitude", "longitude", "data_alerta", "dataset",
                          name="uq_desmatamento_dedup"),
        Index("ix_desmatamento_data", "data_alerta"),
        Index("ix_desmatamento_estado_data", "estado", "data_alerta"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    data_alerta = Column(DateTime(timezone=True), nullable=False)
    tipo_alerta = Column(String(100))
    dataset = Column(String(150))
    resolucao_metros = Column(Float)
    area_hectares = Column(Float)
    bioma = Column(String(50))
    estado = Column(String(2))
    fonte_codigo = Column(String(50), default="global_forest_watch")
    geo_validation_method = Column(String(30))
    coletado_em = Column(DateTime(timezone=True), default=utcnow)
    dados_brutos = Column(JSONB)


class SensorConfig(Base):
    """
    Sensor físico de nível de água (ESP32 + ultrassônico) cadastrado por um
    usuário. Cada conta pode ter vários sensores; o dispositivo se
    identifica pelo `device_token` (único) ao enviar leituras.
    """
    __tablename__ = "sensor_config"

    id = Column(Integer, primary_key=True)
    # Dono do sensor (quem cadastrou). Nullable só para o sensor legado,
    # criado antes de existir conta — ver `_promover_admin_inicial` (main.py).
    usuario_id = Column(String(36), ForeignKey("usuarios.id"), nullable=True, index=True)
    nome = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    altura_instalacao_cm = Column(Float, nullable=False)
    limiar_alerta_cm = Column(Float)
    device_token = Column(String(64), nullable=False, unique=True)
    criado_em = Column(DateTime(timezone=True), default=utcnow)
    atualizado_em = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    usuario = relationship("Usuario", back_populates="sensores")
    leituras = relationship(
        "LeituraNivelAgua", back_populates="sensor", cascade="all, delete-orphan", passive_deletes=True
    )


class LeituraNivelAgua(Base):
    """Leituras enviadas (push) pelo ESP32 — sensor ultrassônico de nível de água."""
    __tablename__ = "leituras_nivel_agua"
    __table_args__ = (
        Index("ix_leitura_nivel_agua_data", "data_leitura"),
        Index("ix_leitura_nivel_agua_sensor_data", "sensor_id", "data_leitura"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    sensor_id = Column(Integer, ForeignKey("sensor_config.id", ondelete="CASCADE"), nullable=True)
    distancia_cm = Column(Float, nullable=False)
    nivel_agua_cm = Column(Float, nullable=False)
    data_leitura = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    fonte_codigo = Column(String(50), default="sensor_nivel_agua")
    geo_validation_method = Column(String(30))
    coletado_em = Column(DateTime(timezone=True), default=utcnow)
    dados_brutos = Column(JSONB)

    sensor = relationship("SensorConfig", back_populates="leituras")


class RegraRisco(Base):
    """
    Regras de classificação de risco, versionadas e com fonte obrigatória
    (seção 8). Uma regra sem `fonte_url` e `fonte_nome` preenchidos deve
    ser marcada como `experimental=True` e nunca apresentada como
    validada cientificamente.
    """
    __tablename__ = "regras_risco"

    id = Column(Integer, primary_key=True)
    codigo = Column(String(100), nullable=False, index=True)
    versao = Column(String(20), nullable=False, default="1.0.0")
    categoria_ambiental = Column(String(30), nullable=False)  # queimada|hidrologia|desmatamento
    nome_indicador = Column(String(200), nullable=False)
    valor_referencia = Column(String(500))
    unidade_medida = Column(String(50))
    regiao_aplicabilidade = Column(String(200))
    fonte_nome = Column(String(300))
    fonte_url = Column(String(500))
    data_publicacao_fonte = Column(String(300))
    justificativa_tecnica = Column(Text)
    limitacoes_conhecidas = Column(Text)
    metodo_classificacao = Column(Text)
    experimental = Column(Boolean, default=True)
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("codigo", "versao", name="uq_regra_codigo_versao"),)


class ClassificacaoRisco(Base):
    """
    Resultado de uma classificação de risco aplicada sobre um conjunto de
    registros, com rastreabilidade até a regra usada (seção 8).
    """
    __tablename__ = "classificacoes_risco"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    categoria_ambiental = Column(String(30), nullable=False)
    regra_id = Column(Integer, ForeignKey("regras_risco.id"))
    # values_callable: grava o .value do enum ("alto") em vez do .name
    # ("ALTO") — o tipo risklevel no Postgres só aceita os valores minúsculos.
    nivel = Column(SAEnum(RiskLevel, values_callable=lambda e: [m.value for m in e]), nullable=False)
    estado = Column(String(2))
    periodo_inicio = Column(DateTime(timezone=True))
    periodo_fim = Column(DateTime(timezone=True))
    justificativa = Column(Text)
    gerado_por = Column(String(50))  # "bot_queimadas", "bot_hidrologico", etc.
    criado_em = Column(DateTime(timezone=True), default=utcnow)
    metadados = Column(JSONB)

    regra = relationship("RegraRisco")


class RegiaoGeografica(Base):
    """
    Bounding boxes de referência do território brasileiro (macrorregiões e
    estados), usadas como filtro barato por latitude/longitude — não como
    geometria exata dos limites (fronteiras reais são irregulares; ver
    `fonte` de cada registro). Mantidas no banco (em vez de hardcoded no
    código) para poderem ser auditadas/corrigidas sem depender de deploy,
    seguindo o mesmo princípio de rastreabilidade usado em `RegraRisco`.
    """
    __tablename__ = "regioes_geograficas"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    codigo = Column(String(20), nullable=False, unique=True, index=True)  # "norte", "SP", "DF"...
    nome = Column(String(100), nullable=False)
    tipo = Column(String(20), nullable=False)  # "macrorregiao" | "estado"
    min_lat = Column(Float, nullable=False)
    max_lat = Column(Float, nullable=False)
    min_lon = Column(Float, nullable=False)
    max_lon = Column(Float, nullable=False)
    fonte = Column(String(200))
    criado_em = Column(DateTime(timezone=True), default=utcnow)


class PontoMonitoramentoHidrologico(Base):
    """
    Pontos de referência usados pela integração Open-Meteo Flood (a API
    exige coordenadas específicas, não tem um "modo Brasil inteiro").
    Mantidos no banco (em vez de hardcoded) para poderem ser expandidos/
    corrigidos sem depender de deploy — mesmo princípio de
    `RegiaoGeografica`. Lista inicial provisória: ver `fonte` de cada
    registro.
    """
    __tablename__ = "pontos_monitoramento_hidrologico"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    nome = Column(String(150), nullable=False, unique=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    estado = Column(String(2))
    bacia_hidrografica = Column(String(100))
    fonte = Column(String(300))
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime(timezone=True), default=utcnow)


class PontoMonitoramentoClima(Base):
    """
    Pontos consultados na Open-Meteo Forecast API (uma capital por UF) —
    mantidos no banco pelo mesmo motivo de `PontoMonitoramentoHidrologico`.
    """
    __tablename__ = "pontos_monitoramento_clima"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    nome = Column(String(150), nullable=False, unique=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    estado = Column(String(2), nullable=False)
    fonte = Column(String(300))
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime(timezone=True), default=utcnow)


class ExecucaoBot(Base):
    """Histórico de execuções dos bots especializados (seção 12)."""
    __tablename__ = "execucoes_bot"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    nome_bot = Column(String(50), nullable=False)
    iniciado_em = Column(DateTime(timezone=True), default=utcnow)
    finalizado_em = Column(DateTime(timezone=True))
    sucesso = Column(Boolean, default=False)
    resumo = Column(Text)
    erro = Column(Text)


class ConversaChat(Base):
    """Histórico de conversas do EcoSmart AI (seção 12)."""
    __tablename__ = "conversas_chat"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    iniciado_em = Column(DateTime(timezone=True), default=utcnow)
    sessao_id = Column(String(100), index=True)

    mensagens = relationship("MensagemChat", back_populates="conversa")


class MensagemChat(Base):
    __tablename__ = "mensagens_chat"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    conversa_id = Column(String(36), ForeignKey("conversas_chat.id"))
    autor = Column(String(10))  # "user" | "assistant"
    conteudo = Column(Text, nullable=False)
    fontes_utilizadas = Column(JSONB)  # quais tabelas/período foram consultados
    criado_em = Column(DateTime(timezone=True), default=utcnow)

    conversa = relationship("ConversaChat", back_populates="mensagens")


class RelatorioGerado(Base):
    __tablename__ = "relatorios_gerados"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    titulo = Column(String(300))
    periodo_inicio = Column(DateTime(timezone=True))
    periodo_fim = Column(DateTime(timezone=True))
    categoria_ambiental = Column(String(30))
    estado_filtro = Column(String(2))
    conteudo_json = Column(JSONB)
    criado_em = Column(DateTime(timezone=True), default=utcnow)


class Usuario(Base):
    """
    Conta de usuário (seção de alertas por responsabilidade regional).
    Cadastro é aberto (qualquer um pode criar conta) — o dashboard
    continua acessível sem login; uma conta só importa para quem for
    designado responsável por um estado (ou quiser virar admin).
    """
    __tablename__ = "usuarios"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    nome = Column(String(200), nullable=False)
    email = Column(String(300), nullable=False, unique=True, index=True)
    senha_hash = Column(String(300), nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    ativo = Column(Boolean, default=True, nullable=False)
    criado_em = Column(DateTime(timezone=True), default=utcnow)

    responsabilidades = relationship(
        "ResponsabilidadeEstado", back_populates="usuario", cascade="all, delete-orphan"
    )
    sensores = relationship("SensorConfig", back_populates="usuario")


class ResponsabilidadeEstado(Base):
    """
    Define que um usuário é responsável por um estado (opcionalmente só
    por uma categoria ambiental específica) — usado para decidir quem
    recebe e-mail de alerta quando o risco naquele estado fica alto.
    """
    __tablename__ = "responsabilidades_estado"
    __table_args__ = (
        UniqueConstraint("usuario_id", "estado", "categoria_ambiental",
                          name="uq_responsabilidade_usuario_estado_categoria"),
    )

    id = Column(String(36), primary_key=True, default=gen_uuid)
    usuario_id = Column(String(36), ForeignKey("usuarios.id"), nullable=False)
    estado = Column(String(2), nullable=False)
    # None = todas as categorias (queimada/hidrologia/desmatamento)
    categoria_ambiental = Column(String(30), nullable=True)
    criado_em = Column(DateTime(timezone=True), default=utcnow)

    usuario = relationship("Usuario", back_populates="responsabilidades")


class AlertaEnviado(Base):
    """
    Registro de um alerta de risco já enviado por e-mail — existe só para
    deduplicação (não reenviar o mesmo alerta a cada ciclo do job
    enquanto o risco permanecer alto).
    """
    __tablename__ = "alertas_enviados"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    usuario_id = Column(String(36), ForeignKey("usuarios.id"), nullable=False)
    estado = Column(String(2), nullable=False)
    categoria_ambiental = Column(String(30), nullable=False)
    nivel_risco = Column(SAEnum(RiskLevel, values_callable=lambda e: [m.value for m in e]), nullable=False)
    resumo = Column(Text)
    # Preenchido nos alertas de sensor: o cooldown é por sensor, para dois
    # sensores no mesmo estado não bloquearem o alerta um do outro.
    sensor_id = Column(Integer, nullable=True)
    enviado_em = Column(DateTime(timezone=True), default=utcnow)
