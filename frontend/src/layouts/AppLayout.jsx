import React, { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity, BarChart3, Bot, Building2, Calendar, CheckSquare, Clock,
  Database, FileCheck2, Inbox, Kanban, Layers, Linkedin, LogOut,
  Mail, Phone, Play, Search, Settings, ShieldBan, Sparkles, Target, Users, Zap,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

const NAV_GROUPS = [
  {
    label: "Overview",
    items: [
      { to: "/", label: "Executive Dashboard", icon: Activity, end: true },
      { to: "/onboarding", label: "Setup Wizard", icon: CheckSquare },
      { to: "/guided-workflow", label: "Guided Journey", icon: Sparkles },
      { to: "/agents", label: "AI Agent Centre", icon: Bot },
      { to: "/simulation", label: "Simulation Control", icon: Clock },
    ],
  },
  {
    label: "Market & ICP",
    items: [
      { to: "/business", label: "Business Profile", icon: Building2 },
      { to: "/knowledge", label: "Knowledge Base", icon: Database },
      { to: "/market-research", label: "Market Research", icon: Sparkles },
      { to: "/icp", label: "ICP Builder", icon: Target },
    ],
  },
  {
    label: "Leads & Campaigns",
    items: [
      { to: "/discovery", label: "Lead Discovery", icon: Search },
      { to: "/research", label: "Web Research", icon: Sparkles },
      { to: "/leads", label: "Lead Management", icon: Users },
      { to: "/campaigns", label: "Campaigns", icon: Layers },
      { to: "/approvals", label: "Approval Queue", icon: CheckSquare },
    ],
  },
  {
    label: "Channels & Inbox",
    items: [
      { to: "/email", label: "Email Simulator", icon: Mail },
      { to: "/linkedin", label: "LinkedIn Tasks", icon: Linkedin },
      { to: "/phone", label: "Phone Simulator", icon: Phone },
      { to: "/inbox", label: "Unified Inbox", icon: Inbox },
    ],
  },
  {
    label: "Pipeline & Growth",
    items: [
      { to: "/pipeline", label: "Sales Pipeline", icon: Kanban },
      { to: "/meetings", label: "Meeting Calendar", icon: Calendar },
      { to: "/analytics", label: "Campaign Analytics", icon: BarChart3 },
      { to: "/learning", label: "AI Learning Centre", icon: Zap },
    ],
  },
  {
    label: "Governance",
    items: [
      { to: "/integrations", label: "Integrations (Rule 9)", icon: Zap },
      { to: "/suppression", label: "Do Not Contact", icon: ShieldBan },
      { to: "/audit", label: "Audit Logs", icon: FileCheck2 },
      { to: "/team", label: "Team", icon: Users },
      { to: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [clock, setClock] = useState(null);

  const loadClock = () => {
    api.get("/simulation/").then((r) => setClock(r.data.clock)).catch(() => {});
  };

  useEffect(() => {
    loadClock();
    const handler = () => loadClock();
    window.addEventListener("sp:clock-updated", handler);
    return () => window.removeEventListener("sp:clock-updated", handler);
  }, []);

  const handleAdvance = async () => {
    await api.post("/simulation/advance/", { days: 1 });
    loadClock();
    window.dispatchEvent(new Event("sp:clock-updated"));
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-brand">
          <div className="brand-mark">S</div>
          <div>
            <div className="brand-title">SalesPilot AI</div>
            <div className="brand-sub">HireFlow AI Workspace</div>
          </div>
        </div>
        <div style={{ flex: 1, paddingBottom: 16 }}>
          {NAV_GROUPS.map((group) => (
            <div className="nav-group" key={group.label}>
              <div className="nav-group-label">{group.label}</div>
              {group.items.map(({ to, label, icon: Icon, end }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
                >
                  <Icon size={15} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <span className="sim-pill">
              <Clock size={13} />
              {clock ? `Day ${clock.day_number} · ${clock.current_date}` : "Simulated Clock"}
            </span>
            <button className="btn btn-secondary btn-sm" onClick={handleAdvance} title="Advance simulated clock by 1 day">
              <Play size={12} /> +1 Day
            </button>
          </div>
          <div className="topbar-right">
            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: 13, fontWeight: 600 }}>{user?.full_name || "Alex Rivera"}</div>
              <div style={{ fontSize: 11, color: "#64748b", textTransform: "capitalize" }}>{user?.role || "owner"}</div>
            </div>
            <button
              className="btn btn-secondary btn-sm"
              onClick={() => {
                logout();
                navigate("/login");
              }}
            >
              <LogOut size={13} /> Logout
            </button>
          </div>
        </header>
        <main className="content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
