import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Loader2 } from "lucide-react";
import MainLayout from "./layouts/MainLayout";
import SobrePage from "./pages/SobrePage";
import RegiaoGuard from "./components/RegiaoGuard";
import AdminGuard from "./components/AdminGuard";
import { AuthProvider } from "./hooks/useAuth";

const EscolherRegiaoPage = lazy(() => import("./pages/EscolherRegiaoPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const QueimadasPage = lazy(() => import("./pages/QueimadasPage"));
const HidrologiaPage = lazy(() => import("./pages/HidrologiaPage"));
const DesmatamentoPage = lazy(() => import("./pages/DesmatamentoPage"));
const SensoresPage = lazy(() => import("./pages/SensoresPage"));
const ChatPage = lazy(() => import("./pages/ChatPage"));
const RelatoriosPage = lazy(() => import("./pages/RelatoriosPage"));
const ConfiguracoesPage = lazy(() => import("./pages/ConfiguracoesPage"));
const LoginPage = lazy(() => import("./pages/LoginPage"));
const RegistrarPage = lazy(() => import("./pages/RegistrarPage"));
const GerenciarUsuariosPage = lazy(() => import("./pages/GerenciarUsuariosPage"));

function CarregandoPagina() {
  return (
    <div className="flex items-center justify-center h-64 text-slate-400 dark:text-slate-500">
      <Loader2 className="animate-spin" size={28} />
    </div>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Suspense fallback={<CarregandoPagina />}>
          <Routes>
            <Route path="/" element={<SobrePage />} />
            <Route path="/escolher-regiao" element={<EscolherRegiaoPage />} />
            <Route path="/entrar" element={<LoginPage />} />
            <Route path="/registrar" element={<RegistrarPage />} />
            <Route element={<MainLayout />}>
              <Route path="/dashboard" element={<RegiaoGuard><DashboardPage /></RegiaoGuard>} />
              <Route path="/queimadas" element={<RegiaoGuard><QueimadasPage /></RegiaoGuard>} />
              <Route path="/hidrologia" element={<RegiaoGuard><HidrologiaPage /></RegiaoGuard>} />
              <Route path="/desmatamento" element={<RegiaoGuard><DesmatamentoPage /></RegiaoGuard>} />
              <Route path="/sensor" element={<SensoresPage />} />
              <Route path="/chat" element={<ChatPage />} />
              <Route path="/relatorios" element={<RelatoriosPage />} />
              <Route path="/configuracoes" element={<ConfiguracoesPage />} />
              <Route path="/usuarios" element={<AdminGuard><GerenciarUsuariosPage /></AdminGuard>} />
            </Route>
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
