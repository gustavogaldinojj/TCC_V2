import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Settings, CheckCircle2, XCircle, AlertCircle, Mail, Send, Loader2 } from "lucide-react";
import {
  AlertaEnviado,
  EmailStatus,
  FonteStatus,
  enviarEmailTeste,
  getFontesStatus,
  getHistoricoAlertas,
  getStatusEmail,
} from "../services/api";
import { useAuth } from "../hooks/useAuth";

const FONTE_EMAIL = "email_alertas";

const CORES_NIVEL: Record<string, string> = {
  alto: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300",
  critico: "bg-red-200 text-red-900 dark:bg-red-950 dark:text-red-200",
};

const NOMES_CATEGORIA: Record<string, string> = {
  queimada: "Queimadas",
  hidrologia: "Hidrologia",
  desmatamento: "Desmatamento",
  clima: "Clima",
  sensor_nivel_agua: "Sensor nível de água",
};

function IconeStatus({ status }: { status: string }) {
  if (status === "configurada") return <CheckCircle2 className="text-green-600" size={18} />;
  if (status === "erro") return <AlertCircle className="text-red-600" size={18} />;
  return <XCircle className="text-slate-400 dark:text-slate-500" size={18} />;
}

function mensagemErro(e: any): string {
  return e?.response?.data?.detail ?? e?.message ?? "Erro desconhecido";
}

