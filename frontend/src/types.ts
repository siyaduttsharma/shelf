export type MediaType = "movie" | "podcast" | "article";

export interface MediaItem {
  id: number;
  title: string;
  creator: string;
  type: MediaType;
  rating: number;
  notes: string;
  consumed_at: string;
  cover_url: string;
}

export interface Recommendation {
  title: string;
  creator: string;
  type: MediaType;
  duration: string;
  reasoning: string;
  cover_url: string;
  url?: string;
}

export interface RecEvent {
  type: "recommendation";
  data: Recommendation;
  guardrail_score: number;
  verified_source: string;
  verification_id: string | null;
  attempt: number;
  layers: Record<string, number>;
  cited: string | null;
}

export interface Intercepted {
  title: string;
  type: MediaType;
  guardrail_score: number;
  reasons: string[];
}

export interface DoneSummary {
  run_id: string;
  mode: string;
  requested: number;
  delivered: number;
  intercepted: number;
  attempts: number;
  avg_guardrail_score: number;
  total_ms: number;
  guardrail_ms: number;
  intercepted_titles: string[];
}

export type StreamEvent =
  | { type: "status"; content: string; mode?: string }
  | { type: "eval_alert"; content: string; intercepted: Intercepted[] }
  | RecEvent
  | { type: "done"; summary: DoneSummary }
  | { type: "error"; content: string };

export interface EvalRow {
  run_id: string;
  prompt: string;
  attempt: number;
  title: string;
  creator: string;
  type: MediaType;
  guardrail_score: number;
  layers: { l1: number; l2: number; l3: number };
  passed: boolean;
  verified_source: string | null;
  verification_id: string | null;
  reasons: string[];
  latency_ms: number;
}

export interface EvalSummary {
  candidates_scored: number;
  delivered: number;
  intercepted: number;
  pass_rate: number;
  avg_guardrail_score: number;
  avg_layer_scores: Record<string, number>;
  runs: number;
  avg_run_latency_ms: number;
  avg_guardrail_latency_ms: number;
  recent: EvalRow[];
}
