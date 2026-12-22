import React from "react";

export function StatusBadge({ value }) {
  const v = (value || "").toLowerCase();
  let cls = "badge-neutral";
  if (["approved", "sent", "qualified", "active", "completed", "meeting_booked", "positive", "meeting_request", "success", "manual_completed"].includes(v)) {
    cls = "badge-success";
  } else if (["pending", "pending_approval", "awaiting_approval", "manual_task", "warning", "objection", "replied", "info_request", "draft"].includes(v)) {
    cls = "badge-warning";
  } else if (["blocked", "rejected", "suppressed", "do_not_contact", "unsubscribed", "bounced", "negative", "failed", "disqualified", "missed", "cancelled"].includes(v)) {
    cls = "badge-danger";
  } else if (["handoff", "interested", "meeting_requested", "info", "new"].includes(v)) {
    cls = "badge-info";
  }
  return <span className={`badge ${cls}`}>{(value || "—").replace(/_/g, " ")}</span>;
}

export function ScoreBar({ score = 0 }) {
  const color = score >= 80 ? "#059669" : score >= 65 ? "#2563eb" : score >= 45 ? "#d97706" : "#dc2626";
  return (
    <div className="score-bar">
      <div className="score-track">
        <div className="score-fill" style={{ width: `${Math.min(100, Math.max(0, score))}%`, background: color }} />
      </div>
      <strong style={{ fontSize: 12, color }}>{score}</strong>
    </div>
  );
}

export function MetricCard({ label, value, hint, icon: Icon, color = "#2563eb" }) {
  return (
    <div className="metric-card">
      <div className="metric-label">
        <span>{label}</span>
        {Icon && <Icon size={16} color={color} />}
      </div>
      <div className="metric-value">{value}</div>
      {hint && <div className="metric-hint">{hint}</div>}
    </div>
  );
}

export function EmptyState({ icon: Icon, title, subtitle }) {
  return (
    <div className="empty-state">
      {Icon && <Icon size={32} style={{ opacity: 0.4, marginBottom: 8 }} />}
      <div style={{ fontWeight: 600, color: "#334155", marginBottom: 4 }}>{title}</div>
      {subtitle && <div style={{ fontSize: 12 }}>{subtitle}</div>}
    </div>
  );
}

export function FictionalBanner() {
  return (
    <div className="banner-fictional">
      <strong>Simulation Safe Mode:</strong> All companies, contacts, emails, LinkedIn tasks, calls, and meetings in the HireFlow AI workspace are fictional. Zero real outreach is ever sent.
    </div>
  );
}
