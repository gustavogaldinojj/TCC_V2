import { useEffect, useState } from "react";
import { TreeDeciduous, Loader2 } from "lucide-react";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import AnaliseRiscoCard from "../components/AnaliseRiscoCard";
import GraficoRisco from "../components/GraficoRisco";
import { seriesDeConcentracao } from "../components/seriesRisco";
import { AnaliseBotResponse, getDesmatamentoEstatisticas } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function DesmatamentoPage() {
  const [analise, setAnalise] = useState<AnaliseBotResponse | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const { regiao } = useRegiao();

  useEffect(() => {
    setCarregando(true);
    getDesmatamentoEstatisticas(regiao)
      .then(setAnalise)
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
  }, [regiao]);

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <TreeDeciduous className="text-forest-600" /> Desmatamento
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">Fonte: Global Forest Watch — alertas de perda de cobertura florestal.</p>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {carregando && (
        <p className="text-slate-500 dark:text-slate-400 text-sm mb-4 flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando análise...
        </p>
      )}

      {analise && (
        <AnaliseRiscoCard
          analise={analise}
          titulo="Análise do bot de desmatamento"
          destaques={[
            { label: "Total de alertas", valor: analise.detalhes.total_alertas ?? 0 },
            { label: "Estado mais afetado", valor: analise.detalhes.estado_mais_afetado ?? "—" },
            { label: "Maior concentração", valor: analise.detalhes.maior_cluster_espacial ?? 0 },
          ]}
        />
      )}

      {analise && (
        <GraficoRisco
          titulo="Risco de desmatamento: concentração de alertas acumulada em 30 dias"
          descricao={`Maior número de alertas a até 1 km uns dos outros desde o início da janela de 30 dias, nos estados com mais alertas. A linha só sobe: mostra quando uma frente de desmatamento se formou. Acima de 3 = atenção, acima de 10 = risco alto. Linha cheia = observado, tracejada = previsão do bot (tendência dos últimos dias). A Global Forest Watch publica os alertas com atraso, então os dias após o último dado publicado também entram como previsão.`}
          rotuloFimObservado="último dado publicado"
          series={seriesDeConcentracao(analise.detalhes.series_concentracao ?? [], {
            unidade: "alertas",
            rotuloAtual: "Concentração em 30 dias",
            rotuloTotal: "Total de alertas (30 dias)",
            limiarAtencao: analise.detalhes.limiar_atencao ?? 3,
            acumulado: true,
          })}
          limiares={[
            { valor: analise.detalhes.limiar_atencao ?? 3, rotulo: `Atenção (${analise.detalhes.limiar_atencao ?? 3})`, nivel: "atencao" },
            { valor: analise.detalhes.limiar_alto ?? 10, rotulo: `Alto (${analise.detalhes.limiar_alto ?? 10})`, nivel: "alto" },
          ]}
          formatarValor={(v) => `${v}`}
          semDados="Nenhum alerta de desmatamento nos últimos 30 dias."
        />
      )}

      {analise?.detalhes?.total_alertas === 0 ? (
        <EmptyState
          title="Nenhum alerta de desmatamento registrado"
          description="A integração com o Global Forest Watch exige uma GFW_API_KEY (cadastro em data-api.globalforestwatch.org). Verifique o status em Configurações."
        />
      ) : (
        <div className="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 h-[480px] p-2">
          <MapaOcorrencias dias={30} regiao={regiao} />
        </div>
      )}
    </div>
  );
}
