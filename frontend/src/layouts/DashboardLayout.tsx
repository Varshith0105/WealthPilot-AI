import React, { useState } from "react";
import {
  LayoutDashboard,
  Users,
  Briefcase,
  Bot,
  TrendingUp,
  ShieldAlert,
  ShieldCheck,
  FlaskConical,
  ArrowLeftRight,
  FileText,
  Search,
  Bell,
  Activity,
  Calendar,
  Menu,
  X,
  UserCog,
  ChevronDown,
} from "lucide-react";
import { useProfile } from "../context/ProfileContext";

export type NavKey =
  | "overview"
  | "clients"
  | "portfolios"
  | "agents"
  | "market"
  | "risk"
  | "compliance"
  | "simulation"
  | "transactions"
  | "reports"
  | "profile";

interface DashboardLayoutProps {
  activePage: NavKey;
  onNavigate: (page: NavKey) => void;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  rejectedCount?: number;
  children: React.ReactNode;
}

const NAV_GROUPS: Array<{
  label: string;
  items: Array<{ key: NavKey; label: string; icon: React.ReactNode }>;
}> = [
  {
    label: "Portfolio",
    items: [
      { key: "overview", label: "Overview", icon: <LayoutDashboard size={17} /> },
      { key: "clients", label: "Clients", icon: <Users size={17} /> },
      { key: "portfolios", label: "Portfolios", icon: <Briefcase size={17} /> },
    ],
  },
  {
    label: "Intelligence & Risk",
    items: [
      { key: "agents", label: "AI Agents", icon: <Bot size={17} /> },
      { key: "market", label: "Market Intelligence", icon: <TrendingUp size={17} /> },
      { key: "risk", label: "Risk Management", icon: <ShieldAlert size={17} /> },
      { key: "compliance", label: "Compliance Center", icon: <ShieldCheck size={17} /> },
    ],
  },
  {
    label: "Operations",
    items: [
      { key: "simulation", label: "Simulation Lab", icon: <FlaskConical size={17} /> },
      { key: "transactions", label: "Transactions", icon: <ArrowLeftRight size={17} /> },
      { key: "reports", label: "Reports", icon: <FileText size={17} /> },
      { key: "profile", label: "Profile Settings", icon: <UserCog size={17} /> },
    ],
  },
];

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  activePage,
  onNavigate,
  searchQuery,
  onSearchChange,
  rejectedCount = 0,
  children,
}) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const { profile } = useProfile();

  const handleNav = (key: NavKey) => {
    onNavigate(key);
    setMobileOpen(false);
    setMenuOpen(false);
  };

  return (
    <div className="min-h-screen flex bg-[#F5F6F4] text-[#030403] overflow-x-hidden">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-30 bg-black/30 lg:hidden"
        />
      )}

      {/* Left Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-[248px] shrink-0 bg-white border-r border-[#E7EAE6] flex flex-col justify-between transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div>
          <div className="px-5 py-4 border-b border-[#E7EAE6] flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="h-9 w-9 rounded-xl bg-[#030403] flex items-center justify-center shadow-sm">
                <span className="h-3 w-3 rounded-full bg-[#5BD62A]" />
              </div>
              <div>
                <h1 className="text-[15px] font-bold tracking-tight text-[#030403]">
                  WealthPilot AI
                </h1>
                <p className="text-[11px] text-[#575B53]">Autonomous Wealth</p>
              </div>
            </div>
            <button
              onClick={() => setMobileOpen(false)}
              className="lg:hidden p-1.5 rounded-lg hover:bg-[#F5F6F4]"
              aria-label="Close navigation"
            >
              <X size={18} />
            </button>
          </div>

          <nav className="p-3 space-y-5">
            {NAV_GROUPS.map((group) => (
              <div key={group.label}>
                <p className="px-3 mb-1.5 text-[10px] font-bold uppercase tracking-widest text-[#AFC0C2]">
                  {group.label}
                </p>
                <div className="space-y-0.5">
                  {group.items.map((item) => {
                    const active = activePage === item.key;
                    return (
                      <button
                        key={item.key}
                        onClick={() => handleNav(item.key)}
                        className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-[13px] font-medium transition-all ${
                          active
                            ? "bg-[#030403] text-white shadow-sm"
                            : "text-[#575B53] hover:bg-[#F5F6F4] hover:text-[#030403]"
                        }`}
                      >
                        <span className={active ? "text-[#5BD62A]" : "text-[#575B53]"}>
                          {item.icon}
                        </span>
                        <span className="truncate">{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </nav>
        </div>

        <div className="p-3 space-y-2.5">
          <button
            onClick={() => handleNav("profile")}
            className={`w-full flex items-center gap-2.5 p-2.5 rounded-2xl border transition text-left ${
              activePage === "profile"
                ? "bg-[#030403] text-white border-[#030403]"
                : "bg-[#F5F6F4] border-[#E7EAE6] hover:bg-[#ECEEEB]"
            }`}
          >
            <div
              className={`h-8 w-8 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
                activePage === "profile"
                  ? "bg-[#5BD62A] text-[#030403]"
                  : "bg-[#030403] text-white"
              }`}
            >
              {profile.initials}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold truncate">{profile.display_name}</p>
              <p
                className={`text-[10px] truncate ${
                  activePage === "profile" ? "text-[#AFC0C2]" : "text-[#575B53]"
                }`}
              >
                {profile.role_title}
              </p>
            </div>
          </button>

          <div className="p-3.5 rounded-2xl bg-[#F5F6F4] border border-[#E7EAE6]">
            <div className="flex items-center gap-2 text-xs font-semibold text-[#030403]">
              <span className="h-2 w-2 rounded-full bg-[#5BD62A]" />
              <span>Compliance Gate Active</span>
            </div>
            <p className="mt-1 text-[11px] text-[#575B53] leading-relaxed">
              Deterministic validation &amp; synthetic market mode.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation */}
        <header className="h-16 bg-white border-b border-[#E7EAE6] px-4 sm:px-8 flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3 flex-1 max-w-md">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-xl border border-[#E7EAE6] hover:bg-[#F5F6F4]"
              aria-label="Open navigation"
            >
              <Menu size={18} />
            </button>
            <div className="relative flex-1">
              <Search
                size={15}
                className="absolute left-3.5 top-1/2 -translate-y-1/2 text-[#575B53]"
              />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder="Search clients, IDs, or mandates..."
                className="w-full pl-9 pr-8 py-2 text-sm bg-[#F5F6F4] border border-[#E7EAE6] rounded-xl focus:outline-none focus:border-[#030403] transition"
              />
              {searchQuery && (
                <button
                  onClick={() => onSearchChange("")}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-[#575B53] hover:text-[#030403]"
                  aria-label="Clear search"
                >
                  <X size={14} />
                </button>
              )}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden xl:inline-flex items-center gap-1.5 rounded-full bg-[#F5F6F4] border border-[#E7EAE6] px-3 py-1.5 text-xs font-medium text-[#575B53]">
              <Calendar size={13} />
              24M Horizon
            </span>
            <button
              onClick={() => handleNav("simulation")}
              className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-[#5BD62A]/15 border border-[#5BD62A]/30 px-3 py-1.5 text-xs font-semibold text-[#1E6B07] hover:bg-[#5BD62A]/25 transition"
            >
              <Activity size={13} />
              50 Accounts Active
            </button>
            <button
              onClick={() => handleNav("compliance")}
              title="Compliance Alerts & Gate"
              className="relative p-2 rounded-xl border border-[#E7EAE6] hover:bg-[#F5F6F4] text-[#575B53] transition"
            >
              <Bell size={17} />
              {rejectedCount > 0 && (
                <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-[#5BD62A]" />
              )}
            </button>
            <div className="relative pl-3 border-l border-[#E7EAE6]">
              <button
                type="button"
                onClick={() => setMenuOpen((o) => !o)}
                aria-label="User account menu"
                className="flex items-center gap-2.5 rounded-xl px-2 py-1 hover:bg-[#F5F6F4] transition"
              >
                <div className="h-8 w-8 rounded-full bg-[#030403] text-white flex items-center justify-center text-xs font-bold">
                  {profile.initials}
                </div>
                <div className="hidden md:block text-left">
                  <p className="text-xs font-semibold text-[#030403]">{profile.display_name}</p>
                  <p className="text-[11px] text-[#575B53]">{profile.role_title}</p>
                </div>
                <ChevronDown size={14} className="text-[#575B53] hidden md:block" />
              </button>

              {menuOpen && (
                <div className="absolute right-0 mt-2 w-52 bg-white rounded-2xl border border-[#E7EAE6] shadow-lg py-2 z-30">
                  <div className="px-3.5 py-2 border-b border-[#E7EAE6]">
                    <p className="text-xs font-bold text-[#030403] truncate">
                      {profile.display_name}
                    </p>
                    <p className="text-[11px] text-[#575B53] truncate">{profile.role_title}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleNav("profile")}
                    className="w-full flex items-center gap-2 px-3.5 py-2 text-xs font-medium text-[#030403] hover:bg-[#F5F6F4] transition text-left"
                  >
                    <UserCog size={14} className="text-[#5BD62A]" />
                    Profile Settings
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
};
