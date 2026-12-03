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
  total_sensores: number;
  sensores_em_alerta: number;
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

/** Com `token`, o chat também responde com os dados completos dos sensores
 *  da própria conta; sem ele, só com o resumo público. */
export const enviarMensagemChat = (mensagem: string, sessaoId?: string, token?: string | null) =>
  api
    .post<ChatResponse>(
      "/chat",
      { mensagem, sessao_id: sessaoId },
      { timeout: 60000, headers: token ? { Authorization: `Bearer ${token}` } : undefined },
    )
    .then((r) => r.data);

// ---------- Sensores de nível de água (cada usuário cadastra os seus) ----------

export interface SensorInput {
  nome: string;
  latitude: number;
  longitude: number;
  altura_instalacao_cm: number;
  limiar_alerta_cm: number | null;
}

export interface UltimaLeitura {
  nivel_agua_cm: number;
  distancia_cm: number;
  data_leitura: string;
}

/** Resumo público (mapa/dashboard): sem token nem dono. */
export interface SensorPublico {
  id: number;
  nome: string;
  latitude: number;
  longitude: number;
  estado: string | null;
  limiar_alerta_cm: number | null;
  status: "alerta" | "normal" | "sem_leituras";
  ultima_leitura: UltimaLeitura | null;
}

/** Visão do dono (ou admin): configuração completa + token do ESP32. */
export interface Sensor extends SensorPublico {
  altura_instalacao_cm: number;
  dono_nome: string | null;
  device_token: string;
  atualizado_em: string | null;
}

export interface LeituraSensor {
  id: string;
  distancia_cm: number;
  nivel_agua_cm: number;
  data_leitura: string;
  fonte_codigo: string;
}

const autenticado = (token: string) => ({ headers: { Authorization: `Bearer ${token}` } });

export const getSensoresPublicos = () => api.get<SensorPublico[]>("/sensores").then((r) => r.data);

export const getMeusSensores = (token: string) =>
  api.get<Sensor[]>("/sensores/meus", autenticado(token)).then((r) => r.data);

export const criarSensor = (payload: SensorInput, token: string) =>
  api.post<Sensor>("/sensores", payload, autenticado(token)).then((r) => r.data);

export const atualizarSensor = (id: number, payload: SensorInput, token: string) =>
  api.put<Sensor>(`/sensores/${id}`, payload, autenticado(token)).then((r) => r.data);

export const excluirSensor = (id: number, token: string) =>
  api.delete(`/sensores/${id}`, autenticado(token)).then(() => undefined);

export const gerarNovoTokenSensor = (id: number, token: string) =>
  api.post<Sensor>(`/sensores/${id}/novo-token`, null, autenticado(token)).then((r) => r.data);

export const getLeiturasDoSensor = (id: number, token: string, limit = 200) =>
  api
    .get<LeituraSensor[]>(`/sensores/${id}/leituras`, { params: { limit }, ...autenticado(token) })
    .then((r) => r.data);

export const getEstatisticasDoSensor = (id: number, token: string) =>
  api.get<AnaliseBotResponse>(`/sensores/${id}/estatisticas`, autenticado(token)).then((r) => r.data);

// ---------- Contas de usuário (alertas por responsabilidade regional) ----------

export interface Usuario {
  id: string;
  nome: string;
  email: string;
  is_admin: boolean;
  ativo: boolean;
}

export interface ResponsabilidadeEstado {
  id: string;
  estado: string;
  categoria_ambiental: string | null;
}

