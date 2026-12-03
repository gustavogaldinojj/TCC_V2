import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, ReferenceLine,
} from "recharts";
import { AlertOctagon, AlertTriangle, CheckCircle2, HelpCircle } from "lucide-react";
import { diaMes } from "./seriesRisco";

/**
 * Gráfico padrão de risco do EcoSmart: uma linha por local (rio, estado,
 * sensor), o eixo Y mostra a MÉTRICA QUE DEFINE O RISCO (não uma simples
 * contagem), com os limiares de atenção/alto tracejados e um card de status
 * por local. Usado em hidrologia, queimadas, desmatamento e no sensor.
 */

// Paleta categórica validada (ordem fixa; a cor segue o local via `indice_cor`).
const CORES_CLARO = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"];
const CORES_ESCURO = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"];
// Cores de status: reservadas para os limiares, nunca usadas em séries.
const COR_LIMIAR = { atencao: "#fab219", alto: "#d03b3b" };
const COR_EIXO = "#898781";

const NIVEIS: Record<string, { rotulo: string; classes: string; Icone: typeof CheckCircle2 }> = {
  normal: { rotulo: "Normal", classes: "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-300", Icone: CheckCircle2 },
  atencao: { rotulo: "Atenção", classes: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300", Icone: AlertTriangle },
  moderado: { rotulo: "Moderado", classes: "bg-orange-50 text-orange-700 dark:bg-orange-900/30 dark:text-orange-300", Icone: AlertTriangle },
  alto: { rotulo: "Alto", classes: "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300", Icone: AlertOctagon },
  critico: { rotulo: "Crítico", classes: "bg-red-100 text-red-800 dark:bg-red-900/50 dark:text-red-200", Icone: AlertOctagon },
  indeterminado: { rotulo: "Sem dados suficientes", classes: "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300", Icone: HelpCircle },
};

export interface PontoRisco {
  data: string; // ISO (dia "2026-10-31" ou data/hora completa)
  valor: number | null;
  previsto?: boolean;
  detalhe?: string; // texto extra no tooltip (ex.: vazão absoluta)
}

export interface SerieRisco {
  id: string;
  nome: string;
  indice_cor: number;
  nivel_risco: string;
  pontos: PontoRisco[];
  resumo: { rotulo: string; valor: string }[]; // linhas do card do local
  aviso?: string; // mostrado no card no lugar do resumo (ex.: sem histórico)
}

export interface LimiarRisco {
  valor: number;
  rotulo: string;
  nivel: "atencao" | "alto";
}

function useTemaEscuro(): boolean {
  const [escuro, setEscuro] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const obs = new MutationObserver(() => setEscuro(document.documentElement.classList.contains("dark")));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => obs.disconnect();
  }, []);
  return escuro;
}

interface LinhaGrafico {
  data: string;
  [chave: string]: number | string | null;
}

/** Uma linha por data; para cada local, duas chaves (observado e previsto)
 *  para desenhar o trecho previsto tracejado. O último observado entra
 *  também na série prevista, para as duas linhas se encontrarem. */
function montarLinhas(series: SerieRisco[]): LinhaGrafico[] {
  const porData = new Map<string, LinhaGrafico>();
  const linha = (data: string) => {
    if (!porData.has(data)) porData.set(data, { data });
    return porData.get(data)!;
  };
  for (const s of series) {
    const pontos = s.pontos.filter((p) => p.valor !== null);
    for (const p of pontos) {
      const l = linha(p.data);
      l[p.previsto ? `prev_${s.id}` : `obs_${s.id}`] = p.valor;
      if (p.detalhe) l[`det_${s.id}`] = p.detalhe;
    }
    const ultimoObs = [...pontos].reverse().find((p) => !p.previsto);
    if (ultimoObs && pontos.some((p) => p.previsto)) linha(ultimoObs.data)[`prev_${s.id}`] = ultimoObs.valor;
  }
  return [...porData.values()].sort((a, b) => a.data.localeCompare(b.data));
}

/** Arredonda para um múltiplo "redondo" proporcional à escala. */
function arredondar(v: number, paraCima: boolean): number {
  const passo = Math.abs(v) <= 20 ? 1 : Math.abs(v) <= 100 ? 5 : 10;
  return (paraCima ? Math.ceil(v / passo) : Math.floor(v / passo)) * passo;
}

function TooltipRisco({ active, label, series, linhas, cores, formatarValor, formatarData }: any) {
  if (!active || !label) return null;
  const linha: LinhaGrafico | undefined = linhas.find((l: LinhaGrafico) => l.data === label);
  if (!linha) return null;
  const previsto = series.some((s: SerieRisco) => linha[`obs_${s.id}`] === undefined && linha[`prev_${s.id}`] !== undefined);
  return (
    <div className="rounded-lg border border-slate-200 dark:border-slate-600 bg-white dark:bg-slate-900 px-3 py-2 text-xs shadow">
      <p className="font-medium text-slate-700 dark:text-slate-200 mb-1">
        {formatarData(label)} {previsto && <span className="text-slate-400">(previsão)</span>}
      </p>
      {series.map((s: SerieRisco) => {
        const valor = (linha[`obs_${s.id}`] ?? linha[`prev_${s.id}`]) as number | null | undefined;
        if (valor === undefined || valor === null) return null;
        const detalhe = linha[`det_${s.id}`];
        return (
          <p key={s.id} className="flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
            <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: cores[s.indice_cor % cores.length] }} />
            <span className="text-slate-700 dark:text-slate-200">{s.nome}:</span>
            {formatarValor(valor)}
            {detalhe && <span className="text-slate-400">· {detalhe}</span>}
          </p>
        );
      })}
    </div>
  );
}

