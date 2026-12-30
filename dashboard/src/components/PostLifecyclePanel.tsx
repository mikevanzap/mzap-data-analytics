import { useEffect, useMemo, useState } from "react";
import { ArrowUpRight, Sparkles } from "lucide-react";
import { fetchPostLifecycle } from "../api/client";
import type { PostLifecyclePayload, SocialPostSummary } from "../api/types";
import { useI18n } from "../i18n/useI18n";
import { EChartBox } from "./EChartBox";

interface PostLifecyclePanelProps {
  posts: SocialPostSummary[];
  theme: "dark" | "light";
}

export function PostLifecyclePanel({ posts, theme }: PostLifecyclePanelProps) {
  const { t } = useI18n();
  const [selectedId, setSelectedId] = useState<string>(posts[0]?.id ?? "");
  const [mode, setMode] = useState<"delta" | "cumulative">("delta");
  const [lifecycle, setLifecycle] = useState<PostLifecyclePayload | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (posts.length > 0 && !posts.some((p) => p.id === selectedId)) {
      setSelectedId(posts[0].id);
    }
  }, [posts, selectedId]);

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    setLoading(true);
    fetchPostLifecycle(selectedId)
      .then((res) => {
        if (active) setLifecycle(res);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedId]);

  const isDark = theme === "dark";

  const chartOption = useMemo(() => {
    const pts = lifecycle?.points ?? [];
    const labels = pts.map((p) => `+${p.hour_since_publish}h (${p.local_label})`);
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
      legend: {
        top: 0,
        textStyle: { color: textColor },
      },
      grid: { top: 42, right: 56, bottom: 32, left: 52 },
      xAxis: {
        type: "category",
        data: labels,
        axisLabel: { color: textColor, fontSize: 11 },
      },
      yAxis: [
        {
          type: "value",
          name: mode === "delta" ? "Δ IG" : "IG Total",
          axisLabel: { color: textColor },
          splitLine: { lineStyle: { color: splitColor } },
        },
        {
          type: "value",
          name: t.posts.igClicksSeries,
          axisLabel: { color: "#34d399" },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: mode === "delta" ? "Δ Likes" : t.posts.colLikes,
          type: "line",
          smooth: true,
          symbol: "none",
          data: pts.map((p) => (mode === "delta" ? p.delta_likes : p.likes)),
          lineStyle: { width: 2.5, color: "#f472b6" },
          areaStyle: { color: "rgba(244, 114, 182, 0.14)" },
        },
        {
          name: mode === "delta" ? "Δ Views (÷10)" : `${t.posts.colViews} (÷10)`,
          type: "line",
          smooth: true,
          symbol: "none",
          data: pts.map((p) => Math.round((mode === "delta" ? p.delta_views : p.views) / 10)),
          lineStyle: { width: 2.5, color: "#38bdf8" },
        },
        {
          name: t.posts.igClicksSeries,
          type: "bar",
          yAxisIndex: 1,
          barMaxWidth: 14,
          itemStyle: { color: "#34d399", borderRadius: [4, 4, 0, 0] },
          data: pts.map((p) => p.ig_web_visits),
        },
      ],
    };
  }, [isDark, lifecycle, mode, t.posts]);

  const badgeTone = (mediaType: string) => {
    if (mediaType === "REELS") return "violet";
    if (mediaType === "CAROUSEL_ALBUM") return "blue";
    return "amber";
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <div>
            <h2 className="card-title">{t.posts.lifecycleTitle}</h2>
            <p className="card-subtitle">
              {lifecycle ? lifecycle.post.title_excerpt : t.posts.lifecycleSub}
            </p>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
            {lifecycle && (
              <span className="badge badge-green">
                <Sparkles size={13} />
                {t.posts.correlatedVisits}: {lifecycle.correlated_ig_web_visits}
              </span>
            )}
            <div className="seg-group">
              <button
                type="button"
                className={`seg-btn ${mode === "delta" ? "active" : ""}`}
                onClick={() => setMode("delta")}
              >
                {t.posts.modeDelta}
              </button>
              <button
                type="button"
                className={`seg-btn ${mode === "cumulative" ? "active" : ""}`}
                onClick={() => setMode("cumulative")}
              >
                {t.posts.modeCumulative}
              </button>
            </div>
          </div>
        </div>
        {loading && !lifecycle ? (
          <p style={{ color: "var(--text-muted)" }}>{t.loading}</p>
        ) : (
          <EChartBox option={chartOption} height={330} theme={theme} />
        )}
      </div>

      <div className="card">
        <div className="card-header">
          <div>
            <h3 className="card-title">{t.posts.listTitle}</h3>
            <p className="card-subtitle">{t.posts.listSub}</p>
          </div>
        </div>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>{t.posts.colPost}</th>
                <th>{t.posts.colFormat}</th>
                <th className="num">{t.posts.colViews}</th>
                <th className="num">{t.posts.colLikes}</th>
                <th className="num">{t.posts.colComments}</th>
                <th className="num">{t.posts.colSaved}</th>
                <th className="num">{t.posts.colShares}</th>
                <th className="num">{t.posts.colEr}</th>
              </tr>
            </thead>
            <tbody>
              {posts.map((post) => (
                <tr
                  key={post.id}
                  onClick={() => setSelectedId(post.id)}
                  className={post.id === selectedId ? "selected-row" : ""}
                  style={{ cursor: "pointer" }}
                >
                  <td>
                    <div className="truncate" title={post.title_excerpt} style={{ fontWeight: 600 }}>
                      {post.title_excerpt}
                    </div>
                    <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 2 }}>
                      {post.published_at.slice(0, 16)} UTC
                      {post.permalink && (
                        <>
                          {" · "}
                          <a
                            href={post.permalink}
                            target="_blank"
                            rel="noreferrer"
                            onClick={(e) => e.stopPropagation()}
                            style={{ color: "var(--accent)", textDecoration: "none" }}
                          >
                            IG <ArrowUpRight size={11} style={{ verticalAlign: "middle" }} />
                          </a>
                        </>
                      )}
                    </div>
                  </td>
                  <td>
                    <span className={`badge badge-${badgeTone(post.media_type)}`}>
                      {post.media_type}
                    </span>
                  </td>
                  <td className="num">{post.views.toLocaleString()}</td>
                  <td className="num">{post.likes.toLocaleString()}</td>
                  <td className="num">{post.comments.toLocaleString()}</td>
                  <td className="num">{post.saved.toLocaleString()}</td>
                  <td className="num">{post.shares.toLocaleString()}</td>
                  <td className="num">
                    <strong>{post.engagement_rate_pct}%</strong>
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
