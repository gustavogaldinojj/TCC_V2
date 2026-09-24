import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Settings, CheckCircle2, XCircle, AlertCircle } from "lucide-react";
import { FonteStatus, getFontesStatus } from "../services/api";

function IconeStatus({ status }: { status: string }) {
  if (status === "configurada") return <CheckCircle2 className="text-green-600" size={18} />;
  if (status === "erro") return <AlertCircle className="text-red-600" size={18} />;
  return <XCircle className="text-slate-400 dark:text-slate-500" size={18} />;
}

export default function ConfiguracoesPage() {
  const [fontes, setFontes] = useState<FonteStatus[]>([]);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    getFontesStatus().then(setFontes).catch((e) => setErro(e.message));
  }, []);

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
        {fontes.map((f) => (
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

      <div className="mt-6 bg-slate-100 dark:bg-slate-800 rounded-xl p-4 text-sm text-slate-600 dark:text-slate-300">
        <p className="font-medium mb-1">Como configurar uma integração não configurada:</p>
        <ol className="list-decimal list-inside space-y-1">
          <li>Edite o arquivo <code>.env</code> na raiz do projeto.</li>
          <li>Preencha a variável correspondente (ex: <code>NASA_FIRMS_MAP_KEY</code>, <code>GFW_API_KEY</code>, <code>GEMINI_API_KEY</code>).</li>
          <li>Reinicie o backend: <code>docker compose restart backend</code>.</li>
        </ol>
      </div>
    </div>
  );
}
