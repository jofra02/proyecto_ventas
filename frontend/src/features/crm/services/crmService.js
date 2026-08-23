import api from '../../../services/api';

export const crmService = {
    list: async (params = {}) => (await api.get('/customers/', { params })).data,
    create: async (payload) => (await api.post('/customers/', payload)).data,
    update: async (id, payload) => (await api.put(`/customers/${id}`, payload)).data,
    getLedger: async (customerId) =>
        (await api.get(`/accounts-receivable/${customerId}/ledger`)).data,
    getBalance: async (customerId) =>
        (await api.get(`/accounts-receivable/${customerId}/balance`)).data,
};
