import axios from 'axios'

const API_BASE_URL = '/api/v1'

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

export const reconciliationAPI = {
  reconcile: async (sourceA, sourceB, strategy = 'strict') => {
    const formData = new FormData()
    formData.append('source_a', sourceA)
    formData.append('source_b', sourceB)
    formData.append('strategy', strategy)

    const response = await apiClient.post('/reconcile', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    })
    return response.data
  },

  getHistory: async (limit = 100) => {
    const response = await apiClient.get('/history', {
      params: { limit },
    })
    return response.data
  },

  getMismatches: async (jobId, page = 1, pageSize = 50) => {
    const response = await apiClient.get(`/reports/${jobId}/mismatches`, {
      params: { page, page_size: pageSize },
    })
    return response.data
  },

  downloadReport: (jobId) => {
    return `${API_BASE_URL}/reports/${jobId}/download`
  },

  healthCheck: async () => {
    const response = await apiClient.get('/health')
    return response.data
  },
}

export default apiClient