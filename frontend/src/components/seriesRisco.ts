/**
 * Adaptadores: convertem o formato de cada fonte (hidrologia, concentração
 * de queimadas/desmatamento, sensor) para o formato único do GraficoRisco.
 */
import {
  LeituraSensor, Sensor, SerieConcentracaoEstado, SerieRiscoFogoEstado, SerieVazaoPonto,
} from "../services/api";
import type { SerieRisco } from "./GraficoRisco";

// "2026-10-31" -> "31/10" sem passar por Date (evita deslocar um dia pelo fuso).
export function diaMes(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split("-");
  return `${d}/${m}`;
}

const fmtNum = (v: number, casas = 0) => v.toLocaleString("pt-BR", { maximumFractionDigits: casas });

const ROTULOS_NIVEL: Record<string, string> = {
  normal: "normal", atencao: "atenção", moderado: "moderado", alto: "alto", critico: "crítico",
};
export const fmtVazao = (v: number) => `${fmtNum(v)} m³/s`;
export const fmtPct = (v: number) => `${v > 0 ? "+" : ""}${fmtNum(v)}%`;

export function seriesDeVazao(series: SerieVazaoPonto[]): SerieRisco[] {
  return series.map((s) => {
    const ultimoObs = [...s.serie].reverse().find((p) => p.tipo === "observado");
    return {
      id: `p${s.indice_cor}`,
      nome: s.ponto,
      indice_cor: s.indice_cor,
      nivel_risco: s.nivel_risco,
      pontos: s.serie.map((p) => ({
        data: p.data,
        valor: p.variacao_pct,
        previsto: p.tipo === "previsao",
        detalhe: fmtVazao(p.vazao_m3s),
      })),
      aviso:
        s.media_historica_m3s === null
          ? "Menos de 5 dias observados: ainda não há média histórica para avaliar o risco."
          : undefined,
      resumo:
        s.media_historica_m3s === null
          ? []
          : [
              {
                rotulo: "Vazão atual",
                valor: `${ultimoObs ? fmtVazao(ultimoObs.vazao_m3s) : "—"}${
                  s.variacao_atual_pct !== null ? ` (${fmtPct(s.variacao_atual_pct)})` : ""
                }`,
              },
              {
                rotulo: "Pico previsto",
                valor: s.pico_previsto
                  ? `${fmtVazao(s.pico_previsto.vazao_m3s)} em ${diaMes(s.pico_previsto.data)} (${fmtPct(s.pico_previsto.variacao_pct)})`
                  : "sem previsão",
              },
              { rotulo: "Média histórica", valor: fmtVazao(s.media_historica_m3s) },
              {
                rotulo: "Limiares",
                valor: `atenção ${fmtVazao(s.limiar_atencao_m3s!)} · alto ${fmtVazao(s.limiar_alto_m3s!)}`,
              },
            ],
    };
  });
}

/** Queimadas (por dia) e desmatamento (acumulado na janela). */
export function seriesDeConcentracao(
  series: SerieConcentracaoEstado[],
  opcoes: { unidade: string; rotuloAtual: string; rotuloTotal: string; limiarAtencao: number; acumulado: boolean },
): SerieRisco[] {
  return series.map((s) => {
    const resumo = [
      { rotulo: opcoes.rotuloAtual, valor: `${s.valor_atual} ${opcoes.unidade}` },
      { rotulo: opcoes.rotuloTotal, valor: fmtNum(s.total) },
    ];
    if (opcoes.acumulado) {
      // Na série acumulada o pico é sempre o último dia: mais útil é saber
      // QUANDO a concentração passou do limiar de atenção.
      const cruzou = s.serie.find((p) => p.valor >= opcoes.limiarAtencao);
      resumo.push({ rotulo: "Passou do limiar de atenção", valor: cruzou ? `em ${diaMes(cruzou.data)}` : "não" });
    } else {
      resumo.push({
        rotulo: "Pico em 30 dias",
        valor: s.pico ? `${s.pico.valor} ${opcoes.unidade} em ${diaMes(s.pico.data)}` : "—",
      });
    }
    if (s.pico_previsto) {
      const nivel = ROTULOS_NIVEL[s.pico_previsto.nivel_risco] ?? s.pico_previsto.nivel_risco;
      resumo.push({
        rotulo: "Previsão (7 dias)",
        valor: `até ${fmtNum(s.pico_previsto.valor)} ${opcoes.unidade} (${nivel}) em ${diaMes(s.pico_previsto.data)}`,
      });
      resumo.push({
        rotulo: "Confiança",
        valor: `${s.confianca_previsao ?? "baixa"} (${s.dias_ajuste ?? 0} dias de histórico)`,
      });
    }
    if (s.amostrado) resumo.push({ rotulo: "Obs.", valor: "estimado por amostragem (volume muito alto)" });
    return {
      id: s.estado,
      nome: s.estado,
      indice_cor: s.indice_cor,
      nivel_risco: s.nivel_risco,
      pontos: [
        ...s.serie.map((p) => ({ data: p.data, valor: p.valor })),
        ...(s.previsao ?? []).map((p) => ({ data: p.data, valor: p.valor, previsto: true })),
      ],
      resumo,
    };
  });
}

