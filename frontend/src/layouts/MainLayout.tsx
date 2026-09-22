import { NavLink, Outlet } from "react-router-dom";
import {
  Leaf, LayoutDashboard, Flame, Droplets, TreeDeciduous, Gauge,
  MessageCircle, FileText, Settings,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Sobre", icon: Leaf, end: true },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/queimadas", label: "Queimadas", icon: Flame },
  { to: "/hidrologia", label: "Hidrológico", icon: Droplets },
  { to: "/desmatamento", label: "Desmatamento", icon: TreeDeciduous },
  { to: "/sensor", label: "Sensor", icon: Gauge },
  { to: "/chat", label: "EcoSmart AI", icon: MessageCircle },
  { to: "/relatorios", label: "Relatórios", icon: FileText },
  { to: "/configuracoes", label: "Configurações", icon: Settings },
];

export default function MainLayout() {
  return (
    <div className="flex h-screen">
      <aside className="w-64 flex-shrink-0 bg-forest-900 text-white flex flex-col">
        <div className="flex items-center gap-2 px-5 py-5 border-b border-white/10">
          <Leaf className="text-forest-500" size={28} />
          <div>
            <h1 className="font-bold text-lg leading-tight">EcoSmart</h1>
            <p className="text-xs text-white/60 leading-tight">Monitor Ambiental</p>
          </div>
        </div>
        <nav className="flex-1 py-4 px-2 space-y-1">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? "bg-forest-600 text-white"
                    : "text-white/70 hover:bg-white/10 hover:text-white"
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-4 text-xs text-white/40 border-t border-white/10">
          Dados oficiais: NASA FIRMS, Open-Meteo, Global Forest Watch.
          <br />
          Não substitui alertas oficiais de emergência.
        </div>
      </aside>
      <main className="flex-1 overflow-y-auto bg-slate-50">
        <Outlet />
      </main>
    </div>
  );
}
