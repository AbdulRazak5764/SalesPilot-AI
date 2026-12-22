import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Calendar, Check, Play, RotateCcw, Sparkles, X } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, MetricCard, StatusBadge } from "../components/UI";

const STAGES = [
  ["qualified", "Qualified"],
  ["outreach_active", "Outreach Active"],
  ["replied", "Replied"],
  ["interested", "Interested"],
  ["meeting_requested", "Meeting Req"],
  ["meeting_booked", "Meeting Booked"],
  ["not_interested", "Not Interested"],
  ["do_not_contact", "Do Not Contact"],
];

export function PipelinePage() {
  const [accounts, setAccounts] = useState([]);
  const load = () => { api.get("/pipeline/").then((r) => setAccounts(r.data || [])); };
  useEffect(() => { load(); }, []);

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Sales Pipeline</h1>
          <p className="page-subtitle">Kanban view of all fictional accounts moving from qualification to booked meeting.</p>
        </div>
      </div>
      <div className="kanban-board">
        {STAGES.map(([key, label]) => {
          const items = accounts.filter((a) => a.stage === key);
          return (
            <div className="kanban-col" key={key}>
              <div className="kanban-col-header">
                <span>{label}</span>
                <span className="badge badge-neutral">{items.length}</span>
              </div>
              {items.map((a) => (
                <div className="kanban-card" key={a.id}>
                  <div style={{ fontWeight: 700, fontSize: 13 }}>{a.company_name}</div>
                  <div style={{ fontSize: 11, color: "#64748b", margin: "2px 0 6px" }}>{a.contact_name} · {a.industry}</div>
                  <div style={{ fontSize: 11, color: "#334155" }}>{a.next_action}</div>
                  {a.is_paused_for_human && <div style={{ marginTop: 6 }}><StatusBadge value="handoff" /></div>}
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function MeetingsPage() {
  const [meetings, setMeetings] = useState([]);
  const [slots, setSlots] = useState([]);
  const [contacts, setContacts] = useState([]);
  const [form, setForm] = useState({ contact: "", title: "HireFlow AI Intro Call", scheduled_at: "" });
  const { showToast } = useToast();

  const load = () => {
    api.get("/meetings/").then((r) => setMeetings(r.data || []));
    api.get("/meetings/slots/").then((r) => {
      setSlots(r.data || []);
      if (r.data?.[0]) setForm((f) => ({ ...f, scheduled_at: f.scheduled_at || r.data[0].scheduled_at }));
    });
    api.get("/contacts/").then((r) => {
      setContacts(r.data || []);
      if (r.data?.[0]) setForm((f) => ({ ...f, contact: f.contact || r.data[0].id }));
    });
  };
  useEffect(() => { load(); }, []);

  const book = async (e) => {
    e.preventDefault();
    const c = contacts.find((x) => x.id === form.contact);
    if (!c) return;
    await api.post("/meetings/", {
      company: c.company, contact: c.id, title: form.title, scheduled_at: form.scheduled_at, duration_minutes: 30,
    });
    showToast("Simulated meeting booked!", "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Meeting Calendar</h1>
          <p className="page-subtitle">Book, review, and track simulated meetings with fictional prospects.</p>
        </div>
      </div>
      <div className="grid-2">
        <div className="card">
          <div className="card-title"><span style={{ display: "flex", alignItems: "center", gap: 6 }}><Calendar size={15} /> Book Simulated Meeting</span></div>
          <form onSubmit={book}>
            <div className="field"><label className="label">Contact</label>
              <select className="select" value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })}>
                {contacts.map((c) => <option key={c.id} value={c.id}>{c.full_name} — {c.company_name}</option>)}
              </select>
            </div>
            <div className="field"><label className="label">Title</label><input className="input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required /></div>
            <div className="field"><label className="label">Available Fictional Slot</label>
              <select className="select" value={form.scheduled_at} onChange={(e) => setForm({ ...form, scheduled_at: e.target.value })}>
                {slots.map((s) => <option key={s.slot_id} value={s.scheduled_at}>{s.label}</option>)}
              </select>
            </div>
            <button className="btn btn-primary btn-sm" type="submit">Book Meeting</button>
          </form>
        </div>

        <div className="card">
          <div className="card-title">Booked Meetings ({meetings.length})</div>
          {meetings.map((m) => (
            <div key={m.id} style={{ padding: "10px 0", borderBottom: "1px solid #f1f5f9" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                <strong>{m.title}</strong>
                <StatusBadge value={m.status} />
              </div>
              <div style={{ fontSize: 12, color: "#64748b", marginTop: 2 }}>{m.contact_name} ({m.company_name}) · {new Date(m.scheduled_at).toLocaleString()}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function AnalyticsPage() {
  const [data, setData] = useState(null);
  useEffect(() => { api.get("/analytics/").then((r) => setData(r.data)); }, []);
  const k = data?.kpis || {};
  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Campaign Analytics</h1>
          <p className="page-subtitle">100% database-driven performance by channel, industry, pain point, and message idea.</p>
        </div>
      </div>
      <div className="grid-4" style={{ marginBottom: 16 }}>
        <MetricCard label="Open Rate" value={`${k.open_rate ?? 0}%`} hint={`${k.open_count ?? 0} opens`} />
        <MetricCard label="Reply Rate" value={`${k.reply_rate ?? 0}%`} hint={`${k.reply_count ?? 0} replies`} />
        <MetricCard label="Positive Reply Rate" value={`${k.positive_reply_rate ?? 0}%`} hint={`${k.positive_reply_count ?? 0} positive`} />
        <MetricCard label="Lead→Meeting Conv." value={`${k.conversion_rate ?? 0}%`} hint={`${k.meetings_booked ?? 0} meetings`} />
      </div>
      <div className="grid-2">
        <div className="card">
          <div className="card-title">Leads by Industry</div>
          <div style={{ width: "100%", height: 240 }}>
            <ResponsiveContainer>
              <BarChart data={data?.industries || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="industry" fontSize={11} />
                <YAxis allowDecimals={false} fontSize={11} />
                <Tooltip />
                <Bar dataKey="leads" fill="#2563eb" radius={[4, 4, 0, 0]} />
                <Bar dataKey="qualified" fill="#059669" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
        <div className="card">
          <div className="card-title">Message Idea Traceability</div>
          <table>
            <thead><tr><th>Message Idea</th><th>Drafted</th><th>Sent</th></tr></thead>
            <tbody>
              {(data?.message_ideas || []).map((m) => (
                <tr key={m.idea}><td>{m.idea}</td><td>{m.drafted}</td><td>{m.sent}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function LearningPage() {
  const [recs, setRecs] = useState([]);
  const { showToast } = useToast();
  const load = () => { api.get("/learning/").then((r) => setRecs(r.data.results || r.data || [])); };
  useEffect(() => { load(); }, []);

  const generate = async () => {
    await api.post("/agents/run/learning/");
    showToast("AnalyticsLearningAgent generated fresh recommendations", "success");
    load();
  };

  const act = async (id, action) => {
    await api.post(`/learning/${id}/${action}/`);
    showToast(`Recommendation ${action}d`, "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Learning Centre</h1>
          <p className="page-subtitle">Closed-loop recommendations fed back into ICP and messaging — human approval required.</p>
        </div>
        <button className="btn btn-primary btn-sm" onClick={generate}><Sparkles size={14} /> Run Learning Agent</button>
      </div>
      <div className="grid-2">
        {recs.map((r) => (
          <div className="card" key={r.id}>
            <div className="card-title"><span>{r.title}</span><StatusBadge value={r.status} /></div>
            <p style={{ fontSize: 13, color: "#475569", marginBottom: 10 }}>{r.rationale}</p>
            <div className="row-actions">
              {r.status === "pending" && (
                <>
                  <button className="btn btn-success btn-sm" onClick={() => act(r.id, "approve")}><Check size={13} /> Approve</button>
                  <button className="btn btn-secondary btn-sm" onClick={() => act(r.id, "dismiss")}><X size={13} /> Dismiss</button>
                </>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SimulationPage() {
  const [sim, setSim] = useState(null);
  const [contacts, setContacts] = useState([]);
  const [contactId, setContactId] = useState("");
  const { showToast } = useToast();

  const load = () => {
    api.get("/simulation/").then((r) => setSim(r.data));
    api.get("/contacts/").then((r) => {
      setContacts(r.data || []);
      if (r.data?.[0]) setContactId((c) => c || r.data[0].id);
    });
  };
  useEffect(() => { load(); }, []);

  const advance = async (days) => {
    await api.post("/simulation/advance/", { days });
    showToast(`Clock advanced +${days} day(s)`, "success");
    window.dispatchEvent(new Event("sp:clock-updated"));
    load();
  };

  const trigger = async (event_type) => {
    const res = await api.post("/simulation/trigger/", { event_type, contact_id: contactId });
    showToast(res.data.description, "success");
    load();
  };

  const reset = async () => {
    await api.post("/simulation/reset/");
    showToast("Demo environment reset!", "info");
    window.dispatchEvent(new Event("sp:clock-updated"));
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Simulation Control Centre</h1>
          <p className="page-subtitle">Advance the centralized clock and trigger prospect behavior events safely.</p>
        </div>
        <button className="btn btn-danger btn-sm" onClick={reset}><RotateCcw size={13} /> Reset Demo Environment</button>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-title">Centralized Simulated Clock</div>
          <div style={{ fontSize: 28, fontWeight: 800, color: "#1d4ed8", marginBottom: 6 }}>
            Day {sim?.clock?.day_number ?? 1} · {sim?.clock?.current_date || "—"}
          </div>
          <div className="row-actions" style={{ marginTop: 12 }}>
            {[1, 3, 7, 30].map((d) => (
              <button key={d} className="btn btn-secondary btn-sm" onClick={() => advance(d)}>
                <Play size={12} /> +{d} Day{d > 1 ? "s" : ""}
              </button>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="card-title">Simulate Prospect Behaviour</div>
          <div className="field">
            <label className="label">Target Fictional Contact</label>
            <select className="select" value={contactId} onChange={(e) => setContactId(e.target.value)}>
              {contacts.map((c) => <option key={c.id} value={c.id}>{c.full_name} ({c.email})</option>)}
            </select>
          </div>
          <div className="row-actions">
            <button className="btn btn-secondary btn-sm" onClick={() => trigger("email_open")}>Email Open</button>
            <button className="btn btn-success btn-sm" onClick={() => trigger("positive_reply")}>Positive Reply</button>
            <button className="btn btn-secondary btn-sm" onClick={() => trigger("objection_reply")}>Objection</button>
            <button className="btn btn-danger btn-sm" onClick={() => trigger("unsubscribe_reply")}>Unsubscribe</button>
            <button className="btn btn-danger btn-sm" onClick={() => trigger("email_bounce")}>Bounce</button>
            <button className="btn btn-primary btn-sm" onClick={() => trigger("linkedin_accept")}>LinkedIn Accept</button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">Recent Simulation Events</div>
        {(sim?.recent_events || []).map((ev) => (
          <div key={ev.id} style={{ padding: "8px 0", borderBottom: "1px solid #f1f5f9", fontSize: 13 }}>
            <StatusBadge value={ev.event_type} /> <span style={{ marginLeft: 8 }}>{ev.description}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
