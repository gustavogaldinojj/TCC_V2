import { BrowserRouter, Routes, Route } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import SobrePage from "./pages/SobrePage";
import DashboardPage from "./pages/DashboardPage";
import QueimadasPage from "./pages/QueimadasPage";
import HidrologiaPage from "./pages/HidrologiaPage";
import DesmatamentoPage from "./pages/DesmatamentoPage";
import SensoresPage from "./pages/SensoresPage";
import ChatPage from "./pages/ChatPage";
import RelatoriosPage from "./pages/RelatoriosPage";
import ConfiguracoesPage from "./pages/ConfiguracoesPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route path="/" element={<SobrePage />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/queimadas" element={<QueimadasPage />} />
          <Route path="/hidrologia" element={<HidrologiaPage />} />
          <Route path="/desmatamento" element={<DesmatamentoPage />} />
          <Route path="/sensor" element={<SensoresPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/relatorios" element={<RelatoriosPage />} />
          <Route path="/configuracoes" element={<ConfiguracoesPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
