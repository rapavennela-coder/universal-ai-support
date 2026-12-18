export interface User {
  id: string
  email: string
  role: string
  is_active: boolean
  created_at: string
}

export interface ApiKey {
  id: string
  name: string
  key_prefix: string
  status: string
  last_used_at: string | null
  expires_at: string | null
  created_at: string
}

export interface Application {
  id: string
  name: string
  app_type: string
  description: string
  environment: string
  integration_details: Record<string, unknown>
  contact_email: string
  status: string
  rate_limit_rpm: number
  created_at: string
  api_keys?: ApiKey[]
  document_count?: number
  investigation_count?: number
}

export interface PipelineStep {
  stage: string
  status: 'pending' | 'running' | 'done' | 'failed' | 'skipped'
  detail: string
  ts?: string | null
}

export interface Evidence {
  source: string
  document_id: string | null
  page: number | null
  score: number
  excerpt: string
}

export interface InvestigationResult {
  problem_summary: string
  symptoms: string[]
  root_cause: string
  root_cause_confidence: number
  facts: string[]
  hypotheses: string[]
  evidence: Evidence[]
  investigation_steps: string[]
  recommended_solution: string
  solution_steps: string[]
  verification_steps: string[]
  prevention: string[]
  missing_information: string[]
  confidence: number
  mode: 'live' | 'mock'
  model_used: string
  requires_authorization: boolean
  authorized_actions: string[]
  verification?: { is_grounded: boolean; notes: string }
}

export interface Investigation {
  id: string
  request_id: string
  application_id: string
  status: string
  stage: number
  priority: string
  problem_summary: string
  confidence: number
  steps: PipelineStep[]
  error: string
  created_at: string
  started_at: string | null
  completed_at: string | null
  result?: InvestigationResult | null
  classification?: { category?: string; severity?: string; summary?: string }
}

export interface DocumentItem {
  id: string
  application_id: string
  filename: string
  doc_type: string
  size_bytes: number
  status: string
  error: string
  chunk_count: number
  meta_info: Record<string, unknown>
  created_at: string
}

export interface Paginated<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface Overview {
  total_applications: number
  active_applications: number
  total_investigations: number
  completed_investigations: number
  failed_investigations: number
  in_progress_investigations: number
  avg_resolution_seconds: number
  total_documents: number
  indexed_documents: number
  active_api_keys: number
  demo_mode: boolean
  investigations_last_7d: { date: string; count: number }[]
  top_categories: { category: string; count: number }[]
}

export interface FeedbackItem {
  id: string
  investigation_id: string
  application_id: string
  rating: number
  resolution_worked: boolean | null
  comment: string
  created_at: string
}
