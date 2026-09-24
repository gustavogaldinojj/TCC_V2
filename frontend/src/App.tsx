import { BrowserRouter, Routes, Route } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import SobrePage from "./pages/SobrePage";
import EscolherRegiaoPage from "./pages/EscolherRegiaoPage";
import DashboardPage from "./pages/DashboardPage";
import QueimadasPage from "./pages/QueimadasPage";
import HidrologiaPage from "./pages/HidrologiaPage";
import DesmatamentoPage from "./pages/DesmatamentoPage";
import SensoresPage from "./pages/SensoresPage";
import ChatPage from "./pages/ChatPage";
import RelatoriosPage from "./pages/RelatoriosPage";
import ConfiguracoesPage from "./pages/ConfiguracoesPage";
import RegiaoGuard from "./components/RegiaoGuard";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route path="/" element={<SobrePage />} />
          <Route path="/escolher-regiao" element={<EscolherRegiaoPage />} />
          <Route path="/dashboard" element={<RegiaoGuard><DashboardPage /></RegiaoGuard>} />
          <Route path="/queimadas" element={<RegiaoGuard><QueimadasPage /></RegiaoGuard>} />
          <Route path="/hidrologia" element={<RegiaoGuard><HidrologiaPage /></RegiaoGuard>} />
          <Route path="/desmatamento" element={<RegiaoGuard><DesmatamentoPage /></RegiaoGuard>} />
          <Route path="/sensor" element={<SensoresPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/relatorios" element={<RelatoriosPage />} />
          <Route path="/configuracoes" element={<ConfiguracoesPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
