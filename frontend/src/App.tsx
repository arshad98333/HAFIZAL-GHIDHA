import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { I18nProvider } from "./i18n/context";
import { LandingPage } from "./pages/LandingPage";
import { SimulationPage } from "./pages/SimulationPage";
import { AskPage } from "./pages/AskPage";
import { LiveOpsPage } from "./pages/LiveOpsPage";

import { WorkspacesPage } from "./pages/WorkspacesPage";
import { AuthCallbackPage } from "./auth/AuthProvider";
import { ArchitecturePage } from "./pages/ArchitecturePage";
import { RequirePermission } from "./auth/RequirePermission";

export default function App() {
  return (
    <I18nProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<LandingPage />} />
            <Route path="simulation" element={<SimulationPage />} />
            <Route path="ask" element={<RequirePermission permission="ask:compliance"><AskPage /></RequirePermission>} />
            <Route path="liveops" element={<LiveOpsPage />} />
            <Route path="workspaces" element={<WorkspacesPage />} />
            <Route path="architecture" element={<ArchitecturePage />} />
            <Route path="auth/callback" element={<AuthCallbackPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </I18nProvider>
  );
}
