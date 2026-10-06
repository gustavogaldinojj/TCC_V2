import axios from "axios";

export const API_URL = (import.meta as any).env?.VITE_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  timeout: 20000,
});

export interface DashboardSummary {
  total_focos_calor: number;
  total_alertas_hidrologicos: number;
  total_alertas_desmatamento: number;
  nivel_agua_atual_cm: number | null;
  fontes_status: FonteStatus[];
  periodo_inicio: string | null;
  periodo_fim: string | null;
}

export interface Regiao {
  codigo: string;
  nome: string;
}

export const getRegioes = () =>
  api.get<Regiao[]>("/regioes").then((r) => r.data);

export interface FonteStatus {
  codigo: string;
  nome: string;
  status: string;
  ultima_coleta_sucesso: string | null;
  ultimo_erro: string | null;
}

export type NivelRisco = "normal" | "atencao" | "moderado" | "alto" | "critico" | "indeterminado";

export interface AnaliseBotResponse {
  sucesso: boolean;
  resumo: string;
  periodo_analisado: string;
  fonte_dados: string;
  nivel_risco: NivelRisco | null;
  detalhes: Record<string, any>;
  limitacoes: string;
  erro?: string | null;
}

export interface ChatResponse {
  resposta: string;
  sessao_id: string;
  fontes_utilizadas: Record<string, any>;
  periodo_consultado: string | null;
  aviso: string | null;
}

export const getDashboardSummary = (dias = 30, regiao?: string) =>
  api.get<DashboardSummary>("/dashboard/summary", { params: { dias, regiao: regiao || undefined } }).then((r) => r.data);

export const getFontesStatus = () =>
  api.get<FonteStatus[]>("/fontes/status").then((r) => r.data);

export const getMapaOcorrencias = (dias = 7, regiao?: string) =>
  api.get("/mapa/ocorrencias", { params: { dias, regiao: regiao || undefined } }).then((r) => r.data);

export const getQueimadasEstatisticas = (regiao?: string) =>
  api.get<AnaliseBotResponse>("/queimadas/estatisticas", { params: { regiao: regiao || undefined } }).then((r) => r.data);

export const getHidrologiaEstatisticas = (regiao?: string) =>
  api.get<AnaliseBotResponse>("/hidrologia/estatisticas", { params: { regiao: regiao || undefined } }).then((r) => r.data);

export const getDesmatamentoEstatisticas = (regiao?: string) =>
  api.get<AnaliseBotResponse>("/desmatamento/estatisticas", { params: { regiao: regiao || undefined } }).then((r) => r.data);

export const enviarMensagemChat = (mensagem: string, sessaoId?: string) =>
  api
    .post<ChatResponse>("/chat", { mensagem, sessao_id: sessaoId }, { timeout: 60000 })
    .then((r) => r.data);

export interface SensorConfig {
  id: number;
  nome: string;
  latitude: number;
  longitude: number;
  altura_instalacao_cm: number;
  limiar_alerta_cm: number | null;
  atualizado_em: string | null;
}

export interface SensorConfigComToken extends SensorConfig {
  device_token: string;
}

export interface SensorConfigInput {
  nome: string;
  latitude: number;
  longitude: number;
  altura_instalacao_cm: number;
  limiar_alerta_cm: number | null;
}

export interface LeituraSensor {
  id: string;
  distancia_cm: number;
  nivel_agua_cm: number;
  data_leitura: string;
  fonte_codigo: string;
}

export const getSensorConfig = () =>
  api.get<SensorConfig | null>("/sensores/config").then((r) => r.data);

export const salvarSensorConfig = (payload: SensorConfigInput, adminToken: string) =>
  api
    .put<SensorConfigComToken>("/sensores/config", payload, {
      headers: { "X-Admin-Token": adminToken },
    })
    .then((r) => r.data);

export const getLeiturasSensor = (limit = 200) =>
  api.get<LeituraSensor[]>("/sensores/leituras", { params: { limit } }).then((r) => r.data);

export const getSensorEstatisticas = () =>
  api.get("/sensores/estatisticas").then((r) => r.data);
