export type Scope = "google_play" | "app_store" | "all_stores";
export type Sentiment =
  | "positive"
  | "neutral"
  | "negative"
  | "mixed"
  | "uncertain";
export type Distribution = {
  denominator: number;
  counts: Record<Sentiment, number>;
  shares: Record<Sentiment, number>;
};
export type Theme = {
  theme_id: string;
  name: string;
  count: number;
  share_of_eligible: number;
};
export type Metrics = {
  theme_metrics: {
    eligible: number;
    processed: number;
    failed: number;
    topic_coverage: number;
    themes: Theme[];
    outcomes: Record<string, number>;
  };
  sentiment: Distribution;
  sentiment_by_theme: Record<string, Distribution>;
  store_counts: Record<string, number>;
};
export type Comparison = {
  status: string;
  reasons: string[];
  warnings: string[];
  previous?: {
    week: string;
    theme_metrics: Metrics["theme_metrics"];
    sentiment: Distribution;
  };
  theme_changes?: {
    theme_id: string;
    name: string;
    current_count: number;
    previous_count: number;
    current_denominator: number;
    previous_denominator: number;
    percentage_point_change: number;
  }[];
  sentiment_changes?: {
    sentiment: Sentiment;
    current_count: number;
    previous_count: number;
    percentage_point_change: number;
  }[];
  sentiment_changes_by_theme?: Record<
    string,
    {
      status: string;
      reason?: string;
      current_denominator: number;
      previous_denominator: number;
      changes?: { sentiment: Sentiment; percentage_point_change: number }[];
    }
  >;
};
export type Group = {
  id: string;
  name: string;
  count: number;
  previous_count: number | null;
  recurring: boolean;
  refs: string[];
  hypothesis: string;
};
export type Analytics = {
  metrics: Metrics;
  comparison: Comparison;
  journeys: Record<string, number>;
  feedback: Record<string, number>;
  requests: Group[];
  experiences: Group[];
  ungrouped_requests: number;
};
export type Evidence = {
  id: string;
  store: string;
  date: string;
  title: string;
  text: string;
  truncated: boolean;
  rating: number | null;
  theme: string | null;
  sentiment: Sentiment;
  journey: string;
  feedback: string[];
};
export type Pulse = {
  analysis_id?: string;
  execution_id?: string;
  week_start: string;
  week_end: string;
  eligible_reviews: number;
  processed_reviews: number;
  coverage_note: string;
  themes: { theme_id: string; name: string; count: number; share: number }[];
  quotes: {
    store: string;
    review_ref: string;
    quote: string;
    polarity: string;
    theme_id: string;
  }[];
  actions: { text: string; theme_id: string; evidence_refs: string[] }[];
  working_well: string;
  provisional: boolean;
  shortages: string[];
  trend_note?: string | null;
};
export type Week = {
  week: string;
  pulse: Pulse;
  markdown: string;
  word_count: number;
  human_accepted: boolean;
  analytics: Record<Scope, Analytics>;
  evidence: Evidence[];
  report_version?: string;
  run?: {
    id: string;
    created_at: string;
    status: string;
    stages: { name: string; status: string; seconds: number }[];
    effects: { name: string; state: string; body_verified: boolean }[];
    document_url: string | null;
  };
};
export type DashboardData = {
  version: "frontend-1";
  generated_at: string;
  latest_week: string;
  weeks: Week[];
};

export type DeliveryHistory = {
  enabled: boolean;
  items: {
    id: string;
    day: string;
    week: string;
    state: string;
    created: number;
    updated: number;
  }[];
};
