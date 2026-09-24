import { useEffect, useState } from "react";
import { Droplets, Loader2 } from "lucide-react";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import { getHidrologiaEstatisticas } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function HidrologiaPage() {
  const [analise, setAnalise] = useState<any>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const { regiao } = useRegiao();

  useEffect(() => {
    setCarregando(true);
    getHidrologiaEstatisticas(regiao)
      .then(setAnalise)
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
  }, [regiao]);

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Droplets className="text-sky-600" /> Monitoramento Hidrológico
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">Fonte: Open-Meteo Flood API — vazão fluvial e tendências.</p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {carregando && (
        <p className="text-slate-500 dark:text-slate-400 text-sm mb-4 flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando análise...
        </p>
      )}

      {analise && (
        <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
          <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-2">Análise do bot hidrológico</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300 mb-2">{analise.resumo}</p>
          <p className="text-xs text-slate-400 dark:text-slate-500">Período: {analise.periodo_analisado}</p>
          <p className="text-xs text-amber-600 dark:text-amber-400 mt-2">⚠ {analise.limitacoes}</p>
        </div>
      )}

      {analise?.detalhes?.total_pontos_monitorados === undefined ||
      analise?.detalhes?.total_pontos_monitorados === 0 ? (
        <EmptyState
          title="Nenhum dado hidrológico disponível"
          description="Aguarde a próxima coleta automática da Open-Meteo Flood API ou dispare uma coleta manual."
        />
      ) : (
        <div className="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 h-[480px] p-2">
          <MapaOcorrencias dias={30} regiao={regiao} />
        </div>
      )}
    </div>
  );
}
