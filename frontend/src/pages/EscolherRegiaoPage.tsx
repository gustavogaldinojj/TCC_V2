import { Link, useNavigate } from "react-router-dom";
import { Leaf, MapPin, ArrowLeft, Sun, Moon } from "lucide-react";
import { REGIOES, useRegiao } from "../hooks/useRegiao";
import { useDarkMode } from "../hooks/useDarkMode";

export default function EscolherRegiaoPage() {
  const { setRegiao } = useRegiao();
  const { escuro, alternar } = useDarkMode();
  const navigate = useNavigate();

  function escolher(valor: string) {
    setRegiao(valor);
    navigate("/dashboard");
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-900">
      <header className="flex items-center justify-between gap-3 px-4 sm:px-8 py-5 border-b border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800">
        <div className="flex items-center gap-2">
          <Leaf className="text-forest-600" size={26} />
          <span className="font-bold text-lg text-forest-900 dark:text-forest-500">EcoSmart Monitor</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={alternar}
            aria-label="Alternar tema"
            className="text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors"
          >
            {escuro ? <Sun size={18} /> : <Moon size={18} />}
          </button>
          <Link
            to="/"
            className="text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 text-sm flex items-center gap-1.5"
          >
            <ArrowLeft size={16} /> Voltar
          </Link>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-4 sm:px-8 py-16 text-center">
        <MapPin className="text-forest-600 mx-auto mb-3" size={36} />
        <h1 className="text-2xl font-bold text-forest-900 dark:text-forest-500 mb-2">Qual região você quer monitorar?</h1>
        <p className="text-slate-600 dark:text-slate-300 mb-8">
          Os dados de queimadas, hidrologia e desmatamento serão filtrados pela
          região escolhida. Você pode trocar essa escolha a qualquer momento
          pelo seletor no topo do Dashboard.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {REGIOES.map((r) => (
            <button
              key={r.value}
              onClick={() => escolher(r.value)}
              className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 hover:border-forest-500 hover:shadow-md transition-all text-left"
            >
              <p className="font-medium text-slate-800 dark:text-slate-100">{r.label}</p>
            </button>
          ))}
        </div>
      </main>
    </div>
  );
}