export default function GraficoRisco({
  titulo,
  descricao,
  series,
  limiares,
  formatarValor,
  formatarData = diaMes,
  linhaBase,
  yMinimo = 0,
  semDados = "Sem dados no período.",
  rotuloFimObservado = "hoje",
}: {
  titulo: string;
  descricao: string;
  series: SerieRisco[];
  limiares: LimiarRisco[];
  formatarValor: (v: number) => string;
  formatarData?: (iso: string) => string;
  linhaBase?: { valor: number; rotulo: string };
  yMinimo?: number;
  semDados?: string;
  /** Rótulo da linha vertical que separa observado e previsto. */
  rotuloFimObservado?: string;
}) {
  const escuro = useTemaEscuro();
  const cores = escuro ? CORES_ESCURO : CORES_CLARO;

  const comDados = series.filter((s) => s.pontos.some((p) => p.valor !== null));
  const linhas = montarLinhas(comDados);
  const temPrevisao = comDados.some((s) => s.pontos.some((p) => p.previsto));
  const ultimaObservada = temPrevisao
    ? linhas.filter((l) => comDados.some((s) => l[`obs_${s.id}`] !== undefined)).slice(-1)[0]?.data
    : undefined;
  const maiorLimiar = Math.max(0, ...limiares.map((l) => l.valor));

  return (
    <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
      <h2 className="font-medium text-slate-700 dark:text-slate-200">{titulo}</h2>
      <p className="text-xs text-slate-500 dark:text-slate-400 mb-3">{descricao}</p>

      {comDados.length === 0 ? (
        <p className="text-sm text-slate-500 dark:text-slate-400 py-8 text-center">{semDados}</p>
      ) : (
        <>
          {comDados.length > 1 && (
            <div className="flex flex-wrap gap-x-4 gap-y-1 mb-2 text-xs text-slate-600 dark:text-slate-300">
              {comDados.map((s) => (
                <span key={s.id} className="inline-flex items-center gap-1.5">
                  <span className="inline-block w-3 h-0.5 rounded" style={{ background: cores[s.indice_cor % cores.length] }} />
                  {s.nome}
                </span>
              ))}
            </div>
          )}
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={linhas} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={escuro ? "#334155" : "#e2e8f0"} vertical={false} />
              <XAxis dataKey="data" tickFormatter={formatarData} tick={{ fontSize: 11, fill: COR_EIXO }} stroke={COR_EIXO} minTickGap={16} />
              <YAxis
                tickFormatter={(v) => formatarValor(v)}
                tick={{ fontSize: 11, fill: COR_EIXO }}
                stroke={COR_EIXO}
                width={64}
                allowDecimals={false}
                domain={[
                  (min: number) => Math.min(arredondar(min, false), yMinimo),
                  (max: number) => Math.max(arredondar(max, true), arredondar(maiorLimiar * 1.2, true)),
                ]}
              />
              <Tooltip
                content={
                  <TooltipRisco series={comDados} linhas={linhas} cores={cores} formatarValor={formatarValor} formatarData={formatarData} />
                }
                cursor={{ stroke: COR_EIXO, strokeDasharray: "3 3" }}
              />
              {linhaBase && (
                <ReferenceLine
                  y={linhaBase.valor}
                  stroke={COR_EIXO}
                  label={{ value: linhaBase.rotulo, position: "insideBottomLeft", fontSize: 10, fill: COR_EIXO }}
                />
              )}
              {limiares.map((l) => (
                <ReferenceLine
                  key={l.rotulo}
                  y={l.valor}
                  stroke={COR_LIMIAR[l.nivel]}
                  strokeDasharray="6 4"
                  label={{ value: l.rotulo, position: "insideTopLeft", fontSize: 10, fill: COR_EIXO }}
                />
              ))}
              {ultimaObservada && (
                <ReferenceLine x={ultimaObservada} stroke={COR_EIXO} label={{ value: rotuloFimObservado, position: "top", fontSize: 10, fill: COR_EIXO }} />
              )}
              {comDados.map((s) => (
                <Line
                  key={`obs_${s.id}`}
                  type="monotone"
                  dataKey={`obs_${s.id}`}
                  name={s.nome}
                  stroke={cores[s.indice_cor % cores.length]}
                  strokeWidth={2}
                  dot={false}
                  activeDot={{ r: 4 }}
                  connectNulls
                  isAnimationActive={false}
                />
              ))}
              {temPrevisao &&
                comDados.map((s) => (
                  <Line
                    key={`prev_${s.id}`}
                    type="monotone"
                    dataKey={`prev_${s.id}`}
                    name={`${s.nome} (previsão)`}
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

      {series.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 mt-4">
          {series.map((s) => {
            const nivel = NIVEIS[s.nivel_risco] ?? NIVEIS.indeterminado;
            const Icone = nivel.Icone;
            return (
              <div key={s.id} className="rounded-lg border border-slate-200 dark:border-slate-700 p-3 text-xs">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span className="flex items-center gap-1.5 font-medium text-sm text-slate-800 dark:text-slate-100">
                    <span className="inline-block w-2.5 h-2.5 rounded-full" style={{ background: cores[s.indice_cor % cores.length] }} />
                    {s.nome}
                  </span>
                  <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${nivel.classes}`}>
                    <Icone size={12} /> {nivel.rotulo}
                  </span>
                </div>
                {s.aviso ? (
                  <p className="text-slate-500 dark:text-slate-400">{s.aviso}</p>
                ) : (
                  <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-0.5 text-slate-600 dark:text-slate-300">
                    {s.resumo.map((r) => (
                      <div key={r.rotulo} className="contents">
                        <dt className="text-slate-400 dark:text-slate-500">{r.rotulo}</dt>
                        <dd>{r.valor}</dd>
                      </div>
                    ))}
                  </dl>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
