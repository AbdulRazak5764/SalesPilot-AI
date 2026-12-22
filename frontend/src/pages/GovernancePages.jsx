import React, { useEffect, useState } from "react";
import { Bot, Plus, ShieldBan } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, StatusBadge } from "../components/UI";

export function AgentsControlPage() {
  const [data, setData] = useState({ agents: [], executions: [] });
  useEffect(() => { api.get("/agents/").then((r) => setData(r.data)); }, []);
  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Agent Control Centre</h1>
          <p className="page-subtitle">Six specialized agents orchestrated by SalesOrchestrator with full execution logs.</p>
        </div>
      </div>
      <div className="grid-3" style={{ marginBottom: 16 }}>
        {data.agents.map((a) => (
          <div className="card" key={a.name}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 700, marginBottom: 4 }}>
              <Bot size={16} color="#2563eb" /> {a.name}
            </div>
            <div style={{ fontSize: 12, color: "#475569", marginBottom: 6 }}>{a.role}</div>
            <StatusBadge value={a.type} />
          </div>
        ))}
      </div>
      <div className="card">
        <div className="card-title">Recent Agent Executions ({data.executions.length})</div>
        <table>
          <thead><tr><th>Agent</th><th>Task</th><th>Model</th><th>Status</th><th>Duration</th></tr></thead>
          <tbody>
            {data.executions.map((ex) => (
              <tr key={ex.id}>
                <td><strong>{ex.agent_name}</strong></td>
                <td>{ex.task}</td>
                <td><code style={{ fontSize: 11 }}>{ex.model_used}</code></td>
                <td><StatusBadge value={ex.status} /></td>
                <td>{ex.duration_ms} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function SuppressionPage() {
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ email: "", domain: "", company_name: "", reason: "manual", notes: "" });
  const { showToast } = useToast();

  const load = () => { api.get("/suppression/").then((r) => setItems(r.data || [])); };
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault();
    await api.post("/suppression/", form);
    setForm({ email: "", domain: "", company_name: "", reason: "manual", notes: "" });
    showToast("Added to Do Not Contact list", "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Suppression & Do Not Contact</h1>
          <p className="page-subtitle">Enforced at ingestion, drafting, approval, and final sending across all channels.</p>
        </div>
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <form onSubmit={add} className="grid-4" style={{ alignItems: "end" }}>
          <div><label className="label">Email</label><input className="input" placeholder="person@domain.example" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          <div><label className="label">Domain</label><input className="input" placeholder="company.example" value={form.domain} onChange={(e) => setForm({ ...form, domain: e.target.value })} /></div>
          <div><label className="label">Reason</label>
            <select className="select" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })}>
              <option value="customer">Existing Customer</option>
              <option value="competitor">Competitor</option>
              <option value="unsubscribed">Unsubscribed</option>
              <option value="bounced">Bounced</option>
              <option value="manual">Manual Suppression</option>
            </select>
          </div>
          <button className="btn btn-danger" type="submit"><ShieldBan size={14} /> Add DNC Rule</button>
        </form>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Target</th><th>Company</th><th>Reason</th><th>Notes</th></tr></thead>
          <tbody>
            {items.map((s) => (
              <tr key={s.id}>
                <td><code>{s.email || s.domain}</code></td>
                <td>{s.company_name || "—"}</td>
                <td><StatusBadge value={s.reason} /></td>
                <td style={{ fontSize: 12, color: "#475569" }}>{s.notes}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [severity, setSeverity] = useState("");
  const load = () => { api.get(`/audit/${severity ? `?severity=${severity}` : ""}`).then((r) => setLogs(r.data || [])); };
  useEffect(() => { load(); }, [severity]);
  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Audit Logs</h1>
          <p className="page-subtitle">Immutable, explainable trail of every approval, simulated send, handoff, and safety block.</p>
        </div>
        <select className="select" style={{ width: 170 }} value={severity} onChange={(e) => setSeverity(e.target.value)}>
          <option value="">All severities</option>
          <option value="blocked">Blocked</option>
          <option value="success">Success</option>
          <option value="warning">Warning</option>
          <option value="info">Info</option>
        </select>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Severity</th><th>Action</th><th>Actor</th><th>Summary</th><th>Sim Date</th></tr></thead>
          <tbody>
            {logs.map((a) => (
              <tr key={a.id}>
                <td><StatusBadge value={a.severity} /></td>
                <td><code style={{ fontSize: 11 }}>{a.action}</code></td>
                <td style={{ fontSize: 12 }}>{a.actor_label}</td>
                <td style={{ fontSize: 12 }}>{a.summary}</td>
                <td style={{ fontSize: 12, color: "#64748b" }}>{a.simulated_date || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function TeamPage() {
  const [members, setMembers] = useState([]);
  const [form, setForm] = useState({ full_name: "", email: "", role: "rep" });
  const { showToast } = useToast();
  const load = () => { api.get("/auth/team/").then((r) => setMembers(r.data || [])); };
  useEffect(() => { load(); }, []);

  const add = async (e) => {
    e.preventDefault();
    try {
      await api.post("/auth/team/", form);
      setForm({ full_name: "", email: "", role: "rep" });
      showToast("Team member added", "success");
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not add member", "error");
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header"><div><h1 className="page-title">Team Management</h1><p className="page-subtitle">Manage workspace owners, managers, and reps.</p></div></div>
      <div className="card" style={{ marginBottom: 16 }}>
        <form onSubmit={add} className="grid-4" style={{ alignItems: "end" }}>
          <div><label className="label">Full Name</label><input className="input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></div>
          <div><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></div>
          <div><label className="label">Role</label>
            <select className="select" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="rep">Sales Rep</option><option value="manager">Sales Manager</option><option value="owner">Owner</option>
            </select>
          </div>
          <button className="btn btn-primary" type="submit"><Plus size={14} /> Add Member</button>
        </form>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Name</th><th>Email</th><th>Role</th></tr></thead>
          <tbody>{members.map((m) => <tr key={m.id}><td><strong>{m.full_name}</strong></td><td>{m.email}</td><td style={{ textTransform: "capitalize" }}>{m.role}</td></tr>)}</tbody>
        </table>
      </div>
    </div>
  );
}

export function SettingsPage() {
  const [settings, setSettings] = useState(null);
  const { showToast } = useToast();
  useEffect(() => { api.get("/settings/").then((r) => setSettings(r.data)); }, []);

  const save = async (e) => {
    e.preventDefault();
    const res = await api.patch("/settings/", settings);
    setSettings(res.data);
    showToast("Workspace limits & safety settings saved", "success");
  };

  if (!settings) return <div className="card">Loading settings...</div>;

  return (
    <div>
      <FictionalBanner />
      <div className="page-header"><div><h1 className="page-title">Settings & Safety Limits</h1><p className="page-subtitle">Daily and monthly limits apply in every mode, including automatic.</p></div></div>
      <form className="card" onSubmit={save} style={{ maxWidth: 680 }}>
        <div className="grid-2">
          <div className="field"><label className="label">Daily Send Limit</label><input className="input" type="number" value={settings.daily_send_limit} onChange={(e) => setSettings({ ...settings, daily_send_limit: Number(e.target.value) })} /></div>
          <div className="field"><label className="label">Monthly Send Limit</label><input className="input" type="number" value={settings.monthly_send_limit} onChange={(e) => setSettings({ ...settings, monthly_send_limit: Number(e.target.value) })} /></div>
        </div>
        <div className="field" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input type="checkbox" checked={settings.one_touch_per_day} onChange={(e) => setSettings({ ...settings, one_touch_per_day: e.target.checked })} />
          <span>Enforce 1 touch per contact per day (cross-channel)</span>
        </div>
        <div className="field" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input type="checkbox" checked={settings.strict_no_invention} onChange={(e) => setSettings({ ...settings, strict_no_invention: e.target.checked })} />
          <span>Enforce strict No-Invention knowledge check</span>
        </div>
        <div className="field" style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <input type="checkbox" checked={settings.auto_mode_allowed} onChange={(e) => setSettings({ ...settings, auto_mode_allowed: e.target.checked })} />
          <span>Allow campaigns to switch to bounded Automatic mode</span>
        </div>
        <button className="btn btn-primary" type="submit">Save Settings</button>
      </form>
    </div>
  );
}
