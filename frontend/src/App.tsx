import { lazy } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { I18nProvider } from "./i18n/context";
import { LandingPage } from "./pages/LandingPage";
import { AuthCallbackPage } from "./auth/AuthProvider";
import { RequirePermission } from "./auth/RequirePermission";

const CasesPage = lazy(() => import("./pages/CasesPage").then(({ CasesPage }) => ({ default: CasesPage })));
const SimulationPage = lazy(() => import("./pages/SimulationPage").then(({ SimulationPage }) => ({ default: SimulationPage })));
const AskPage = lazy(() => import("./pages/AskPage").then(({ AskPage }) => ({ default: AskPage })));
const LiveOpsPage = lazy(() => import("./pages/LiveOpsPage").then(({ LiveOpsPage }) => ({ default: LiveOpsPage })));
const WorkspacesPage = lazy(() => import("./pages/WorkspacesPage").then(({ WorkspacesPage }) => ({ default: WorkspacesPage })));
const ArchitecturePage = lazy(() => import("./pages/ArchitecturePage").then(({ ArchitecturePage }) => ({ default: ArchitecturePage })));

export default function App() {
  return (
    <I18nProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<LandingPage />} />
            <Route path="cases" element={<CasesPage />} />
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
