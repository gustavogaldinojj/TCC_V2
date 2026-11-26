import { useEffect, useState } from "react";
import { Flame, Loader2 } from "lucide-react";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import AnaliseRiscoCard from "../components/AnaliseRiscoCard";
import GraficoRisco from "../components/GraficoRisco";
import { seriesDeConcentracao, seriesDeRiscoFogo } from "../components/seriesRisco";
import { AnaliseBotResponse, getQueimadasEstatisticas } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function QueimadasPage() {
  const [analise, setAnalise] = useState<AnaliseBotResponse | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const { regiao } = useRegiao();

  useEffect(() => {
    setCarregando(true);
    getQueimadasEstatisticas(regiao)
      .then(setAnalise)
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
  }, [regiao]);

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <Flame className="text-orange-500" /> Queimadas
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">Fonte: NASA FIRMS — focos de calor detectados por satélite.</p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {carregando && (
        <p className="text-slate-500 dark:text-slate-400 text-sm mb-4 flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando análise...
        </p>
      )}

      {analise && (
        <AnaliseRiscoCard
          analise={analise}
          titulo="Análise do bot de queimadas"
          destaques={[
            { label: "Total de focos", valor: analise.detalhes.total_focos ?? 0 },
            { label: "Estado mais afetado", valor: analise.detalhes.estado_mais_afetado ?? "—" },
            { label: "Maior concentração", valor: analise.detalhes.maior_cluster_espacial ?? 0 },
          ]}
        />
      )}

      {analise && (
        <GraficoRisco
          titulo="Risco de queimada: maior concentração de focos por dia"
          descricao={`Maior número de focos de calor a até 5 km uns dos outros no mesmo dia, nos estados com mais focos nos últimos 30 dias. Acima de 10 = atenção, acima de 30 = risco alto (focos espalhados não indicam incêndio grande; concentrados, sim). Linha cheia = observado, tracejada = previsão do bot para 7 dias (tendência dos últimos dias; confiança baixa enquanto houver pouco histórico).`}
          rotuloFimObservado="último dia completo"
          series={seriesDeConcentracao(analise.detalhes.series_concentracao ?? [], {
            unidade: "focos",
            rotuloAtual: "Concentração nas últimas 24h",
            rotuloTotal: "Total de focos (30 dias)",
            limiarAtencao: analise.detalhes.limiar_atencao ?? 10,
            acumulado: false,
          })}
          limiares={[
            { valor: analise.detalhes.limiar_atencao ?? 10, rotulo: `Atenção (${analise.detalhes.limiar_atencao ?? 10})`, nivel: "atencao" },
            { valor: analise.detalhes.limiar_alto ?? 30, rotulo: `Alto (${analise.detalhes.limiar_alto ?? 30})`, nivel: "alto" },
          ]}
          formatarValor={(v) => `${v}`}
          semDados="Nenhum foco de calor nos últimos 30 dias."
        />
      )}

      {analise && (
        <GraficoRisco
          titulo="Previsão de risco de fogo (próximos 7 dias)"
          descricao={`Calculada pelo bot com a Fórmula de Monte Alegre: acumula a secura do ar dia a dia (umidade mínima) e diminui ou zera com a chuva, usando a previsão do tempo de cada capital. Trecho tracejado = previsão. Acima de ${analise.detalhes.limiares_risco_fogo?.atencao ?? 3} = perigo médio (atenção), acima de ${analise.detalhes.limiares_risco_fogo?.alto ?? 8} = alto; acima de 20 = muito alto. Mostra os 5 estados com maior risco previsto. Indica propensão ao fogo, não prevê focos.`}
          series={seriesDeRiscoFogo(analise.detalhes.series_risco_fogo ?? [])}
          limiares={[
            { valor: analise.detalhes.limiares_risco_fogo?.atencao ?? 3, rotulo: "Médio (3)", nivel: "atencao" },
            { valor: analise.detalhes.limiares_risco_fogo?.alto ?? 8, rotulo: "Alto (8)", nivel: "alto" },
          ]}
          formatarValor={(v) => v.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}
          semDados="Sem dados de umidade ainda — aguarde a próxima coleta de clima."
        />
      )}

      {analise?.detalhes?.total_focos === 0 ? (
        <EmptyState
          title="Nenhum foco de calor registrado"
          description="Configure NASA_FIRMS_MAP_KEY no .env ou aguarde a próxima coleta automática."
        />
      ) : (
        <div className="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 h-[480px] p-2">
          <MapaOcorrencias dias={2} regiao={regiao} />
        </div>
      )}
    </div>
  );
}
