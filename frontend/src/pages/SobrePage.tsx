import { Link } from "react-router-dom";
import { Flame, Droplets, TreeDeciduous, ShieldAlert } from "lucide-react";

export default function SobrePage() {
  return (
    <div className="max-w-4xl mx-auto px-8 py-12">
      <h1 className="text-3xl font-bold text-forest-900 mb-2">EcoSmart Monitor</h1>
      <p className="text-slate-600 mb-8">
        Plataforma de monitoramento ambiental com foco exclusivo no território
        brasileiro, desenvolvida como Trabalho de Conclusão de Curso em
        Ciência da Computação.
      </p>

      <section className="mb-8">
        <h2 className="text-xl font-semibold mb-2">O que o sistema monitora</h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="bg-white rounded-xl p-4 shadow-sm border border-slate-100">
            <Flame className="text-orange-500 mb-2" />
            <h3 className="font-medium">Queimadas</h3>
            <p className="text-sm text-slate-500">Focos de calor via satélite (NASA FIRMS).</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-slate-100">
            <Droplets className="text-sky-600 mb-2" />
            <h3 className="font-medium">Hidrologia</h3>
            <p className="text-sm text-slate-500">Vazão fluvial e tendências (Open-Meteo Flood API).</p>
          </div>
          <div className="bg-white rounded-xl p-4 shadow-sm border border-slate-100">
            <TreeDeciduous className="text-forest-600 mb-2" />
            <h3 className="font-medium">Desmatamento</h3>
            <p className="text-sm text-slate-500">Alertas de perda de cobertura florestal (Global Forest Watch).</p>
          </div>
        </div>
      </section>

      <section className="mb-8">
        <h2 className="text-xl font-semibold mb-2">Como funciona</h2>
        <p className="text-slate-600 text-sm leading-relaxed">
          O backend coleta periodicamente dados das três fontes acima, valida
          se as ocorrências estão dentro do território brasileiro e as
          armazena em um banco PostgreSQL. Bots especializados analisam esses
          dados usando regras de risco documentadas e versionadas. Um agente
          de IA (Gemini) responde perguntas em linguagem natural, sempre
          consultando os dados reais armazenados — nunca inventando números.
        </p>
      </section>

      <section className="mb-8 bg-amber-50 border border-amber-200 rounded-xl p-4">
        <div className="flex items-start gap-2">
          <ShieldAlert className="text-amber-600 flex-shrink-0 mt-0.5" size={20} />
          <div>
            <h3 className="font-medium text-amber-800">Limitações importantes</h3>
            <ul className="text-sm text-amber-700 list-disc list-inside mt-1 space-y-1">
              <li>Um foco de calor não confirma um incêndio de grandes proporções.</li>
              <li>Vazão estimada por modelo não equivale ao nível real de água em ruas.</li>
              <li>Um alerta de perda de cobertura florestal não é desmatamento ilegal confirmado.</li>
              <li>Este sistema NÃO substitui alertas oficiais de emergência (Defesa Civil, INPE, ANA).</li>
            </ul>
          </div>
        </div>
      </section>

      <Link
        to="/dashboard"
        className="inline-block bg-forest-600 hover:bg-forest-700 text-white font-medium px-5 py-2.5 rounded-lg transition-colors"
      >
        Acessar Dashboard
      </Link>
    </div>
  );
}
