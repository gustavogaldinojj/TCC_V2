import { Link } from "react-router-dom";
import {
  Leaf, Flame, Droplets, TreeDeciduous, Gauge, ShieldAlert, ArrowRight,
  Server, Database, LayoutDashboard, Sparkles, Container, Sun, Moon,
} from "lucide-react";
import { useDarkMode } from "../hooks/useDarkMode";

const FONTES = [
  {
    icon: Flame, color: "text-orange-500", titulo: "Queimadas",
    texto: "Focos de calor detectados por satélite, via NASA FIRMS (API pública).",
  },
  {
    icon: Droplets, color: "text-sky-600", titulo: "Hidrologia",
    texto: "Vazão fluvial e tendências em pontos de referência, via Open-Meteo Flood API.",
  },
  {
    icon: TreeDeciduous, color: "text-forest-600", titulo: "Desmatamento",
    texto: "Alertas de perda de cobertura florestal, via Global Forest Watch Data API.",
  },
  {
    icon: Gauge, color: "text-cyan-600", titulo: "Sensor de nível de água",
    texto: "Leituras de um sensor ultrassônico (ESP32) próprio, enviadas via HTTP.",
  },
];

const TECNOLOGIAS = [
  {
    icon: Server, titulo: "Backend",
    itens: ["FastAPI", "SQLAlchemy", "PostgreSQL + PostGIS", "Alembic", "APScheduler"],
  },
  {
    icon: LayoutDashboard, titulo: "Frontend",
    itens: ["React", "TypeScript", "Vite", "Tailwind CSS", "Leaflet", "Recharts"],
  },
  {
    icon: Sparkles, titulo: "Inteligência Artificial",
    itens: ["Google Gemini — chat contextual sobre os dados coletados"],
  },
  {
    icon: Container, titulo: "Infraestrutura",
    itens: ["Docker", "Docker Compose"],
  },
];

export default function SobrePage() {
  const { escuro, alternar } = useDarkMode();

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
            to="/escolher-regiao"
            className="bg-forest-600 hover:bg-forest-700 text-white font-medium text-sm px-4 py-2 rounded-lg transition-colors flex items-center gap-1.5"
          >
            Acessar o Sistema <ArrowRight size={16} />
          </Link>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-4 sm:px-8 py-16">
        <section className="text-center mb-16">
          <h1 className="text-4xl font-bold text-forest-900 dark:text-forest-500 mb-4">
            Monitoramento ambiental do Brasil, em um só lugar
          </h1>
          <p className="text-slate-600 dark:text-slate-300 text-lg max-w-2xl mx-auto mb-8">
            Trabalho de Conclusão de Curso em Ciência da Computação. Reúne
            queimadas, hidrologia, desmatamento e um sensor físico próprio de
            nível de água, com dados sempre reais — nunca simulados — e
            filtráveis por região do país.
          </p>
          <Link
            to="/escolher-regiao"
            className="inline-flex items-center gap-2 bg-forest-600 hover:bg-forest-700 text-white font-medium px-6 py-3 rounded-lg transition-colors"
          >
            Escolher região e ver os dados <ArrowRight size={18} />
          </Link>
        </section>

        <section className="mb-16">
          <h2 className="text-xl font-semibold text-slate-800 dark:text-slate-100 mb-4">O que o sistema monitora</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {FONTES.map((f) => (
              <div key={f.titulo} className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700">
                <f.icon className={`${f.color} mb-2`} />
                <h3 className="font-medium text-slate-800 dark:text-slate-100">{f.titulo}</h3>
                <p className="text-sm text-slate-500 dark:text-slate-400">{f.texto}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mb-16">
          <h2 className="text-xl font-semibold text-slate-800 dark:text-slate-100 mb-4">Tecnologias utilizadas</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {TECNOLOGIAS.map((t) => (
              <div key={t.titulo} className="bg-white dark:bg-slate-800 rounded-xl p-4 shadow-sm border border-slate-100 dark:border-slate-700">
                <div className="flex items-center gap-2 mb-2">
                  <t.icon className="text-forest-600" size={18} />
                  <h3 className="font-medium text-slate-800 dark:text-slate-100">{t.titulo}</h3>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {t.itens.map((item) => (
                    <span key={item} className="text-xs bg-slate-100 dark:bg-slate-700 text-slate-600 dark:text-slate-300 rounded-full px-2.5 py-1">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="mb-16">
          <h2 className="text-xl font-semibold text-slate-800 dark:text-slate-100 mb-4">Como funciona</h2>
          <div className="bg-white dark:bg-slate-800 rounded-xl p-5 shadow-sm border border-slate-100 dark:border-slate-700 flex items-start gap-3">
            <Database className="text-forest-600 flex-shrink-0 mt-0.5" size={20} />
            <p className="text-slate-600 dark:text-slate-300 text-sm leading-relaxed">
              O backend coleta periodicamente dados das fontes acima, valida
              se as ocorrências estão dentro do território brasileiro e as
              armazena em um banco PostgreSQL. Bots especializados analisam
              esses dados usando regras de risco documentadas e versionadas.
              Um agente de IA (Gemini) responde perguntas em linguagem
              natural, sempre consultando os dados reais armazenados — nunca
              inventando números. Ao acessar o sistema, você escolhe uma
              região do Brasil (ou o país todo) e todas as telas — dashboard,
              mapa e análises — passam a refletir só aquela região.
            </p>
          </div>
        </section>

        <section className="mb-16 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-xl p-4">
          <div className="flex items-start gap-2">
            <ShieldAlert className="text-amber-600 dark:text-amber-400 flex-shrink-0 mt-0.5" size={20} />
            <div>
              <h3 className="font-medium text-amber-800 dark:text-amber-300">Limitações importantes</h3>
              <ul className="text-sm text-amber-700 dark:text-amber-400 list-disc list-inside mt-1 space-y-1">
                <li>Um foco de calor não confirma um incêndio de grandes proporções.</li>
                <li>Vazão estimada por modelo não equivale ao nível real de água em ruas.</li>
                <li>Um alerta de perda de cobertura florestal não é desmatamento ilegal confirmado.</li>
                <li>Este sistema NÃO substitui alertas oficiais de emergência (Defesa Civil, INPE, ANA).</li>
              </ul>
            </div>
          </div>
        </section>

        <div className="text-center">
          <Link
            to="/escolher-regiao"
            className="inline-flex items-center gap-2 bg-forest-600 hover:bg-forest-700 text-white font-medium px-6 py-3 rounded-lg transition-colors"
          >
            Acessar o Sistema <ArrowRight size={18} />
          </Link>
        </div>
      </main>
    </div>
  );
}
