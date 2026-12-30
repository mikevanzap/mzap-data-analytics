import type { DashboardPayload, PostLifecyclePayload, ProjectInfo } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "";

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { Accept: "application/json" },
    credentials: "omit",
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`HTTP ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export async function fetchProjects(): Promise<ProjectInfo[]> {
  const data = await getJson<{ projects: ProjectInfo[] }>("/api/projects");
  return data.projects;
}

export async function fetchDashboard(
  projectId: string,
  days: number,
  tzOffset = 1,
): Promise<DashboardPayload> {
  const params = new URLSearchParams({
    project_id: projectId,
    days: String(days),
    tz_offset: String(tzOffset),
  });
  return getJson<DashboardPayload>(`/api/dashboard?${params.toString()}`);
}

export async function fetchPostLifecycle(
  postId: string,
  tzOffset = 1,
): Promise<PostLifecyclePayload> {
  const params = new URLSearchParams({ tz_offset: String(tzOffset) });
  return getJson<PostLifecyclePayload>(
    `/api/posts/${encodeURIComponent(postId)}/lifecycle?${params.toString()}`,
  );
}

export async function sendTestTrackerPing(projectId: string, path: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/collect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "omit",
    body: JSON.stringify({
      project_id: projectId,
      path,
      referrer_host: "l.instagram.com",
      utm_source: "instagram",
      utm_medium: "bio",
      utm_campaign: "dashboard-live-test",
      device_type: "mobile",
    }),
  });
  if (!res.ok) {
    throw new Error(`Collect ping failed: HTTP ${res.status}`);
  }
}
