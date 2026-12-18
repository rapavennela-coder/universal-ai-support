/**
 * Universal AI Support — JavaScript/TypeScript SDK.
 * Zero-dependency (fetch) client for the Universal AI Support System API.
 */

export interface InvestigatePayload {
  problem: string
  errorMessage?: string
  stackTrace?: string
  logs?: string
  environmentInfo?: Record<string, unknown>
  metadata?: Record<string, unknown>
  priority?: 'low' | 'normal' | 'high' | 'critical'
  requestId?: string
}

export interface Ticket {
  investigation_id: string
  request_id: string
  status: string
  stages: string[]
  mode: 'live' | 'mock'
  idempotent_replay?: boolean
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
}

export interface InvestigationStatus {
  id: string
  status: string
  stage: number
  error: string
  steps: { stage: string; status: string; detail: string }[]
}

export class UniSupportError extends Error {
  constructor(public status: number, public detail: string) {
    super(`HTTP ${status}: ${detail}`)
  }
}

export class UniSupport {
  constructor(
    private baseUrl: string,
    private apiKey: string,
    private pollIntervalMs = 1000,
    private pollTimeoutMs = 300000,
  ) {
    this.baseUrl = baseUrl.replace(/\/$/, '')
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const resp = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers: {
        'X-API-Key': this.apiKey,
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
    if (!resp.ok) {
      let detail = await resp.text()
      try { detail = (await resp.json()).detail ?? detail } catch { /* keep text */ }
      throw new UniSupportError(resp.status, detail)
    }
    if (resp.status === 204) return undefined as T
    return (await resp.json()) as T
  }

  async investigate(payload: InvestigatePayload): Promise<Ticket> {
    return this.request<Ticket>('POST', '/support/investigate', {
      problem: payload.problem,
      error_message: payload.errorMessage ?? '',
      stack_trace: payload.stackTrace ?? '',
      logs: payload.logs ?? '',
      environment_info: payload.environmentInfo ?? {},
      metadata: payload.metadata ?? {},
      priority: payload.priority ?? 'normal',
      request_id: payload.requestId ?? crypto.randomUUID(),
    })
  }

  async getInvestigation(id: string): Promise<InvestigationStatus> {
    return this.request<InvestigationStatus>('GET', `/support/investigations/${id}`)
  }

  async getResult(id: string): Promise<InvestigationResult> {
    return this.request<InvestigationResult>('GET', `/support/investigations/${id}/result`)
  }

  async waitForResult(id: string): Promise<InvestigationResult> {
    const deadline = Date.now() + this.pollTimeoutMs
    while (Date.now() < deadline) {
      const inv = await this.getInvestigation(id)
      if (inv.status === 'completed') return this.getResult(id)
      if (inv.status === 'failed') throw new UniSupportError(500, `investigation failed: ${inv.error}`)
      await new Promise((r) => setTimeout(r, this.pollIntervalMs))
    }
    throw new Error(`investigation ${id} did not finish in time`)
  }

  async uploadDocument(filename: string, content: string | Blob): Promise<{ document_id: string }> {
    const data = typeof content === 'string' ? new Blob([content]) : content
    const resp = await fetch(`${this.baseUrl}/knowledge/upload`, {
      method: 'POST',
      headers: { 'X-API-Key': this.apiKey },
      body: (() => { const form = new FormData(); form.append('file', data, filename); return form })(),
    })
    if (!resp.ok) throw new UniSupportError(resp.status, await resp.text())
    return resp.json()
  }

  async sendFeedback(
    investigationId: string,
    rating: number,
    resolutionWorked?: boolean,
    comment = '',
  ): Promise<void> {
    await this.request('POST', '/feedback', {
      investigation_id: investigationId,
      rating,
      resolution_worked: resolutionWorked ?? null,
      comment,
    })
  }
}
