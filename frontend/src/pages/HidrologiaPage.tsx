import { useEffect, useState } from "react";
import { Droplets, Loader2 } from "lucide-react";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import AnaliseRiscoCard from "../components/AnaliseRiscoCard";
import GraficoTendencia from "../components/GraficoTendencia";
import { AnaliseBotResponse, getHidrologiaEstatisticas } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function HidrologiaPage() {
  const [analise, setAnalise] = useState<AnaliseBotResponse | null>(null);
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
        <AnaliseRiscoCard
          analise={analise}
          titulo="Análise do bot hidrológico"
          destaques={[
            { label: "Pontos monitorados", valor: analise.detalhes.total_pontos_monitorados ?? 0 },
            { label: "Pontos em alerta", valor: analise.detalhes.pontos_com_alerta?.length ?? 0 },
            { label: "Dados insuficientes", valor: analise.detalhes.pontos_indeterminados ?? 0 },
          ]}
        />
      )}

      {analise && (
        <GraficoTendencia
          titulo="Registros hidrológicos observados por dia (últimos 30 dias)"
          dados={analise.detalhes.serie_diaria ?? []}
          corLinha="#0284c7"
        />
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
