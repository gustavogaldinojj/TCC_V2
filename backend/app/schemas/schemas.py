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


class SensorConfigIn(BaseModel):
    nome: str
    latitude: float
    longitude: float
    altura_instalacao_cm: float
    limiar_alerta_cm: Optional[float] = None


class SensorConfigOut(BaseModel):
    id: int
    nome: str
    latitude: float
    longitude: float
    altura_instalacao_cm: float
    limiar_alerta_cm: Optional[float]
    atualizado_em: Optional[datetime]

    class Config:
        from_attributes = True


class SensorConfigComTokenOut(SensorConfigOut):
    device_token: str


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
    nivel_agua_atual_cm: Optional[float]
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


class ChatRequest(BaseModel):
    mensagem: str
    sessao_id: Optional[str] = None


class ChatResponse(BaseModel):
    resposta: str
    sessao_id: str
    fontes_utilizadas: dict[str, Any]
    periodo_consultado: Optional[str]
    aviso: Optional[str] = None
