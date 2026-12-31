import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  Flame,
  Globe,
  Instagram,
  Moon,
  Search,
  Send,
  ShieldCheck,
  Sun,
  Users,
} from "lucide-react";
import { fetchDashboard, fetchProjects, sendTestTrackerPing } from "./api/client";
import type { DashboardPayload, ProjectInfo } from "./api/types";
import { ActivityHeatmap } from "./components/ActivityHeatmap";
import { AudienceAndFormats } from "./components/AudienceAndFormats";
import { EChartBox } from "./components/EChartBox";
import { KpiCard } from "./components/KpiCard";
import { PostLifecyclePanel } from "./components/PostLifecyclePanel";
import { SeoPanel } from "./components/SeoPanel";
import { useI18n } from "./i18n/useI18n";

type TabId = "overview" | "heatmap" | "posts" | "seo" | "audience";

export default function App() {
  const { lang, setLang, t } = useI18n();
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [projects, setProjects] = useState<ProjectInfo[]>([]);
  const [projectId, setProjectId] = useState<string>("edouard-camians");
  const [days, setDays] = useState<number>(30);
  const [tab, setTab] = useState<TabId>("overview");
  const [dashboard, setDashboard] = useState<DashboardPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showTestPing = useMemo(() => {
    if (typeof window === "undefined") return false;
    const host = window.location.hostname;
    const qs = new URLSearchParams(window.location.search);
    return host === "localhost" || host === "127.0.0.1" || qs.get("debug") === "1";
  }, []);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    fetchProjects()
      .then((list) => {
        setProjects(list);
        if (list.length > 0 && !list.some((p) => p.id === projectId)) {
          setProjectId(list[0].id);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchDashboard(projectId, days);
      setDashboard(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }, [projectId, days]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleTestPing = async () => {
    try {
      await sendTestTrackerPing(projectId, projectId === "edouard-camians" ? "/vystavy" : "/analytics");
      setToast(t.testPingSuccess);
      await loadDashboard();
      setTimeout(() => setToast(null), 3500);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  };

  const isDark = theme === "dark";

  const dailyTrafficOption = useMemo(() => {
    if (!dashboard) return {};
    const textColor = isDark ? "#94a3b8" : "#475569";
    const splitColor = isDark ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.08)";
    const seriesSpec = [
      { key: "google", label: t.sources.google, color: "#38bdf8" },
      { key: "instagram", label: t.sources.instagram, color: "#ec4899" },
      { key: "seznam", label: t.sources.seznam, color: "#f97316" },
      { key: "direct", label: t.sources.direct, color: "#34d399" },
      { key: "facebook", label: t.sources.facebook, color: "#818cf8" },
    ] as const;

    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "axis",
        backgroundColor: isDark ? "#0f172a" : "#ffffff",
        borderColor: isDark ? "#334155" : "#cbd5e1",
        textStyle: { color: isDark ? "#f1f5f9" : "#0f172a" },
      },
      legend: { top: 0, textStyle: { color: textColor } },
      grid: { top: 40, right: 16, bottom: 28, left: 42 },
      xAxis: {
        type: "category",
        data: dashboard.daily_web.map((d) => d.date.slice(5)),
        axisLabel: { color: textColor },
      },
      yAxis: {
        type: "value",
        axisLabel: { color: textColor },
        splitLine: { lineStyle: { color: splitColor } },
      },
      series: seriesSpec.map((s) => ({
        name: s.label,
        type: "line",
        stack: "visits",
        smooth: true,
        symbol: "none",
        lineStyle: { width: 1.8, color: s.color },
        areaStyle: { opacity: 0.25, color: s.color },
        data: dashboard.daily_web.map((d) => d[s.key]),
      })),
    };
  }, [dashboard, isDark, t.sources]);

  const sourcesDonutOption = useMemo(() => {
    if (!dashboard) return {};
    const colorMap: Record<string, string> = {
      google: "#38bdf8",
      instagram: "#ec4899",
      seznam: "#f97316",
      direct: "#34d399",
      facebook: "#818cf8",
      other: "#94a3b8",
    };
    return {
      backgroundColor: "transparent",
      tooltip: {
        trigger: "item",
        backgroundColor: isDark ? "#0f172a" : "#ffffff",
        borderColor: isDark ? "#334155" : "#cbd5e1",
        textStyle: { color: isDark ? "#f1f5f9" : "#0f172a" },
      },
      legend: {
        bottom: 0,
        textStyle: { color: isDark ? "#94a3b8" : "#475569", fontSize: 12 },
      },
      series: [
        {
          type: "pie",
          radius: ["48%", "74%"],
          center: ["50%", "44%"],
          itemStyle: {
            borderRadius: 6,
            borderColor: isDark ? "#131f37" : "#ffffff",
            borderWidth: 2,
          },
          label: { show: false },
          data: dashboard.sources.map((s) => ({
            name: t.sources[s.source as keyof typeof t.sources] || s.source,
            value: s.visits,
            itemStyle: { color: colorMap[s.source] || "#64748b" },
          })),
        },
      ],
    };
  }, [dashboard, isDark, t.sources]);

  const fmtPct = (v: number | null) =>
    v === null ? undefined : `${v >= 0 ? "+" : ""}${v}% ${t.kpi.vsPrev}`;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark">MZ</div>
            <div>
              <div className="brand-title">MZAPDataAnalytics</div>
              <div className="brand-sub">{t.subtitle}</div>
            </div>
          </div>

          <div className="controls">
            <select
              aria-label="Project selector"
              className="select-box"
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.domain})
                </option>
              ))}
            </select>

            <div className="seg-group">
              {[7, 14, 30, 60].map((d) => (
                <button
                  key={d}
                  type="button"
                  className={`seg-btn ${days === d ? "active" : ""}`}
                  onClick={() => setDays(d)}
                >
                  {t.daysLabel(d)}
                </button>
              ))}
            </div>

            {showTestPing && (
              <button type="button" className="btn btn-primary" onClick={handleTestPing}>
                <Send size={14} />
                {t.testPingBtn}
              </button>
            )}

            <div className="seg-group">
              {(["cs", "en"] as const).map((code) => (
                <button
                  key={code}
                  type="button"
                  className={`seg-btn ${lang === code ? "active" : ""}`}
                  onClick={() => setLang(code)}
                >
                  {code.toUpperCase()}
                </button>
              ))}
            </div>

            <button
              type="button"
              className="btn"
              aria-label="Toggle theme"
              onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
            >
              {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
            </button>
          </div>
        </div>
      </header>

      <nav className="nav-bar">
        {(
          [
            ["overview", t.tabs.overview, <BarChart3 size={15} key="i" />],
            ["heatmap", t.tabs.heatmap, <Flame size={15} key="i" />],
            ["posts", t.tabs.posts, <Instagram size={15} key="i" />],
            ["seo", t.tabs.seo, <Search size={15} key="i" />],
            ["audience", t.tabs.audience, <Users size={15} key="i" />],
          ] as [TabId, string, React.ReactNode][]
        ).map(([id, label, icon]) => (
          <button
            key={id}
            type="button"
            className={`nav-tab ${tab === id ? "active" : ""}`}
            onClick={() => setTab(id)}
          >
            {icon}
            {label}
          </button>
        ))}
      </nav>

      <main className="main-content">
        <div className="privacy-bar">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <ShieldCheck size={17} />
            <span>{t.privacyBanner}</span>
          </div>
          {dashboard && (
            <span style={{ opacity: 0.85 }}>
              {dashboard.project.domain} • UTC+{dashboard.tz_offset_hours}
            </span>
          )}
        </div>

        {error && (
          <div className="error-box">
            <strong>{t.apiErrorTitle}</strong>
            <p style={{ margin: "6px 0 4px", fontSize: 13 }}>{error}</p>
            <p style={{ margin: 0, fontSize: 12.5, opacity: 0.85 }}>{t.apiErrorHint}</p>
          </div>
        )}

        {loading && !dashboard ? (
          <div className="card">{t.loading}</div>
        ) : dashboard ? (
          <>
            <section className="kpi-grid">
              <KpiCard
                title={t.kpi.webVisits}
                value={dashboard.kpis.web_visits.toLocaleString()}
                icon={<Globe size={18} />}
                badgeText={fmtPct(dashboard.kpis.web_visits_change_pct)}
                badgeTone={
                  (dashboard.kpis.web_visits_change_pct ?? 0) >= 0 ? "green" : "rose"
                }
              />
              <KpiCard
                title={t.kpi.igReferrals}
                value={dashboard.kpis.ig_web_referrals.toLocaleString()}
                icon={<Instagram size={18} />}
                badgeText={`${dashboard.kpis.ig_web_share_pct}%`}
                badgeTone="violet"
                subtext={t.kpi.ofAllVisits}
              />
              <KpiCard
                title={t.kpi.seoClicks}
                value={dashboard.kpis.seo_clicks.toLocaleString()}
                icon={<Search size={18} />}
                badgeText={`CTR ${dashboard.kpis.seo_avg_ctr_pct}%`}
                badgeTone="blue"
                subtext={`${dashboard.kpis.seo_impressions.toLocaleString()} ${t.kpi.impressions}`}
              />
              <KpiCard
                title={t.kpi.igPerformance}
                value={dashboard.kpis.ig_views.toLocaleString()}
                icon={<Activity size={18} />}
                badgeText={`+${dashboard.kpis.ig_followers_delta} ${t.kpi.followers}`}
                badgeTone="amber"
                subtext={`${dashboard.kpis.ig_interactions.toLocaleString()} ${t.kpi.interactions} · ${dashboard.kpis.ig_saved.toLocaleString()} ${t.kpi.saved}`}
              />
            </section>

            {tab === "overview" && (
              <>
                <div className="grid-3-2">
                  <div className="card">
                    <div className="card-header">
                      <div>
                        <h2 className="card-title">{t.charts.dailyTrafficTitle}</h2>
                        <p className="card-subtitle">{t.charts.dailyTrafficSub}</p>
                      </div>
                    </div>
                    <EChartBox option={dailyTrafficOption} height={300} theme={theme} />
                  </div>

                  <div className="card">
                    <div className="card-header">
                      <div>
                        <h2 className="card-title">{t.charts.sourcesTitle}</h2>
                        <p className="card-subtitle">{t.charts.sourcesSub}</p>
                      </div>
                    </div>
                    <EChartBox option={sourcesDonutOption} height={300} theme={theme} />
                  </div>
                </div>

                <div className="grid-2">
                  <div className="card">
                    <div className="card-header">
                      <h3 className="card-title">{t.charts.topPages}</h3>
                    </div>
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>URL</th>
                            <th className="num">{t.charts.visits}</th>
                            <th className="num">{t.charts.fromIg}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {dashboard.top_pages.map((p) => (
                            <tr key={p.path}>
                              <td>
                                <code>{p.path}</code>
                              </td>
                              <td className="num">{p.visits.toLocaleString()}</td>
                              <td className="num">
                                <span className="badge badge-violet">{p.ig_visits}</span>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  <div className="card">
                    <div className="card-header">
                      <h3 className="card-title">{t.charts.devicesTitle}</h3>
                    </div>
                    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                      {dashboard.devices.map((d) => (
                        <div key={d.device}>
                          <div
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              fontSize: 13,
                              marginBottom: 6,
                            }}
                          >
                            <strong>
                              {t.devices[d.device as keyof typeof t.devices] || d.device}
                            </strong>
                            <span>
                              {d.visits.toLocaleString()} ({d.share_pct}%)
                            </span>
                          </div>
                          <div
                            style={{
                              height: 10,
                              borderRadius: 999,
                              background: "var(--bg-elevated)",
                              overflow: "hidden",
                            }}
                          >
                            <div
                              style={{
                                width: `${d.share_pct}%`,
                                height: "100%",
                                borderRadius: 999,
                                background: "linear-gradient(90deg, #38bdf8, #818cf8)",
                              }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </>
            )}

            {tab === "heatmap" && <ActivityHeatmap heatmaps={dashboard.heatmaps} theme={theme} />}
            {tab === "posts" && <PostLifecyclePanel posts={dashboard.posts} theme={theme} />}
            {tab === "seo" && <SeoPanel seo={dashboard.seo} theme={theme} />}
            {tab === "audience" && (
              <AudienceAndFormats audience={dashboard.audience} theme={theme} />
            )}
          </>
        ) : null}
      </main>

      {toast && (
        <div className="toast">
          <ShieldCheck size={16} color="var(--emerald)" />
          <span>{toast}</span>
        </div>
      )}
    </div>
  );
}
