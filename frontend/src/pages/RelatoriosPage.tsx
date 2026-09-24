import { useState } from "react";
import { FileText, Loader2 } from "lucide-react";
import { api } from "../services/api";

export default function RelatoriosPage() {
  const [dias, setDias] = useState(30);
  const [estado, setEstado] = useState("");
  const [relatorio, setRelatorio] = useState<any>(null);
  const [carregando, setCarregando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  async function gerar() {
    setCarregando(true);
    setErro(null);
    try {
      const params: any = { dias };
      if (estado) params.estado = estado;
      const { data } = await api.get("/relatorios", { params });
      setRelatorio(data);
    } catch (e: any) {
      setErro(e.message);
    } finally {
      setCarregando(false);
    }
  }

  return (
    <div className="px-4 sm:px-8 py-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <FileText className="text-forest-600" /> Relatórios
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Gere um relatório consolidado por período e estado, com metodologia e fontes.
      </p>

      <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 flex flex-wrap items-end gap-3 mb-6">
        <div>
          <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Período (dias)</label>
          <input
            type="number"
            value={dias}
            onChange={(e) => setDias(Number(e.target.value))}
            className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm w-24 bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
          />
        </div>
        <div>
          <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Estado (UF, opcional)</label>
          <input
            value={estado}
            onChange={(e) => setEstado(e.target.value)}
            placeholder="Ex: AM"
            maxLength={2}
            className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm w-24 uppercase bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
          />
        </div>
        <button
          onClick={gerar}
          disabled={carregando}
          className="bg-forest-600 hover:bg-forest-700 text-white rounded-lg px-4 py-2 text-sm flex items-center gap-2"
        >
          {carregando && <Loader2 size={16} className="animate-spin" />}
          Gerar relatório
        </button>
      </div>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {relatorio && (
        <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 space-y-3">
          <h2 className="font-semibold text-lg text-slate-800 dark:text-slate-100">{relatorio.titulo}</h2>
          <p className="text-xs text-slate-400 dark:text-slate-500">
            Período: {new Date(relatorio.periodo_inicio).toLocaleDateString("pt-BR")} a{" "}
            {new Date(relatorio.periodo_fim).toLocaleDateString("pt-BR")}
          </p>
          <div>
            <h3 className="text-sm font-medium text-slate-700 dark:text-slate-200">Resumo consolidado</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300 whitespace-pre-wrap">{relatorio.resumo_consolidado}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-slate-700 dark:text-slate-200">Metodologia</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">{relatorio.metodologia}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-slate-700 dark:text-slate-200">Fontes</h3>
            <ul className="text-sm text-slate-600 dark:text-slate-300 list-disc list-inside">
              {relatorio.fontes.map((f: string) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
          <p className="text-xs text-amber-600 dark:text-amber-400">⚠ {relatorio.aviso}</p>
        </div>
      )}
    </div>
  );
}
