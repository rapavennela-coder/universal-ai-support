import { api, setToken, getToken } from './api'

export { setToken, getToken }
import type {
  Application, DocumentItem, FeedbackItem, Investigation,
  InvestigationResult, Overview, Paginated,
} from '../types'

export const authService = {
  async login(email: string, password: string) {
    const { data } = await api.post('/auth/login', { email, password })
    return data as { access_token: string; refresh_token: string; role: string; email: string }
  },
  async me() {
    const { data } = await api.get('/auth/me')
    return data
  },
}

export const appService = {
  async list(page = 1, pageSize = 50) {
    const { data } = await api.get('/applications', { params: { page, page_size: pageSize } })
    return data as Paginated<Application>
  },
  async get(id: string) {
    const { data } = await api.get(`/applications/${id}`)
    return data as Application
  },
  async create(payload: Partial<Application>) {
    const { data } = await api.post('/applications', payload)
    return data as Application
  },
  async update(id: string, payload: Partial<Application>) {
    const { data } = await api.patch(`/applications/${id}`, payload)
    return data as Application
  },
  async remove(id: string) {
    await api.delete(`/applications/${id}`)
  },
  async createApiKey(id: string, name = 'default') {
    const { data } = await api.post(`/applications/${id}/api-keys`, null, { params: { name } })
    return data as { api_key: string } & { id: string }
  },
  async revokeApiKey(appId: string, keyId: string) {
    await api.delete(`/applications/${appId}/api-keys/${keyId}`)
  },
}

export const knowledgeService = {
  async upload(applicationId: string, file: File) {
    const form = new FormData()
    form.append('file', file)
    const { data } = await api.post('/knowledge/upload', form, {
      params: { application_id: applicationId },
    })
    return data
  },
  async list(applicationId?: string, page = 1, pageSize = 50) {
    const { data } = await api.get('/knowledge/documents', {
      params: { application_id: applicationId, page, page_size: pageSize },
    })
    return data as Paginated<DocumentItem>
  },
  async remove(id: string) {
    await api.delete(`/knowledge/documents/${id}`)
  },
}

export const investigationService = {
  async list(params: { application_id?: string; status?: string; page?: number; page_size?: number } = {}) {
    const { data } = await api.get('/investigations', { params: { page_size: 50, ...params } })
    return data as Paginated<Investigation>
  },
  async get(id: string) {
    const { data } = await api.get(`/investigations/${id}`)
    return data as Investigation
  },
}

export const analyticsService = {
  async overview() {
    const { data } = await api.get('/analytics/overview')
    return data as Overview
  },
}

export const feedbackService = {
  async list(page = 1, pageSize = 50) {
    const { data } = await api.get('/feedback', { params: { page, page_size: pageSize } })
    return data as Paginated<FeedbackItem>
  },
  async submit(investigationId: string, rating: number, resolutionWorked: boolean | null, comment: string, apiKey?: string) {
    const headers = apiKey ? { 'X-API-Key': apiKey } : {}
    const { data } = await api.post(
      '/feedback',
      { investigation_id: investigationId, rating, resolution_worked: resolutionWorked, comment },
      { headers },
    )
    return data
  },
}

export type { InvestigationResult }
