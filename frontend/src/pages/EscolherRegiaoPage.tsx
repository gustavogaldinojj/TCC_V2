import { Link, useNavigate } from "react-router-dom";
import { Leaf, MapPin, ArrowLeft } from "lucide-react";
import { REGIOES, useRegiao } from "../hooks/useRegiao";

export default function EscolherRegiaoPage() {
  const { setRegiao } = useRegiao();
  const navigate = useNavigate();

  function escolher(valor: string) {
    setRegiao(valor);
    navigate("/dashboard");
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="flex items-center justify-between px-8 py-5 border-b border-slate-200 bg-white">
        <div className="flex items-center gap-2">
          <Leaf className="text-forest-600" size={26} />
          <span className="font-bold text-lg text-forest-900">EcoSmart Monitor</span>
        </div>
        <Link
          to="/"
          className="text-slate-500 hover:text-slate-700 text-sm flex items-center gap-1.5"
        >
          <ArrowLeft size={16} /> Voltar
        </Link>
      </header>

      <main className="max-w-3xl mx-auto px-8 py-16 text-center">
        <MapPin className="text-forest-600 mx-auto mb-3" size={36} />
        <h1 className="text-2xl font-bold text-forest-900 mb-2">Qual região você quer monitorar?</h1>
        <p className="text-slate-600 mb-8">
          Os dados de queimadas, hidrologia e desmatamento serão filtrados pela
          região escolhida. Você pode trocar essa escolha a qualquer momento
          pelo seletor no topo do Dashboard.
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {REGIOES.map((r) => (
            <button
              key={r.value}
              onClick={() => escolher(r.value)}
              className="bg-white rounded-xl p-5 shadow-sm border border-slate-100 hover:border-forest-500 hover:shadow-md transition-all text-left"
            >
              <p className="font-medium text-slate-800">{r.label}</p>
            </button>
          ))}
        </div>
      </main>
    </div>
  );
}
