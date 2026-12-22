import React, { useEffect, useState } from "react";
import { Check, CheckCheck, Edit3, Plus, Send, ShieldAlert, X } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, StatusBadge } from "../components/UI";

export function CampaignsPage() {
  const [campaigns, setCampaigns] = useState([]);
  const [form, setForm] = useState({ name: "", description: "", daily_limit: 5, total_limit: 40 });
  const { showToast } = useToast();

  const load = () => {
    api.get("/campaigns/").then((r) => setCampaigns(r.data || []));
  };
  useEffect(() => { load(); }, []);

  const create = async (e) => {
    e.preventDefault();
    await api.post("/campaigns/", form);
    setForm({ name: "", description: "", daily_limit: 5, total_limit: 40 });
    showToast("Campaign created", "success");
    load();
  };

  const generateDrafts = async (id, channel = "email") => {
    try {
      const res = await api.post(`/campaigns/${id}/generate-drafts/`, { channel });
      showToast(`Generated ${res.data.drafted_count} ${channel} draft(s)`, "success");
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Draft generation failed", "error");
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Campaign Management</h1>
          <p className="page-subtitle">Configure approval-first or bounded automatic outreach campaigns.</p>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-title">Create Campaign</div>
        <form onSubmit={create} className="grid-4" style={{ alignItems: "end" }}>
          <div><label className="label">Name</label><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Q2 SaaS Outreach" required /></div>
          <div><label className="label">Daily Limit</label><input className="input" type="number" value={form.daily_limit} onChange={(e) => setForm({ ...form, daily_limit: Number(e.target.value) })} /></div>
          <div><label className="label">Total Limit</label><input className="input" type="number" value={form.total_limit} onChange={(e) => setForm({ ...form, total_limit: Number(e.target.value) })} /></div>
          <button className="btn btn-primary" type="submit"><Plus size={14} /> Create</button>
        </form>
      </div>

      <div className="grid-2">
        {campaigns.map((c) => (
          <div className="card" key={c.id}>
            <div className="card-title">
              <span>{c.name}</span>
              <StatusBadge value={c.status} />
            </div>
            <p style={{ fontSize: 13, color: "#64748b", marginBottom: 10 }}>{c.description}</p>
            <div style={{ fontSize: 12, marginBottom: 12 }}>
              <strong>Mode:</strong> {c.mode.replace(/_/g, " ")} · <strong>Limits:</strong> {c.daily_limit}/day, {c.total_limit} total · <strong>Drafts:</strong> {c.messages_count}
            </div>
            <div className="row-actions">
              <button className="btn btn-primary btn-sm" onClick={() => generateDrafts(c.id, "email")}>Draft Emails</button>
              <button className="btn btn-secondary btn-sm" onClick={() => generateDrafts(c.id, "linkedin_connect")}>Queue LinkedIn</button>
              <button className="btn btn-secondary btn-sm" onClick={() => generateDrafts(c.id, "phone")}>Draft Call Script</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function ApprovalsPage() {
  const [messages, setMessages] = useState([]);
  const [selected, setSelected] = useState([]);
  const [editing, setEditing] = useState(null);
  const { showToast } = useToast();

  const load = () => {
    api.get("/outreach/").then((r) => setMessages(r.data || []));
  };
  useEffect(() => { load(); }, []);

  const act = async (id, action, payload = {}) => {
    try {
      const res = await api.post(`/outreach/${id}/${action}/`, payload);
      if (action === "send") {
        showToast(res.data.reason || "Simulated send complete", "success");
      } else {
        showToast(`Message ${action}d`, "success");
      }
      load();
    } catch (err) {
      const msg = err.response?.data?.reason || err.response?.data?.detail || "Action blocked by safety guard";
      showToast(msg, "error");
      load();
    }
  };

  const batchApprove = async () => {
    if (selected.length === 0) return;
    const res = await api.post("/approvals/batch/", { message_ids: selected });
    showToast(`Batch: ${res.data.approved.length} approved, ${res.data.blocked.length} blocked`, res.data.blocked.length ? "warning" : "success");
    setSelected([]);
    load();
  };

  const saveEdit = async () => {
    await api.patch(`/outreach/${editing.id}/`, { subject: editing.subject, body: editing.body });
    showToast("Message edited — new version requires fresh approval", "info");
    setEditing(null);
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Outreach Approval Queue</h1>
          <p className="page-subtitle">Human approval is bound to exact message versions. Editing resets approval automatically.</p>
        </div>
        {selected.length > 0 && (
          <button className="btn btn-success btn-sm" onClick={batchApprove}>
            <CheckCheck size={14} /> Batch Approve ({selected.length})
          </button>
        )}
      </div>

      {editing && (
        <div className="card" style={{ marginBottom: 16, borderColor: "#2563eb" }}>
          <div className="card-title">Edit Message (creates v{editing.current_version + 1} & resets approval)</div>
          <div className="field"><label className="label">Subject</label><input className="input" value={editing.subject} onChange={(e) => setEditing({ ...editing, subject: e.target.value })} /></div>
          <div className="field"><label className="label">Body</label><textarea className="textarea" rows={5} value={editing.body} onChange={(e) => setEditing({ ...editing, body: e.target.value })} /></div>
          <div className="row-actions">
            <button className="btn btn-primary btn-sm" onClick={saveEdit}>Save New Version</button>
            <button className="btn btn-secondary btn-sm" onClick={() => setEditing(null)}>Cancel</button>
          </div>
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {messages.map((m) => (
          <div className="card" key={m.id}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 12, marginBottom: 8 }}>
              <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
                {m.status === "pending_approval" && (
                  <input
                    type="checkbox"
                    checked={selected.includes(m.id)}
                    onChange={(e) =>
                      setSelected((prev) => e.target.checked ? [...prev, m.id] : prev.filter((x) => x !== m.id))
                    }
                    style={{ marginTop: 4 }}
                  />
                )}
                <div>
                  <div style={{ fontWeight: 700 }}>{m.contact_name} · <span style={{ color: "#64748b", fontWeight: 500 }}>{m.company_name}</span></div>
                  <div style={{ fontSize: 12, color: "#64748b" }}>
                    {m.channel.replace(/_/g, " ")} · v{m.current_version} · Idea: <strong>{m.message_idea || "—"}</strong>
                  </div>
                </div>
              </div>
              <StatusBadge value={m.status} />
            </div>

            {m.subject && <div style={{ fontSize: 13, fontWeight: 600, marginBottom: 4 }}>Subject: {m.subject}</div>}
            <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", fontSize: 13, background: "#f8fafc", padding: 10, borderRadius: 8, marginBottom: 10 }}>{m.body}</pre>

            {m.blocked_reason && (
              <div style={{ background: "#fef2f2", color: "#b91c1c", padding: "8px 10px", borderRadius: 8, fontSize: 12, marginBottom: 10, display: "flex", alignItems: "center", gap: 6 }}>
                <ShieldAlert size={14} /> {m.blocked_reason}
              </div>
            )}

            <div className="row-actions">
              {m.status === "pending_approval" && (
                <>
                  <button className="btn btn-success btn-sm" onClick={() => act(m.id, "approve")}><Check size={13} /> Approve v{m.current_version}</button>
                  <button className="btn btn-secondary btn-sm" onClick={() => setEditing({ ...m })}><Edit3 size={13} /> Edit</button>
                  <button className="btn btn-danger btn-sm" onClick={() => act(m.id, "reject")}><X size={13} /> Reject</button>
                </>
              )}
              {m.status === "approved" && (
                <button className="btn btn-primary btn-sm" onClick={() => act(m.id, "send")}><Send size={13} /> Send (Simulated)</button>
              )}
              {m.status === "blocked" && (
                <button className="btn btn-secondary btn-sm" onClick={() => act(m.id, "send")}>Retry Send (Test Guard)</button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
