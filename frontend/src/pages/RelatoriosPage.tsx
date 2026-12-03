import { useState } from "react";
import { AlertTriangle, Download, FileText, Loader2 } from "lucide-react";
import SeletorEstado from "../components/SeletorEstado";
import { NivelRisco, Relatorio, baixarRelatorioPdf, gerarRelatorio } from "../services/api";

const PERIODOS = [7, 15, 30, 90, 180, 365];

// Mesmas cores das etiquetas do PDF (relatorio_pdf.py) e do e-mail.
const NIVEIS: Record<NivelRisco, { rotulo: string; cor: string }> = {
  normal: { rotulo: "Normal", cor: "#15803d" },
  atencao: { rotulo: "Atenção", cor: "#ca8a04" },
  moderado: { rotulo: "Moderado", cor: "#ea580c" },
  alto: { rotulo: "Alto", cor: "#dc2626" },
  critico: { rotulo: "Crítico", cor: "#7f1d1d" },
  indeterminado: { rotulo: "Sem dados suficientes", cor: "#64748b" },
};

const dataBr = (iso: string, comHora = false) =>
  new Date(iso).toLocaleString("pt-BR", comHora
    ? { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "2-digit", year: "numeric" });

function mensagemErro(e: any): string {
  return e?.response?.data?.detail ?? e?.message ?? "Erro desconhecido";
}

/** Pré-visualização do relatório como uma folha A4 — mesma ordem e
 *  conteúdo do PDF gerado pelo servidor. Sempre branca, mesmo no tema escuro. */
