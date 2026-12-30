import { useMemo } from "react";
import { Lightbulb } from "lucide-react";
import type { DashboardPayload } from "../api/types";
import { useI18n } from "../i18n/useI18n";
import { EChartBox } from "./EChartBox";

interface SeoPanelProps {
  seo: DashboardPayload["seo"];
  theme: "dark" | "light";
}

export function SeoPanel({ seo, theme }: SeoPanelProps) {
  const { t } = useI18n();
  const isDark = theme === "dark";

  const option = useMemo(() => {
    const textColor = isDark ? "#94a3b8" : "#475569";
    const splitColor = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.08)";
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: isDark ? "#0f172a" : "#ffffff",
        borderColor: isDark ? "#334155" : "#cbd5e1",
        textStyle: { color: isDark ? "#f1f5f9" : "#0f172a" },
      },
      legend: { top: 0, textStyle: { color: textColor } },
      grid: { top: 40, right: 54, bottom: 28, left: 52 },
      xAxis: {
        type: "category",
        data: seo.daily.map((d) => d.date.slice(5)),
        axisLabel: { color: textColor },
      },
      yAxis: [
        {
          type: "value",
          name: t.seo.colClicks,
          axisLabel: { color: "#38bdf8" },
          splitLine: { lineStyle: { color: splitColor } },
        },
        {
          type: "value",
          name: t.seo.colImpressions,
          axisLabel: { color: "#a78bfa" },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: t.seo.colClicks,
          type: "bar",
          barMaxWidth: 16,
          itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] },
          data: seo.daily.map((d) => d.clicks),
        },
        {
          name: t.seo.colImpressions,
          type: "line",
          yAxisIndex: 1,
          smooth: true,
          symbol: "none",
          lineStyle: { width: 2.5, color: "#a78bfa" },
          data: seo.daily.map((d) => d.impressions),
        },
      ],
    };
  }, [isDark, seo.daily, t.seo]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">{t.seo.trendTitle}</h2>
            <p className="card-subtitle">{t.seo.trendSub}</p>
          </div>
        </div>
        <EChartBox option={option} height={300} theme={theme} />
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
              <Lightbulb size={18} color="var(--amber)" />
              <h3 className="card-title">{t.seo.oppTitle}</h3>
            </div>
            <p className="card-subtitle">{t.seo.oppSub}</p>
          </div>
        </div>
        {seo.opportunities.length === 0 ? (
          <p style={{ color: "var(--text-muted)", margin: 0 }}>{t.seo.noOpp}</p>
        ) : (
          <div className="opp-grid">
            {seo.opportunities.map((opp) => (
              <div key={opp.query} className="opp-card">
                <div style={{ display: "flex", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
                  <strong style={{ fontSize: 14 }}>{opp.query}</strong>
                  <span className="badge badge-green">
                    {t.seo.potentialClicks(opp.potential_extra_clicks ?? 0)}
                  </span>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                  {t.seo.colPos}: <strong>#{opp.avg_position}</strong> · {t.seo.colImpressions}:{" "}
                  <strong>{opp.impressions.toLocaleString()}</strong> · CTR: <strong>{opp.ctr_pct}%</strong>
                </div>
                <div style={{ fontSize: 12, color: "var(--accent)" }}>{opp.top_page}</div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{t.seo.oppTip}</div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">{t.seo.tableTitle}</h3>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t.seo.colQuery}</th>
                <th>{t.seo.colPage}</th>
                <th className="num">{t.seo.colClicks}</th>
                <th className="num">{t.seo.colImpressions}</th>
                <th className="num">{t.seo.colCtr}</th>
                <th className="num">{t.seo.colPos}</th>
              </tr>
            </thead>
            <tbody>
              {seo.top_queries.map((q) => (
                <tr key={q.query}>
                  <td>
                    <strong>{q.query}</strong>
                  </td>
                  <td style={{ color: "var(--text-muted)", fontSize: 12 }}>{q.top_page}</td>
                  <td className="num">{q.clicks.toLocaleString()}</td>
                  <td className="num">{q.impressions.toLocaleString()}</td>
                  <td className="num">{q.ctr_pct}%</td>
                  <td className="num">
                    <span
                      className={`badge ${
                        q.avg_position <= 3.5
                          ? "badge-green"
                          : q.avg_position <= 10
                            ? "badge-amber"
                            : "badge-rose"
                      }`}
                    >
                      #{q.avg_position}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
