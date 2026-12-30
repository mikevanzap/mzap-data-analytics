import type { ReactNode } from "react";

interface KpiCardProps {
  title: string;
  value: string;
  icon: ReactNode;
  badgeText?: string;
  badgeTone?: "green" | "blue" | "violet" | "amber" | "rose";
  subtext?: string;
}

export function KpiCard({
  title,
  value,
  icon,
  badgeText,
  badgeTone = "blue",
  subtext,
}: KpiCardProps) {
  return (
    <div className="card">
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <span style={{ fontSize: 13, fontWeight: 600, color: "var(--text-muted)" }}>{title}</span>
        <span style={{ color: "var(--accent)", display: "inline-flex" }}>{icon}</span>
      </div>
      <div className="kpi-value">{value}</div>
      <div className="kpi-meta">
        {badgeText && <span className={`badge badge-${badgeTone}`}>{badgeText}</span>}
        {subtext && <span>{subtext}</span>}
      </div>
    </div>
  );
}
