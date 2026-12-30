import { useMemo, useState } from "react";
import { Flame, Globe } from "lucide-react";
import type { HeatmapsPayload } from "../api/types";
import { useI18n } from "../i18n/useI18n";
import { EChartBox } from "./EChartBox";

type MetricKey = "ig_delta_interactions" | "web_visits" | "ig_delta_likes" | "ig_delta_views";

interface ActivityHeatmapProps {
  heatmaps: HeatmapsPayload;
  theme: "dark" | "light";
}

export function ActivityHeatmap({ heatmaps, theme }: ActivityHeatmapProps) {
  const { t } = useI18n();
  const [metric, setMetric] = useState<MetricKey>("ig_delta_interactions");

  const data = heatmaps[metric];
  const maxVal = useMemo(() => Math.max(1, ...data.map((d) => d[2])), [data]);
  const isDark = theme === "dark";

  const hours = useMemo(() => Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`), []);
  const days = [...t.heatmap.daysShort];

  const option = useMemo(
    () => ({
      backgroundColor: "transparent",
      tooltip: {
        position: "top",
        backgroundColor: isDark ? "#0f172a" : "#ffffff",
        borderColor: isDark ? "#334155" : "#cbd5e1",
        textStyle: { color: isDark ? "#f1f5f9" : "#0f172a" },
        formatter: (params: { value: [number, number, number] }) => {
          const [hr, dow, val] = params.value;
          return `<strong>${days[dow]} ${hours[hr]}</strong><br/>${val.toLocaleString()}`;
        },
      },
      grid: { top: 16, right: 20, bottom: 56, left: 48 },
      xAxis: {
        type: "category",
        data: hours,
        splitArea: { show: true },
        axisLabel: { color: isDark ? "#94a3b8" : "#475569", interval: 1, fontSize: 11 },
      },
      yAxis: {
        type: "category",
        data: days,
        inverse: true,
        splitArea: { show: true },
        axisLabel: { color: isDark ? "#cbd5e1" : "#334155", fontWeight: 600 },
      },
      visualMap: {
        min: 0,
        max: maxVal,
        calculable: true,
        orient: "horizontal",
        left: "center",
        bottom: 4,
        textStyle: { color: isDark ? "#94a3b8" : "#475569" },
        inRange: {
          color:
            metric === "web_visits"
              ? isDark
                ? ["#0f172a", "#0369a1", "#0ea5e9", "#38bdf8", "#a5f3fc"]
                : ["#f1f5f9", "#bae6fd", "#38bdf8", "#0284c7", "#0c4a6e"]
              : isDark
                ? ["#131c31", "#4c1d95", "#7c3aed", "#ec4899", "#fbbf24"]
                : ["#f8fafc", "#ddd6fe", "#a78bfa", "#ec4899", "#f59e0b"],
        },
      },
      series: [
        {
          type: "heatmap",
          data,
          label: { show: false },
          itemStyle: {
            borderRadius: 4,
            borderColor: isDark ? "#0b1120" : "#ffffff",
            borderWidth: 2,
          },
          emphasis: {
            itemStyle: { shadowBlur: 10, shadowColor: "rgba(0,0,0,0.45)" },
          },
        },
      ],
    }),
    [data, days, hours, isDark, maxVal, metric],
  );

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">{t.heatmap.title}</h2>
            <p className="card-subtitle">{t.heatmap.subtitle}</p>
          </div>
          <div className="seg-group">
            {(
              [
                ["ig_delta_interactions", t.heatmap.metricInteractions],
                ["web_visits", t.heatmap.metricWeb],
                ["ig_delta_likes", t.heatmap.metricLikes],
                ["ig_delta_views", t.heatmap.metricViews],
              ] as [MetricKey, string][]
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`seg-btn ${metric === key ? "active" : ""}`}
                onClick={() => setMetric(key)}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
        <EChartBox option={option} height={360} theme={theme} />
      </div>

      <div className="grid-2">
        <div className="card">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Flame size={18} color="var(--amber)" />
            <h3 className="card-title">{t.heatmap.bestIgTitle}</h3>
          </div>
          <div className="slot-pills">
            {heatmaps.best_ig_slots.map((slot, idx) => (
              <div key={`${slot.day_of_week}-${slot.hour}`} className="slot-pill">
                <span className="badge badge-amber">#{idx + 1}</span>
                <strong>
                  {days[slot.day_of_week]} {String(slot.hour).padStart(2, "0")}:00
                </strong>
                <span style={{ color: "var(--text-muted)" }}>({slot.value.toLocaleString()} Δ)</span>
              </div>
            ))}
          </div>
        </div>

        <div className="card">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Globe size={18} color="var(--accent)" />
            <h3 className="card-title">{t.heatmap.bestWebTitle}</h3>
          </div>
          <div className="slot-pills">
            {heatmaps.best_web_slots.map((slot, idx) => (
              <div key={`${slot.day_of_week}-${slot.hour}`} className="slot-pill">
                <span className="badge badge-blue">#{idx + 1}</span>
                <strong>
                  {days[slot.day_of_week]} {String(slot.hour).padStart(2, "0")}:00
                </strong>
                <span style={{ color: "var(--text-muted)" }}>({slot.value.toLocaleString()})</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
