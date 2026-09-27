import { CheckCircle2, AlertTriangle, AlertOctagon, HelpCircle } from "lucide-react";
import { AnaliseBotResponse, NivelRisco } from "../services/api";

interface Destaque {
  label: string;
  valor: string | number;
}

const NIVEIS: Record<
  NivelRisco,
  { rotulo: string; classes: string; Icone: typeof CheckCircle2 }
> = {
  normal: {
    rotulo: "Normal",
    classes: "bg-green-50 text-green-700 dark:bg-green-900/30 dark:text-green-300",
    Icone: CheckCircle2,
  },
  atencao: {
    rotulo: "Atenção",
    classes: "bg-amber-50 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300",
    Icone: AlertTriangle,
  },
  moderado: {
    rotulo: "Moderado",
    classes: "bg-orange-50 text-orange-700 dark:bg-orange-900/30 dark:text-orange-300",
    Icone: AlertTriangle,
  },
  alto: {
    rotulo: "Alto",
    classes: "bg-red-50 text-red-700 dark:bg-red-900/30 dark:text-red-300",
    Icone: AlertOctagon,
  },
  critico: {
    rotulo: "Crítico",
    classes: "bg-red-100 text-red-800 dark:bg-red-900/50 dark:text-red-200",
    Icone: AlertOctagon,
  },
  indeterminado: {
    rotulo: "Indeterminado",
    classes: "bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300",
    Icone: HelpCircle,
  },
};

export default function AnaliseRiscoCard({
  analise,
  titulo,
  destaques,
}: {
  analise: AnaliseBotResponse;
  titulo?: string;
  destaques?: Destaque[];
}) {
  const nivel = analise.nivel_risco ? NIVEIS[analise.nivel_risco] : NIVEIS.indeterminado;
  const Icone = nivel.Icone;

  return (
    <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 mb-6">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        {titulo && <h2 className="font-medium text-slate-700 dark:text-slate-200">{titulo}</h2>}
        <div className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${nivel.classes}`}>
          <Icone size={14} />
          Nível: {nivel.rotulo}
        </div>
      </div>

      <p className="text-sm text-slate-600 dark:text-slate-300 mb-2">{analise.resumo}</p>
      <p className="text-xs text-slate-400 dark:text-slate-500">Período: {analise.periodo_analisado}</p>

      {destaques && destaques.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-3">
          {destaques.map((d) => (
            <div
              key={d.label}
              className="text-xs bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-700 rounded-lg px-3 py-1.5"
            >
              <span className="text-slate-500 dark:text-slate-400">{d.label}: </span>
              <span className="font-medium text-slate-800 dark:text-slate-100">{d.valor}</span>
            </div>
          ))}
        </div>
      )}

      {analise.limitacoes && (
        <p className="text-xs text-amber-600 dark:text-amber-400 mt-3">⚠ {analise.limitacoes}</p>
      )}
    </div>
  );
}
