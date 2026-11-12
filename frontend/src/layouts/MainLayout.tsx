import { useState } from "react";
import { NavLink, Link, Outlet } from "react-router-dom";
import {
  Leaf, LayoutDashboard, Flame, Droplets, TreeDeciduous, Gauge,
  MessageCircle, FileText, Settings, Menu, X, Sun, Moon, Users, LogIn, LogOut,
} from "lucide-react";
import { useDarkMode } from "../hooks/useDarkMode";
import { useAuth } from "../hooks/useAuth";

const NAV_ITEMS = [
  { to: "/", label: "Sobre", icon: Leaf, end: true },
  { to: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { to: "/queimadas", label: "Queimadas", icon: Flame },
  { to: "/hidrologia", label: "Hidrológico", icon: Droplets },
  { to: "/desmatamento", label: "Desmatamento", icon: TreeDeciduous },
  { to: "/sensor", label: "Meus sensores", icon: Gauge },
  { to: "/chat", label: "EcoSmart AI", icon: MessageCircle },
  { to: "/relatorios", label: "Relatórios", icon: FileText },
  { to: "/configuracoes", label: "Configurações", icon: Settings },
];

export default function MainLayout() {
  const [menuAberto, setMenuAberto] = useState(false);
  const { escuro, alternar } = useDarkMode();
  const { usuario, logout } = useAuth();

  const navItems = usuario?.is_admin
    ? [...NAV_ITEMS, { to: "/usuarios", label: "Gerenciar usuários", icon: Users }]
    : NAV_ITEMS;

  return (
    <div className="flex h-screen">
      {menuAberto && (
        <div
          className="fixed inset-0 bg-black/50 z-30 md:hidden"
          onClick={() => setMenuAberto(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 flex-shrink-0 bg-forest-900 text-white flex flex-col transition-transform duration-200 md:static md:translate-x-0 ${
          menuAberto ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between gap-2 px-5 py-5 border-b border-white/10">
          <div className="flex items-center gap-2">
            <Leaf className="text-forest-500" size={28} />
            <div>
              <h1 className="font-bold text-lg leading-tight">EcoSmart</h1>
              <p className="text-xs text-white/60 leading-tight">Monitor Ambiental</p>
            </div>
          </div>
          <button
            onClick={() => setMenuAberto(false)}
            className="md:hidden text-white/70 hover:text-white"
            aria-label="Fechar menu"
          >
            <X size={22} />
          </button>
        </div>
        <nav className="flex-1 py-4 px-2 space-y-1">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              onClick={() => setMenuAberto(false)}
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
        <button
          onClick={alternar}
          className="mx-2 mb-2 flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-white/70 hover:bg-white/10 hover:text-white transition-colors"
        >
          {escuro ? <Sun size={18} /> : <Moon size={18} />}
          {escuro ? "Modo claro" : "Modo escuro"}
        </button>

        {usuario ? (
          <button
            onClick={logout}
            className="mx-2 mb-2 flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-white/70 hover:bg-white/10 hover:text-white transition-colors"
          >
            <LogOut size={18} />
            Sair ({usuario.nome})
          </button>
        ) : (
          <Link
            to="/entrar"
            onClick={() => setMenuAberto(false)}
            className="mx-2 mb-2 flex items-center gap-2 px-3 py-2 rounded-lg text-sm text-white/70 hover:bg-white/10 hover:text-white transition-colors"
          >
            <LogIn size={18} />
            Entrar
          </Link>
        )}

        <div className="p-4 text-xs text-white/40 border-t border-white/10">
          Dados oficiais: NASA FIRMS, Open-Meteo, Global Forest Watch.
          <br />
          Não substitui alertas oficiais de emergência.
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <div className="md:hidden flex items-center gap-2 px-4 py-3 bg-forest-900 text-white">
          <button onClick={() => setMenuAberto(true)} aria-label="Abrir menu">
            <Menu size={22} />
          </button>
          <Leaf className="text-forest-500" size={20} />
          <span className="font-bold">EcoSmart</span>
        </div>
        <main className="flex-1 overflow-y-auto bg-slate-50 dark:bg-slate-900">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