/** Previsão de risco de fogo (FMA): observado + próximos dias tracejados. */
export function seriesDeRiscoFogo(series: SerieRiscoFogoEstado[]): SerieRisco[] {
  return series.map((s) => ({
    id: s.estado,
    nome: s.estado,
    indice_cor: s.indice_cor,
    nivel_risco: s.nivel_risco,
    pontos: s.serie.map((p) => ({ data: p.data, valor: p.valor, previsto: p.tipo === "previsao" })),
    resumo: [
      { rotulo: "Índice hoje", valor: s.valor_atual !== null ? fmtNum(s.valor_atual, 1) : "—" },
      {
        rotulo: "Pico previsto",
        valor: `${fmtNum(s.pico_previsto.valor, 1)} (${s.classe_pico}) em ${diaMes(s.pico_previsto.data)}`,
      },
    ],
  }));
}

/** Campos de previsão que o bot do sensor devolve em `detalhes`. */
export interface PrevisaoSensor {
  previsao?: { data: string; valor: number }[];
  taxa_cm_h?: number | null;
  previsao_cruza_limiar_em?: string | null;
}

export function seriesDoSensor(
  leituras: LeituraSensor[], config: Sensor | null, previsao?: PrevisaoSensor,
): SerieRisco[] {
  if (!config) return [];
  // A API devolve as leituras da mais recente para a mais antiga.
  const ordenadas = [...leituras].reverse();
  const atual = ordenadas.slice(-1)[0];
  const maxima = ordenadas.reduce<LeituraSensor | null>(
    (m, l) => (m === null || l.nivel_agua_cm > m.nivel_agua_cm ? l : m),
    null,
  );
  const limiar = config.limiar_alerta_cm;
  const nivel = !atual ? "indeterminado" : limiar !== null && atual.nivel_agua_cm >= limiar ? "alto" : "normal";
  return [
    {
      id: "sensor",
      nome: config.nome,
      indice_cor: 0,
      nivel_risco: nivel,
      pontos: [
        ...ordenadas.map((l) => ({
          data: l.data_leitura,
          valor: l.nivel_agua_cm,
          detalhe: `distância ${fmtNum(l.distancia_cm, 1)} cm`,
        })),
        // Previsão do bot: tendência linear dos últimos 30 min, 1 ponto/min.
        ...(atual ? previsao?.previsao ?? [] : []).map((p) => ({ data: p.data, valor: p.valor, previsto: true })),
      ],
      aviso: atual ? undefined : "Nenhuma leitura recebida ainda.",
      resumo: [
        { rotulo: "Nível atual", valor: atual ? `${fmtNum(atual.nivel_agua_cm, 1)} cm` : "—" },
        { rotulo: "Máximo no período", valor: maxima ? `${fmtNum(maxima.nivel_agua_cm, 1)} cm` : "—" },
        { rotulo: "Limiar de alerta", valor: limiar !== null ? `${fmtNum(limiar, 1)} cm` : "não configurado" },
        { rotulo: "Altura de instalação", valor: `${fmtNum(config.altura_instalacao_cm, 1)} cm` },
        ...(previsao?.taxa_cm_h != null
          ? [{ rotulo: "Tendência (30 min)", valor: `${previsao.taxa_cm_h > 0 ? "+" : ""}${fmtNum(previsao.taxa_cm_h, 1)} cm/h` }]
          : []),
        ...(previsao?.previsao_cruza_limiar_em
          ? [{ rotulo: "Cruza o limiar", valor: `previsto para ~${diaHora(previsao.previsao_cruza_limiar_em)}` }]
          : []),
      ],
    },
  ];
}

/** "2026-11-10T14:32:05Z" -> "10/11 11:32" (no fuso local). */
export function diaHora(iso: string): string {
  const d = new Date(iso);
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  return `${dd}/${mm} ${hh}:${mi}`;
}
