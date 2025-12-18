import { apiClient } from './client';
import type { Case, CaseListResponse } from '@/types';

export const casesApi = {
  list: () => apiClient.get<CaseListResponse>('/cases'),

  get: (id: string) => apiClient.get<Case>(`/cases/${id}`),

  create: (data: { name: string; description?: string }) =>
    apiClient.post<Case>('/cases', data),

  update: (id: string, data: { name?: string; description?: string }) =>
    apiClient.put<Case>(`/cases/${id}`, data),

  delete: (id: string) => apiClient.delete(`/cases/${id}`),
};
