import React, { useState } from "react";
import { DashboardLayout, type NavKey } from "./layouts/DashboardLayout";
import { OverviewPage } from "./pages/OverviewPage";
import { ClientsPage } from "./pages/ClientsPage";
import { PortfoliosPage } from "./pages/PortfoliosPage";
import { AgentsPage } from "./pages/AgentsPage";
import { MarketPage } from "./pages/MarketPage";
import { RiskPage } from "./pages/RiskPage";
import { CompliancePage } from "./pages/CompliancePage";
import { SimulationPage } from "./pages/SimulationPage";
import { TransactionsPage } from "./pages/TransactionsPage";
import { ReportsPage } from "./pages/ReportsPage";
import { ProfileSettingsPage } from "./pages/ProfileSettingsPage";
import { ProfileProvider } from "./context/ProfileContext";

export function App() {
  const [activePage, setActivePage] = useState<NavKey>("overview");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedClientId, setSelectedClientId] = useState<string | null>(null);
  const [rejectedCount, setRejectedCount] = useState(0);

  const handleSelectClient = (clientId: string) => {
    setSelectedClientId(clientId);
    setActivePage("clients");
  };

  return (
    <ProfileProvider>
      <DashboardLayout
        activePage={activePage}
        onNavigate={setActivePage}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        rejectedCount={rejectedCount}
      >
        {activePage === "overview" && (
          <OverviewPage
            searchQuery={searchQuery}
            onNavigate={setActivePage}
            onSelectClient={handleSelectClient}
            onClearSearch={() => setSearchQuery("")}
            onStatsLoaded={setRejectedCount}
          />
        )}
        {activePage === "clients" && (
          <ClientsPage searchQuery={searchQuery} initialClientId={selectedClientId} />
        )}
        {activePage === "portfolios" && <PortfoliosPage />}
        {activePage === "agents" && <AgentsPage />}
        {activePage === "market" && <MarketPage />}
        {activePage === "risk" && <RiskPage />}
        {activePage === "compliance" && <CompliancePage />}
        {activePage === "simulation" && <SimulationPage />}
        {activePage === "transactions" && <TransactionsPage />}
        {activePage === "reports" && <ReportsPage />}
        {activePage === "profile" && <ProfileSettingsPage />}
      </DashboardLayout>
    </ProfileProvider>
  );
}

export default App;
