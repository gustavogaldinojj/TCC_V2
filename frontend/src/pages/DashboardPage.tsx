import { useEffect, useState } from "react";
import { Flame, Droplets, TreeDeciduous, RadioTower, Gauge } from "lucide-react";
import IndicatorCard from "../components/IndicatorCard";
import EmptyState from "../components/EmptyState";
import MapaOcorrencias from "../components/MapaOcorrencias";
import { DashboardSummary, Regiao, getDashboardSummary, getRegioes } from "../services/api";
import { useRegiao } from "../hooks/useRegiao";

export default function DashboardPage() {
  const [dados, setDados] = useState<DashboardSummary | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState<string | null>(null);
  const [dias, setDias] = useState(30);
  const [regioes, setRegioes] = useState<Regiao[]>([]);
  const { regiao, setRegiao } = useRegiao();

  useEffect(() => {
    getRegioes().then(setRegioes).catch(() => {});
  }, []);

  useEffect(() => {
    setCarregando(true);
    getDashboardSummary(dias, regiao)
      .then(setDados)
      .catch((e) => setErro(e.message))
      .finally(() => setCarregando(false));
  }, [dias, regiao]);

  const semDadosNenhuns =
    dados &&
    dados.total_focos_calor === 0 &&
    dados.total_alertas_hidrologicos === 0 &&
    dados.total_alertas_desmatamento === 0;

  return (
    <div className="px-4 sm:px-8 py-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100">Dashboard Ambiental</h1>
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Filtrar por região"
            value={regiao}
            onChange={(e) => setRegiao(e.target.value)}
            className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100"
          >
            {regioes.map((r) => (
              <option key={r.codigo} value={r.codigo}>{r.nome}</option>
            ))}
          </select>
          <select
            aria-label="Filtrar por período"
            value={dias}
            onChange={(e) => setDias(Number(e.target.value))}
            className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-100"
          >
            <option value={7}>Últimos 7 dias</option>
            <option value={30}>Últimos 30 dias</option>
            <option value={90}>Últimos 90 dias</option>
          </select>
        </div>
      </div>

      {erro && (
        <div className="bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-800 text-red-700 dark:text-red-400 text-sm rounded-lg p-3 mb-4">
          Erro ao carregar dados do backend: {erro}. Verifique se o backend está em execução
          (docker compose up) e acessível em {"{VITE_API_URL}"}.
        </div>
      )}

      {carregando && <p className="text-slate-500 dark:text-slate-400 text-sm">Carregando indicadores...</p>}

      {dados && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <IndicatorCard
              title="Focos de calor"
              value={dados.total_focos_calor}
              icon={Flame}
              colorClass="text-orange-500"
              subtitle={`Fonte: NASA FIRMS`}
            />
            <IndicatorCard
              title="Registros hidrológicos"
              value={dados.total_alertas_hidrologicos}
              icon={Droplets}
              colorClass="text-sky-600"
              subtitle={`Fonte: Open-Meteo Flood API`}
            />
            <IndicatorCard
              title="Alertas de desmatamento"
              value={dados.total_alertas_desmatamento}
              icon={TreeDeciduous}
              colorClass="text-forest-600"
              subtitle={`Fonte: Global Forest Watch`}
            />
            <IndicatorCard
              title="Sensores de nível de água"
              value={dados.total_sensores}
              icon={Gauge}
              colorClass="text-cyan-600"
              subtitle={
                dados.total_sensores === 0
                  ? "Nenhum sensor cadastrado na região"
                  : `${dados.sensores_em_alerta} em alerta · Fonte: ESP32 dos usuários`
              }
            />
          </div>

          <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
            <h2 className="font-medium text-slate-700 dark:text-slate-200 mb-2 flex items-center gap-2">
              <RadioTower size={16} /> Status das integrações
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              {dados.fontes_status.map((f) => (
                <div key={f.codigo} className="border border-slate-100 dark:border-slate-700 rounded-lg p-3 text-sm">
                  <p className="font-medium text-slate-800 dark:text-slate-100">{f.nome}</p>
                  <p
                    className={`text-xs mt-1 inline-block px-2 py-0.5 rounded-full ${
                      f.status === "configurada"
                        ? "bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300"
                        : f.status === "erro"
                        ? "bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300"
                        : "bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300"
                    }`}
                  >
                    {f.status}
                  </p>
                  <p className="text-xs text-slate-400 dark:text-slate-500 mt-1">
                    Última coleta: {f.ultima_coleta_sucesso
                      ? new Date(f.ultima_coleta_sucesso).toLocaleString("pt-BR")
                      : "nunca"}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {semDadosNenhuns ? (
            <EmptyState
              title="Ainda não há dados coletados"
              description="Configure as chaves de API no arquivo .env e aguarde a próxima coleta automática, ou dispare uma coleta manual pelo endpoint administrativo /api/v1/admin/coletas/{fonte}."
            />
          ) : (
            <div className="bg-white dark:bg-slate-800 rounded-xl shadow-sm border border-slate-100 dark:border-slate-700 h-[480px] p-2">
              <MapaOcorrencias dias={dias} regiao={regiao} />
            </div>
          )}
        </>
      )}
    </div>
  );
}