function CardAlertasEmail({ statusFonte }: { statusFonte?: string }) {
  const { token, usuario } = useAuth();
  const isAdmin = !!usuario?.is_admin && !!token;
  const [status, setStatus] = useState<EmailStatus | null>(null);
  const [historico, setHistorico] = useState<AlertaEnviado[]>([]);
  const [enviando, setEnviando] = useState(false);
  const [mensagem, setMensagem] = useState<{ ok: boolean; texto: string } | null>(null);

  useEffect(() => {
    if (!isAdmin || !token) return;
    getStatusEmail(token).then(setStatus).catch(() => setStatus(null));
    getHistoricoAlertas(token).then(setHistorico).catch(() => setHistorico([]));
  }, [isAdmin, token]);

  const testar = async () => {
    if (!token) return;
    setEnviando(true);
    setMensagem(null);
    try {
      const r = await enviarEmailTeste(token);
      setMensagem({ ok: true, texto: `E-mail de teste enviado para ${r.destinatario} via ${r.provedor.toUpperCase()}.` });
    } catch (e) {
      setMensagem({ ok: false, texto: mensagemErro(e) });
    } finally {
      setEnviando(false);
    }
  };

  const configurado = status ? status.configurado : statusFonte === "configurada";

  return (
    <div className="mt-6 bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-3">
          <Mail className="text-slate-600 dark:text-slate-300" size={18} />
          <div>
            <p className="font-medium text-sm text-slate-800 dark:text-slate-100">Alertas por e-mail</p>
            <p className="text-xs text-slate-400 dark:text-slate-500">
              {configurado
                ? `Configurado${status?.provedor ? ` (${status.provedor.toUpperCase()})` : ""}`
                : "Não configurado — alertas são apenas registrados no log"}
            </p>
          </div>
        </div>
        {isAdmin && (
          <button
            onClick={testar}
            disabled={enviando || !configurado}
            className="text-xs bg-green-700 hover:bg-green-800 disabled:opacity-50 text-white rounded-lg px-3 py-1.5 flex items-center gap-1"
          >
            {enviando ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
            Enviar e-mail de teste
          </button>
        )}
      </div>

      <p className="text-xs text-slate-500 dark:text-slate-400">
        Responsáveis por um estado recebem e-mail quando o risco fica ALTO ou CRÍTICO em queimadas,
        hidrologia (incluindo previsão de cheia), desmatamento ou clima (chuva intensa, vento forte,
        onda de calor, queda de temperatura), e quando o sensor de nível de água passa do limiar.
      </p>

      {mensagem && (
        <p className={`mt-2 text-xs ${mensagem.ok ? "text-green-700 dark:text-green-400" : "text-red-600 dark:text-red-400"}`}>
          {mensagem.texto}
        </p>
      )}

      {isAdmin && (
        <div className="mt-4">
          <p className="text-xs font-medium text-slate-600 dark:text-slate-300 mb-2">Últimos alertas enviados</p>
          {historico.length === 0 ? (
            <p className="text-xs text-slate-400 dark:text-slate-500">Nenhum alerta enviado ainda.</p>
          ) : (
            <ul className="divide-y divide-slate-100 dark:divide-slate-700">
              {historico.map((a) => (
                <li key={a.id} className="py-2 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`px-2 py-0.5 rounded font-semibold uppercase ${CORES_NIVEL[a.nivel_risco] ?? "bg-slate-100 text-slate-700 dark:bg-slate-700 dark:text-slate-200"}`}>
                      {a.nivel_risco}
                    </span>
                    <span className="font-medium text-slate-700 dark:text-slate-200">
                      {a.estado} · {NOMES_CATEGORIA[a.categoria_ambiental] ?? a.categoria_ambiental}
                    </span>
                    <span className="text-slate-400 dark:text-slate-500">
                      {a.enviado_em ? new Date(a.enviado_em).toLocaleString("pt-BR") : ""} → {a.email_destinatario}
                    </span>
                  </div>
                  {a.resumo && (
                    <p className="mt-1 text-slate-500 dark:text-slate-400 line-clamp-2" title={a.resumo}>
                      {a.resumo}
                    </p>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

export default function ConfiguracoesPage() {
  const [fontes, setFontes] = useState<FonteStatus[]>([]);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    getFontesStatus().then(setFontes).catch((e) => setErro(e.message));
  }, []);

  const fonteEmail = fontes.find((f) => f.codigo === FONTE_EMAIL);

  return (
    <div className="px-4 sm:px-8 py-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Settings className="text-slate-600 dark:text-slate-300" /> Configurações e Status das APIs
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Nenhuma chave de API é exibida nesta tela, conforme requisito de segurança do projeto.
      </p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      <div className="space-y-3">
        {fontes
          .filter((f) => f.codigo !== FONTE_EMAIL)
          .map((f) => (
          <div
            key={f.codigo}
            className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 flex flex-wrap items-center justify-between gap-2"
          >
            <div className="flex items-center gap-3">
              <IconeStatus status={f.status} />
              <div>
                <p className="font-medium text-sm text-slate-800 dark:text-slate-100">{f.nome}</p>
                <p className="text-xs text-slate-400 dark:text-slate-500">Código: {f.codigo}</p>
              </div>
            </div>
            {f.codigo === "sensor_nivel_agua" ? (
              <Link
                to="/sensor"
                className="text-xs bg-cyan-600 hover:bg-cyan-700 text-white rounded-lg px-3 py-1.5"
              >
                Configurar sensor →
              </Link>
            ) : (
              <div className="text-right text-xs text-slate-500 dark:text-slate-400">
                <p>Status: {f.status}</p>
                <p>
                  Última coleta:{" "}
                  {f.ultima_coleta_sucesso
                    ? new Date(f.ultima_coleta_sucesso).toLocaleString("pt-BR")
                    : "nunca"}
                </p>
                {f.ultimo_erro && <p className="text-red-500 dark:text-red-400 max-w-xs truncate" title={f.ultimo_erro}>Erro: {f.ultimo_erro}</p>}
              </div>
            )}
          </div>
        ))}
      </div>

      <CardAlertasEmail statusFonte={fonteEmail?.status} />

      <div className="mt-6 bg-slate-100 dark:bg-slate-800 rounded-xl p-4 text-sm text-slate-600 dark:text-slate-300">
        <p className="font-medium mb-1">Como configurar uma integração não configurada:</p>
        <ol className="list-decimal list-inside space-y-1">
          <li>Edite o arquivo <code>.env</code> na raiz do projeto.</li>
          <li>Preencha a variável correspondente (ex: <code>NASA_FIRMS_MAP_KEY</code>, <code>GFW_API_KEY</code>, <code>GEMINI_API_KEY</code>).</li>
          <li>
            Para e-mail: <code>SMTP_HOST</code>, <code>SMTP_USUARIO</code> e <code>SMTP_SENHA</code> (no Gmail,
            use uma "senha de app") — ou <code>RESEND_API_KEY</code>.
          </li>
          <li>
            Recrie o backend para reler o <code>.env</code>: <code>docker compose up -d backend</code>
            (um simples <code>restart</code> não recarrega variáveis do <code>.env</code>).
          </li>
        </ol>
      </div>
    </div>
  );
}
