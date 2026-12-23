import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  ArrowLeft, ArrowRight, CheckCircle2, Globe, Lock, Mail, MessageSquare,
  Plug, ShieldCheck, Sparkles, AlertTriangle, ExternalLink, Compass,
} from "lucide-react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { StatusBadge } from "../components/UI";

const ONBOARDING_STEPS = [
  "Business Info",
  "Products & ICP",
  "Approved Facts",
  "Comm Rules",
  "Channels",
  "Test Recipients",
  "Review & Finish",
];

export function OnboardingPage() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [step, setStep] = useState(1);
  const [integrations, setIntegrations] = useState(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    business_name: "HireFlow AI",
    industry: "HR & Recruiting Software",
    website: "https://hireflow-ai.example",
    description: "Helps recruitment teams organize candidate screening and structured resume reviews.",
    products: "Screening Workflow Engine, Structured Resume Review Board",
    icp_target: "Mid-market SaaS & Tech teams (40–500 employees)",
    approved_fact: "HireFlow AI provides a centralized recruitment workflow interface.",
    daily_send_limit: 10,
    monthly_send_limit: 200,
    require_human_approval: true,
    channels_email: true,
    channels_whatsapp: true,
    test_email: "",
    test_phone: "",
  });

  useEffect(() => {
    api.get("/onboarding/").then((r) => {
      if (r.data.onboarding_step) setStep(r.data.onboarding_step);
      if (r.data.onboarding_data && Object.keys(r.data.onboarding_data).length) {
        setForm((f) => ({ ...f, ...r.data.onboarding_data }));
      }
      setIntegrations(r.data.integrations);
    }).catch(() => {});
  }, []);

  const persistStep = async (nextStep) => {
    setSaving(true);
    try {
      await api.patch("/onboarding/", { onboarding_step: nextStep, onboarding_data: form });
      setStep(nextStep);
    } catch (err) {
      showToast("Could not save onboarding step", "error");
    } finally {
      setSaving(false);
    }
  };

  const finish = async () => {
    setSaving(true);
    try {
      const res = await api.post("/onboarding/complete/", { onboarding_data: form });
      localStorage.setItem("sp_user", JSON.stringify(res.data.user));
      showToast("Onboarding completed! Sandbox outbound unlocked under Rule 9.", "success");
      window.location.href = "/guided-workflow";
    } catch (err) {
      showToast(err.response?.data?.detail || "Please check your inputs.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ maxWidth: 860, margin: "0 auto" }}>
      <div className="page-header">
        <div>
          <h1 className="page-title">First-Time Setup Wizard</h1>
          <p className="page-subtitle">
            Complete all 7 steps to configure {user?.workspace?.name || "your workspace"}.
            Outbound communication remains disabled in the backend until setup finishes.
          </p>
        </div>
        <span className="badge badge-warning"><Lock size={12} /> Safe Mode Locked</span>
      </div>

      {/* Progress Bar */}
      <div className="card" style={{ marginBottom: 16, padding: "14px 16px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", gap: 6, flexWrap: "wrap" }}>
          {ONBOARDING_STEPS.map((label, idx) => {
            const num = idx + 1;
            const active = num === step;
            const done = num < step;
            return (
              <div key={label} style={{ flex: 1, minWidth: 95, textAlign: "center" }}>
                <div style={{
                  width: 28, height: 28, borderRadius: "50%", margin: "0 auto 4px",
                  display: "grid", placeItems: "center", fontSize: 12, fontWeight: 700,
                  background: done ? "#059669" : active ? "#2563eb" : "#e2e8f0",
                  color: done || active ? "#fff" : "#475569",
                }}>
                  {done ? "✓" : num}
                </div>
                <div style={{ fontSize: 11, fontWeight: active ? 700 : 500, color: active ? "#0f172a" : "#64748b" }}>
                  {label}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      <div className="card">
        {step === 1 && (
          <>
            <div className="card-title">Step 1 — Business Information</div>
            <div className="grid-2">
              <div className="field"><label className="label">Business Name</label><input className="input" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} /></div>
              <div className="field"><label className="label">Industry</label><input className="input" value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} /></div>
            </div>
            <div className="field"><label className="label">Website</label><input className="input" value={form.website} onChange={(e) => setForm({ ...form, website: e.target.value })} /></div>
            <div className="field"><label className="label">Business Description</label><textarea className="textarea" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          </>
        )}

        {step === 2 && (
          <>
            <div className="card-title">Step 2 — Products, Services & ICP</div>
            <div className="field"><label className="label">Products & Services</label><textarea className="textarea" rows={2} value={form.products} onChange={(e) => setForm({ ...form, products: e.target.value })} /></div>
            <div className="field"><label className="label">Target Audience / Ideal Customer Profile</label><textarea className="textarea" rows={3} value={form.icp_target} onChange={(e) => setForm({ ...form, icp_target: e.target.value })} /></div>
          </>
        )}

        {step === 3 && (
          <>
            <div className="card-title">Step 3 — Approved Business Facts (No-Invention Guard)</div>
            <p style={{ fontSize: 12, color: "#64748b", marginBottom: 10 }}>
              AI drafts may only state facts approved here. Never enter unverified pricing or customer names.
            </p>
            <div className="field"><label className="label">Approved Fact Statement</label><textarea className="textarea" rows={3} value={form.approved_fact} onChange={(e) => setForm({ ...form, approved_fact: e.target.value })} /></div>
          </>
        )}

        {step === 4 && (
          <>
            <div className="card-title">Step 4 — Communication Rules & Limits</div>
            <div className="grid-2">
              <div className="field"><label className="label">Daily Send Limit</label><input className="input" type="number" min={1} value={form.daily_send_limit} onChange={(e) => setForm({ ...form, daily_send_limit: Number(e.target.value) })} /></div>
              <div className="field"><label className="label">Monthly Send Limit</label><input className="input" type="number" min={1} value={form.monthly_send_limit} onChange={(e) => setForm({ ...form, monthly_send_limit: Number(e.target.value) })} /></div>
            </div>
            <div style={{ fontSize: 13, color: "#065f46", background: "#ecfdf5", padding: 10, borderRadius: 8 }}>
              <ShieldCheck size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
              Approval-First, One-Touch-Per-Day, Stop-on-Reply, DNC, No-Invention, and Manual LinkedIn Only are permanently enforced in backend code.
            </div>
          </>
        )}

        {step === 5 && (
          <>
            <div className="card-title">Step 5 — Connected Sandbox Channels</div>
            <div className="grid-2">
              <div className="card" style={{ boxShadow: "none" }}>
                <strong><Mail size={14} /> Email Sandbox</strong>
                <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>{integrations?.email?.provider || "SimulatedEmailProvider"}</div>
                <div style={{ marginTop: 6 }}><StatusBadge value={integrations?.email?.configured ? "active" : "pending"} /></div>
              </div>
              <div className="card" style={{ boxShadow: "none" }}>
                <strong><MessageSquare size={14} /> WhatsApp Sandbox</strong>
                <div style={{ fontSize: 12, color: "#64748b", marginTop: 4 }}>{integrations?.whatsapp?.provider || "SimulatedWhatsAppProvider"}</div>
                <div style={{ marginTop: 6 }}><StatusBadge value={integrations?.whatsapp?.configured ? "active" : "pending"} /></div>
              </div>
            </div>
            <p style={{ fontSize: 12, color: "#64748b", marginTop: 10 }}>
              Configure Mailtrap (`EMAIL_PROVIDER=mailtrap`) or Twilio WhatsApp (`WHATSAPP_PROVIDER=twilio`) via `.env`. LinkedIn stays manual-only.
            </p>
          </>
        )}

        {step === 6 && (
          <>
            <div className="card-title">Step 6 — Approved Test Recipients (Rule 9)</div>
            <p style={{ fontSize: 12, color: "#64748b", marginBottom: 10 }}>
              Real sandbox sends are restricted exclusively to recipients in backend <code>ALLOWED_TEST_EMAILS</code> and <code>ALLOWED_TEST_PHONE_NUMBERS</code>.
            </p>
            <div className="grid-2">
              <div className="field"><label className="label">Your Test Email</label><input className="input" type="email" placeholder="you@example.com" value={form.test_email} onChange={(e) => setForm({ ...form, test_email: e.target.value })} /></div>
              <div className="field"><label className="label">Your Test Phone (E.164)</label><input className="input" placeholder="+14155550100" value={form.test_phone} onChange={(e) => setForm({ ...form, test_phone: e.target.value })} /></div>
            </div>
          </>
        )}

        {step === 7 && (
          <>
            <div className="card-title">Step 7 — Review & Complete Setup</div>
            <table style={{ marginBottom: 12 }}>
              <tbody>
                <tr><td><strong>Business</strong></td><td>{form.business_name} ({form.industry})</td></tr>
                <tr><td><strong>ICP</strong></td><td>{form.icp_target}</td></tr>
                <tr><td><strong>Approved Fact</strong></td><td>{form.approved_fact}</td></tr>
                <tr><td><strong>Limits</strong></td><td>{form.daily_send_limit}/day · {form.monthly_send_limit}/month (Human approval required)</td></tr>
                <tr><td><strong>Test Email / Phone</strong></td><td>{form.test_email || "Env allowlist"} · {form.test_phone || "Env allowlist"}</td></tr>
                <tr><td><strong>Outbound Mode</strong></td><td><StatusBadge value="active" /> Sandbox Only (Rule 9 Enforced)</td></tr>
              </tbody>
            </table>
          </>
        )}

        <div style={{ display: "flex", justifyContent: "space-between", marginTop: 18 }}>
          <button className="btn btn-secondary btn-sm" disabled={step <= 1 || saving} onClick={() => setStep(step - 1)}>
            <ArrowLeft size={14} /> Back
          </button>
          {step < 7 ? (
            <button className="btn btn-primary btn-sm" disabled={saving} onClick={() => persistStep(step + 1)}>
              Save & Next <ArrowRight size={14} />
            </button>
          ) : (
            <button className="btn btn-success" disabled={saving} onClick={finish}>
              <CheckCircle2 size={15} /> Complete Setup & Start Guided Journey
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

export function LeadResearchPage() {
  const [records, setRecords] = useState([]);
  const [companyName, setCompanyName] = useState("");
  const [domain, setDomain] = useState("");
  const [running, setRunning] = useState(false);
  const { showToast } = useToast();

  const load = () => { api.get("/leads/research/").then((r) => setRecords(r.data || [])); };
  useEffect(() => { load(); }, []);

  const runResearch = async (e) => {
    e.preventDefault();
    if (!companyName.trim()) return;
    setRunning(true);
    try {
      const res = await api.post("/leads/research/", { company_name: companyName, domain });
      showToast(`Researched '${res.data.company_name}' via ${res.data.provider}`, "success");
      setCompanyName("");
      setDomain("");
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Research failed", "error");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Real Web Research</h1>
          <p className="page-subtitle">Public web search with source attribution, unknown-fact marking, and prompt-injection defense.</p>
        </div>
      </div>

      <form className="card" onSubmit={runResearch} style={{ marginBottom: 16 }}>
        <div className="grid-3" style={{ alignItems: "end" }}>
          <div><label className="label">Company Name</label><input className="input" placeholder="e.g. Stripe or Atlassian" value={companyName} onChange={(e) => setCompanyName(e.target.value)} required /></div>
          <div><label className="label">Domain (optional)</label><input className="input" placeholder="e.g. stripe.com" value={domain} onChange={(e) => setDomain(e.target.value)} /></div>
          <button className="btn btn-primary" type="submit" disabled={running}>
            <Globe size={14} /> {running ? "Researching..." : "Run Real Web Research"}
          </button>
        </div>
      </form>

      <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
        {records.map((rec) => (
          <div className="card" key={rec.id}>
            <div className="card-title">
              <span>{rec.company_name} <span style={{ color: "#64748b", fontWeight: 400, fontSize: 12 }}>via {rec.provider} · {rec.llm_model_used || "none"}</span></span>
              {rec.prompt_injection_detected ? (
                <span className="badge badge-danger"><AlertTriangle size={11} /> Injection Neutralized</span>
              ) : (
                <StatusBadge value="success" />
              )}
            </div>
            <p style={{ fontSize: 13, color: "#334155", marginBottom: 8 }}>{rec.summary}</p>
            {rec.injection_notes && <div style={{ fontSize: 12, color: "#b91c1c", marginBottom: 6 }}>{rec.injection_notes}</div>}
            <div style={{ fontSize: 12, color: "#475569" }}>
              <strong>Sources ({(rec.sources || []).length}):</strong>
              <ul style={{ marginLeft: 18, marginTop: 4 }}>
                {(rec.sources || []).map((s, i) => (
                  <li key={i}>
                    {s.url ? <a href={s.url} target="_blank" rel="noreferrer" style={{ color: "#2563eb" }}>{s.title} <ExternalLink size={10} /></a> : s.title}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        ))}
        {records.length === 0 && <div className="card" style={{ color: "#64748b" }}>No web research records yet. Enter a public company name above to run real research.</div>}
      </div>
    </div>
  );
}

export function IntegrationsPage() {
  const [status, setStatus] = useState(null);
  useEffect(() => { api.get("/integrations/").then((r) => setStatus(r.data)).catch(() => {}); }, []);

  if (!status) return <div className="card">Loading integration status...</div>;

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Integrations & Sandbox Safety (Rule 9)</h1>
          <p className="page-subtitle">Live provider connection status (secret-free). Production sending is permanently blocked in code.</p>
        </div>
        <span className="badge badge-success"><ShieldCheck size={12} /> OUTBOUND_MODE = {status.outbound_mode}</span>
      </div>

      <div className="grid-3" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-title"><span><Mail size={15} /> Email Channel</span><StatusBadge value={status.email.configured ? "active" : "pending"} /></div>
          <div style={{ fontSize: 13 }}>{status.email.provider}</div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 4 }}>Mode: {status.email.mode}</div>
        </div>
        <div className="card">
          <div className="card-title"><span><MessageSquare size={15} /> WhatsApp Channel</span><StatusBadge value={status.whatsapp.configured ? "active" : "pending"} /></div>
          <div style={{ fontSize: 13 }}>{status.whatsapp.provider}</div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 4 }}>Mode: {status.whatsapp.mode}</div>
        </div>
        <div className="card">
          <div className="card-title"><span><Sparkles size={15} /> LLM & Web Search</span><StatusBadge value={status.llm.configured ? "active" : "warning"} /></div>
          <div style={{ fontSize: 13 }}>{status.llm.provider} ({status.llm.model})</div>
          <div style={{ fontSize: 11, color: "#64748b", marginTop: 4 }}>Web Research: {status.web_research.provider}</div>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><Plug size={15} /> Backend Rule 9 Test-Recipient Allowlist</div>
        <div className="grid-2" style={{ fontSize: 13 }}>
          <div><strong>Allowed Test Emails:</strong> {status.allowed_test_emails?.length ? status.allowed_test_emails.join(", ") : "None (fails closed for real Mailtrap sends)"}</div>
          <div><strong>Allowed Test Phones:</strong> {status.allowed_test_phone_numbers?.length ? status.allowed_test_phone_numbers.join(", ") : "None (fails closed for real Twilio sends)"}</div>
        </div>
      </div>
    </div>
  );
}

export function GuidedWorkflowPage() {
  const stages = [
    { key: "FOUND", title: "1. Find Company", desc: "Discover a publicly searchable company or pick a lead.", to: "/discovery" },
    { key: "RESEARCHED", title: "2. Real Web Research", desc: "Collect public URLs, neutralize prompt injection, save facts.", to: "/research" },
    { key: "QUALIFIED", title: "3. AI Qualification", desc: "Review deterministic 0–100 score & LLM explanation.", to: "/leads" },
    { key: "APPROVAL", title: "4. Human Approval", desc: "Review exact message version before any send.", to: "/approvals" },
    { key: "CONTACTED", title: "5. Sandbox Send (Rule 9)", desc: "Send only to allowlisted test email or WhatsApp.", to: "/integrations" },
    { key: "MEETING BOOKED", title: "6. Book Test Meeting", desc: "Complete the account journey safely.", to: "/meetings" },
  ];
  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title"><Compass size={20} style={{ verticalAlign: "middle", marginRight: 6 }} /> Guided Account Journey</h1>
          <p className="page-subtitle">Walk one account end-to-end from discovery to booked meeting with zero real-prospect outreach.</p>
        </div>
      </div>
      <div className="grid-3">
        {stages.map((s) => (
          <div className="card" key={s.key}>
            <span className="badge badge-info" style={{ marginBottom: 8 }}>{s.key}</span>
            <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 4 }}>{s.title}</div>
            <p style={{ fontSize: 12, color: "#64748b", marginBottom: 12 }}>{s.desc}</p>
            <a href={s.to} className="btn btn-primary btn-sm">Open Step →</a>
          </div>
        ))}
      </div>
    </div>
  );
}
