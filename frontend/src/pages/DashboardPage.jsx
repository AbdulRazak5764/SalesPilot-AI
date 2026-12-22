import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import {
  Calendar, CheckSquare, Mail, ShieldAlert, TrendingUp, Users,
} from "lucide-react";
import api from "../services/api";
import { FictionalBanner, MetricCard, StatusBadge } from "../components/UI";

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [audit, setAudit] = useState([]);

  const load = () => {
    api.get("/analytics/").then((r) => setData(r.data)).catch(() => {});
    api.get("/audit/").then((r) => setAudit((r.data || []).slice(0, 6))).catch(() => {});
  };

  useEffect(() => {
    load();
    window.addEventListener("sp:clock-updated", load);
    return () => window.removeEventListener("sp:clock-updated", load);
  }, []);

  const k = data?.kpis || {};

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Executive Overview</h1>
          <p className="page-subtitle">Real-time view of the HireFlow AI autonomous go-to-market loop and safety guardrails.</p>
        </div>
        <div className="row-actions">
          <Link to="/approvals" className="btn btn-primary btn-sm">
            <CheckSquare size={14} /> Review Approvals ({k.messages_pending ?? 0})
          </Link>
          <Link to="/simulation" className="btn btn-secondary btn-sm">
            Simulation Centre
          </Link>
        </div>
      </div>

      <div className="grid-4" style={{ marginBottom: 16 }}>
        <MetricCard label="Total Fictional Leads" value={k.total_leads ?? 0} hint={`${k.qualified_leads ?? 0} qualified · ${k.suppressed_leads ?? 0} DNC`} icon={Users} />
        <MetricCard label="Simulated Touches Sent" value={k.sent_count ?? 0} hint={`Open rate ${k.open_rate ?? 0}%`} icon={Mail} color="#4f46e5" />
        <MetricCard label="Replies & Positive" value={`${k.reply_count ?? 0} / ${k.positive_reply_count ?? 0}`} hint={`Reply rate ${k.reply_rate ?? 0}%`} icon={TrendingUp} color="#059669" />
        <MetricCard label="Meetings Booked" value={k.meetings_booked ?? 0} hint={`${k.messages_blocked ?? 0} blocked by guard`} icon={Calendar} color="#d97706" />
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-title">Go-To-Market Funnel (Database-Driven)</div>
          <div style={{ width: "100%", height: 260 }}>
            <ResponsiveContainer>
              <BarChart data={data?.funnel || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="stage" fontSize={11} />
                <YAxis fontSize={11} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card">
          <div className="card-title">Channel Performance</div>
          <div style={{ width: "100%", height: 260 }}>
            <ResponsiveContainer>
              <BarChart data={data?.channels || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="channel" fontSize={11} />
                <YAxis fontSize={11} allowDecimals={false} />
                <Tooltip />
                <Bar dataKey="sent" name="Sent" fill="#2563eb" radius={[4, 4, 0, 0]} />
                <Bar dataKey="opened" name="Opened" fill="#6366f1" radius={[4, 4, 0, 0]} />
                <Bar dataKey="replied" name="Replied" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <span>Recent Safety & Activity Audit Trail</span>
          <Link to="/audit" style={{ fontSize: 12, color: "#2563eb", textDecoration: "none" }}>View all →</Link>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Severity</th><th>Action</th><th>Summary</th><th>Sim Date</th></tr>
            </thead>
            <tbody>
              {audit.map((a) => (
                <tr key={a.id}>
                  <td><StatusBadge value={a.severity} /></td>
                  <td><code style={{ fontSize: 11 }}>{a.action}</code></td>
                  <td>{a.summary}</td>
                  <td style={{ whiteSpace: "nowrap", color: "#64748b" }}>{a.simulated_date || "—"}</td>
                </tr>
              ))}
              {audit.length === 0 && (
                <tr><td colSpan={4} style={{ textAlign: "center", color: "#64748b" }}>No audit events yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
