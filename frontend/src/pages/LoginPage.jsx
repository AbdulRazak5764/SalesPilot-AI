import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function LoginPage() {
  const [email, setEmail] = useState("owner@hireflow.example");
  const [password, setPassword] = useState("SalesPilot123!");
  const [submitting, setSubmitting] = useState(false);
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await login(email, password);
      showToast("Welcome to SalesPilot AI", "success");
      navigate("/");
    } catch (err) {
      showToast(err.response?.data?.detail || "Invalid credentials", "error");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div style={{ display: "flex", alignItems: "center", gap: 12, marginBottom: 22 }}>
          <div className="brand-mark" style={{ width: 42, height: 42, fontSize: 18 }}>S</div>
          <div>
            <h1 style={{ fontSize: 20, fontWeight: 800, letterSpacing: "-0.02em" }}>SalesPilot AI</h1>
            <p style={{ fontSize: 12, color: "#64748b" }}>Autonomous Multi-Agent B2B Sales Platform</p>
          </div>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label className="label">Work Email</label>
            <input className="input" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          </div>
          <div className="field">
            <label className="label">Password</label>
            <input className="input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
          </div>
          <button className="btn btn-primary" style={{ width: "100%", marginTop: 6, padding: "10px 14px" }} disabled={submitting}>
            <Lock size={14} /> {submitting ? "Signing in..." : "Sign in to Workspace"}
          </button>
        </form>

        <div style={{ marginTop: 18, padding: 12, background: "#f8fafc", borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12, color: "#475569" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 600, color: "#0f172a", marginBottom: 4 }}>
            <ShieldCheck size={14} color="#059669" /> Demo Credentials (Fictional Workspace)
          </div>
          <div>Owner: <code>owner@hireflow.example</code> / <code>SalesPilot123!</code></div>
          <div>Rep: <code>rep@hireflow.example</code> / <code>SalesPilot123!</code></div>
        </div>
      </div>
    </div>
  );
}
