import { useEffect, useState } from "react";
import { TreeDeciduous, Loader2 } from "lucide-react";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import { getDesmatamentoEstatisticas } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function DesmatamentoPage() {
  const [analise, setAnalise] = useState<any>(null);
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
    <div className="px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 mb-1 flex items-center gap-2">
        <TreeDeciduous className="text-forest-600" /> Desmatamento
      </h1>
      <p className="text-sm text-slate-500 mb-6">Fonte: Global Forest Watch — alertas de perda de cobertura florestal.</p>

      {erro && <p className="text-red-600 text-sm mb-4">Erro: {erro}</p>}

      {carregando && (
        <p className="text-slate-500 text-sm mb-4 flex items-center gap-2">
          <Loader2 size={16} className="animate-spin" /> Carregando análise...
        </p>
      )}

      {analise && (
        <div className="bg-white rounded-xl p-5 shadow-sm border border-slate-100 mb-6">
          <h2 className="font-medium text-slate-700 mb-2">Análise do bot de desmatamento</h2>
          <p className="text-sm text-slate-600 mb-2">{analise.resumo}</p>
          <p className="text-xs text-slate-400">Período: {analise.periodo_analisado}</p>
          <p className="text-xs text-amber-600 mt-2">⚠ {analise.limitacoes}</p>
        </div>
      )}

      {analise?.detalhes?.total_alertas === 0 ? (
        <EmptyState
          title="Nenhum alerta de desmatamento registrado"
          description="A integração com o Global Forest Watch exige uma GFW_API_KEY (cadastro em data-api.globalforestwatch.org). Verifique o status em Configurações."
        />
      ) : (
        <div className="bg-white rounded-xl shadow-sm border border-slate-100 h-[480px] p-2">
          <MapaOcorrencias dias={30} regiao={regiao} />
        </div>
      )}
    </div>
  );
}
