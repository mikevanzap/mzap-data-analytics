import { useMemo } from "react";
import type { DashboardPayload } from "../api/types";
import { useI18n } from "../i18n/useI18n";
import { EChartBox } from "./EChartBox";

interface AudienceAndFormatsProps {
  audience: DashboardPayload["audience"];
  theme: "dark" | "light";
}

export function AudienceAndFormats({ audience, theme }: AudienceAndFormatsProps) {
  const { t } = useI18n();
  const isDark = theme === "dark";

  const followersOption = useMemo(() => {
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
      grid: { top: 40, right: 54, bottom: 28, left: 54 },
      xAxis: {
        type: "category",
        data: audience.daily.map((d) => d.date.slice(5)),
        axisLabel: { color: textColor },
      },
      yAxis: [
        {
          type: "value",
          scale: true,
          name: t.audience.followers,
          axisLabel: { color: "#34d399" },
          splitLine: { lineStyle: { color: splitColor } },
        },
        {
          type: "value",
          name: t.audience.profileViews,
          axisLabel: { color: "#a78bfa" },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: t.audience.followers,
          type: "line",
          smooth: true,
          symbol: "none",
          lineStyle: { width: 3, color: "#34d399" },
          areaStyle: { color: "rgba(52, 211, 153, 0.14)" },
          data: audience.daily.map((d) => d.followers),
        },
        {
          name: t.audience.profileViews,
          type: "bar",
          yAxisIndex: 1,
          barMaxWidth: 14,
          itemStyle: { color: "rgba(167, 139, 250, 0.65)", borderRadius: [4, 4, 0, 0] },
          data: audience.daily.map((d) => d.profile_views),
        },
      ],
    };
  }, [audience.daily, isDark, t.audience]);

  const formatsOption = useMemo(() => {
    const textColor = isDark ? "#94a3b8" : "#475569";
    const splitColor = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.08)";
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        backgroundColor: isDark ? "#0f172a" : "#ffffff",
        borderColor: isDark ? "#334155" : "#cbd5e1",
        textStyle: { color: isDark ? "#f1f5f9" : "#0f172a" },
      },
      legend: { top: 0, textStyle: { color: textColor } },
      grid: { top: 40, right: 20, bottom: 28, left: 52 },
      xAxis: {
        type: "category",
        data: audience.formats.map((f) => f.media_type),
        axisLabel: { color: textColor, fontWeight: 600 },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: textColor },
        splitLine: { lineStyle: { color: splitColor } },
      },
      series: [
        {
          name: t.audience.avgLikes,
          type: "bar",
          itemStyle: { color: "#f472b6", borderRadius: [4, 4, 0, 0] },
          data: audience.formats.map((f) => f.avg_likes),
        },
        {
          name: t.audience.avgSaved,
          type: "bar",
          itemStyle: { color: "#fbbf24", borderRadius: [4, 4, 0, 0] },
          data: audience.formats.map((f) => f.avg_saved),
        },
        {
          name: t.audience.avgShares,
          type: "bar",
          itemStyle: { color: "#38bdf8", borderRadius: [4, 4, 0, 0] },
          data: audience.formats.map((f) => f.avg_shares),
        },
      ],
    };
  }, [audience.formats, isDark, t.audience]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">{t.audience.followersTitle}</h2>
            <p className="card-subtitle">{t.audience.followersSub}</p>
          </div>
        </div>
        <EChartBox option={followersOption} height={300} theme={theme} />
      </div>

      <div className="grid-2">
        <div className="card">
          <div className="card-header">
            <div>
              <h3 className="card-title">{t.audience.formatsTitle}</h3>
              <p className="card-subtitle">{t.audience.formatsSub}</p>
            </div>
          </div>
          <EChartBox option={formatsOption} height={270} theme={theme} />
        </div>

        <div className="card">
          <div className="card-header">
            <h3 className="card-title">{t.audience.formatsTitle}</h3>
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>{t.posts.colFormat}</th>
                  <th className="num">{t.audience.postsCount}</th>
                  <th className="num">{t.audience.avgViews}</th>
                  <th className="num">{t.audience.avgLikes}</th>
                  <th className="num">{t.audience.avgSaved}</th>
                  <th className="num">{t.posts.colEr}</th>
                </tr>
              </thead>
              <tbody>
                {audience.formats.map((f) => (
                  <tr key={f.media_type}>
                    <td>
                      <strong>{f.media_type}</strong>
                    </td>
                    <td className="num">{f.posts_count}</td>
                    <td className="num">{f.avg_views.toLocaleString()}</td>
                    <td className="num">{f.avg_likes.toLocaleString()}</td>
                    <td className="num">{f.avg_saved.toLocaleString()}</td>
                    <td className="num">
                      <span className="badge badge-green">{f.avg_engagement_rate_pct}%</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
