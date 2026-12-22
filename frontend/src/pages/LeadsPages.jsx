import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Plus, RefreshCw, Search, Sparkles } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, ScoreBar, StatusBadge } from "../components/UI";

export function LeadDiscoveryPage() {
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const [csvText, setCsvText] = useState("company_name,domain,industry,employee_count,first_name,last_name,email,job_title,pain_point\nSample Corp,samplecorp.example,SaaS,150,Jordan,Lee,jordan.lee@samplecorp.example,Head of Talent,Disorganized candidate screening workflows");
  const { showToast } = useToast();

  const runDiscovery = async () => {
    setRunning(true);
    try {
      const res = await api.post("/agents/run/lead-discovery/");
      setResult(res.data.result);
      showToast("Discovery & deterministic scoring complete", "success");
    } catch (err) {
      showToast(err.response?.data?.detail || "Discovery failed", "error");
    } finally {
      setRunning(false);
    }
  };

  const importCsv = async () => {
    try {
      const res = await api.post("/leads/import-csv/", { csv_text: csvText });
      showToast(`CSV imported: ${res.data.created} created, ${res.data.duplicates} duplicates skipped`, "success");
    } catch (err) {
      showToast("CSV import failed", "error");
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Lead Discovery</h1>
          <p className="page-subtitle">Discover fictional ICP-matched accounts or import via CSV through the unified intake pipeline.</p>
        </div>
        <button className="btn btn-primary" onClick={runDiscovery} disabled={running}>
          <Sparkles size={14} /> {running ? "Discovering..." : "Run Lead Discovery Agent"}
        </button>
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-title">Agent Discovery Result</div>
          {result ? (
            <pre style={{ background: "#f8fafc", padding: 12, borderRadius: 8, fontSize: 12 }}>{JSON.stringify(result, null, 2)}</pre>
          ) : (
            <p style={{ color: "#64748b", fontSize: 13 }}>Runs duplicate detection, suppression checks, enrichment, and 0–100 deterministic scoring on every candidate.</p>
          )}
        </div>
        <div className="card">
          <div className="card-title">CSV Import (Fictional Records)</div>
          <textarea className="textarea" rows={5} value={csvText} onChange={(e) => setCsvText(e.target.value)} style={{ fontFamily: "monospace", fontSize: 12 }} />
          <button className="btn btn-secondary btn-sm" style={{ marginTop: 10 }} onClick={importCsv}>
            <Plus size={14} /> Import Through Unified Intake
          </button>
        </div>
      </div>
    </div>
  );
}

export function LeadManagementPage() {
  const [leads, setLeads] = useState([]);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const { showToast } = useToast();

  const load = () => {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (statusFilter) params.set("status", statusFilter);
    api.get(`/leads/?${params.toString()}`).then((r) => setLeads(r.data || []));
  };
  useEffect(() => { load(); }, [statusFilter]);

  const rescoreAll = async () => {
    await api.post("/agents/run/lead-scoring/");
    showToast("All leads rescored deterministically", "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Lead Management</h1>
          <p className="page-subtitle">Unified lead table with deterministic scores, DNC flags, and explainable rationale.</p>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={rescoreAll}>
          <RefreshCw size={14} /> Rescore All
        </button>
      </div>

      <div className="card" style={{ marginBottom: 16, display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
        <div style={{ position: "relative", flex: 1, minWidth: 220 }}>
          <Search size={14} style={{ position: "absolute", left: 10, top: 10, color: "#94a3b8" }} />
          <input className="input" style={{ paddingLeft: 32 }} placeholder="Search company, contact, or email..." value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && load()} />
        </div>
        <select className="select" style={{ width: 180 }} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="qualified">Qualified</option>
          <option value="handoff">Human Handoff</option>
          <option value="suppressed">Suppressed / DNC</option>
          <option value="disqualified">Disqualified</option>
        </select>
        <button className="btn btn-primary btn-sm" onClick={load}>Filter</button>
      </div>

      <div className="card">
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Contact</th><th>Company</th><th>Industry / Size</th><th>Score</th><th>Status</th><th></th></tr>
            </thead>
            <tbody>
              {leads.map((l) => (
                <tr key={l.id}>
                  <td>
                    <div style={{ fontWeight: 600 }}>{l.contact.full_name}</div>
                    <div style={{ fontSize: 11, color: "#64748b" }}>{l.contact.job_title} · {l.contact.email}</div>
                  </td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{l.company.name}</div>
                    <div style={{ fontSize: 11, color: "#64748b" }}>{l.company.domain}</div>
                  </td>
                  <td>{l.company.industry} · {l.company.employee_count}</td>
                  <td><ScoreBar score={l.score} /></td>
                  <td><StatusBadge value={l.status} /></td>
                  <td><Link to={`/leads/${l.id}`} className="btn btn-secondary btn-sm">Explain →</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function LeadDetailPage() {
  const { id } = useParams();
  const [lead, setLead] = useState(null);

  useEffect(() => {
    api.get(`/leads/${id}/`).then((r) => setLead(r.data));
  }, [id]);

  if (!lead) return <div className="card">Loading lead explanation...</div>;
  const sd = lead.score_detail || {};
  const breakdown = [
    ["Industry Fit", sd.industry_fit ?? 0, 25, sd.breakdown_notes?.industry],
    ["Company Size Fit", sd.company_size_fit ?? 0, 20, sd.breakdown_notes?.size],
    ["Job Title Relevance", sd.job_title_relevance ?? 0, 15, sd.breakdown_notes?.title],
    ["Pain Point Relevance", sd.pain_point_relevance ?? 0, 20, sd.breakdown_notes?.pain_point],
    ["Buying Signal Strength", sd.buying_signal_strength ?? 0, 20, sd.breakdown_notes?.buying_signal],
  ];

  return (
    <div>
      <Link to="/leads" className="btn btn-secondary btn-sm" style={{ marginBottom: 14 }}>
        <ArrowLeft size={14} /> Back to Leads
      </Link>
      <div className="page-header">
        <div>
          <h1 className="page-title">{lead.contact.full_name} — {lead.company.name}</h1>
          <p className="page-subtitle">{lead.contact.job_title} · {lead.contact.email} (Fictional)</p>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <ScoreBar score={lead.score} />
          <StatusBadge value={lead.status} />
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="card-title">Plain-English Explanation</div>
        <p style={{ fontSize: 14, color: "#334155" }}>{lead.explanation}</p>
        {lead.pain_point && <p style={{ fontSize: 13, color: "#475569", marginTop: 8 }}><strong>Pain Point:</strong> {lead.pain_point}</p>}
      </div>

      <div className="card">
        <div className="card-title">Deterministic Score Breakdown (0–100)</div>
        <table>
          <thead><tr><th>Factor</th><th>Score</th><th>Why</th></tr></thead>
          <tbody>
            {breakdown.map(([label, val, max, note]) => (
              <tr key={label}>
                <td style={{ fontWeight: 600 }}>{label}</td>
                <td><strong>{val}</strong> / {max}</td>
                <td style={{ color: "#475569" }}>{note || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
