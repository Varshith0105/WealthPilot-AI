import React, { Suspense, lazy, useState } from "react";
import { DashboardLayout, type NavKey } from "./layouts/DashboardLayout";
import { ProfileProvider } from "./context/ProfileContext";

const OverviewPage = lazy(() =>
  import("./pages/OverviewPage").then((m) => ({ default: m.OverviewPage }))
);
const ClientsPage = lazy(() =>
  import("./pages/ClientsPage").then((m) => ({ default: m.ClientsPage }))
);
const PortfoliosPage = lazy(() =>
  import("./pages/PortfoliosPage").then((m) => ({ default: m.PortfoliosPage }))
);
const AgentsPage = lazy(() =>
  import("./pages/AgentsPage").then((m) => ({ default: m.AgentsPage }))
);
const MarketPage = lazy(() =>
  import("./pages/MarketPage").then((m) => ({ default: m.MarketPage }))
);
const RiskPage = lazy(() =>
  import("./pages/RiskPage").then((m) => ({ default: m.RiskPage }))
);
const CompliancePage = lazy(() =>
  import("./pages/CompliancePage").then((m) => ({ default: m.CompliancePage }))
);
const SimulationPage = lazy(() =>
  import("./pages/SimulationPage").then((m) => ({ default: m.SimulationPage }))
);
const TransactionsPage = lazy(() =>
  import("./pages/TransactionsPage").then((m) => ({ default: m.TransactionsPage }))
);
const ReportsPage = lazy(() =>
  import("./pages/ReportsPage").then((m) => ({ default: m.ReportsPage }))
);
const ProfileSettingsPage = lazy(() =>
  import("./pages/ProfileSettingsPage").then((m) => ({ default: m.ProfileSettingsPage }))
);

const PageFallback: React.FC = () => (
  <div className="space-y-6 animate-pulse">
    <div className="h-10 w-64 bg-white rounded-2xl border border-[#E7EAE6]" />
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
      {[1, 2, 3, 4, 5].map((i) => (
        <div key={i} className="h-[132px] bg-white rounded-2xl border border-[#E7EAE6]" />
      ))}
    </div>
    <div className="h-80 bg-white rounded-2xl border border-[#E7EAE6]" />
  </div>
);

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
        <Suspense fallback={<PageFallback />}>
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
        </Suspense>
      </DashboardLayout>
    </ProfileProvider>
  );
}

export default App;
