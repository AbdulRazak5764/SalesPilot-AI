import React, { useEffect, useState } from "react";
import { CheckCircle2, Plus, Sparkles, Target } from "lucide-react";
import api from "../services/api";
import { useToast } from "../context/ToastContext";
import { FictionalBanner, StatusBadge } from "../components/UI";

export function BusinessProfilePage() {
  const [form, setForm] = useState({});
  const { showToast } = useToast();

  useEffect(() => {
    api.get("/business/").then((r) => setForm(r.data || {})).catch(() => {});
  }, []);

  const save = async (e) => {
    e.preventDefault();
    await api.put("/business/", form);
    showToast("Business profile saved", "success");
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Business Profile</h1>
          <p className="page-subtitle">Define the B2B software business your AI agent team sells for.</p>
        </div>
      </div>
      <form className="card" onSubmit={save} style={{ maxWidth: 760 }}>
        <div className="grid-2">
          <div className="field">
            <label className="label">Business Name</label>
            <input className="input" value={form.name || ""} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="field">
            <label className="label">Industry</label>
            <input className="input" value={form.industry || ""} onChange={(e) => setForm({ ...form, industry: e.target.value })} />
          </div>
        </div>
        <div className="grid-2">
          <div className="field">
            <label className="label">Website (Fictional)</label>
            <input className="input" value={form.website || ""} onChange={(e) => setForm({ ...form, website: e.target.value })} />
          </div>
          <div className="field">
            <label className="label">Target Region</label>
            <input className="input" value={form.target_region || ""} onChange={(e) => setForm({ ...form, target_region: e.target.value })} />
          </div>
        </div>
        <div className="field">
          <label className="label">Tagline</label>
          <input className="input" value={form.tagline || ""} onChange={(e) => setForm({ ...form, tagline: e.target.value })} />
        </div>
        <div className="field">
          <label className="label">Description</label>
          <textarea className="textarea" rows={3} value={form.description || ""} onChange={(e) => setForm({ ...form, description: e.target.value })} />
        </div>
        <div className="field">
          <label className="label">Value Proposition</label>
          <textarea className="textarea" rows={2} value={form.value_proposition || ""} onChange={(e) => setForm({ ...form, value_proposition: e.target.value })} />
        </div>
        <button className="btn btn-primary" type="submit">Save Profile</button>
      </form>
    </div>
  );
}

