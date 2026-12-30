export interface ProjectInfo {
  id: string;
  name: string;
  domain: string;
  default_lang: string;
  gsc_site_url: string | null;
  ig_account_id: string | null;
  fb_page_id: string | null;
  created_at: string;
}

export interface DashboardKpis {
  web_visits: number;
  web_visits_change_pct: number | null;
  ig_web_referrals: number;
  ig_web_share_pct: number;
  seo_clicks: number;
  seo_clicks_change_pct: number | null;
  seo_impressions: number;
  seo_avg_ctr_pct: number;
  ig_views: number;
  ig_interactions: number;
  ig_saved: number;
  ig_followers: number;
  ig_followers_delta: number;
}

export interface DailyWebPoint {
  date: string;
  total: number;
  instagram: number;
  google: number;
  seznam: number;
  facebook: number;
  direct: number;
  other: number;
}

export interface SourceItem {
  source: string;
  visits: number;
  share_pct: number;
}

export interface DeviceItem {
  device: string;
  visits: number;
  share_pct: number;
}

export interface TopPageItem {
  path: string;
  visits: number;
  ig_visits: number;
}

export interface BestSlot {
  day_of_week: number;
  hour: number;
  value: number;
}

export interface HeatmapsPayload {
  web_visits: [number, number, number][];
  ig_delta_likes: [number, number, number][];
  ig_delta_views: [number, number, number][];
  ig_delta_interactions: [number, number, number][];
  best_web_slots: BestSlot[];
  best_ig_slots: BestSlot[];
}

export interface SocialPostSummary {
  id: string;
  platform: string;
  published_at: string;
  title_excerpt: string;
  permalink: string;
  media_type: string;
  likes: number;
  comments: number;
  shares: number;
  saved: number;
  reach: number;
  views: number;
  interactions: number;
  engagement_rate_pct: number;
}

export interface SeoDailyPoint {
  date: string;
  clicks: number;
  impressions: number;
  ctr_pct: number;
  avg_position: number;
}

export interface SeoQueryItem {
  query: string;
  top_page: string;
  clicks: number;
  impressions: number;
  ctr_pct: number;
  avg_position: number;
  potential_extra_clicks?: number;
}

export interface AudienceDailyPoint {
  date: string;
  platform: string;
  followers: number;
  media_count: number;
  profile_views: number;
}

export interface FormatBenchmark {
  media_type: string;
  posts_count: number;
  avg_likes: number;
  avg_comments: number;
  avg_saved: number;
  avg_shares: number;
  avg_views: number;
  avg_engagement_rate_pct: number;
}

export interface DashboardPayload {
  project: ProjectInfo;
  range_days: number;
  tz_offset_hours: number;
  generated_at: string;
  kpis: DashboardKpis;
  daily_web: DailyWebPoint[];
  sources: SourceItem[];
  devices: DeviceItem[];
  top_pages: TopPageItem[];
  heatmaps: HeatmapsPayload;
  posts: SocialPostSummary[];
  seo: {
    daily: SeoDailyPoint[];
    top_queries: SeoQueryItem[];
    opportunities: SeoQueryItem[];
  };
  audience: {
    daily: AudienceDailyPoint[];
    formats: FormatBenchmark[];
  };
}

export interface PostLifecyclePoint {
  hour_since_publish: number;
  captured_at: string;
  local_label: string;
  likes: number;
  comments: number;
  shares: number;
  saved: number;
  reach: number;
  views: number;
  delta_likes: number;
  delta_comments: number;
  delta_views: number;
  delta_interactions: number;
  ig_web_visits: number;
  all_web_visits: number;
}

export interface PostLifecyclePayload {
  post: {
    id: string;
    project_id: string;
    platform: string;
    published_at: string;
    title_excerpt: string;
    permalink: string;
    media_type: string;
  };
  correlated_ig_web_visits: number;
  points: PostLifecyclePoint[];
}
