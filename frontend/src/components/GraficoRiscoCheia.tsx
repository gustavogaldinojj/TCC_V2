import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import { AlertOctagon, AlertTriangle, CheckCircle2, HelpCircle } from "lucide-react";
import { NivelRisco, SerieVazaoPonto } from "../services/api";

// Paleta categórica validada (ordem fixa, cor segue o ponto — `indice_cor`
// vem do backend e não muda com o filtro de região).
const CORES_CLARO = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"];
const CORES_ESCURO = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"];
// Cores de status (reservadas para os limiares, nunca usadas em séries).
const COR_ATENCAO = "#fab219";
const COR_ALTO = "#d03b3b";

const LIMIAR_ATENCAO_PCT = 50;
const LIMIAR_ALTO_PCT = 100;

const NIVEIS: Record<string, { rotulo: string; classes: string; Icone: typeof CheckCircle2 }> = {
  normal: { rotulo: "Normal", classes: "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-300", Icone: CheckCircle2 },
  atencao: { rotulo: "Atenção", classes: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300", Icone: AlertTriangle },
  alto: { rotulo: "Alto", classes: "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300", Icone: AlertOctagon },
  indeterminado: { rotulo: "Sem histórico", classes: "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300", Icone: HelpCircle },
};

function useTemaEscuro(): boolean {
  const [escuro, setEscuro] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const obs = new MutationObserver(() => setEscuro(document.documentElement.classList.contains("dark")));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => obs.disconnect();
  }, []);
  return escuro;
}

// "2026-10-31" -> "31/10" sem passar por Date (evita deslocar um dia pelo fuso).
function diaMes(iso: string): string {
  const [, m, d] = iso.split("-");
  return `${d}/${m}`;
}

function hojeIso(): string {
  const agora = new Date();
  const m = String(agora.getMonth() + 1).padStart(2, "0");
  const d = String(agora.getDate()).padStart(2, "0");
  return `${agora.getFullYear()}-${m}-${d}`;
}

const fmtVazao = (v: number) => `${v.toLocaleString("pt-BR", { maximumFractionDigits: 0 })} m³/s`;
const fmtPct = (v: number) => `${v > 0 ? "+" : ""}${v.toLocaleString("pt-BR", { maximumFractionDigits: 0 })}%`;

interface LinhaGrafico {
  data: string;
  [chave: string]: number | string | null;
}

/** Uma linha por data; para cada ponto, duas chaves (observado e previsto)
 *  para desenhar o trecho previsto tracejado. O último observado entra
 *  também na série prevista, para as duas linhas se encontrarem. */
function montarLinhas(series: SerieVazaoPonto[]): LinhaGrafico[] {
  const porData = new Map<string, LinhaGrafico>();
  const linha = (data: string) => {
    if (!porData.has(data)) porData.set(data, { data });
    return porData.get(data)!;
  };
  for (const s of series) {
    const pontos = s.serie.filter((p) => p.variacao_pct !== null);
    const ultimoObs = [...pontos].reverse().find((p) => p.tipo === "observado");
    for (const p of pontos) {
      const l = linha(p.data);
      const chave = p.tipo === "observado" ? `obs_${s.indice_cor}` : `prev_${s.indice_cor}`;
      l[chave] = p.variacao_pct;
      l[`vazao_${s.indice_cor}`] = p.vazao_m3s;
    }
    if (ultimoObs) linha(ultimoObs.data)[`prev_${s.indice_cor}`] = ultimoObs.variacao_pct;
  }
  return [...porData.values()].sort((a, b) => a.data.localeCompare(b.data));
}

function TooltipCheia({ active, label, series, linhas, cores }: any) {
  if (!active || !label) return null;
  const linha: LinhaGrafico | undefined = linhas.find((l: LinhaGrafico) => l.data === label);
  if (!linha) return null;
  const previsto = label > hojeIso();
  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-600 bg-white dark:bg-slate-900 px-3 py-2 text-xs shadow">
      <p className="font-medium text-slate-700 dark:text-slate-200 mb-1">
        {diaMes(label)} {previsto && <span className="text-slate-400">(previsão)</span>}
      </p>
      {series.map((s: SerieVazaoPonto) => {
        const pct = (linha[`obs_${s.indice_cor}`] ?? linha[`prev_${s.indice_cor}`]) as number | null | undefined;
        const vazao = linha[`vazao_${s.indice_cor}`] as number | undefined;
        if (pct === undefined || pct === null || vazao === undefined) return null;
        return (
          <p key={s.ponto} className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: cores[s.indice_cor % cores.length] }} />
            <span className="text-slate-700 dark:text-slate-200">{s.ponto}:</span>
            {fmtVazao(vazao)} ({fmtPct(pct)} vs média)
          </p>
        );
      })}
    </div>
  );
}