export interface UsuarioComResponsabilidades extends Usuario {
  responsabilidades: ResponsabilidadeEstado[];
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export const registrar = (nome: string, email: string, senha: string) =>
  api.post<TokenResponse>("/auth/registrar", { nome, email, senha }).then((r) => r.data);

export const login = (email: string, senha: string) =>
  api.post<TokenResponse>("/auth/login", { email, senha }).then((r) => r.data);

export const getUsuarioAtual = (token: string) =>
  api.get<Usuario>("/auth/me", { headers: { Authorization: `Bearer ${token}` } }).then((r) => r.data);

export const getEstados = () =>
  api.get<Regiao[]>("/estados").then((r) => r.data);

export const getUsuarios = (token: string) =>
  api
    .get<UsuarioComResponsabilidades[]>("/usuarios", { headers: { Authorization: `Bearer ${token}` } })
    .then((r) => r.data);

export const definirResponsabilidades = (
  usuarioId: string,
  responsabilidades: { estado: string; categoria_ambiental: string | null }[],
  token: string
) =>
  api
    .put<UsuarioComResponsabilidades>(
      `/usuarios/${usuarioId}/responsabilidades`,
      { responsabilidades },
      { headers: { Authorization: `Bearer ${token}` } }
    )
    .then((r) => r.data);

export const definirUsuarioAtivo = (usuarioId: string, ativo: boolean, token: string) =>
  api
    .patch<UsuarioComResponsabilidades>(
      `/usuarios/${usuarioId}/ativo`,
      { ativo },
      { headers: { Authorization: `Bearer ${token}` } }
    )
    .then((r) => r.data);

export const definirUsuarioAdmin = (usuarioId: string, is_admin: boolean, token: string) =>
  api
    .patch<UsuarioComResponsabilidades>(
      `/usuarios/${usuarioId}/admin`,
      { is_admin },
      { headers: { Authorization: `Bearer ${token}` } }
    )
    .then((r) => r.data);

// ---------- Alertas por e-mail ----------

export interface EmailStatus {
  configurado: boolean;
  provedor: "smtp" | "resend" | null;
}

export interface AlertaEnviado {
  id: string;
  email_destinatario: string;
  estado: string;
  categoria_ambiental: string;
  nivel_risco: string;
  resumo: string | null;
  enviado_em: string | null;
}

export const getStatusEmail = (token: string) =>
  api
    .get<EmailStatus>("/alertas/status-email", { headers: { Authorization: `Bearer ${token}` } })
    .then((r) => r.data);

export const enviarEmailTeste = (token: string) =>
  api
    .post<{ enviado: boolean; destinatario: string; provedor: string }>(
      "/alertas/teste",
      null,
      { headers: { Authorization: `Bearer ${token}` }, timeout: 40000 }
    )
    .then((r) => r.data);

export const getHistoricoAlertas = (token: string, limite = 20) =>
  api
    .get<AlertaEnviado[]>("/alertas/historico", {
      params: { limite },
      headers: { Authorization: `Bearer ${token}` },
    })
    .then((r) => r.data);

// ---------- Hidrologia: risco de cheia por ponto ----------

export interface SerieVazaoPonto {
  ponto: string;
  indice_cor: number;
  media_historica_m3s: number | null;
  limiar_atencao_m3s: number | null;
  limiar_alto_m3s: number | null;
  nivel_risco: NivelRisco;
  variacao_atual_pct: number | null;
  pico_previsto: { data: string; vazao_m3s: number; variacao_pct: number } | null;
  serie: { data: string; vazao_m3s: number; tipo: "observado" | "previsao"; variacao_pct: number | null }[];
}

// ---------- Queimadas / desmatamento: concentração espacial por estado ----------

export interface SerieConcentracaoEstado {
  estado: string;
  indice_cor: number;
  total: number;
  valor_atual: number;
  nivel_risco: NivelRisco;
  pico: { data: string; valor: number } | null;
  amostrado: boolean;
  serie: { data: string; valor: number }[];
  // Previsão calculada pelo bot (tendência; ausente/vazia sem histórico suficiente).
  previsao?: { data: string; valor: number }[];
  pico_previsto?: { data: string; valor: number; nivel_risco: NivelRisco } | null;
  dias_ajuste?: number;
  confianca_previsao?: "baixa" | "moderada" | null;
}

/** Previsão de risco de fogo por UF (Fórmula de Monte Alegre), calculada
 *  pelo bot de queimadas a partir da umidade e chuva previstas. */
export interface SerieRiscoFogoEstado {
  estado: string;
  indice_cor: number;
  nivel_risco: NivelRisco;
  classe_pico: string; // nulo | pequeno | médio | alto | muito alto
  valor_atual: number | null;
  pico_previsto: { data: string; valor: number };
  serie: { data: string; valor: number; tipo: "observado" | "previsao" }[];
}

// ---------- Relatórios (folha A4 na tela + download em PDF) ----------

export interface SecaoRelatorio {
  categoria: "queimadas" | "hidrologia" | "desmatamento" | "clima";
  titulo: string;
  nivel_risco: NivelRisco;
  resumo: string;
  periodo: string;
  destaques: { rotulo: string; valor: string }[];
  limitacoes: string;
}

export interface Relatorio {
  titulo: string;
  estado_nome: string;
  gerado_em: string;
  periodo_inicio: string;
  periodo_fim: string;
  filtros: { estado: string | null; categoria: string | null };
  secoes: SecaoRelatorio[];
  metodologia: string;
  fontes: string[];
  limitacoes: string;
  aviso: string;
}

const paramsRelatorio = (dias: number, estado: string | null) => ({ dias, estado: estado || undefined });

export const gerarRelatorio = (dias: number, estado: string | null) =>
  api.get<Relatorio>("/relatorios", { params: paramsRelatorio(dias, estado), timeout: 60000 }).then((r) => r.data);

/** Baixa o PDF e devolve o arquivo + o nome sugerido pelo servidor. */
export const baixarRelatorioPdf = async (dias: number, estado: string | null) => {
  const r = await api.get<Blob>("/relatorios/pdf", {
    params: paramsRelatorio(dias, estado),
    responseType: "blob",
    timeout: 60000,
  });
  const disposicao: string = r.headers["content-disposition"] ?? "";
  const nome = /filename="?([^"]+)"?/.exec(disposicao)?.[1] ?? `relatorio-ecosmart-${estado || "brasil"}.pdf`;
  return { arquivo: r.data, nome };
};