export function KnowledgeBasePage() {
  const [facts, setFacts] = useState([]);
  const [sources, setSources] = useState([]);
  const [newFact, setNewFact] = useState({ fact_code: "", category: "capability", statement: "" });
  const { showToast } = useToast();

  const load = () => {
    api.get("/knowledge/facts/").then((r) => setFacts(r.data.results || r.data || []));
    api.get("/knowledge/sources/").then((r) => setSources(r.data.results || r.data || []));
  };
  useEffect(() => { load(); }, []);

  const addFact = async (e) => {
    e.preventDefault();
    try {
      await api.post("/knowledge/facts/", newFact);
      setNewFact({ fact_code: "", category: "capability", statement: "" });
      showToast("Approved knowledge fact added", "success");
      load();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not add fact", "error");
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">Product Knowledge Base</h1>
          <p className="page-subtitle">No-Invention Guardrail: outgoing messages may ONLY state facts approved here.</p>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div className="card">
          <div className="card-title">Add Approved Fact</div>
          <form onSubmit={addFact}>
            <div className="grid-2">
              <div className="field">
                <label className="label">Fact Code</label>
                <input className="input" placeholder="HF-005" value={newFact.fact_code} onChange={(e) => setNewFact({ ...newFact, fact_code: e.target.value })} required />
              </div>
              <div className="field">
                <label className="label">Category</label>
                <select className="select" value={newFact.category} onChange={(e) => setNewFact({ ...newFact, category: e.target.value })}>
                  <option value="capability">Capability</option>
                  <option value="workflow">Workflow</option>
                  <option value="feature">Feature</option>
                  <option value="constraint">Constraint</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label className="label">Approved Statement</label>
              <textarea className="textarea" rows={2} placeholder="Exact factual statement allowed in outreach..." value={newFact.statement} onChange={(e) => setNewFact({ ...newFact, statement: e.target.value })} required />
            </div>
            <button className="btn btn-primary btn-sm" type="submit"><Plus size={14} /> Add Approved Fact</button>
          </form>
        </div>

        <div className="card">
          <div className="card-title">Approved Sources</div>
          {sources.map((s) => (
            <div key={s.id} style={{ padding: "10px 0", borderBottom: "1px solid #f1f5f9" }}>
              <div style={{ fontWeight: 600 }}>{s.title}</div>
              <div style={{ fontSize: 12, color: "#64748b", marginTop: 2 }}>{s.content}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <div className="card-title">Approved Knowledge Facts ({facts.length})</div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Code</th><th>Category</th><th>Statement</th><th>Status</th></tr>
            </thead>
            <tbody>
              {facts.map((f) => (
                <tr key={f.id}>
                  <td><code>{f.fact_code}</code></td>
                  <td style={{ textTransform: "capitalize" }}>{f.category}</td>
                  <td>{f.statement}</td>
                  <td><StatusBadge value={f.is_approved ? "approved" : "pending"} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function MarketResearchPage() {
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null);
  const { showToast } = useToast();

  const runAgent = async () => {
    setRunning(true);
    try {
      const res = await api.post("/agents/run/market-research/");
      setResult(res.data.result);
      showToast("MarketResearchAgent completed", "success");
    } catch (err) {
      showToast(err.response?.data?.detail || "Agent failed", "error");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Market Research</h1>
          <p className="page-subtitle">Run MarketResearchAgent to analyze HireFlow AI's approved facts and propose an ICP.</p>
        </div>
        <button className="btn btn-primary" onClick={runAgent} disabled={running}>
          <Sparkles size={14} /> {running ? "Analyzing..." : "Run Market Research Agent"}
        </button>
      </div>
      <div className="card">
        <div className="card-title">Latest Research Output</div>
        {result ? (
          <pre style={{ background: "#f8fafc", padding: 14, borderRadius: 8, fontSize: 12, overflowX: "auto" }}>
            {JSON.stringify(result, null, 2)}
          </pre>
        ) : (
          <p style={{ color: "#64748b" }}>Click "Run Market Research Agent" to analyze the business profile and generate an ICP proposal grounded in approved facts.</p>
        )}
      </div>
    </div>
  );
}

export function ICPBuilderPage() {
  const [icps, setIcps] = useState([]);
  const { showToast } = useToast();

  const load = () => {
    api.get("/icp/").then((r) => setIcps(r.data.results || r.data || []));
  };
  useEffect(() => { load(); }, []);

  const approve = async (id) => {
    await api.post(`/icp/${id}/approve/`);
    showToast("ICP approved", "success");
    load();
  };

  return (
    <div>
      <FictionalBanner />
      <div className="page-header">
        <div>
          <h1 className="page-title">ICP Builder</h1>
          <p className="page-subtitle">Versioned Ideal Customer Profiles. Human approval is required before lead discovery runs.</p>
        </div>
      </div>

      <div className="grid-2">
        {icps.map((icp) => (
          <div className="card" key={icp.id}>
            <div className="card-title">
              <span style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <Target size={16} color="#2563eb" /> {icp.name} (v{icp.current_version})
              </span>
              <StatusBadge value={icp.status} />
            </div>
            <p style={{ fontSize: 13, color: "#475569", marginBottom: 12 }}>{icp.rationale}</p>
            <div style={{ fontSize: 12, marginBottom: 6 }}><strong>Industries:</strong> {(icp.target_industries || []).join(", ")}</div>
            <div style={{ fontSize: 12, marginBottom: 6 }}><strong>Company Size:</strong> {icp.company_size_min}–{icp.company_size_max} employees</div>
            <div style={{ fontSize: 12, marginBottom: 6 }}><strong>Buyer Personas:</strong> {(icp.buyer_personas || []).join(", ")}</div>
            <div style={{ fontSize: 12, marginBottom: 6 }}><strong>Pain Points:</strong> {(icp.pain_points || []).join(" · ")}</div>
            <div style={{ fontSize: 12, marginBottom: 12 }}><strong>Buying Signals:</strong> {(icp.buying_signals || []).join(" · ")}</div>
            {icp.status !== "approved" && (
              <button className="btn btn-success btn-sm" onClick={() => approve(icp.id)}>
                <CheckCircle2 size={14} /> Approve ICP
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