export default function GraficoRiscoCheia({ series }: { series: SerieVazaoPonto[] }) {
  const escuro = useTemaEscuro();
  const cores = escuro ? CORES_ESCURO : CORES_CLARO;
  const corEixo = "#898781";

  if (!series || series.length === 0) return null;

  const comBase = series.filter((s) => s.media_historica_m3s !== null);
  const linhas = montarLinhas(comBase);
  const hoje = hojeIso();
  const temPrevisao = linhas.some((l) => l.data > hoje);

  return (
    <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
      <h2 className="font-medium text-slate-700 dark:text-slate-200">
        Risco de cheia: vazão em relação à média histórica de cada rio
      </h2>
      <p className="text-xs text-slate-500 dark:text-slate-400 mb-3">
        0% = vazão normal do próprio rio. Acima de +{LIMIAR_ATENCAO_PCT}% = atenção, acima de +{LIMIAR_ALTO_PCT}% = risco alto
        de cheia. Linha cheia = observado, tracejada = previsão.
      </p>

      {comBase.length > 0 && (
        <>
          <div className="flex flex-wrap gap-x-4 gap-y-1 mb-2 text-xs text-slate-600 dark:text-slate-300">
            {comBase.map((s) => (
              <span key={s.ponto} className="inline-flex items-center gap-1.5">
                <span className="inline-block w-3 h-0.5 rounded" style={{ background: cores[s.indice_cor % cores.length] }} />
                {s.ponto}
              </span>
            ))}
          </div>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={linhas} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={escuro ? "#334155" : "#e2e8f0"} vertical={false} />
              <XAxis dataKey="data" tickFormatter={diaMes} tick={{ fontSize: 11, fill: corEixo }} stroke={corEixo} minTickGap={16} />
              <YAxis
                tickFormatter={(v) => `${v}%`}
                tick={{ fontSize: 11, fill: corEixo }}
                stroke={corEixo}
                width={52}
                domain={[
                  (min: number) => Math.min(Math.floor(min / 10) * 10, -20),
                  (max: number) => Math.max(Math.ceil(max / 10) * 10, LIMIAR_ALTO_PCT + 20),
                ]}
              />
              <Tooltip
                content={<TooltipCheia series={comBase} linhas={linhas} cores={cores} />}
                cursor={{ stroke: corEixo, strokeDasharray: "3 3" }}
              />
              <ReferenceLine y={0} stroke={corEixo} label={{ value: "média", position: "insideBottomLeft", fontSize: 10, fill: corEixo }} />
              <ReferenceLine
                y={LIMIAR_ATENCAO_PCT}
                stroke={COR_ATENCAO}
                strokeDasharray="6 4"
                label={{ value: "Atenção (+50%)", position: "insideTopLeft", fontSize: 10, fill: corEixo }}
              />
              <ReferenceLine
                y={LIMIAR_ALTO_PCT}
                stroke={COR_ALTO}
                strokeDasharray="6 4"
                label={{ value: "Alto (+100%)", position: "insideTopLeft", fontSize: 10, fill: corEixo }}
              />
              {temPrevisao && (
                <ReferenceLine x={hoje} stroke={corEixo} label={{ value: "hoje", position: "top", fontSize: 10, fill: corEixo }} />
              )}
              {comBase.map((s) => (
                <Line
                  key={`obs_${s.ponto}`}
                  type="monotone"
                  dataKey={`obs_${s.indice_cor}`}
                  name={s.ponto}
                  stroke={cores[s.indice_cor % cores.length]}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4 }}
                  connectNulls
                  isAnimationActive={false}
                />
              ))}
              {comBase.map((s) => (
                <Line
                  key={`prev_${s.ponto}`}
                  type="monotone"
                  dataKey={`prev_${s.indice_cor}`}
                  name={`${s.ponto} (previsão)`}
                  stroke={cores[s.indice_cor % cores.length]}
                  strokeWidth={2}
                  strokeDasharray="5 4"
                  dot={false}
                  activeDot={{ r: 4 }}
                  connectNulls
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </>
      )}

      <div className="grid gap-3 sm:grid-cols-2 mt-4">
        {series.map((s) => {
          const nivel = NIVEIS[s.nivel_risco as NivelRisco] ?? NIVEIS.indeterminado;
          const Icone = nivel.Icone;
          const ultimoObs = [...s.serie].reverse().find((p) => p.tipo === "observado");
          return (
            <div key={s.ponto} className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 text-xs">
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="flex items-center gap-1.5 font-medium text-sm text-slate-800 dark:text-slate-100">
                  <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: cores[s.indice_cor % cores.length] }} />
                  {s.ponto}
                </span>
                <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${nivel.classes}`}>
                  <Icone size={12} /> {nivel.rotulo}
                </span>
              </div>
              {s.media_historica_m3s === null ? (
                <p className="text-slate-500 dark:text-slate-400">
                  Menos de 5 dias observados: ainda não há média histórica para avaliar o risco.
                </p>
              ) : (
                <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-0.5 text-slate-600 dark:text-slate-300">
                  <dt className="text-slate-400 dark:text-slate-500">Vazão atual</dt>
                  <dd>
                    {ultimoObs ? fmtVazao(ultimoObs.vazao_m3s) : "—"}
                    {s.variacao_atual_pct !== null && ` (${fmtPct(s.variacao_atual_pct)})`}
                  </dd>
                  <dt className="text-slate-400 dark:text-slate-500">Pico previsto</dt>
                  <dd>
                    {s.pico_previsto
                      ? `${fmtVazao(s.pico_previsto.vazao_m3s)} em ${diaMes(s.pico_previsto.data)} (${fmtPct(s.pico_previsto.variacao_pct)})`
                      : "sem previsão"}
                  </dd>
                  <dt className="text-slate-400 dark:text-slate-500">Média histórica</dt>
                  <dd>{fmtVazao(s.media_historica_m3s)}</dd>
                  <dt className="text-slate-400 dark:text-slate-500">Limiares</dt>
                  <dd>
                    atenção {fmtVazao(s.limiar_atencao_m3s!)} · alto {fmtVazao(s.limiar_alto_m3s!)}
                  </dd>
                </dl>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
