import React from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import AppLayout from "./layouts/AppLayout";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import { BusinessProfilePage, ICPBuilderPage, KnowledgeBasePage, MarketResearchPage } from "./pages/BusinessKnowledgePages";
import { LeadDetailPage, LeadDiscoveryPage, LeadManagementPage } from "./pages/LeadsPages";
import { ApprovalsPage, CampaignsPage } from "./pages/CampaignsApprovalsPages";
import { EmailSimulatorPage, LinkedInTasksPage, PhoneSimulatorPage, UnifiedInboxPage } from "./pages/ChannelsInboxPages";
import { AnalyticsPage, LearningPage, MeetingsPage, PipelinePage, SimulationPage } from "./pages/PipelineAnalyticsPages";
import { AgentsControlPage, AuditLogsPage, SettingsPage, SuppressionPage, TeamPage } from "./pages/GovernancePages";
import { GuidedWorkflowPage, IntegrationsPage, LeadResearchPage, OnboardingPage } from "./pages/Round2Pages";

function Protected({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div style={{ padding: 40, textAlign: "center" }}>Loading SalesPilot AI...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (user.onboarding_completed === false && location.pathname !== "/onboarding") {
    return <Navigate to="/onboarding" replace />;
  }
  return children;
}

export default function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <Protected>
                  <AppLayout />
                </Protected>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="onboarding" element={<OnboardingPage />} />
              <Route path="guided-workflow" element={<GuidedWorkflowPage />} />
              <Route path="research" element={<LeadResearchPage />} />
              <Route path="integrations" element={<IntegrationsPage />} />
              <Route path="business" element={<BusinessProfilePage />} />
              <Route path="knowledge" element={<KnowledgeBasePage />} />
              <Route path="market-research" element={<MarketResearchPage />} />
              <Route path="icp" element={<ICPBuilderPage />} />
              <Route path="discovery" element={<LeadDiscoveryPage />} />
              <Route path="leads" element={<LeadManagementPage />} />
              <Route path="leads/:id" element={<LeadDetailPage />} />
              <Route path="campaigns" element={<CampaignsPage />} />
              <Route path="agents" element={<AgentsControlPage />} />
              <Route path="approvals" element={<ApprovalsPage />} />
              <Route path="email" element={<EmailSimulatorPage />} />
              <Route path="linkedin" element={<LinkedInTasksPage />} />
              <Route path="phone" element={<PhoneSimulatorPage />} />
              <Route path="inbox" element={<UnifiedInboxPage />} />
              <Route path="pipeline" element={<PipelinePage />} />
              <Route path="meetings" element={<MeetingsPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
              <Route path="learning" element={<LearningPage />} />
              <Route path="simulation" element={<SimulationPage />} />
              <Route path="suppression" element={<SuppressionPage />} />
              <Route path="audit" element={<AuditLogsPage />} />
              <Route path="team" element={<TeamPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}
