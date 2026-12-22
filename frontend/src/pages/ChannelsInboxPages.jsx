import React, { useEffect, useState } from "react";
import { Check, Linkedin, Mail, Phone, Send } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, StatusBadge } from "../components/UI";

export function EmailSimulatorPage() {
  const [events, setEvents] = useState([]);
  useEffect(() => {
    api.get("/communications/?channel=email").then((r) => setEvents(r.data || []));
  }, []);
  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Email Simulator</h1>
          <p className="page-subtitle">Simulated mailbox activity (sent, opened, replied, bounced, blocked).</p>
        </div>
      </div>
      <div className="card">
        <table>
          <thead><tr><th>Event</th><th>Contact</th><th>Idea / Pain Point</th><th>Detail</th><th>Sim Date</th></tr></thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id}>
                <td><StatusBadge value={e.event_type} /></td>
                <td><strong>{e.contact_name}</strong><div style={{ fontSize: 11, color: "#64748b" }}>{e.contact_email}</div></td>
                <td style={{ fontSize: 12 }}>{e.message_idea || "—"}</td>
                <td style={{ fontSize: 12 }}>{e.detail}</td>
                <td style={{ fontSize: 12, color: "#64748b" }}>{e.simulated_date}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function LinkedInTasksPage() {
  const [tasks, setTasks] = useState([]);
  const { showToast } = useToast();

  const load = () => {
    api.get("/outreach/").then((r) =>
      setTasks((r.data || []).filter((m) => m.channel.startsWith("linkedin")))
    );
  };
  useEffect(() => { load(); }, []);

  const markManualDone = async (id) => {
    try {
      await api.post(`/outreach/${id}/send/`, { manual_linkedin_completed: true });
      showToast("Manual LinkedIn task marked completed", "success");
      load();
    } catch (err) {
      showToast(err.response?.data?.reason || "Blocked by safety guard", "error");
    }
  };

  const testAutoBlocked = async (id) => {
    try {
      await api.post(`/outreach/${id}/send/`, { automated: true });
    } catch (err) {
      showToast(err.response?.data?.reason || "LinkedIn automation blocked!", "error");
      load();
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">LinkedIn Manual Tasks</h1>
          <p className="page-subtitle">Connection requests & DMs are human-executed tasks only. Automation is blocked in code.</p>
        </div>
      </div>
      <div className="grid-2">
        {tasks.map((t) => (
          <div className="card" key={t.id}>
            <div className="card-title">
              <span style={{ display: "flex", alignItems: "center", gap: 6 }}><Linkedin size={15} color="#2563eb" /> {t.contact_name} — {t.company_name}</span>
              <StatusBadge value={t.status} />
            </div>
            <div style={{ fontSize: 12, color: "#64748b", marginBottom: 8 }}>{t.linkedin_url}</div>
            <pre style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", background: "#f8fafc", padding: 10, borderRadius: 8, fontSize: 13, marginBottom: 10 }}>{t.body}</pre>
            <div className="row-actions">
              {t.status !== "manual_completed" && (
                <>
                  <button className="btn btn-success btn-sm" onClick={() => markManualDone(t.id)}><Check size={13} /> Mark Sent Manually</button>
                  <button className="btn btn-secondary btn-sm" onClick={() => testAutoBlocked(t.id)}>Test Auto-Block</button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function PhoneSimulatorPage() {
  const [calls, setCalls] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [selectedContact, setSelectedContact] = useState("");
  const [transcript, setTranscript] = useState("Hi, yes I have two minutes — tell me briefly how HireFlow AI organizes resume reviews.");
  const { showToast } = useToast();

  useEffect(() => {
    api.get("/outreach/").then((r) => setCalls((r.data || []).filter((m) => m.channel === "phone")));
    api.get("/contacts/").then((r) => {
      setContacts(r.data || []);
      if (r.data?.[0]) setSelectedContact(r.data[0].id);
    });
  }, []);

  const simulateCallReply = async () => {
    await api.post("/conversations/simulate-reply/", { contact_id: selectedContact, body: transcript, channel: "phone" });
    showToast("Simulated phone conversation classified & logged", "success");
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Phone Simulator</h1>
          <p className="page-subtitle">Text-based simulated phone conversations with fictional prospects.</p>
        </div>
      </div>
      <div className="grid-2">
        <div className="card">
          <div className="card-title"><span style={{ display: "flex", alignItems: "center", gap: 6 }}><Phone size={15} /> Simulate Prospect Call Reply</span></div>
          <div className="field">
            <label className="label">Fictional Contact</label>
            <select className="select" value={selectedContact} onChange={(e) => setSelectedContact(e.target.value)}>
              {contacts.map((c) => <option key={c.id} value={c.id}>{c.full_name} ({c.company_name})</option>)}
            </select>
          </div>
          <div className="field">
            <label className="label">Prospect Response</label>
            <textarea className="textarea" rows={3} value={transcript} onChange={(e) => setTranscript(e.target.value)} />
          </div>
          <button className="btn btn-primary btn-sm" onClick={simulateCallReply}>Log & Classify Call</button>
        </div>
        <div className="card">
          <div className="card-title">Drafted Call Scripts ({calls.length})</div>
          {calls.map((c) => (
            <div key={c.id} style={{ padding: "8px 0", borderBottom: "1px solid #f1f5f9" }}>
              <div style={{ fontWeight: 600 }}>{c.contact_name} — {c.company_name} <StatusBadge value={c.status} /></div>
              <div style={{ fontSize: 12, color: "#475569", marginTop: 4 }}>{c.body}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function UnifiedInboxPage() {
  const [conversations, setConversations] = useState([]);
  const [active, setActive] = useState(null);
  const [replyText, setReplyText] = useState("");
  const { showToast } = useToast();

  const load = () => {
    api.get("/conversations/").then((r) => {
      const list = r.data || [];
      setConversations(list);
      if (list.length && !active) setActive(list[0]);
      else if (active) setActive(list.find((c) => c.id === active.id) || list[0] || null);
    });
  };
  useEffect(() => { load(); }, []);

  const sendHumanReply = async () => {
    if (!active || !replyText.trim()) return;
    await api.post(`/conversations/${active.id}/send-human-reply/`, { body: replyText });
    setReplyText("");
    showToast("Human reply logged", "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Unified Inbox</h1>
          <p className="page-subtitle">AI-classified replies across channels. Positive replies pause automation and assign a human owner.</p>
        </div>
      </div>
      <div className="grid-3">
        <div className="card" style={{ padding: 12 }}>
          <div className="card-title">Conversations ({conversations.length})</div>
          {conversations.map((c) => (
            <div
              key={c.id}
              onClick={() => setActive(c)}
              style={{
                padding: 10, borderRadius: 8, cursor: "pointer", marginBottom: 6,
                background: active?.id === c.id ? "#eff6ff" : "#f8fafc",
                border: `1px solid ${active?.id === c.id ? "#bfdbfe" : "#e2e8f0"}`,
              }}
            >
              <div style={{ fontWeight: 600, fontSize: 13 }}>{c.contact_name}</div>
              <div style={{ fontSize: 11, color: "#64748b", marginBottom: 4 }}>{c.company_name} · {c.channel}</div>
              <StatusBadge value={c.status} />
            </div>
          ))}
        </div>

        <div className="card" style={{ gridColumn: "span 2" }}>
          {active ? (
            <>
              <div className="card-title">
                <span>{active.contact_name} ({active.company_name})</span>
                <StatusBadge value={active.status} />
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 10, marginBottom: 14 }}>
                {(active.replies || []).map((rep) => (
                  <div key={rep.id} style={{ padding: 12, borderRadius: 10, background: rep.direction === "inbound" ? "#f8fafc" : "#eff6ff", border: "1px solid #e2e8f0" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 4 }}>
                      <strong>{rep.direction === "inbound" ? active.contact_name : "Sales Team (Human)"}</strong>
                      <StatusBadge value={rep.classification} />
                    </div>
                    <div style={{ fontSize: 13 }}>{rep.body}</div>
                    {rep.recommended_action && (
                      <div style={{ fontSize: 11, color: "#2563eb", marginTop: 6 }}>
                        <strong>AI Recommended Action:</strong> {rep.recommended_action}
                      </div>
                    )}
                  </div>
                ))}
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <input className="input" placeholder="Write a human follow-up reply..." value={replyText} onChange={(e) => setReplyText(e.target.value)} />
                <button className="btn btn-primary btn-sm" onClick={sendHumanReply}><Send size={13} /> Send</button>
              </div>
            </>
          ) : (
            <p style={{ color: "#64748b" }}>Select a conversation to view replies and handoff details.</p>
          )}
        </div>
      </div>
    </div>
  );
}
