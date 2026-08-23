import api from '../../../services/api';

export const salesService = {
    list: async (params = {}) => (await api.get('/sales/', { params })).data,
    get: async (id) => (await api.get(`/sales/${id}`)).data,
    create: async (payload) => (await api.post('/sales/', payload)).data,
    confirm: async (id) => (await api.post(`/sales/${id}/confirm`)).data,
    cancel: async (id) => (await api.post(`/sales/${id}/cancel`)).data,
};
