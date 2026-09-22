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
    <div className="px-8 py-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-800 mb-1 flex items-center gap-2">
        <FileText className="text-forest-600" /> Relatórios
      </h1>
      <p className="text-sm text-slate-500 mb-6">
        Gere um relatório consolidado por período e estado, com metodologia e fontes.
      </p>

      <div className="bg-white rounded-xl p-4 shadow-sm border border-slate-100 flex flex-wrap items-end gap-3 mb-6">
        <div>
          <label className="text-xs text-slate-500 block mb-1">Período (dias)</label>
          <input
            type="number"
            value={dias}
            onChange={(e) => setDias(Number(e.target.value))}
            className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm w-24"
          />
        </div>
        <div>
          <label className="text-xs text-slate-500 block mb-1">Estado (UF, opcional)</label>
          <input
            value={estado}
            onChange={(e) => setEstado(e.target.value)}
            placeholder="Ex: AM"
            maxLength={2}
            className="border border-slate-300 rounded-lg px-3 py-1.5 text-sm w-24 uppercase"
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

      {erro && <p className="text-red-600 text-sm mb-4">Erro: {erro}</p>}

      {relatorio && (
        <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-100 space-y-3">
          <h2 className="font-semibold text-lg">{relatorio.titulo}</h2>
          <p className="text-xs text-slate-400">
            Período: {new Date(relatorio.periodo_inicio).toLocaleDateString("pt-BR")} a{" "}
            {new Date(relatorio.periodo_fim).toLocaleDateString("pt-BR")}
          </p>
          <div>
            <h3 className="text-sm font-medium text-slate-700">Resumo consolidado</h3>
            <p className="text-sm text-slate-600 whitespace-pre-wrap">{relatorio.resumo_consolidado}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-slate-700">Metodologia</h3>
            <p className="text-sm text-slate-600">{relatorio.metodologia}</p>
          </div>
          <div>
            <h3 className="text-sm font-medium text-slate-700">Fontes</h3>
            <ul className="text-sm text-slate-600 list-disc list-inside">
              {relatorio.fontes.map((f: string) => (
                <li key={f}>{f}</li>
              ))}
            </ul>
          </div>
          <p className="text-xs text-amber-600">⚠ {relatorio.aviso}</p>
        </div>
      )}
    </div>
  );
}
