from datetime import datetime
from typing import Optional, Any
from pydantic import BaseModel


class FocoCalorOut(BaseModel):
    id: str
    latitude: float
    longitude: float
    data_hora_deteccao: datetime
    satelite: Optional[str]
    confianca: Optional[str]
    frp: Optional[float]
    estado: Optional[str]
    fonte_codigo: str

    class Config:
        from_attributes = True


class RegistroHidrologicoOut(BaseModel):
    id: str
    latitude: float
    longitude: float
    nome_ponto_monitoramento: Optional[str]
    data_referencia: datetime
    tipo_dado: str
    vazao_m3s: Optional[float]
    unidade: str
    estado: Optional[str]
    fonte_codigo: str

    class Config:
        from_attributes = True


class AlertaDesmatamentoOut(BaseModel):
    id: str
    latitude: float
    longitude: float
    data_alerta: datetime
    tipo_alerta: Optional[str]
    dataset: Optional[str]
    area_hectares: Optional[float]
    estado: Optional[str]
    fonte_codigo: str

    class Config:
        from_attributes = True


class SensorLeituraIn(BaseModel):
    distancia_cm: float
    bateria_v: Optional[float] = None


class SensorLeituraOut(BaseModel):
    id: str
    distancia_cm: float
    nivel_agua_cm: float
    data_leitura: datetime
    fonte_codigo: str

    class Config:
        from_attributes = True


class SensorIn(BaseModel):
    nome: str
    latitude: float
    longitude: float
    altura_instalacao_cm: float
    limiar_alerta_cm: Optional[float] = None


class UltimaLeituraOut(BaseModel):
    nivel_agua_cm: float
    distancia_cm: float
    data_leitura: datetime


class SensorPublicoOut(BaseModel):
    """O que qualquer visitante vê de um sensor (mapa/dashboard): sem token
    do dispositivo e sem dados do dono."""
    id: int
    nome: str
    latitude: float
    longitude: float
    estado: Optional[str] = None
    limiar_alerta_cm: Optional[float] = None
    status: str  # "alerta" | "normal" | "sem_leituras"
    ultima_leitura: Optional[UltimaLeituraOut] = None


class SensorOut(SensorPublicoOut):
    """Visão do dono (ou admin): configuração completa + token do ESP32."""
    altura_instalacao_cm: float
    dono_nome: Optional[str] = None
    device_token: str
    atualizado_em: Optional[datetime] = None


class FonteStatusOut(BaseModel):
    codigo: str
    nome: str
    status: str
    ultima_coleta_sucesso: Optional[datetime]
    ultimo_erro: Optional[str]

    class Config:
        from_attributes = True


class DashboardSummaryOut(BaseModel):
    total_focos_calor: int
    total_alertas_hidrologicos: int
    total_alertas_desmatamento: int
    total_sensores: int = 0
    sensores_em_alerta: int = 0
    fontes_status: list[FonteStatusOut]
    periodo_inicio: Optional[datetime]
    periodo_fim: Optional[datetime]


class RegiaoOut(BaseModel):
    codigo: str
    nome: str

    class Config:
        from_attributes = True


class AnaliseBotOut(BaseModel):
    sucesso: bool
    resumo: str
    periodo_analisado: str
    fonte_dados: str
    nivel_risco: Optional[str] = None
    detalhes: dict[str, Any] = {}
    limitacoes: str = ""
    erro: Optional[str] = None

    class Config:
        from_attributes = True


class OcorrenciaQueimadaMapaOut(BaseModel):
    id: str
    lat: float
    lon: float
    data: str
    confianca: Optional[str] = None
    fonte: str


class OcorrenciaHidrologiaMapaOut(BaseModel):
    id: str
    lat: float
    lon: float
    data: str
    tipo_dado: str
    vazao_m3s: Optional[float] = None
    nome: Optional[str] = None
    fonte: str


class OcorrenciaDesmatamentoMapaOut(BaseModel):
    id: str
    lat: float
    lon: float
    data: str
    dataset: Optional[str] = None
    fonte: str


class OcorrenciaSensorMapaOut(BaseModel):
    id: Any
    lat: float
    lon: float
    data: str
    nivel_agua_cm: Optional[float] = None
    nome: Optional[str] = None
    status: str
    fonte: str


class MapaOcorrenciasOut(BaseModel):
    queimada: list[OcorrenciaQueimadaMapaOut] = []
    hidrologia: list[OcorrenciaHidrologiaMapaOut] = []
    desmatamento: list[OcorrenciaDesmatamentoMapaOut] = []
    sensor_nivel_agua: list[OcorrenciaSensorMapaOut] = []


class DestaqueRelatorioOut(BaseModel):
    rotulo: str
    valor: str


class SecaoRelatorioOut(BaseModel):
    categoria: str
    titulo: str
    nivel_risco: str
    resumo: str
    periodo: str
    destaques: list[DestaqueRelatorioOut]
    limitacoes: str


class RelatorioOut(BaseModel):
    titulo: str
    estado_nome: str
    gerado_em: str
    secoes: list[SecaoRelatorioOut]
    periodo_inicio: str
    periodo_fim: str
    filtros: dict[str, Optional[str]]
    resumo_consolidado: str
    detalhes: dict[str, Any]
    metodologia: str
    fontes: list[str]
    limitacoes: str
    aviso: str


class ColetaManualOut(BaseModel):
    fonte: str
    sucesso: bool
    registros_coletados: Optional[int] = 0
    registros_novos: Optional[int] = 0
    registros_duplicados: Optional[int] = 0
    erro: Optional[str] = None


class ChatRequest(BaseModel):
    mensagem: str
    sessao_id: Optional[str] = None


class ChatResponse(BaseModel):
    resposta: str
    sessao_id: str
    fontes_utilizadas: dict[str, Any]
    periodo_consultado: Optional[str]
    aviso: Optional[str] = None


class UsuarioRegistrarIn(BaseModel):
    nome: str
    email: str
    senha: str


class UsuarioLoginIn(BaseModel):
    email: str
    senha: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ResponsabilidadeEstadoOut(BaseModel):
    id: str
    estado: str
    categoria_ambiental: Optional[str] = None

    class Config:
        from_attributes = True


class UsuarioOut(BaseModel):
    id: str
    nome: str
    email: str
    is_admin: bool
    ativo: bool

    class Config:
        from_attributes = True


class UsuarioComResponsabilidadesOut(UsuarioOut):
    responsabilidades: list[ResponsabilidadeEstadoOut] = []


class ResponsabilidadeEstadoIn(BaseModel):
    estado: str
    categoria_ambiental: Optional[str] = None


class ResponsabilidadesDefinirIn(BaseModel):
    responsabilidades: list[ResponsabilidadeEstadoIn]


class UsuarioAtivoIn(BaseModel):
    ativo: bool


class UsuarioAdminIn(BaseModel):
    is_admin: bool


class EmailStatusOut(BaseModel):
    configurado: bool
    provedor: Optional[str] = None  # "smtp" | "resend" | None


class EmailTesteOut(BaseModel):
    enviado: bool
    destinatario: str
    provedor: str


class AlertaEnviadoOut(BaseModel):
    id: str
    email_destinatario: str
    estado: str
    categoria_ambiental: str
    nivel_risco: str
    resumo: Optional[str] = None
    enviado_em: Optional[datetime] = None