function FolhaRelatorio({ relatorio }: { relatorio: Relatorio }) {
  return (
    <article className="mx-auto w-full max-w-[794px] min-h-[1123px] bg-white text-slate-900 shadow-xl ring-1 ring-black/5 flex flex-col">
      <header className="bg-[#15803d] text-white px-6 sm:px-14 py-3 flex items-center justify-between text-sm">
        <strong>EcoSmart Monitor</strong>
        <span className="text-xs opacity-90 hidden sm:inline">Monitoramento ambiental do Brasil</span>
      </header>

      <div className="px-6 sm:px-14 py-8 flex-1">
        <h2 className="text-xl sm:text-2xl font-bold leading-tight mb-2">{relatorio.titulo}</h2>
        <p className="text-sm text-slate-600"><strong>Local:</strong> {relatorio.estado_nome}</p>
        <p className="text-sm text-slate-600 mb-6">
          <strong>Período:</strong> {dataBr(relatorio.periodo_inicio)} a {dataBr(relatorio.periodo_fim)}
          {" · "}
          <strong>Gerado em:</strong> {dataBr(relatorio.gerado_em, true)}
        </p>

        {relatorio.secoes.map((s) => {
          const nivel = NIVEIS[s.nivel_risco] ?? NIVEIS.indeterminado;
          return (
            <section key={s.categoria} className="mb-6 break-inside-avoid">
              <h3 className="text-base font-bold mb-1">{s.titulo}</h3>
              <span
                className="inline-block text-[11px] font-bold uppercase tracking-wide text-white px-2 py-0.5 mb-2"
                style={{ background: nivel.cor }}
              >
                {nivel.rotulo}
              </span>
              <p className="text-sm leading-relaxed mb-1">{s.resumo}</p>
              <p className="text-xs text-slate-500 mb-2">Período analisado: {s.periodo}</p>
              <table className="w-full text-sm border border-slate-200">
                <tbody>
                  {s.destaques.map((d) => (
                    <tr key={d.rotulo} className="border-b border-slate-200 last:border-b-0">
                      <td className="w-[42%] bg-slate-50 text-xs text-slate-600 px-2 py-1.5 align-middle">{d.rotulo}</td>
                      <td className="px-2 py-1.5 font-semibold">{d.valor}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {s.limitacoes && (
                <p className="text-xs text-slate-500 mt-1.5"><em>Limitações:</em> {s.limitacoes}</p>
              )}
            </section>
          );
        })}

        <section className="mb-5">
          <h3 className="text-base font-bold mb-1">Metodologia</h3>
          <p className="text-sm leading-relaxed">{relatorio.metodologia}</p>
          <p className="text-xs text-slate-500 mt-1">{relatorio.limitacoes}</p>
        </section>
        <section className="mb-5">
          <h3 className="text-base font-bold mb-1">Fontes de dados</h3>
          <ul className="text-sm list-disc list-inside break-words">
            {relatorio.fontes.map((f) => <li key={f}>{f}</li>)}
          </ul>
        </section>
        <p className="text-xs text-amber-800"><strong>Aviso:</strong> {relatorio.aviso}</p>
      </div>

      <footer className="mx-6 sm:mx-14 border-t border-slate-200 py-3 text-[11px] text-slate-500 flex justify-between gap-2">
        <span>{relatorio.estado_nome} · gerado em {dataBr(relatorio.gerado_em, true)}</span>
        <span>EcoSmart Monitor</span>
      </footer>
    </article>
  );
}

export default function RelatoriosPage() {
  const [dias, setDias] = useState(30);
  const [estado, setEstado] = useState<string | null>(null);
  const [relatorio, setRelatorio] = useState<Relatorio | null>(null);
  // Filtros com que a folha atual foi gerada: o PDF usa exatamente eles.
  const [filtrosGerados, setFiltrosGerados] = useState<{ dias: number; estado: string | null } | null>(null);
  const [carregando, setCarregando] = useState(false);
  const [baixando, setBaixando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const filtrosMudaram = filtrosGerados !== null && (filtrosGerados.dias !== dias || filtrosGerados.estado !== estado);

  async function gerar() {
    setCarregando(true);
    setErro(null);
    try {
      setRelatorio(await gerarRelatorio(dias, estado));
      setFiltrosGerados({ dias, estado });
    } catch (e) {
      setErro(mensagemErro(e));
    } finally {
      setCarregando(false);
    }
  }

  async function baixarPdf() {
    if (!filtrosGerados) return;
    setBaixando(true);
    setErro(null);
    try {
      const { arquivo, nome } = await baixarRelatorioPdf(filtrosGerados.dias, filtrosGerados.estado);
      const url = URL.createObjectURL(arquivo);
      const link = document.createElement("a");
      link.href = url;
      link.download = nome;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (e) {
      setErro(`Não foi possível gerar o PDF: ${mensagemErro(e)}`);
    } finally {
      setBaixando(false);
    }
  }

  return (
    <div className="px-4 sm:px-8 py-6">
      <h1 className="text-2xl font-bold text-slate-800 dark:text-slate-100 mb-1 flex items-center gap-2">
        <FileText className="text-forest-600" /> Relatórios
      </h1>
      <p className="text-sm text-slate-500 dark:text-slate-400 mb-6">
        Gere um relatório consolidado por período e estado, com metodologia e fontes, e baixe em PDF.
      </p>

      <div className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700 flex flex-wrap items-end gap-3 mb-6 max-w-4xl">
        <div className="w-full sm:w-auto">
          <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Estado</label>
          <SeletorEstado valor={estado} onChange={setEstado} />
        </div>
        <div>
          <label className="text-xs text-slate-500 dark:text-slate-400 block mb-1">Período</label>
          <select
            value={dias}
            onChange={(e) => setDias(Number(e.target.value))}
            className="border border-slate-300 dark:border-slate-600 rounded-lg px-3 py-1.5 text-sm bg-white dark:bg-slate-900 text-slate-800 dark:text-slate-100"
          >
            {PERIODOS.map((p) => <option key={p} value={p}>Últimos {p} dias</option>)}
          </select>
        </div>
        <button
          onClick={gerar}
          disabled={carregando}
          className="bg-forest-600 hover:bg-forest-700 disabled:opacity-60 text-white rounded-lg px-4 py-2 text-sm flex items-center gap-2"
        >
          {carregando && <Loader2 size={16} className="animate-spin" />}
          {relatorio ? "Gerar novamente" : "Gerar relatório"}
        </button>
      </div>

      {erro && <p className="text-red-600 dark:text-red-400 text-sm mb-4">Erro: {erro}</p>}

      {relatorio && (
        // Fundo cinza em volta da folha, como num visualizador de documentos.
        <div className="rounded-xl bg-slate-200 dark:bg-slate-950 p-3 sm:p-8">
          <div className="mx-auto max-w-[794px] flex flex-wrap items-center justify-between gap-3 mb-4">
            {filtrosMudaram ? (
              <p className="text-sm text-amber-700 dark:text-amber-400 flex items-center gap-1.5">
                <AlertTriangle size={16} /> Os filtros mudaram — clique em "Gerar novamente" para atualizar a folha.
              </p>
            ) : (
              <p className="text-sm text-slate-600 dark:text-slate-400">Pré-visualização (folha A4)</p>
            )}
            <button
              onClick={baixarPdf}
              disabled={baixando || filtrosMudaram}
              title={filtrosMudaram ? "Gere novamente para baixar o PDF com os filtros atuais" : undefined}
              className="bg-forest-600 hover:bg-forest-700 disabled:opacity-50 text-white rounded-lg px-4 py-2 text-sm flex items-center gap-2 shadow"
            >
              {baixando ? <Loader2 size={16} className="animate-spin" /> : <Download size={16} />}
              Baixar PDF
            </button>
          </div>
          <FolhaRelatorio relatorio={relatorio} />
        </div>
      )}
    </div>
  );
}
