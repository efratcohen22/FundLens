// Mirrors backend/app/schemas/__init__.py and ai/models.py.
export type Status = "supported" | "proxy" | "unsupported";
export type Unit = "eur" | "eur2" | "percent" | "count" | "number";

export interface MetricValue {
  id: string;
  name: string;
  unit: Unit;
  status: Status;
  value: number | null;
  formatted: string;
  definition: string;
  limitations: string;
  reason: string | null;
  alternatives: string[];
  ignores_date_filter: boolean;
}

export interface MetricDefinition {
  id: string;
  name: string;
  group: string;
  status: Status;
  unit: Unit;
  definition: string;
  formula: string;
  view: string | null;
  denominator: string | null;
  filters: string;
  exclusions: string;
  currency: string;
  time_grain: string;
  null_handling: string;
  zero_handling: string;
  limitations: string;
  reason: string | null;
  alternatives: string[];
  synonyms: string[];
  sql: string | null;
  dax: string | null;
}

export interface TrendPoint {
  month: string;
  is_stable_window: boolean;
  collected: number;
  individual: number;
  matched: number;
  donations: number;
}

export interface Breakdown {
  dimension: string;
  metrics: string[];
  rows: Record<string, string | number | null>[];
}

export interface BackerPoint {
  month: string;
  new_backers: number;
  returning_backers: number;
  returning_share: number | null;
  is_stable_window: boolean;
}

export interface GiftBand {
  gift_band: string;
  gifts: number;
  amount: number;
  share_of_gifts: number;
  share_of_amount: number;
}

export interface CohortCell {
  launch_quarter: string;
  campaigns: number;
  week: number;
  cumulative_share: number;
}

export interface Campaign {
  campaign_key: number;
  campaign_name: string;
  url: string | null;
  funding_type: string;
  category: string;
  language: string;
  legal_type: string;
  published_date: string;
  finished_date: string;
  duration_days: number;
  is_successful: boolean;
  min_goal: number;
  collected_amount: number;
  pledged_amount: number;
  matched_collected: number;
  goal_achievement: number;
  backers: number;
  new_backers: number | null;
  returning_backers: number | null;
  days_to_goal: number | null;
}

export interface CampaignPage {
  items: Campaign[];
  total: number;
  page: number;
  page_size: number;
}

export interface CampaignDetail {
  campaign: Campaign;
  daily: { day: string; individual: number; matched: number }[];
}

export interface FilterOptions {
  funding_types: string[];
  categories: string[];
  date_min: string;
  date_max: string;
  stable_start: string;
  stable_end: string;
}

export interface EtlRun {
  run_id: number;
  started_at: string;
  finished_at: string | null;
  status: string;
  rows_extracted: number | null;
  rows_loaded: number | null;
  rows_quarantined: number | null;
  duration_seconds: number | null;
}

export interface EtlStatus {
  last_success: EtlRun | null;
  runs: EtlRun[];
}

export interface DataQuality {
  last_run: EtlRun | null;
  issues: {
    rule_code: string;
    severity: "error" | "warning" | "info";
    entity: string;
    description: string;
    action: string;
    record_count: number;
    amount_eur: number | null;
  }[];
  reconciliation: {
    check_name: string;
    expected: number;
    actual: number;
    difference: number;
    passed: boolean;
    note: string | null;
  }[];
  columns: {
    source_table: string;
    column_name: string;
    row_count: number;
    missing_count: number;
    distinct_count: number;
    completeness: number;
  }[];
}

export interface SourceInfo {
  title: string;
  doi: string;
  version: string;
  license: string;
  url: string;
  files: { name: string; bytes: number; sha256: string }[];
}

export interface AssistantInfo {
  mode: "live" | "demo";
  model: string | null;
  suggested_questions: string[];
}

/** The plan is sent back unchanged with a follow-up question; the page never reads it. */
export type Plan = Record<string, unknown>;

export interface AssistantAnswer {
  mode: "live" | "demo";
  question: string;
  status: "answered" | "not_supported" | "refused" | "failed";
  direct_answer: string;
  evidence: string[];
  date_range: string | null;
  metrics: { id: string; name: string; status: Status; unit: Unit; definition: string; limitations: string }[];
  sources: string[];
  sql: string | null;
  sql_parameters: Record<string, unknown>;
  rows: Record<string, string | number | boolean | null>[];
  chart: { type: "bar" | "line" | "stat"; x: string | null; y: string[] } | null;
  limitations: string[];
  recommendations: string[];
  checks: { name: string; passed: boolean; detail: string }[];
  suggested_questions: string[];
  plan: Plan | null;
  latency_ms: number;
  model: string | null;
}
